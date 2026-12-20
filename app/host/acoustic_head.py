"""A bounded acoustic keyword branch for an offline Japanese transducer.
No additional encoder or VAD, no transcript log. The small matrix consumes
the same 40 ms rows used by the transducer. Acoustic scores are not posteriors
about a person's intent. Never infer a direction from an omitted locative.
"""
import hashlib,re,math
from pathlib import Path
import numpy as np
from listening import safe
from intent_frame import evidence,_OBJECT,_FOOD,_SHIFT,NON_RUBBER,_MEDICAL,_ART,_DEST
from jp_asr import clean

EXPECTED='77aa73592b340277bdbb9d65967a6a81a7a29025582d44c70869bd487915d70b'
WORDS={
  'guard':('避妊',),'rubber':('ゴム',),'raw':('生で','ナマ','なま'),
  'preg':('妊娠',),'emit':('射精',),'fluid':('精子','精液'),'seed':('子種',),
  'pair':('セフレ',),'spouse':('主人','旦那'),'anus':('肛門','アナル'),'womb':('子宮',),
  'in':('中に','中で'),'out':('外に','外で'),'oral':('口の中',),
  'stop':('やめて','止めて','やめろ'),'wait':('待って','待て'),
  'no':('だめ','ダメ','嫌だ','無理'),'deny':('ないで',)}
LOC={'in':'中','out':'外','oral':'口の中'}
DENY=re.compile('ない|ません|なく|無い|だめ|ダメ|駄目|嫌|いや|なかった|やめ|止め|やだ|痛|待[てっ]|無理|するな|出すな|違う|しない|ださな|出さな')
SAFE=re.compile('裁判|訴え|容疑|無実|事件|犯罪|否定|政治|写生会|芸術|描|囚人|刑務|保育|子供|子ども|幼児|学校|授業|校門前|校庭|放課後|登校|教室|先生|教師|医者|診察|手術|製紙工場|地球環境|地球上|温暖|惑星|天体|手当|給与|支給額|貯金|資金|現金|金額|死亡|生命|生死を分|静止画|紙の|歌|演奏|舞台|ニュース|番組|放送|銃|剣|競技|移動|病気|録音|試合|ゲーム|台詞|俳優|取材|法廷|劇場|事故|仕事|裁判|選挙|法律|政治|野菜|事故|戦闘|通学|病院|映画')
BODY=re.compile('触|入れ|入っ|奥|痛|愛撫|挿|膣|締め|激し|気持ち|舐め|なめ|突[いき]|届[いく]|当た|刺激|熱|濡れ|響く|感じ|広げ|敏感')
ACT=re.compile('セックス|性交|性行為|勃起|フェラ|挿入|性欲|避妊|孕|精液|射精|乳首|精子|膣|ペニス|アナル|肛門|子宮|オーガズム|陰茎|陰部|イキそう|愛撫|ピル|中出し|妊娠|ゴム(?:を|は|が)|コンドーム|子種|まんこ|マンコ|チンポ|ちんぽ|ちんこ|チンコ')
COUPLE=re.compile('夫婦|付き合|彼氏|旦那|妻|夫の|主人|彼女|浮気|結婚|奥さん|不倫|愛人|恋人|婚約')
MOVE=re.compile('行き先|迎え|出かけ|急いで|乗[っり]|駅|先に|話[すし]|帰|連れ|逃げ|タクシー|行ってき|授業|玄関|出張|どこ|駅|遅刻|出て行|病院|会社|[へにを]行|待ち合|仕事|買い|変わ|電車|通り|歩|到着|一緒に行|寝室|場所|行きま|何時|秘密|言葉|気付|気づ|見つか|こっち|あそこ|そっち|バレ|急ぐ|早く行ってよ')
MOTION=re.compile('行かさ|行かせ|行っちゃ|行きそ|行くぞ|行ってる|行った|行くよ|いかされ')
OKSHORT=re.compile('^(?:もう|ちょっと|あっ|まだ|いや|いやだ)?(?:待って|待て|待ちなさい|よして|離して|放して|やめろ|やめて|止めて|だめ|ダメ|駄目|大丈夫|無理|痛い|やだ|嫌だ|苦しい|怖い|お願い|だめだ|いやだ|うん|はい|違う|いいえ|やめてください|しないで|出さないで|やだよ|やめてよ|嫌です|できない|好き|本当|ごめん)(?:ね|よ|って|です|だって|なの|から|ください)?$')
def hit(s,k):
    return any(w in s for w in WORDS.get(k,()))
