"""Causal endpoint and partial-coverage checks. Does not inspect a film or reference."""
import re
from contextual import fixed
from listening import safe
from intent_frame import _SHIFT

_REJECT=re.compile('音楽|拍手|笑い|ご視聴|番組|チャンネル|登録|提供|字幕|翻訳|配信|エンディング|サブタイトル|[a-zA-Z0-9]|[一-鿿]語版|(.)'+r'\1\1')
_REST=re.compile('^(?:あ+|うん|ううん|ええ|はい|いいえ|ああ|あっ|もう|いや|フフ|おい|おお|おっ|そっか|うっ|えっ|うんうん|ねえ|それ|よし|たぶん|どう|なんか|ここ|あれ|これ|それ|その|じゃあ|でも|そう|なに|何|ほんと|本当|[ぁあっーゥウんンはふえお]+)$')
_STOP=re.compile('(?:ちょっと|もう|まだ|あっ|お願い|それは|そんなの|そこは)?(待って|やめて|止めて|やめろ|止めろ|だめ|ダメ|駄目|無理|放して|離して|痛い|嫌だ|やだ|嫌です|やめないで|止めないで|しないで)(?:よ|ね|ください|って|だよ)?')
_ADDRESS=re.compile(r'^[ぁ-んァ-ヶー一-鿿]{1,5}(?:ちゃん|さん|君|くん|さま|様)$')
_RISK=re.compile(r'避妊|中出し|ゴム|コンドーム|精液|精子|射精|性[欲交]|挿入|膣|子宮|生で|生の|セックス|出[しすさせ]|イ[クくっ]|行[っく]|やめ|止め|待って|離して|放して|嫌|[な無]い|ません|ダメ|駄目|だめ|たくな|肛門|アナル|彼|私|俺|妻|(?<!丈)夫|主人|お前|貴方|あなた|幼|小学生|子供|子ども')
_TURN=re.compile(r'^(?:もう|本当[に]?|ほんとに|ねぇ|とても|すごく|ちょっと|ああ|あっ)?(?:[ぁ-んァ-ン一-鿿]{1,6}(?:しい|かった|です|でした|ください|なの|かよ|だよ|だな)|大丈夫|違う|待て|どうして|やった|お願い|ごめん|ありがとう|好き|わかった|わからない|助けて|分かった|痛い|すごい|怖い|わるい|悪い|なに|何で|なぜ|本当|そうか|本当か|ゆっくり|うそ|嘘)(?:ね|よ|な|わ|ぞ)?$')
def atom(s):
    if not safe(s) or _SHIFT.search(s) or _REJECT.search(s) or _REST.fullmatch(s) or not 2<=len(s)<=10:return False
    return bool(_STOP.fullmatch(s) or fixed(s) or (_TURN.fullmatch(s) and not _RISK.search(s)))

def merge(left,right,prior,confidence,tag):
    """Only prepend an independently located complete turn. Never replace a predicate."""
    if not left or not right or not atom(left) or confidence<-.32:return
    if left in right or right in left or left in prior or len(right)>48 or _SHIFT.search(right):return
    if any(left.endswith(right[:k])for k in range(2,min(len(left),len(right))+1)):return
    if re.match('^(?:[はがをのにてとかもで]|ない|ません|なかった|って|じゃ|くれ|まし|なよ|ほしい|ください|ず|そうな|たり|ちゃ|から|なきゃ|なく|ほど)',right):return
    if _STOP.fullmatch(left) and re.search('やめ|待っ|ない|嫌|止め|いいよ|もっと|許|欲し|だめ|ダメ|駄目|違う|放し|離し|痛い',right):return
    if tag not in ('prefix','valley','island','restart'):return
    return left+'。'+right

def attach(j,activity,last_pad):
    # Save only ranges of sustained speech in the new, unpadded portion.
    j['end_pad']=last_pad
    n=len(j['data'])//512-j.get('cut',0)-last_pad
    if n<11 or n+last_pad>len(activity) or j.get('masked') or j.get('rescue'):return
    v=list(activity)[-n-last_pad:][:n]
    ix=[i for i,p in enumerate(v) if p>=.23]
    if len(ix)<7:return
    j['span_voice']=[ix[0],ix[-1]+1,len(ix)]
    runs=[]
    for i in ix:
        if not runs or i-runs[-1][-1]>=5:runs.append([])
        runs[-1].append(i)
    good=[r for r in runs if len(r)>=6 and max(v[i]for i in r)>=.39]
    if len(good)>=2:
        a,b=good[0],good[1]
        if b[0]-a[-1]>=5 and a[-1]<68:
            j['restart']=[a[0],a[-1]+1,b[0],len(a)]
def boundary(j,words,text,ja):
    if not ja or len(ja)<3 or len(words)<2 or len(j['data'])<20000 or j.get('masked'):return
    cut=j.get('cut',0)
    tt=[w[1]-cut*.032 for w in words if w[1]-cut*.032>.08]
    if not tt:return
    if j.get('restart'):
        a,b,c,count=j['restart']
        if count>=8 and b-a>=9 and tt[0]>=((b+c)*.5-2)*.032 and len(ja)>=4:
            left=max(0,a-7);right=min(c+1,b+6)
            if 14<=right-left<=68:return 'restart',j['data'][(cut+left)*512:(cut+right)*512]
    # The encoder tends to pin token one to time zero. Look beyond it.
    v=j.get('span_voice')
    if not v or len(tt)<3 or len(words)<4 or j['voice']<32:return
    a,b,count=v
    if tt[0]-a*.032<1.48 or tt[-1]-tt[0]<.46 or tt[0]>2.8:return
    start=max(0,a-6)
    data=j['data'][(cut+start)*512:round((cut*.032+tt[0]-.09)*16000)]
    if 16640<=len(data)<=39168:return 'prefix',data

