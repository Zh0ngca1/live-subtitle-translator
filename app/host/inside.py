"""Detect *unexplained* voiced intervals inside one ongoing K2 turn.
Coordinates are 32 ms capture frames relative to fresh (unpadded) audio.
No lookahead, file handles, wall time or reference data.
"""
import re
import numpy as np
from listening import safe
from turn_repair import atom, _REJECT, _RISK, _REST, _STOP, _ADDRESS, _SHIFT

_END=re.compile(r'(?:ました|です|だった|かった|ですね|ます|ません|でした|だよ|だな|だろ|だわ|した|たぞ|てる|ている|てよ|だね|だぞ|だっけ|そうか|ください|お願い|だめ|ダメ|ないで|れない|できない|かな|のか|ますか|ですか|でしょう|ありがとう|ごめん|すごい|分かった|わかった|大丈夫|好き|いいよ|本当|やった|いくぞ|痛い|ちゃう|してくれ|ほしい|だってば|なさい|ちゃん|くん|さん)$')
_BIND=re.compile(r'^(?:ん[だで]|[はをがにのでやとへ]|も(?!う)|な[いかく]|って|[ぁぃぅぇぉゃゅょァィゥェォャュョー]|られ|させ|じゃ|ません|なきゃ|けど|だった|でした|ながら|ちゃ|て[くほい]|しま|みたい|なら|から|ため|ので|そうだ|とか|のに|わけ|はず|たり|なんて|さえ|だけ|まし|くな|くて)')
_BLOCK=re.compile(r'[「」『』？！?!。、]|(?:と|って|なんて)(?:言|聞)|たとえ|わけ|ではなく|じゃなく|なのに|ないと|なきゃ|許可|ていい')
_NEG=re.compile(r'やめ|止め|待って|待て|待った|ない|なかった|なく|いけな|いや|だめ|ダメ|駄目|嫌|無理|禁止|だろうか|違|やだ|放して|離して|するな|やるな|ません')
_CRITICAL=re.compile(r'中[にでへ]|口[にへ]|外[にでへ]|体外|口内|体内|膣内|[生な]ま?で|ゴム|射精|出[さしす]|避妊|妊娠|コンドーム|アナル|肛門|生じゃ|中出し|外出し|欲しい|ほしい|いいよ|好きに(?!な)')
_REPLY=re.compile(r'^(?:(?:もう|ちょっと|それは|そこは|まだ|いや|お願い|あっ)?(?:待って|待て|やめて|やめろ|止めて|だめ|ダメ|駄目|無理|嫌だ|やだ|放して|離して|しないで)(?:よ|ね|って|ください)?)+$')
def _evidence(t):
    if 'ないで' in t:return 'deny'
    if re.search('待っ|待て',t):return 'wait'
    if re.search('やめ|止め',t):return 'stop'
    if re.search('駄目|ダメ|だめ|無理|嫌だ|やだ',t):return 'no'

def attach(j,v,pad):
    if any(j.get(k) for k in ('rescue','gap','partial','weak_turn','cancelled')):return
    cut=j.get('cut',0)
    length=len(j['data'])//512-cut-pad
    if length<17 or length+pad>len(v):return
    data=list(v)[-length-pad:][:length]
    # Keep quantised probabilities only with this utterance. No second VAD.
    j['end_pad']=pad
    j['voicing']=[int(min(100,max(0,p*100+.5)))for p in data]

def _segments(v):
    runs=[]
    for i,p in enumerate(v):
        if p<15:continue
        if not runs or i-runs[-1][-1]>=5:runs.append([])
        runs[-1].append(i)
    for run in runs:
        if len(run)<6 or run[-1]-run[0]<6:continue
        peak=max(v[i]for i in run)
        if peak<34 or sum(v[i]>=23 for i in run)<4:continue
        yield run[0],run[-1]+1,peak,len(run)

