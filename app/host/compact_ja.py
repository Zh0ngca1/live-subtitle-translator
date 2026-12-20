"""Bounded complete Japanese constructions for an inexpensive local fast path.
All input must parse. Never strip a suffix or infer an omitted action."""
import re
from syntax_ja import _PERSON,person,alt
from continuity import eligible
from phrasing import _NOUN

_NOUN_OBJ={**_NOUN,'両足':'双腿','両脚':'双腿','目':'眼睛','目線':'视线','顔':'脸','腕':'胳膊','尻':'屁股','指':'手指','膝':'膝盖','両手':'双手','背中':'后背','肩':'肩膀','背筋':'背','手首':'手腕','お腹':'肚子','首':'脖子'}
_LEGS={'股','両脚','脚','足','両足'}
_SPREAD=_LEGS|{'手','両手','指','腕'}
_PAIRS={
    '開け':('张开',{'目','口'}),'開い':('张开',_SPREAD),
    '閉じ':('闭上',{'目','口'}|_LEGS),'広げ':('张开',_SPREAD),'揃え':('并拢',_LEGS|{'両手','指'}),
    '曲げ':('弯曲',{'膝','指','腕','手首','脚','足','両足','両脚'}),'伸ばし':('伸直',_SPREAD|{'背筋','膝'}),
    '上げ':('抬起',{'顔','腕','手','両手','足','両足','腰','お尻','尻'}),
    '下げ':('放低',{'腕','手','両手','腰','肩'}),'隠し':('遮住',set(_NOUN_OBJ)),
    '見せ':('给我看看',set(_NOUN_OBJ)),'動かし':('动一动',_SPREAD|{'肩','腰','首','膝'}),
    '離し':('松开',{'手','両手'}),'触っ':('摸',set(_NOUN_OBJ))}
_CLAUSE=re.compile('('+alt(_NOUN_OBJ)+')を('+alt(_PAIRS)+')(ないでください|ないで|るな|てください|てくれ|てよ|てね|て|ろ)')
_ADVERB={'もう少し':'再稍微','少し':'稍微','もっと':'再','ちゃんと':'好好','ゆっくり':'慢慢','早く':'快','':''}
_AD=re.compile(alt(_ADVERB))
_ICHIDAN={'開け','閉じ','広げ','揃え','曲げ','上げ','下げ','見せ'}
def commands(s):
    if not eligible(s) or len(s)>58:return
    s=re.sub('^(?:ねえ|ほら|おい|こら|さあ)[、 ]?','',s)
    parts=[]
    while s and len(parts)<3:
        mod=_AD.match(s)[0]
        m=_CLAUSE.match(s,len(mod))
        if not m:return
        obj,verb,suffix=m.groups()
        action,allowed=_PAIRS[verb]
        if obj not in allowed or suffix[0] in 'なれるろ' and verb not in _ICHIDAN:return
        if suffix=='て' and s[m.end():].startswith(('も','いい','から','ほし','しま','くれ','ない','いる','たら','みて')):return
        neg=suffix in ('ないで','ないでください','るな')
        if neg and mod:return
        if obj in _LEGS and verb in ('閉じ','開い','広げ','揃え'):
            action='合拢' if verb in ('閉じ','揃え') else '张开'
            word='双腿'
        else:word=_NOUN_OBJ[obj]
        if verb=='開け' and obj=='目':action='睁开'
        if mod in ('もっと','少し','もう少し') and action not in ('张开','睁开','抬起','放低'):return
        if mod and verb=='見せ':return
        phr=('请' if suffix.endswith('ください') else '')+('别' if neg else '')+_ADVERB[mod]
        if neg and verb=='見せ':return
        if parts and parts[-1][1]=='て' and neg:return
        parts.append((phr+action+word,suffix))
        s=s[m.end():].lstrip('、')
    if s or not parts:return
    return '，'.join(z for z,_ in parts)

_LINK={'でも':'可是','だが':'但','だけど':'但','しかし':'不过','やはり':'果然','やっぱり':'果然','結局':'说到底，','すべて':'全都','全部':'全都','':''}
_SAKE=re.compile('('+alt(_LINK)+')('+_PERSON+')(のために|の為に|のためだ|のためなんだ|のためにだけ|のためなら|のためじゃない|のためではない|のためだった|のためだから)(?:よ|ね|な|ぞ|わ)?')
_TAIL={'のために':'为了{}','の為に':'为了{}','のためだ':'是为了{}','のためなんだ':'是为了{}','のためにだけ':'只为了{}','のためなら':'只要是为了{}……','のためじゃない':'不是为了{}','のためではない':'不是为了{}','のためだった':'当时是为了{}','のためだから':'因为是为了{}'}
_DEFER={'これ':'这个','それ':'那个','あれ':'那个','そんなもの':'那种事','こんなこと':'这种事','その話':'那件事','この話':'这件事','その件':'那件事','あの件':'那件事','仕事':'工作','掃除':'打扫','食事':'吃饭','準備':'准备','片付け':'收拾'}
_TIME={'後で':'待会儿','あとで':'待会儿','明日':'明天','来週':'下周','次回':'下次','今度':'下次'}
_LATER=re.compile('('+alt(_DEFER)+')(は|なら)('+alt(_TIME)+')(でいい|でいいです|いい|構わない|にして|にしよう)(?:よ|ね|ぞ|わ)?')
_FEEL={'痛い':'疼','痛すぎる':'太疼了','大きい':'好大','大きすぎる':'太大了','小さすぎる':'太小了','ひどい':'太过分了','気持ちいい':'好舒服','苦しい':'好难受','つらい':'好难受','恥ずかしい':'好难为情','怖い':'好害怕','熱い':'好烫','嬉しい':'好开心','だめ':'不行','ダメ':'不行','嫌だ':'不要','やめて':'住手','待って':'等等'}
_PAIR=re.compile('('+alt(_FEEL)+')(?:よ|わ|ね|っ)?[、。]?('+alt(_FEEL)+')(?:よ|わ|ね|の|な|です|んです)?')
def render(s):
    if not eligible(s) or len(s)>58 or re.search(r'[？！?!…「」]',s):return
    if 'を' in s:
        z=commands(s)
        if z:return z
    m=_SAKE.fullmatch(s)
    if m and person(m[2]):return _LINK[m[1]]+_TAIL[m[3]].format(person(m[2]))
    m=_LATER.fullmatch(s)
    if m:
        noun,_,t,end=m.groups()
        if (t.endswith('で'))!=(end in ('いい','構わない')):return
        if t.endswith('で') and end=='構わない':return
        return _DEFER[noun]+_TIME[t]+('再说也行' if end=='構わない' else '再说吧')
    m=_PAIR.fullmatch(s)
    if m and m[1]!=m[2]:return _FEEL[m[1]]+'，'+_FEEL[m[2]]