def restored(j,raw,prob,previous,reason):
    if not raw or not safe(raw) or _REJECT.search(raw) or _SHIFT.search(raw) or raw in previous or _REST.fullmatch(raw):return
    if _ADDRESS.fullmatch(raw) and j['voice']>=8 and prob>=-.32:return raw
    if _STOP.fullmatch(raw) and prob>=-.36 and j['voice']>=6:return raw
    if atom(raw) and prob>=-.19 and j['voice']>=7:return raw
    if reason=='isolate' and not _RISK.search(raw) and j['voice']>=14 and prob>=-.19 and 4<=len(raw)<=20 and (re.search('どこ|なに|どうして|なんで|だれ|誰|なんだ|ですか|ますか|お願い',raw) or re.search('(?:かった|でした|だよ|ですね|ますよ|です|ました|だぞ|でしたか|ましたか|ましょう|してくれ)$',raw)):
        return raw
def isolate(j,text,p):
    if j.get('masked') or j.get('gap') or j.get('weak_turn') or j.get('rescue') or j.get('partial'):return
    a,b,count=j.get('span_voice',(0,0,0))
    if count<9 or j.get('confidence',0)<.55 or not 9<=b-a<=72:return
    if not j.get('cut') and a<13 and len(text)<2:return
    cut=j.get('cut',0)
    start=max(0,a-6)
    data=j['data'][(start+cut)*512:(b+cut+3)*512]
    if 8000<=len(data)<=38000:return 'isolate',data

# A clipped topic is not a complete utterance. Only carry a literal noun
# heard with its own topic marker to a directly continuous predicate.
_TOPIC=re.compile(r'(?:(?:彼女|わたし|私|あたし|僕|俺|彼|うち|あなた|君)の)?(?:彼女|彼氏|(?<!丈)夫|妻|旦那|主人|恋人|相手|二人|両親|友達|友人|家族|上司|部下|先輩|後輩|同僚|お客さん|店長|社長|先生|客|男性|女性|姉|妹|兄|弟)は')
_DEP=re.compile(r'^(?:よく|すごく|いつも|つい|また|結構|あまり|ずっと|ちゃんと|ちょっと|少し|なかなか|普段|前から|[一-鿿ぁ-ん]{1,6}(?:すぎ|過ぎ|がち|そうで|ですけど|なんです|だった|らしい))')
def carry(last,j,ja):
    if not last or not ja or len(ja)>27 or j.get('gap') or j.get('weak_turn') or j.get('rescue') or j.get('partial') or j.get('masked'):return ja
    gen,key,edge,topic=last
    if gen!=j['gen'] or key+1!=j['key'] or not edge or j.get('boundary')!=edge or not j.get('cut'):return ja
    if not _TOPIC.fullmatch(topic) or not _DEP.search(ja) or not safe(ja) or _SHIFT.search(ja):return ja
    if re.search('私|俺|僕|君|彼|あたし|あなた|(?<!丈)夫|妻|[はがを]|お願い|くれ|てね|[？?！!。]|ですか|ますか',ja[:7]) or _RISK.search(ja):return ja
    return topic+ja
def topic_candidate(j,s,conf):
    if j.get('gap') or j.get('masked') or j.get('weak_turn') or j.get('rescue') or j.get('partial'):return
    if (conf>=-.235 and _TOPIC.fullmatch(s) and j.get('cut') and
        j['confidence']>=.8 and j['voice']>=14):
        return (j['gen'],j['key'],j.get('edge'),s)
def initial_support(other,words,score,reason):
    # K2 can align the first token with the leading pad at time zero.
    # For a separate short emotion word require a reliable remaining
    # morpheme and no subject, locative, action or negation.
    if (reason not in ('prefix','valley','island','restart') or not other or
        len(words)<4 or len(other)!=len(words) or score<-.49 or
        not other.endswith(('しい','かった','ですね','だよ','だね','です','だな')) or
        _RISK.search(other) or re.search('ない|悪い|だめ|てくれ|ません|なく|無理',other)):return score
    if words[0][1]>.12 or words[1][1]-words[0][1]<.5:return score
    rest=[p for _,_,p in words[1:]]
    if min(rest)<-.58 or max(rest)<-.25:return score
    return max(score,sum(rest)/len(rest))

# Prevent substitution of a protected predicate when the alternative
# disagrees about polarity or a spoken argument, even with a higher score.
_INVARIANT=re.compile('やめないで|止めないで|止めて|やめて|だめ|ダメ|駄目|嫌|無理|ません|ない|なく|なかった|ぬよ|するな|出すな|避妊|コンドーム|ゴム|生で|生じゃ|妊娠|射精|中出し|外出し|口の中|口内|膣内|体[内外]|[中外口](?=[でにへ])|アナル|肛門|私|僕|俺|(?<!丈)夫|妻|旦那|彼女|彼|あなた')
def compatible(left,right):
    if not left or not right or left==right or right.endswith('。'+left):return True
    return _INVARIANT.findall(left)==_INVARIANT.findall(right)
