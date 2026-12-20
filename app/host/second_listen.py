"""One bounded retry on under-covered speech. Reuse the resident Japanese model."""
from collections import deque
import re,time
import turn_repair as repair
from jp_asr import clean
import inside,recover

# Low evidence can mean a large negative log probability, old tokens spilling
# across the cut, or many voiced frames before the first genuine syllable.
_EMPTY=re.compile(r'^[あーっうはぇおんふフエアスッァ]+$')
_STUB=re.compile(r'^(?:たけど|でした|んです|します|ます|まし|です|でした|だろう|ろう|けど|だけど|だが|ません|ました|だよ|だぞ|かりました|だね|たから|いと)$')
_HANG=re.compile('^(?:が|を|には|では|の|にも|とは|でも)(?:ない|ないの|なくて|なかった|ある|あった|できない|いる|いい|ください|ほしい|いない|んだ|だよ)$')
_PROTECTED=re.compile('待っ|待て|やめ|止め|止ま|怖|恐い|痛|やだ|いや|イヤ|嫌|だめ|ダメ|駄目|無理|しないで|ないで|するな|くれ|ません|ないよ|違う|離し|放し|^(?:うん|ええ|いいよ|行く|好き|まだ|大丈夫|はい|いいえ|ない|だいじょうぶ)[よね]?$')
class Limit:
    def __init__(self):
        self.spent=deque()
    def take(self,n,now,*,optional=False):
        # Use monotonic time throughout, even across seeks.
        while self.spent and now-self.spent[0][0]>=60:self.spent.popleft()
        if self.spent and now-self.spent[-1][0]<1.05:return False
        # Keep one slot and enough seconds for an actual gap or clipping.
        if len(self.spent)>=(5 if optional else 6) or n+sum(t[1] for t in self.spent)>16000*(10 if optional else 13):return False
        self.spent.append((now,n));return True

    def confirm_same(self,n,now,charged):
        # A second boundary may recheck that exact gap once, at full cost.
        # The inter-turn cooldown still applies to every different gap.
        if (not self.spent or self.spent[-1] is not charged or now<charged[0] or
                now-charged[0]>.36 or n>charged[1] or n<1):return False
        if len(self.spent)>=6 or n+sum(z[1]for z in self.spent)>13*16000:return False
        self.spent.append((now,n))
        return True

def optional_score(reason,job,text):
    # Spend a reserved slot on a clipped conjugation at the start of
    # an overlapping turn. The other score and replacement tests still
    # apply. This does not increase the 6-pass/13-second total budget.
    if reason in ('isolate','island_voice'):return True
    if reason!='score':return False
    clipped=(job.get('cut') and re.fullmatch(
        r'[いきぎしじちにびみりれけせめね]ま(?:した|して|す)(?:よ|ね|か)?',text))
    return not clipped