def block(s):
    return _SHIFT.search(s) or SAFE.search(s) or _FOOD.search(s) or NON_RUBBER.search(s) or not safe(s)
def supported(k,s,prior,older):
    if not s or block(s) or _OBJECT.search(s):return False
    if not prior or block(prior) or _OBJECT.search(prior):prior=older=''
    if not older or block(older):older=''
    ctx=prior+' '+s
    topic=evidence(prior) or (evidence(older) and len(prior)<19 and BODY.search(ctx))
    if k in LOC:
        return bool(topic or ACT.search(s)) and not MOVE.search(ctx) and not re.search('箱|物|荷|庭|家の|背中|舌|手を|声|息|顔を|窓|口から|最中',ctx)
    if k=='spouse':return bool(COUPLE.search(prior+older) and re.search('私の|わたしの|うちの|あたしの',s))
    if k=='pair':return bool(COUPLE.search(ctx) or topic or ACT.search(s))
    if k in ('raw','rubber','guard','preg'):
        return bool((topic or ACT.search(s) or re.search('破れ|装着|外さな|つけて|着けて|外す|入れられ|挿れ|産み|産む|産ま|赤ちゃんができ',s)) and not _MEDICAL.search(ctx))
    if k in ('anus','womb'):return bool((topic or ACT.search(s) or BODY.search(prior)) and BODY.search(s))
    if k in ('seed','fluid'):
        return bool(re.search('妊活|受精|精液|妊娠|精子|欲し|精力|射精|勃起|子作り|子づくり|子供が欲|排卵|授か|子宮|孕',ctx) or topic)
    if k=='emit':return bool(topic or ACT.search(s) or re.search('体外|体内|口の中|口内|[中外]に',s)) and not _ART.search(ctx)
    return False
class Detector:
    def __init__(self,path=None):
        path=path or Path(__file__).with_name('detector.npz')
        if path.stat().st_size>62000:raise ValueError('size')
        with np.load(path,allow_pickle=False)as z:
            self.w=z['w'].astype('f');self.b=z['b'].astype('f');self.classes=z['classes'].tolist()
            self.th=float(z['threshold'])
        if set(self.classes)!=set(WORDS)|{'climax'} or self.w.shape!=(512,19) or self.b.shape!=(19,) or not .60<=self.th<=1:raise ValueError('acoustic schema')
        if not np.isfinite(self.w).all() or not np.isfinite(self.b).all():raise ValueError('finite')
    def infer(self,y,cut=0):
        start=max(0,int(cut*.8)-3)
        pool=y[start:max(start+1,len(y)-3)]
        if not len(pool):return {}
        a=pool*(12/np.sqrt(np.maximum(1e-10,np.einsum('ij,ij->i',pool,pool))))[:,None]
        # Fixed thread-count operation, do not spawn a BLAS worker pool.
        score=np.einsum('th,hk->tk',a,self.w)+self.b
        idx=score.argmax(axis=0)
        m=score.max(axis=0)
        val=m+np.log(np.exp(2*(score-m)).sum(axis=0))*.5
        prob=1/(1+np.exp(-np.clip(val,-32,32)))
        return {k:(float(prob[i]),int(idx[i])+start)for i,k in enumerate(self.classes)}