def decide(j,text,words):
    """Ignore K2's frame-zero token as an alignment anchor, not as text."""
    v=j.get('voicing')
    if not v or not text or not words or not safe(text) or _BLOCK.search(text) or _SHIFT.search(text):return
    if text!=''.join(w[0] for w in words) or len(text)<2:return
    if any(j.get(k)for k in ('rescue','gap','partial','weak_turn','masked','cancelled','acoustic_choice')):return
    cut=j.get('cut',0)
    marks=[(i,round(t/.032)-cut) for i,(_,t,_)in enumerate(words) if t>.085 and t>=cut*.032-.28]
    if not marks:return
    spans=list(_segments(v))
    choices=[]
    for i,(a,b,peak,n) in enumerate(spans):
        # A natural vowel can have 200-300 ms of unaligned tail. Require
        # clear separation from the decoded part and leave it untouched.
        if b-a>59 or n<7 or b-a<8:continue
        covered=[k for k,t in marks if a-4<=t<=b+1]
        if covered:continue
        before=[(k,t) for k,t in marks if t<a-4]
        after=[(k,t) for k,t in marks if t>b+1]
        if not before and not after:continue
        if before and a-before[-1][1]<8 or after and after[0][1]-b<4:continue
        pos=after[0][0]if after and before else len(words) if before else 0
        left=''.join(w[0]for w in words[:pos])
        right=text[len(left):]
        if left and not _END.search(left) or right and _BIND.search(right):continue
        if before and after and (len(left)<2 or len(right)<2):continue
        if not before and after and (after[0][0]>1 or len(spans)<2 and after[0][1]-b<10):continue
        if not after and before and len(spans)<2 and a-before[-1][1]<13:continue
        l=max(0,a-8,spans[i-1][1]+1 if i else 0,before[-1][1]+3 if before else 0)
        h=min(len(v)+3,b+5,spans[i+1][0]+1 if i+1<len(spans)else b+5,after[0][1]-2 if after else b+5)
        if h-l<14 or h-l>68:continue
        # A selective retry can never splice a predicate or split 否定.
        choices.append((min(24,n)+peak*.07,l,h,len(left),a,b))
    if not choices:return
    _,l,h,pos,a,b=max(choices)
    return l,h,pos,a,b

def plan(j,ja,words):
    candidate=decide(j,ja,words)
    if not candidate:return
    l,h,pos,a,b=candidate
    c=j.get('cut',0)
    data=j['data'][(l+c)*512:(h+c)*512]
    if len(data)<7168 or np.max(abs(data))<.004:return
    j['local_gap']=[l,h,pos,a,b]
    return 'inside',data

def splice(text,other,score,prior,j):
    """Only an intact, evidenced short utterance may enter an empty interval."""
    l,h,k,a,b=j['local_gap']
    if not text or not other or not 0<=k<=len(text) or len(other)>14 or score<-.285:return text
    if not safe(other) or _REJECT.search(other) or _SHIFT.search(other) or _REST.fullmatch(other):return text
    if other in text or text in other or other in prior or _BLOCK.search(text+other):return text
    left,right=text[:k],text[k:]
    if left and not _END.search(left) or right and _BIND.search(right):return text
    for n in range(1,min(len(other),6)+1):
        if left.endswith(other[:n]) or right.startswith(other[-n:]):return text
    if _NEG.search(other):
        # Do not infer an imperative or a negation from an exhalation.
        evidence=_evidence(other)
        if (not (_REPLY.fullmatch(other) or request(other)) or not evidence or score<-.22 or
            evidence not in j.get('local_hits',[]) or _NEG.search(text) or
            _CRITICAL.search(text) or 'ない' in other and evidence!='deny'):return text
    elif _RISK.search(other) or _CRITICAL.search(other) or _CRITICAL.search(text):return text
    elif not (atom(other) or _ADDRESS.fullmatch(other) and score>=-.17 and len(other)>=4):return text
    if len(other)>max(4,round((b-a)*.39)):return text
    return '。'.join(x for x in (left,other,right) if x)