# Keep these domains closed. Productive inflections may replace an entire
# inference, but parsing a prefix is never enough.
_Q={'誰':'谁','だれ':'谁','どこ':'哪里','何':'什么','なに':'什么','いつ':'什么时候','どうして':'为什么','なぜ':'为什么','いくら':'多少钱','どっち':'哪边','どちら':'哪一边','何時':'几点','どれ':'哪个','どんな人':'什么样的人','どんな気持ち':'什么感受'}
_ASK=re.compile('('+alt(_Q)+')(かな|なのかな|だろう|なんだろう|なんだ|だ|だよ|ですか|なんですか|かしら|なの|の|だった|だったの|でしょうか|だろ)[?？]?')
_POINT={'これ':'这','それ':'那','あれ':'那','この':'这','その':'那','あの':'那'}
_TRAIT={'痛み':'疼痛','強さ':'力度','大きさ':'尺寸','高さ':'高度','深さ':'深度','音':'声音','声':'声音','格好':'样子','匂い':'味道','感じ':'感觉','気持ち':'心情','顔':'表情','状態':'状态','姿勢':'姿势','態度':'态度','手紙':'封信','荷物':'包裹','反応':'反应','速さ':'速度'}
_WHAT=re.compile('(?:えっ|え|ええっ)?(?:何|なに)(?:よ|だ)?[、 ]?(この|その|あの)('+alt(_TRAIT)+')[?？]?')
_COPULA={'約束':'约定','冗談':'玩笑','本気':'认真的','特技':'拿手本事','勘違い':'误会','ご褒美':'奖励','理由':'理由','仕事':'工作','条件':'条件','契約':'合同','秘密':'秘密','命令':'命令','お願い':'请求','習慣':'习惯','好み':'喜好','趣味':'爱好','決まり':'规矩','初めて':'第一次','責任':'责任','希望':'愿望'}
_BE=re.compile('(?:('+_PERSON+')の)?('+alt(_COPULA)+')(だよ|よ|だ|なんだ|なんです|だね|です|なの|なのか|ですか|なんですか|だった|でした|じゃないよ|じゃありません|ではない)')
# Ambiguous invitations, refusals and one-word replies need the full translator.
_SIMPLE={'なるほどね':'原来如此','もちろんです':'当然','お願いします':'拜托了','失礼しました':'失礼了','お邪魔します':'打扰了','ごめんなさい':'对不起','すみませんでした':'真对不起','お願いです':'拜托了','はじめまして':'初次见面','お待たせしました':'让你久等了','行ってきます':'我出门了','行ってらっしゃい':'路上小心','お帰りなさい':'欢迎回来','本当にありがとう':'真的谢谢你','気をつけて':'小心点','おやすみなさい':'晚安','お疲れ様でした':'辛苦了','もう一回':'再来一次','その通りです':'没错','どういう意味':'什么意思？','分かりません':'不明白','何でもない':'没什么','どうしたんですか':'怎么了？','そんなことない':'没那回事'}
def short(s):
    if not eligible(s) or len(s)>23:return
    if s in _SIMPLE:return _SIMPLE[s]
    m=_ASK.fullmatch(s)
    if m:
        q,z=m.groups()
        if q in ('なぜ','どうして') and z not in ('なんですか','だ','なの','ですか','なんだ','かな'):return
        return ('原来是' if z.startswith('だった') else '')+_Q[q]+('呢？' if z.endswith(('かな','しら','ろう')) else '？')
    m=_WHAT.fullmatch(s)
    if m:return _POINT[m[1]]+_TRAIT[m[2]]+'是怎么回事？'
    m=_BE.fullmatch(s)
    if m:
        who,thing,tail=m.groups()
        if who and (not person(who) or thing in ('本気','初めて')):return
        if tail=='なの':return
        noun=(person(who)+'的' if who else '')+_COPULA[thing]
        if tail in ('ではない','じゃありません','じゃないよ'):return '不是'+noun
        if tail.endswith('か'):return '是'+noun+'吗？'
        return ('以前是' if tail in ('だった','でした') else '是')+noun