class Selector:
    def __init__(self,det=None):
        if det is None:
            f=Path(__file__).with_name('detector.npz')
            if f.stat().st_size>62000 or hashlib.sha256(f.read_bytes()).hexdigest()!=EXPECTED:raise ValueError('hash')
            det=Detector(f)
        self.head=det
        self.clear()
    def clear(self):self.last=None
    def history(self,j,prior,text):
        earlier=''
        g,key,end=j['gen'],j['key'],j['end']
        if self.last:
            oldg,oldkey,oldend,oldtext,prev=self.last
            if (oldg==g and oldkey+1==key and -.4<=j['begin']-oldend<=2.2 and
                    0<end-oldend<=6 and prior and oldtext.endswith(prior)):
                earlier=prev
            else:prior=''
        else:prior=''
        if not text or j.get('gap') or j.get('weak_turn') or j.get('rescue') or not safe(text) or _SHIFT.search(text):
            self.clear()
        else:self.last=(g,key,end,text[-45:],prior[-30:])
        return prior,earlier
    def select(self,a,cap,j,text,p,prior):
        prior,older=self.history(j,prior,text)
        if not cap or j.get('partial') or j.get('cancelled'):return
        y,tracks,offset,words=cap
        score=self.head.infer(y,j.get('cut',0))
        if not score:return
        above=[k for k,(v,t) in score.items()if v>=self.head.th]
        if above:j['sound_hits']=above
        # Short weak turns can be legitimate even when the generic filter
        # rejects two kana. Require the entire short response in the actual ASR.
        if (text and (j.get('rescue') or j.get('gap')) and len(text)<=11 and OKSHORT.fullmatch(text)
            and j.get('voice',0)>=5 and not j.get('masked') and
            (p>=-.146 or (p>=-.26 and set(above)&{'stop','no','deny','wait'})) and
            not re.fullmatch('うん|はい|ええ',text) and clean(text,p,dict(j,rescue=False))==text):
            if not clean(text,p,j) or j.get('weak_turn') or j.get('uncovered'):
                return text,'reply'
        if not text or j.get('rescue') or j.get('gap') or j['voice']<8 or p<-.62:return
        if block(text) or len(text)>55 or not tracks:return
        if text!=''.join(w[0] for w in words[offset:]) or len(text)!=len(words)-offset:return
        # Preserve a complete onset accidentally assigned to the previous
        # turn. Never copy a word from past context, nor duplicate an ending.
        if 0<offset<=9 and prior:
            pre=''.join(w[0]for w in words[:offset])
            if (OKSHORT.fullmatch(pre) and not prior.endswith(pre) and len(pre)>=2 and pre not in text
                and not prior.endswith(pre[-2:]) and pre not in prior and pre[-1]!=text[0]
                and words[offset-1][1]>=j.get('cut',0)*.032-.16 and words[offset][1]-words[offset-1][1]>=.28
                and min(q[2]for q in words[:offset])>=-.25 and set(above)&{'stop','no','deny','wait'}
                and not re.match('って|と言|など|とか|じゃ|だと|ない|くな',text)):
                return pre+'。'+text,'onset'
        if not safe(text) or re.search('って言|という|じゃないわけ|言った|と言|じゃなく|じゃなくて|ではなく|[「」]|やめさせ',text):return
        # Low-margin two-token nouns may have a supported alternative.
        # Use an explicit possessive boundary, *both* the local phonetic
        # match and a competing decoder path. No location/verb edits.
        if (len(text)>=4 and tracks and j.get('voice',0)>=10 and not DENY.search(text)
            and not re.search('金額|値段|金銭|財布|金融|貯金|給料|経済|小銭|手当|現金|費用|料金|お金|支払い|買い|預金',text+prior+older)
            and prior and not block(prior) and j.get('domain_live')
            and re.search('望|ほし|欲し|いらな|求め|ちょうだい|好き|嫌い|愛し|抱い|気持ち|感じ|濡れ|興奮|しそう',prior)
            and re.search('(?:男|女|彼|彼氏|旦那|夫|妻|彼女|あたし|私|僕|君|あなた|俺|あの人|この人|お前|主人|恋人)の[一-鿿]{2}$',text)
            and a.probe and not re.search('精液|精子|子種|射精|避妊|子宮|肛門|生殖|妊娠|陰茎|精力|性欲',text)):
            candidates={'子種':'seed','精子':'fluid','精液':'fluid','子宮':'womb','肛門':'anus'}
            rival=a.probe(candidates)
            if rival:
                word,loss=rival
                key=candidates[word]
                strength,frame=score[key]
                if (word!=text[-2:] and loss<=1.35 and strength>=.68 and
                    abs(tracks[-2][0]-frame)<=12 and set(text[-2:])&set(word)):
                    return text[:-2]+word,key+'-noun'
        chosen=self.paths(a,y,tracks,offset,words,text,j,prior,score)
        if chosen:return chosen
        # A heard causative/passive is preserved. Never infer ejaculation
        # or a new actor from the ambiguous intransitive verb.
        if ('climax' in above and MOTION.search(text) and prior and
            (ACT.search(prior) or evidence(older) and BODY.search(prior)) and
            (BODY.search(prior+text) or re.search('快感|快楽|絶頂|エッチ|興奮|我慢でき|喘い|性行為|たまらな|感度|感じすぎ',prior+text)) and
            not MOVE.search(text+prior) and not DENY.search(text) and
            not re.search('予定|外出|出発|[仕事]に|店|遠く|行先|明日|そっち|あっち|予定|時間|病気|授業|命|生き|活かす|どうして|出勤|学校|習い事|用事',prior+text)):
            revised=re.sub('行(?=かさ|かせ|っちゃ|きそ|くぞ|ってる|った|くよ)','イ',text,count=1)
            if revised!=text:return revised,'climax-sound'
        # Same sounds, different kanji. Ambiguity requires previous topic or
        # independent predicate evidence. Reject contradictory ordinary senses.
        words_readings=[
          ('guard','否認|ひにん|ヒニン','避妊'),('emit','写生|しゃせい|シャセイ','射精'),
          ('womb','しきゅう|シキュウ|支給|地球','子宮'),('anus','こうもん|コウモン|校門','肛門'),
          ('seed','こだね|コダネ|子だね|子金','子種'),('fluid','せいし|セイシ|生死|静止','精子'),
          ('fluid','せいえき|セイエキ','精液'),('pair','せふれ|せぶれ|セブレ|せぐれ|セグレ','セフレ'),
          ('spouse','しゅじん|シュジン','主人'),('preg','にんしん|ニンシン','妊娠')]
        for k,rx,w in words_readings:
            v,idx=score[k]
            if v<max(.8,self.head.th):continue
            m=re.search('(?:'+rx+')(?=[をのがはにもとでだしかすさせま]|$)',text)
            if not m or not supported(k,text,prior,older):continue
            if k=='seed' and ('いい子' in text or '良い子' in text or (m[0]=='子だね'and not text[m.end():])):continue
            if m[0] in ('校門','支給','地球') and not re.search('触|入[れっ]|舐|感じ|当た|痛|熱|震え|突[いき]|響|挿|広げ|舐め|刺激|奥',text):continue
            if abs(tracks[m.start()+offset][0]-idx)>15:continue
            return text[:m.start()]+w+text[m.end():],k+'-sound'
        # Only a heard locative may carry a destination. No in/out exchange.
        for k,rx in (('oral','口のなか'),('in','なか'),('out','そと')):
            if k not in above or not supported(k,text,prior,older):continue
            if sum(t in above for t in LOC)>1:continue
            m=re.search('(?<![一-龥ァ-ヾ])'+rx+'(?=[でにへ])',text)
            if not m or text.count(rx)!=1 or re.search('(?:中|外|なか|そと)[でにへ].*(?:中|外|なか|そと)[でにへ]',text):continue
            repl=LOC[k]+text[m.end():]
            if _DEST.match(repl):return text[:m.start()]+repl,k+'-sound'
        # Sparse constrained path search over the RNN-T joiner. Keep the
        # original plus up to two rival units. Recompute histories only at
        # corresponding emission times. No second pass through the encoder.
        return self.branch(a,j,text,prior,older,y,tracks,offset,score)
    def branch(self,a,j,text,b,c,y,tracks,offset,score):
        # Seed at the weakest related emission, not just the tail of a noun.
        seeds=[];calls=0;answers=[]
        for k,ws in WORDS.items():
            if k in LOC or k in ('stop','wait','no','deny','spouse') or hit(text,k):continue
            v,peak=score[k]
            if not supported(k,text,b,c):continue
            if k in ('raw','rubber') and re.search('膣|アナル|後ろ|陰茎|肛門|尻|口に|コンドーム|ゴム|避妊|生で|なまで|ナマで|口の中',text):continue
            if k=='fluid' and re.search('精子|精液|子種|子だね|生死を|静止画',text):continue
            if k in ('seed','fluid') and not re.search('の|精|欲[しし]|妊娠|出す|子供|受精|産む|孕|飲ん',text):continue
            if k=='pair' and COUPLE.search(text):continue
            for w in ws:
                for i in range(len(text)-len(w)+1):
                    old=text[i:i+len(w)]
                    if not old or old==w or DENY.search(old) or re.search('[私僕俺夫妻彼君内外中口]|自分|名前|男|女|主人|旦那|社長|相手|だれ|誰|ゴム|避妊|生で|性欲|精力|膣|精子|精液|精巣|陰茎|アナル|乳首|胸|肛門|子宮|無理',old):continue
                    # Candidate must be bounded by plausible morphological edges.
                    l=text[:i];r=text[i+len(w):]
                    if l and not re.search('(?:[のがにはでもとをあえそた]|[今前次]回|もっと|まだ|ちゃんと|そろそろ|何度|もう|さっき|ねえ|私|お前|あなた|彼|こっち|[一二三]度)$',l):continue
                    if r and not re.match('は|を|で|の|に|な|し|す|が|まで|も|と|だ|せ|さ|なん|から|使|入|つけ|外|って|じゃ|や|無|しよ|した|欲|絶|付|はい',r):continue
                    if k=='raw' and not (w=='生で' and old.endswith('で') or w!='生で' and r.startswith('で')):continue
                    if k=='raw' and not re.search('挿入|入れ|や[るり]|する|しよ|したい|セックス',r):continue
                    if k in ('rubber','raw','anus','womb','pair') and v<max(self.head.th,.88):continue
                    if k=='seed' and old=='子だね':continue
                    j0=i+offset;steps=tracks[j0:j0+len(w)]
                    if steps[-1][0]-steps[0][0]>16:continue
                    idx=next(d for d,t in enumerate(w)if old[d]!=t)
                    at,prev,best,row=steps[idx]
                    tid=a.vocab.get(w[idx])
                    if not tid:continue
                    diff=float(row[best]-row[tid])
                    if diff>3.8 or (v<.50 and diff>1.4):continue
                    if v>=.50 and abs(peak-at)>18:continue
                    if v<.50 and not (len(w)==2 and old[0]==w[0] and len(l)>=1 and l.endswith('の')):continue
                    seeds.append((diff-.8*v,j0,idx,k,w,old,l,r,v))
        for _,j0,idx,k,w,old,l,r,v in sorted(seeds)[:4]:
            state=[tracks[j0][1],a.vocab.get(w[0])];cost=0.;complete=True
            for h,t in enumerate(w):
                frame,prev,best,row=tracks[j0+h]
                tid=a.vocab.get(t)
                if not tid:complete=False;break
                if h>idx:
                    if calls>=6:complete=False;break
                    calls+=1
                    row=a.join.run(None,dict(encoder_out=y[frame:frame+1],decoder_out=a.predict(*state)))[0][0]
                cost+=float(row.max()-row[tid])
                if cost>3.9:complete=False;break
                if h:state=state[-1:]+[tid]
            if complete:
                answers.append((cost,k,l+w+r,v,old,w))
                if len(answers)>=2:break
        if not answers:return
        answers.sort()
        j['acoustic_rivals']=len(answers)
        cost,k,result,v,old,w=answers[0]
        if len(answers)>1 and answers[1][0]-cost<.67:return
        if cost>(2.95 if v>=max(.9,self.head.th) else 1.25):return
        if DENY.findall(result)!=DENY.findall(text):return
        # Preserve a distinct spoken clause. A weak ending with two
        # plausible histories is not sufficient evidence for a new action.
        if k in ('raw','rubber') and cost>1.65:return
        if not safe(result) or not any(t in old for t in w) and v<self.head.th:return
        return result,k+'-rival'
    def paths(self,a,y,tracks,offset,words,s,j,prior,score):
        # Fork at the least certain symbol. Each rival must earn its
        # place under its own last-two-symbol prediction state. All paths
        # reconverge after the two original suffix symbols. Fixed alignment.
        slots=[ix for ix in range(offset,len(tracks)) if words[ix][2]<=-.16]
        if not slots:return
        i=min(slots,key=lambda t:words[t][2])
        t,prev,orig,z=tracks[i]
        losses=[]
        top=np.argpartition(z,-5)[-5:]
        for nxt in sorted(top,key=lambda u:-float(z[u])):
            if nxt in (orig,0,5222,5223) or len(a.tokens[nxt])!=1:continue
            margin=float(z[orig]-z[nxt])
            if margin>3.15:continue
            losses.append((margin,int(nxt)))
            if len(losses)==2:break
        if not losses:return
        # The unmodified best path remains an explicit option.
        candidates=[]
        for loss,nxt in losses:
            state=(prev,nxt)
            for h in range(i+1,min(i+3,len(tracks))):
                frame,_,current,_=tracks[h]
                row=a.join.run(None,dict(encoder_out=y[frame:frame+1],decoder_out=a.predict(*state)))[0][0]
                lp=float(row[current]-row.max()-np.log(np.exp(row-row.max()).sum()))
                loss+=words[h][2]-lp
                state=(nxt,current)
                if loss>6:break
            pos=i-offset;variant=s[:pos]+a.tokens[nxt]+s[pos+1:]
            candidates.append((loss,variant))
        candidates.sort()
        j['paths']=1+len(candidates)
        # Score a rival only when it improves the whole local likelihood
        # and matches a separately detected sound with corroborating context.
        if candidates[0][0]>-.35 or len(candidates)>1 and candidates[1][0]-candidates[0][0]<.65:return
        new=candidates[0][1]
        if DENY.findall(s)!=DENY.findall(new) or block(new):return
        if re.findall('内|外|中|口|私|彼|僕|妻|夫|君|主人|旦那|俺|男|女|膣|肛門|アナル|無|なし|生で|ゴム|コンドーム|に|を|は|が',s)!=re.findall('内|外|中|口|私|彼|僕|妻|夫|君|主人|旦那|俺|男|女|膣|肛門|アナル|無|なし|生で|ゴム|コンドーム|に|を|は|が',new):return
        for k in ('pair','womb','seed','guard','fluid','emit','preg'):
            if hit(s,k) or not hit(new,k) or not supported(k,s,prior,''):continue
            prob,peak=score[k]
            if prob>=max(.84,self.head.th) and abs(peak-t)<=14:return new,k+'-path'