def punctuate(text,words,j):
    """Preserve both utterances. Do not divide clauses at a bound suffix."""
    v=j.get('voicing')
    if j.get('masked') or not v or len(words)<4 or text!=''.join(w[0]for w in words) or _BLOCK.search(text):return text
    c=j.get('cut',0)
    for i in range(2,len(words)-1):
        t=round(words[i-1][1]/.032)-c
        u=round(words[i][1]/.032)-c
        if t<1 or not 14<=u-t<64 or u>len(v)+6 or min(words[i-1][2],words[i][2])<-.52:continue
        a=''.join(w[0]for w in words[:i]);b=text[len(a):]
        if not _END.search(a) or _BIND.search(b) or _CRITICAL.search(a+b):continue
        if _NEG.search(a+b) and not (_REPLY.fullmatch(a) and _REPLY.fullmatch(b)):continue
        if min(max(v[max(t-12,0):t+4],default=0),max(v[u-4:u+12],default=0))<32:continue
        if any(max(v[k:k+5])<11 for k in range(t+2,min(len(v)-4,u-4))):
            return a+'。'+b
    return text

class Calls:
    """A few recent complete vocatives. Never do approximate name matching."""
    def __init__(self):
        from collections import deque
        self.keys=deque(maxlen=6)
    @staticmethod
    def kana(text):
        from continuity import vocative,canonical_name
        if not text or not vocative(text):return ''
        return canonical_name(text)
    def note(self,j,text,p):
        if (p<-.26 or j.get('partial') or j.get('weak_turn') or j.get('rescue')
            or j.get('retry') or j.get('cancelled') or not j.get('edge')):return
        name=self.kana(text)
        if name:self.keys.append((j['gen'],j['edge'],name))
    def exact(self,j,other,score,words):
        if (not self.keys or not other or score<-.65 or j.get('voice',0)<9
            or not j.get('cut') or j.get('weak_turn') or j.get('partial') or
            j.get('rescue') or j.get('masked') or j.get('confidence',0)<.60 or
            len(words)<4 or other!=''.join(w[0]for w in words) or
            max(w[1] for w in words)<.36 or min(w[2]for w in words)<-1.55
            or max(w[1]-p[1]for p,w in zip(words,words[1:]))>.6 or
            min(w[2]for w in words[-2:])<-.25):return False
        name=self.kana(other)
        return bool(name and any(gen==j['gen'] and 0<j['edge']-edge<=5625 and name==seen
                                for gen,edge,seen in self.keys))

def cut_tail(j,text,words,previous):
    """Only a tiny fragment is aligned to history, while new audio has speech."""
    cut=j.get('cut',0)
    if not (cut and text and words and len(text)<=5 and j.get('voice',0)>=9):return
    if any(j.get(k)for k in ('gap','rescue','partial','cancelled','acoustic_choice')):return
    if not previous or text!=''.join(w[0]for w in words):return
    old=previous.endswith(text) and text[0] in 'ゃょゅぁぃぅぇぉャュョァィゥェォっッー'
    stub=bool(re.fullmatch('(?:[ぁ-ん]?(?:かな|です|だけ|ます|たら|ません|ちゃう|てよ)|[ァ-ヶー一-鿿]さん)',text))
    if not old and not stub:return
    gap=round(words[-1][1]/.032)-cut
    length=len(j['data'])//512-cut-j.get('end_pad',0)
    if (stub and not old and text.endswith(('さん','くん','ちゃん')) and words[0][2]<-.48
        and 0<=round(words[0][1]/.032)-cut<=17 and length<=78):
        return 'stub',j['data'][cut*512:]
    if gap>12 or length-gap<17 or length>82:return
    v=j.get('voicing',[])
    if len(v)!=length or sum(p>=21 for p in v[max(0,gap+3):])<6:return
    if _NEG.search(text) and not old:return
    start=max(0,min(gap-3,j.get('onset',0)-7))
    j['history_stub']=bool(old)
    return 'stub',j['data'][(cut+start)*512:(cut+length+4)*512]