def plan(job,ja,text,p,prev,words):
    if job.get('acoustic_choice') or job.get('partial') or job.get('cancelled') or 'confirmed' in job:return
    if job.get('masked') and ja==text:
        head=inside.masked_front(job,text,words)
        if head:return head
    if job.get('gap') or job.get('rescue'):return
    cut=job.get('cut',0)
    data=job['data'][cut*512:]
    sec=len(data)/16000
    voice=job['voice']
    if ja and text==ja and sec>=.7 and job['confidence']>=.43:
        probe=inside.cut_tail(job,text,words,prev)
        if probe:return probe
    if (not ja and job.get('masked') and not cut and voice>=18 and job['confidence']>=.68
        and p<-.68 and job.get('onset',0)>=14):
        tail=data[(job['onset']-9)*512:]
        if 12800<=len(tail)<=41300:return 'voiced',tail
    restore=recover.plan(job,text,ja)
    if restore and restore[0]=='stem':return restore
    if voice<11 or job['confidence']<.43 or sec<.58:return
    island=job.get('island',0)
    if (island and not cut and ja and len(words)>=3 and words[0][1]<.12
        and words[1][1]>(island+5)*.032 and p<-.23):
        return 'island',data[:island*512]
    if (cut and sec>=3.8 and voice>=46 and len(words)>=5 and ja
        and words[0][1]<.16 and 1.23<=words[1][1]-cut*.032<=2.4
        and job.get('first_voice',0)>=13):
        # A voiced onset followed by a small pause, even though the decoder
        # starts its second token much later. Probe just that short first turn.
        margin=-.04 if job.get('restart') and words[1][1]-cut*.032>=1.65 else .21
        return 'valley',data[:round((words[1][1]-cut*.032+margin)*16000)]
    if (not cut and sec>=3.85 and voice>=38 and len(words)>=3 and ja and
            words[1][1]>=2.55 and len(ja)<sec*2.1):
        # Transducers often place token 1 at frame zero. Use token 2 to
        # delimit a blind spot, and require acoustic evidence at its left.
        until=min(sec/2+.375,words[1][1]-.08,3.3)
        if job.get('first_voice',0)>=10 and until>=1.45:
            return 'prefix',data[:round(until*16000)]
    if ja and ja==text:
        piece=inside.plan(job,ja,words)
        if piece:return piece
    if ja and not _PROTECTED.search(text):
        candidate=repair.boundary(job,words,text,ja)
        if candidate:return candidate
    if sec>3.8 or (ja and _PROTECTED.search(text)):return
    # An orphaned kana, a recycled tail or the particle half of a
    # construction can score highly even if fresh speech was not covered.
    if cut and voice>=16 and sec>=.75 and len(text)<=7:
        repeated=prev and len(text)>=2 and prev.endswith(text)
        fragment=(re.fullmatch('[ゃゅょャュョっッぁぃぅぇぉ]+',text)
                  or re.match('^[はをがにのと](?=[一-鿿]{2,})',text))
        if (repeated and not re.fullmatch('うん|いや|だめ|ダメ|まだ|好き|はい|行く|大丈夫',text)) or fragment:
            onset=job.get('onset',0)
            return 'boundary',data[max(0,onset-9)*512:]
    if cut and voice>=16 and (not text or (prev and prev.endswith(text) and len(text)<6)
            or _STUB.fullmatch(text) or _HANG.fullmatch(text)):
        # With an empty trimmed result, center the retry on speech, with
        # the same consonant margin as the normal nine-frame VAD lead.
        onset=job.get('onset',0)
        if not text and 12<=onset and sec<2.4 and sec-.032*onset>=.65:
            data=data[(onset-9)*512:]
        return 'overlap',data
    if not ja and (not text or job.get('sound_hits') or len(text)>2 and not _EMPTY.fullmatch(text)):
        find=repair.isolate(job,text,p)
        if find:return find
    if _EMPTY.fullmatch(text) or not text:return
    if not ja and p<-.45 and voice>=15:
        return 'filtered',data if cut else data[3072:]
    if ja and p<-.38 and voice>=18 and len(ja)>=2 and not _EMPTY.fullmatch(ja):
        return 'score',data if cut else data[3072:]

