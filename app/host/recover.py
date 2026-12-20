"""Use a speech island or the other side of a cut. A retry has to stand
on its own audio. No predicted Chinese is used to recover Japanese."""
import re
from listening import safe
from turn_repair import _REJECT,_RISK,_SHIFT,_REST,_ADDRESS
from inside import _segments,_BLOCK,_END,_NEG,_CRITICAL
_NOISE=re.compile('[ぁあうぅえぇおぉッっんアエオハフふーは]+')
_TAIL=re.compile('(?:[いきぎしじちにびみりれけせめね]ま(?:した|して|す)|[らわせけれし]て(?:た|る)|[っん]たんです)(?:か|よ|ね)?')
_PREF=re.compile('(?:っ|ゃ|ゅ|ょ|ッ|ャ|ュ|ョ|ー)')
_ROLE=re.compile('あたし|あなた|お前|旦那|夫|主人|彼|妻|私|俺|僕|君|嫁|社長|女房|相手|自分')
_BAN=re.compile('許|いいよ|いいです|していい|構わ|かまわ|了承|賛成|大丈夫|勝手|応じ|[い良]いか|平気|いや|行け|行く|いく|いけ|いいの|欲し|ほしい')
def plan(j,s,clean):
    if any(j.get(k) for k in ('masked','rescue','gap','partial','cancelled','weak_turn','acoustic_choice')):return
    v=j.get('voicing')
    if not v or len(v)<19 or j.get('voice',0)<13 or j.get('confidence',0)<.68:return
    cut=j.get('cut',0)
    if cut and clean==s and s and (_TAIL.fullmatch(s) or
            _PREF.match(s) and len(s)>3 and not (_CRITICAL.search(s) or _NEG.search(s))):
        # The original history can eat the beginning of a conjugated form.
        # Leave a lead for unvoiced consonants. No frame before the cut.
        a=max(0,j.get('onset',0)-10)
        b=len(v)+min(5,j.get('end_pad',0))
        if 20<=b-a<=87:return 'stem',j['data'][(cut+a)*512:(cut+b)*512]
    if clean or s and not _NOISE.fullmatch(s):return
    # A loud gasp alone is insufficient. Prefer a multi-mora, sustained
    # vocal island. A pause can isolate it from a breath earlier in the turn.
    runs=[seg for seg in _segments(v) if seg[3]>=19 and seg[2]>=66 and seg[1]-seg[0]>=21]
    if not runs:return
    a,b,_,n=max(runs,key=lambda z:z[3])
    if b-a>73 or n<.67*(b-a):return
    if not cut and a<10 and b+8>=len(v):return
    a=max(0,a-8);b=min(len(v)+j.get('end_pad',0),b+5)
    return 'island_voice',j['data'][(cut+a)*512:(cut+b)*512]

def choose(reason,s,other,score,words,prev):
    if (not other or len(other)>28 or not safe(other) or other in prev or _SHIFT.search(other)
        or _REJECT.search(other) or _REST.fullmatch(other) or _BLOCK.search(other) or
        _CRITICAL.search(other) or _RISK.search(other) or _NEG.search(other) or _ROLE.search(other)
        or _BAN.search(other) or _PREF.match(other) or not words):return s
    if reason=='stem':
        if (score<-.30 or not s or not other.endswith(s) or not 1<=len(other)-len(s)<=6
            or not re.search('[一-鿿ァ-ヺ]',other) or other[:-len(s)] in prev[-5:]
            or min(x[2] for x in words[:len(other)-len(s)])<-.76):return s
        if _TAIL.fullmatch(s) or _PREF.match(s):return other
    if reason=='island_voice' and not s:
        if score<-.255 or len(other)<3:return ''
        if _ADDRESS.fullmatch(other) and score>=-.21:return other
        if not re.search('[一-鿿]',other) or len(other)<4:return ''
        if not (_END.search(other) or re.search('(?:よう|だろう|てくれる|のかな|だっけ|のです|でしょう|かったね)$',other)):return ''
        if sum(x[2]<-.75 for x in words)>1:return ''
        return other
    return s

# A single kana left of a cut is often the tail of a sentence-final particle
# or a long vowel. Drop it only if both acoustic and previous-text alignment
# agree, there is an actual pause, and a fresh independent clause follows.
_VOWEL=re.compile('(?:[ろよしょ]う|[れせてね]い|[だたけこが]ら)$')
_START=re.compile('^(?:そこ|それ|さて|そう|この|その|あの|だから|けれど|でも|ところ|今[日度]|私[はが]|僕[はが]|俺[はが]|[一-鿿]{2,}[はがをに])')
def discard_echo(words,cut,prev):
    if not cut or not prev or len(words)<4 or len(prev)<3:return False
    c,t,p=words[0]
    dt=words[1][1]-cut*.032
    if not (c in 'ねよなろしせてがたはだけぞさわ' and t<cut*.032-.085 and dt>=.16 and
            words[1][1]-t>.40 and words[1][2]>=-.5):return False
    if not (prev.endswith(c) or _VOWEL.search(prev) and prev[-2]==c and prev[-1]=='う'):return False
    return bool(_START.match(''.join(w[0] for w in words[1:])))

# The acoustic features have already been computed. If a leading breath
# is followed by zero lexical tokens, try a fresh two-symbol history near
# the human voice. Never lower the threshold of the transducer's blank.
def rejoin(net,cap,j,s,prev,hits):
    if not cap or not j.get('voice') or j['voice']<8 or not hits:return
    if s and not _NOISE.fullmatch(s):return
    if j.get('partial') or j.get('cancelled') or j.get('masked'):return
    from inside import _evidence,_REPLY
    from jp_asr import clean
    from numpy import log,exp
    keys=set(hits)&{'wait','stop','deny','no'}
    if not keys:return
    y,_,_,_=cap
    cut=j.get('cut',0)
    start=round(max(0,cut+j.get('onset',0)-5)*.8)
    if start==0:
        if len(y)<22:return
        start=4
    if not 10<=len(y)-start<=78:return
    state=[-1,0];tokens=[];quality=[]
    emb=net.predict(*state)
    for k in range(start,len(y)):
        h=net.join.run(None,dict(encoder_out=y[k:k+1],decoder_out=emb))[0][0]
        best=int(h.argmax())
        if best in (0,5222,5223):continue
        tokens.append(net.tokens[best])
        if len(tokens)>12:return
        quality.append(-float(log(exp(h-h[best]).sum())))
        state=[state[1],best];emb=net.predict(*state)
    out=''.join(tokens)
    if not _REPLY.fullmatch(out) or out in prev or _evidence(out) not in keys:return
    mean=sum(quality)/len(quality)
    if mean<-.22 or min(quality)<-.78 or len(out)<3:return
    if clean(out,mean,j)==out:return out