def extend(j,ja,other,score,previous):
    # Only independently recovered new content is allowed. Do not
    # discard or move a genuine negative, a verb argument or a role.
    if (not ja or not other or not safe(other) or _SHIFT.search(other) or _BLOCK.search(other)
        or _REST.fullmatch(other) or _REJECT.search(other) or _CRITICAL.search(other)
        or other in previous or score<-.275 or len(other)>14):return ja
    if j.get('history_stub'):
        if not previous.endswith(ja) or ja[0] not in 'ゃょゅぁぃぅぇぉャュョァィゥェォっッー':return ja
        if _NEG.search(other) or _RISK.search(other):return ja
        if len(other)>=3 and (atom(other) or _ADDRESS.fullmatch(other) or
             score>=-.195 and _END.search(other) and re.search('[一-鿿ァ-ヺ]',other)):
            return other
    elif other.endswith(ja) and len(other)>len(ja) and len(other)>=3:
        if _NEG.search(ja+other) or _RISK.search(other):return ja
        if score>=-.28 and _ADDRESS.fullmatch(other) and len(ja)>=3 and ja.endswith(('さん','ちゃん','くん')):return other
        if score>=-.18 and (_ADDRESS.fullmatch(other) or _END.search(other) or
            re.search('[一-鿿]',other) and re.search('(?:かな|ます|だけ|てよ)$',other)):return other
    return ja

def masked_front(j,text,words):
    """Check a weak onset masked by music; require nonstationary voiced energy."""
    if (not j.get('masked') or j.get('partial') or j.get('weak_turn') or j.get('cancelled')
        or j.get('cut') or not text or j.get('voice',0)<12 or len(words)<3
        or words[0][1]>.1 or words[1][1]<2.15 or text!=''.join(w[0] for w in words)
        or _BLOCK.search(text) or _NEG.search(text) or _CRITICAL.search(text)
        or _BIND.search(text) or _SHIFT.search(text) or not safe(text)):return
    v=j.get('voicing')
    if not v:return
    # The first transducer token can be pinned to zero. Do not trim it.
    # Analyse the leading interval ending before the next reliable token.
    stop=min(96,round((words[1][1]-.18)/.032),len(v)-3)
    if stop<31:return
    min_p=6 if j.get('gap') else 16
    pts=[i for i,p in enumerate(v[:stop-2]) if p>=min_p]
    if j.get('gap'):
        # This recovery job already required multiple speech frames and
        # independent energy checks. Keep the complete leading context.
        if max(v)<12 or sum(p>=6 for p in v)<12:return
        start=0
    else:
        if len(pts)<6 or pts[0]>stop-16:return
        start=max(0,pts[0]-9)
    if stop-start<18:return
    energy=np.mean(j['data'][start*512:stop*512].reshape(-1,512)**2,axis=1)
    if not (energy.max()>.0001 and energy.max()>4.0*max(1e-9,float(energy.min()))):return
    if j.get('gap') and max(v[:stop])<6:return
    j['local_gap']=[start,stop,0,start,stop]
    return 'inside',j['data'][start*512:stop*512]

def marked_fragment(text,other,score,prior,j):
    # A method is independent of an anatomical site. Agreement from
    # both the short recognizer and the acoustic detector is mandatory.
    if (not other or not text or score<-.22 or j['local_gap'][2]!=0 or
        other in text or other in prior or _BLOCK.search(text+other)
        or _CRITICAL.search(text) or _NEG.search(text) or not safe(other)
        or _SHIFT.search(other+text) or _REJECT.search(other)):return
    hits=set(j.get('local_hits',()))
    if not hits:return
    from bound_predicate import valid,render_bound,_MOVE
    if _MOVE.search(text) or re.search('天気|買い物|遊び|待ち合わせ|道具|旅|ご飯|料理|窓|ドア|借り|貸し',text):return
    if not valid(other,prior,'') or not render_bound(other,prior):return
    if _NEG.search(other) and not hits.intersection({'no','deny','stop'}):return
    if (('rubber'in hits and other.startswith(('ゴム','コンドーム'))) or
        ('raw' in hits and other.startswith(('生で','なまで','ナマで'))) or
        ('guard'in hits and other.startswith('避妊具'))):
        return other+'。'+text