def resolve(reason,ja,text,p,prev,other,score,job):
    if not ja and other:
        short=repair.restored(job,other,score,prev,reason)
        if short:return short
    if reason=='isolate':return ja
    if not other or score<-.39 or _EMPTY.fullmatch(other) or _STUB.fullmatch(other):return ja
    if prev.endswith(other) or (ja and ja==other):return ja
    if reason in ('boundary','score','overlap') and _PROTECTED.search(text):return ja
    if reason=='boundary':
        # Require new content actually heard in the isolated pass. Never
        # swap an instruction, polarity marker or a clearly repeated reply.
        if re.search('やめ|いや|嫌|ダメ|だめ|くれ|ません|ない|なよ|するな|ろよ|待っ|てよ|無理|いいよ|いけな|よね|やだ|違う',text):return ja
        if score<-.24 or len(other)<3 or other in prev or other in text:return ja
        if ja and other.endswith(ja) and len(other)>len(ja):
            return other if score>=p-.14 else ja
        if not ja or (prev.endswith(text) and score>p+.15):
            if re.search('[一-鿿ァ-ヺ]',other) and len(other)>=4:return other
        return ja
    if reason in ('restart','island','prefix','valley'):
        more=repair.merge(other,ja,prev,score,reason)
        if more:return more
        if reason=='restart':return ja
    if reason=='island':
        # Two independent bursts; no inferred word or topic from context.
        if (not 2<=len(other)<=6 or score<-.14 or other in ja or ja in other
            or other in prev or other[-1]==ja[0] or re.search('([ぁ-ヺ])\\1|[をがにのはでと]$',other)):
            return ja
        return other+'。'+ja
    if reason=='valley':
        if score<-.195 or other in ja or other in prev or len(other)>8:return ja
        if re.fullmatch(r'(?:もう|まだ|あっ|ねえ)?(?:来た|やめて|だめ|ダメ|駄目|無理|だめだ|怖い|痛い|待って|待て|よかった|いやだ|やだ|いや|すごい|早く|なに|何で|もっと|見て|放して|離して|お願い|行くよ|行くぞ|いく|うそ|やめろ|ごめん)',other):
            return other+'。'+ja
        return ja
    if reason=='prefix':
        if (len(other)<3 or score<-.235 or other in ja or ja in other or
            not re.search('[一-鿿ァ-ヶ]',other) or re.search(r'(?:うう|ああ|んん|っっ)',other)):return ja
        if any(other[-n:]==ja[:n] for n in range(2,min(len(other),len(ja))+1)):return ja
        # A complete clause can precede the existing caption without changing its action.
        question=re.search('どこ|誰|なぜ|どうして|いつ|ですか$|ますか$|なのか$|何だ$',other)
        if not question and not re.search(r'(?:ます|ない|だよ|だぞ|です|だった|った|だめ|ダメ|駄目|待って|やめて|ください|助けて)$',other):return ja
        return other+('？' if question else '。')+ja
    if reason=='overlap' and _STUB.fullmatch(text) and re.fullmatch('[ぁ-んァ-ヶー]{2,5}(?:ちゃん|さん|くん)',other) and score>-.31:return other
    if len(other)<3 or len(other)>max(7,(len(job['data'])-job.get('cut',0)*512)//1350):return ja
    if re.search('(?:たくない|ないで|嫌だ|ダメ|やめて|やめろ|ほしくない|するな)',ja) and not ('ない' in other or ja in other):return ja
    if reason=='overlap':
        if _HANG.fullmatch(text):return other if other.endswith(text) and len(other)>len(text) else ja
        if _STUB.fullmatch(text) and ja and not prev.endswith(text) and text not in other and score<-.24:return ja
        if len(other)>len(ja) and (re.search('[一-鿿ァ-ヺ]',other) or score>-.19):return other
    if reason=='filtered':
        if not (re.search('[一-鿿]',other) or re.search('(?:ちゃん|さん|くん|ないで|だめ|ダメ|待って|やめて|ごめん)$',other)):return ja
        if other[0]!=text[0] and score<-.21:return ja
        return other
    # Re-score an impoverished kana tail only if the isolated decode has
    # a substantial lexical head. Preserve negation, commands and refusals.
    if (reason=='score' and job.get('cut') and re.fullmatch('[ぁ-ん]{1,2}',ja)
        and not re.search('ない|なかった|なく|否|いや|嫌|だめ|やだ|だろ|やめ|無理|違|待|止|せん|ぬ|ず',other)
        and not re.search('いや|やだ|だめ|だっ|やめ|うん|ええ|ぬ|ず|ない|なよ|待|嫌|ねえ',ja)
        and score>-.18 and score>p+.23 and len(other)>=5
        and len(re.findall('[一-鿿]',other))>=2 and re.search('[はがをにも]$',other)):
        return other
    # The isolated decode agrees on the entire prefix but not on a
    # poorly supported appended noun. Do not truncate predicates or negation.
    if (reason=='score' and not job.get('cut') and score>=p+.15 and
        len(other)>=4 and ja.startswith(other) and other[-1] in 'がをにはもとで' and
        re.fullmatch('[一-鿿]{1,3}',ja[len(other):]) and not re.search('無|否|不|嫌|禁|未',ja[len(other):])
        and job.get('uncertain_suffix',False)):
        return other
    if reason=='score' and score>p+.16 and len(other)>=len(ja) and any(t in other for t in ja if t not in 'がでもにとなをのは'):
        if re.search('ない|ません|いや|嫌|やめ|だめ|ダメ|なく|いけ|やだ|無理|ないと|違う',ja+other):return ja
        return other
    return ja

def within_budget(reason,samples,elapsed,wait,load):
    # Keep a common ASR envelope. For short isolated onsets only, move
    # unused retry time to the first pass. Do not grant the extra slack to
    # a whole-utterance decode, a backlogged engine, or slow preparations.
    if elapsed<=.275:return True
    if (reason not in ('prefix','valley','island','inside','voiced') or samples>32000
            or wait>.02 or load>.48 or elapsed>.38):return False
    return elapsed+wait+.05*samples/16000<=.46

def listen(engine,job,stamp,wait,ja,text,p,prev):
    words=getattr(engine.model,'last_words',())
    cand=plan(job,ja,text,p,prev,words)
    if job.get('acoustic_choice'):return ja
    if not cand:
        # Short, supported contextual terms may have been rejected by a
        # generic rescue filter. No extra pass or prompt is needed.
        if not ja and job.get('rescue') and not job.get('masked') and not job.get('weak_turn') and not job.get('gap'):
            return repair.restored(job,text,p,prev,'short') or ja
        return ja
    reason,data=cand
    # In economical mode the original complete utterance wins when
    # confidence alone is low. Keep actual gaps, broken words, weak replies
    # and scarce acoustic evidence, including refusals.
    if (getattr(getattr(engine,'seg',None),'eco',False)
            and reason=='score' and ja and not job.get('sound_hits')
            and not (_PROTECTED.search(text) or inside._CRITICAL.search(text) or inside._NEG.search(text))):
        engine.counters['saved_retry']=engine.counters.get('saved_retry',0)+1
        return ja
    engine.counters['uncertain']+=1
    clock=time.monotonic()
    heat,pressure=engine.budget.sample()
    if (engine.stopping or job['gen']!=engine.generation or engine.mt_busy.is_set()
        or not engine.decoded.empty() or not engine.tasks.empty() or heat!=0 or pressure not in (1,2)
        or wait>.055 or engine.budget.load>.69
        or not (within_budget(reason,len(data),clock-stamp,wait,engine.budget.load)
          or (reason in ('restart','overlap','boundary','score','prefix','valley','inside','voiced') and wait<.018
              and clock-stamp<.38 and clock-stamp+len(data)/16000*.057<.487 and engine.budget.load<.54))
        or not engine.retry_limit.take(len(data),clock,optional=optional_score(reason,job,text))):
        engine.counters['retry_deferred']+=1
        return ja
    engine.counters['second_pass']+=1
    try:
        s,score,q=engine.model.decode(data)
        if engine.stopping or job.get("cancelled") or engine.generation!=job["gen"]:return ja
        other=clean(s,score,dict(job,data=data))
        if (reason=='score' and other and ja.startswith(other) and len(ja)==len(words)>len(other)
            and max(t[2] for t in words[len(other):])<-.64):
            job['uncertain_suffix']=True
        calibrated=repair.initial_support(other,getattr(engine.model,'last_words',()),score,reason)
        if reason in ('stem','island_voice'):
            best=recover.choose(reason,ja,other,score,engine.model.last_words,prev)
        elif reason=='voiced':
            best=inside.restore_unread(job,other,score) or ja
        elif reason=='stub':
            best=inside.extend(job,ja,other,score,prev)
            if best!=ja:job['repair_cue']=True
        elif reason=='inside':
            engine.counters['inside_pass']+=1
            # A new denial needs support on the isolated audio itself.
            hits={}
            if other and (inside.conditional(other) or inside._NEG.search(other) or inside._CRITICAL.search(other)) and engine.ear and engine.model.frameset is not None:
                node=engine.ear.head
                hits=node.infer(engine.model.frameset[0])
                job['local_hits']=[k for k,(prob,_)in hits.items() if prob>=node.th]
            best=(inside.marked_fragment(ja,other,score,prev,job)
                  or inside.splice(ja,other,score,prev,job))
            if (best==ja and other and inside.conditional(other) and job['local_gap'][2]==0
                and inside.confirmation(ja,other,score,hits,engine.domain.live(job))):
                # A clipped, ambiguous protection condition needs a second
                # acoustic boundary. Charge for the entire second window.
                charged=engine.retry_limit.spent[-1]
                now=time.monotonic()
                if (len(data)>=12800 and not engine.mt_busy.is_set() and not engine.stopping
                    and engine.tasks.empty() and engine.decoded.empty() and now-stamp+wait<.43
                    and engine.budget.sample() in ((0,1),(0,2))
                    and engine.retry_limit.confirm_same(len(data)-2048,now,charged)):
                    again,sc,_=engine.model.decode(data[:-2048])
                    job['confirm_samples']=len(data)-2048
                    engine.counters['confirm_window']=engine.counters.get('confirm_window',0)+1
                    if (again==other and sc>=-.28 and job['gen']==engine.generation and
                        not engine.stopping and not job.get('cancelled')):
                        job['confirmed_method']=True
                        best=other+'。'+ja
            if best!=ja:engine.counters['inside_keep']+=1
        else:
            best=resolve(reason,ja,text,p,prev,other,calibrated,job)
            if best!=ja and not repair.compatible(ja,best):best=ja
            if (not ja and not best and reason in ('boundary','overlap')
                    and engine.calls.exact(job,other,score,engine.model.last_words)):
                best=other
                job['same_call']=True
                engine.counters['call_keep']+=1
        if not best and not ja and reason in ('overlap','boundary','isolate'):
            fragment=repair.topic_candidate(job,other,score)
            if fragment:engine.pending_topic=fragment
        job['retry']=[reason,len(data),round(time.monotonic()-clock,4),best!=ja]
        if best!=ja and ja and best.endswith('。'+ja):engine.counters['merged_onsets']+=1
        if best!=ja and reason=='isolate':engine.counters['isolated_units']+=1
        if best!=ja:engine.counters['replaced' if ja else 'recovered']+=1
        return best
    except Exception:
        engine.counters['retry_error']+=1
        return ja
    finally:
        if hasattr(engine.model,'frameset'):engine.model.frameset=None