# Carry only the fact that recent, clear speech has established the domain.
# This flag cannot supply a name, object, direction, polarity or an action.
_TOPIC=re.compile('性行為|セックス|性交|膣|ペニス|コンドーム|精液|チンポ|射精|オーガズム|避妊|中出し|アナル')
_TOPIC_BREAK=re.compile('食べ|飲み|料理|ご飯|卵|刺身|肉屋|ビール|テレビ|中継|ライブ|生放送|配信|試合|学校|番組|撮影|教室|注文|焼く|焼いて|魚|材料|髪留め|輪ゴム|消しゴム|原稿')
class Domain:
    def __init__(self):self.stamp=None
    def note(self,j,s,p):
        if not safe(s) or _SHIFT.search(s) or _TOPIC_BREAK.search(s):
            self.stamp=None
        elif (not j.get('rescue') and not j.get('partial') and not j.get('weak_turn') and
              not j.get('retry') and p>=-.36 and j.get('edge') and
              (len(set(_TOPIC.findall(s)))>=2 or re.search('コンドーム|避妊|中出し|射精|性行為',s))):
            self.stamp=(j['gen'],j['edge'])
    def live(self,j):
        return bool(self.stamp and self.stamp[0]==j['gen'] and j.get('edge') and 0<j['edge']-self.stamp[1]<=937)
_PREFIX=re.compile(r'(?:(?:私|僕|俺|こっち|そっち|ここ|そこ|あそこ|今回|今度|今日|それ|あれ|これ)(?:は|も|なら)|でも|えっ|ちょっと|まさか|え)?(生|なま|ナマ|ゴム無し|ゴムなし|コンドーム無し|コンドームなし|避妊なし)(じゃ|なら|だと|では|だったら|でなら)(?:さ|ね|な|よ)?')
def conditional(s):
    m=_PREFIX.fullmatch(s)
    if not m:return
    if re.match('^(?:私|僕|俺)(?:は|も|なら)',s):return
    head=''
    for k,t in [('そこ','那儿'),('ここ','这儿'),('あそこ','那儿'),('今回','这次'),('今度','这次'),('今日','今天'),('こっち','这边'),('そっち','那边'),('でも','可是')]:
        if s.startswith(k):head=t;break
    return head+'要是不戴套的话……'
def confirmation(text,s,score,evidence,active):
    if (not active or score<-.24 or not conditional(s) or _BLOCK.search(text) or _SHIFT.search(text)
        or _TOPIC_BREAK.search(text) or _NEG.search(text) or _CRITICAL.search(text) or not safe(text)):return False
    return evidence.get('raw',(0,))[0]>=.5 or evidence.get('rubber',(0,))[0]>=.78
def request(s):
    return bool(re.fullmatch('(?:まだ|もう|ちょっと|お願い|どうか)?(?:言わ|見せ|見|触ら|動か|話さ|やら|来|行か|笑わ|呼ば|聞か|押さ|開け|隠さ|辞め|離れ|変え|続け)ないで(?:よ|ね|ください)?',s))
def restore_unread(j,other,score):
    if not other or score<-.29 or not 4<=len(other)<=18 or not safe(other) or _SHIFT.search(other):return ''
    if _RISK.search(other) or _CRITICAL.search(other) or _NEG.search(other) or _REJECT.search(other):return ''
    if not re.search('[一-鿿]',other):return ''
    return other if re.search('どこ|だれ|誰|いつ|何[をがにで]|どうして|なぜ|ですか$|ますか$|でした$|ました$|だろう$|ください$',other) else ''
