"""Recognise a complete, explicitly marked object + verb + inflection.
A trailing fragment may be linked ONLY to the immediately adjacent
utterance with shared audio. Do not complete from an implied location.
"""
import re
from spoken_slots import context,scope,render,normalize,_LOC,_SPILL,_ART,_MEDICAL,_SHIFT,_FOOD
from listening import safe
from intent_frame import NON_RUBBER
_BAD=re.compile(r'[「」『』、。！？?!…]|って言|言う|じゃなく|ではなく|なんて|わけ|つもり|らしい|よね|のに|どうして|やっぱり|だけど|でもさ|なくも|なかったら')
_EXPLICIT=re.compile('コンドーム|避妊具|中出し|膣内射精|体外射精|射精|精液')
_MOVE=re.compile('店|車|箱|玄関|ゴミ|ごみ|仕事|勘定|郵便|部屋|財布|現金|手袋|髪|髪留め|ガム|消し|駅|動物|犬|猫|扉|銀行|外出する|学校|授業|飲み物|料理|卵|ご飯|お茶|絵|景色|公園|容疑|事件|供述|裁判|犯人|不起訴|病院|手術|研究|説明|ニュース|口に出して言|声に出')
_OBJ=r'(?:ごむ|ゴム|コンドーム|こんどーむ|避妊具)'
_DEST=r'(?:口の中|くちのなか|体外|体内|膣内|腟内|口内|中|なか|外|そと)(?:に|で|へ)(?:は)?'
_LEFT=re.compile(r'(?:'+_OBJ+r'(?:を|は)(?:(?:付|つ|着)け|外さ|取ら|はずさ|とら|外し|取っ|はずし|とっ)?|'+_DEST+r'(?:(?:出|だ)[さし])?|(?:中出し|射精|膣内射精|体外射精)(?:は|を|し|しちゃ)|(?:生|ナマ|なま|ゴムなし|コンドームなし)(?:で|じゃ|は))')
_PLACE=re.compile('('+_DEST+r')(?:出|だ)(.+)')
_GEAR=re.compile('('+_OBJ+r')(?:を|は)?((?:付|つ|着)け|外さ|取ら|はずさ|とら|外し|取っ|はずし|とっ)(.+)')
_NAMED=re.compile('(中出し|射精|膣内射精|体外射精)(?:は|を)?(.+)')
_BARE=re.compile('(生|なま|ナマ|ゴムなし|コンドームなし)(で|じゃ|は)(.+)')
_NEAR={'ごむ':'ゴム','こんどーむ':'コンドーム','くちのなか':'口の中','なか':'中','そと':'外'}
_NEGATIVE={'ないで':'别{}','ないでよ':'别{}','ないでね':'别{}','ないでって':'都说了别{}','ないでくれ':'别{}','ないでほしい':'希望你别{}','ないで下さい':'请别{}','ないでください':'请别{}','ないでほしいんだ':'希望你别{}','ないでお願い':'求你别{}','ない方がいい':'最好别{}','ないほうがいい':'最好别{}','なくてもいい':'不用{}','なくていい':'不用{}','なきゃ':'得{}','なきゃだめ':'必须{}','なきゃダメ':'必须{}','なきゃいけない':'必须{}','ないといけない':'必须{}','ないとダメ':'必须{}','ないとだめ':'必须{}','ないと駄目':'必须{}'}
_REQUEST={'て':'{}','てよ':'{}','てね':'{}','てくれ':'{}','てください':'请{}','て下さい':'请{}','てほしい':'想让你{}','て欲しい':'想让你{}','てほしくない':'不想让你{}','て欲しくない':'不想让你{}','たくない':'不想{}','てはいけない':'不能{}','てはダメ':'不能{}','てはだめ':'不能{}','ちゃだめ':'不能{}','ちゃダメ':'不能{}','ちゃ駄目':'不能{}','ちゃいけない':'不能{}','ちゃいや':'不想让你{}','ちゃ嫌':'不想让你{}','ちゃ嫌だ':'不想让你{}','てもいいの':'可以{}吗？','てもいいですか':'可以{}吗？','ていいの':'可以{}吗？','ても構わない':'可以{}'}
_WITHOUT={'は無理':'没戴套不行','はムリ':'没戴套不行','はやだ':'不想无套做','はいや':'不想无套做','は嫌だ':'不想无套做','じゃ嫌だ':'不想无套做','じゃいや':'不想无套做','じゃ無理':'没戴套不行','じゃダメ':'没戴套不行','じゃだめ':'没戴套不行','でしないで':'别无套做','で入れないで':'别不戴套就插进来','でやらないで':'别无套做','でやりたくない':'不想无套做','でしたくない':'不想无套做','でしてもいいの':'可以无套做吗？','でしていいの':'可以无套做吗？','でやってもいいの':'可以无套做吗？'}
def valid(s,b,c):
    if not s or len(s)>34 or not safe(s) or _BAD.search(s) or _SHIFT.search(s):return False
    if any(x.search(s) for x in (_MOVE,_SPILL,_ART,_MEDICAL,_FOOD,NON_RUBBER)):return False
    if _EXPLICIT.search(s):return True
    return bool(not _MOVE.search(b) and context(s,b,c))

def render_bound(s,b='',c=''):
    if not valid(s,b,c):return
    m=_GEAR.fullmatch(s)
    if m:
        obj,stem,end=m.groups()
        put=stem.endswith('け')
        form=_NEGATIVE.get(end) if put or stem.endswith(('さ','ら')) else None
        form=form or (_REQUEST.get(end) if put or stem.endswith(('し','っ')) else None)
        if form:return form.format('戴套' if put else '摘套')
    m=_PLACE.fullmatch(s)
    if m:
        dest,act=m.groups()
        term=re.sub('(?:に|で|へ)は?$','',dest)
        word=_LOC[_NEAR.get(term,term)]
        if act=='すな':return '别'+word
        if act.startswith(('さ','し')):
            form=(_NEGATIVE if act.startswith('さ')else _REQUEST).get(act[1:])
            if form:return form.format(word)
    m=_NAMED.fullmatch(s)
    if m:
        act,tail=m.groups()
        term={'中出し':'内射','射精':'射精','膣内射精':'射进阴道','体外射精':'射在外面'}[act]
        if tail.startswith('し'):
            form=_NEGATIVE.get(tail[1:])or _REQUEST.get(tail[1:])
            if form:return form.format(term)
        if tail=='するな':return '别'+term
        if tail in ('だめ','ダメ','駄目','禁止','はだめ','はダメ'):return '不能'+term
        if tail in ('しそう','しちゃいそう','しそうだ','しそうだよ'):return '快要'+term+'了'
    m=_BARE.fullmatch(s)
    if m:return _WITHOUT.get(m[2]+m[3])

def connected(prev,s,topic):
    # A complete clause, new actor, unmarked object and quotations cannot join.
    if not prev or not s or not _LEFT.fullmatch(prev) or _BAD.search(s):return
    if not re.fullmatch('[ぁ-んァ-ヶー一-鿿]{1,18}',s):return
    line=prev+s
    if not valid(line,topic,''):return
    return render_bound(line,topic) or scope(line,topic) or render(normalize(line,topic),topic)

# Causative-passive and potential forms carry role and polarity by themselves.
# Require a specific sexual sense in the recent discourse, and no destination.
_CUES=re.compile('オーガズム|絶頂|性交|セックス|性行為|性器|クリトリス|陰茎|挿入|愛撫|膣|フェラ|自慰|イかせ|イかされ|射精|精液')
_PATH=re.compile('行き先|出かけ|会い|来[てる]|どこ|あっち|そっち|連れ|出張|迎え|トイレ|通[いわう]|旅行|家に|の家|向か|一人で|出発|外に|帰|呼ば|呼ん|病院|店|先に|予定|約束|もう一軒|早く|会社|会場|会議|仕事|友達|飲み会|教室|学校|明日|昨日|急いで|移動|間に合|遅れ|駅|電車|場所|ホテル')
_VOICE={'かされた':'被弄到高潮了','かされる':'被弄到高潮','かされちゃった':'被弄到高潮了','かされたくない':'不想被弄到高潮','かせられた':'被弄到高潮了','かせてほしい':'想让你把我弄到高潮','かせないで':'别让我高潮','かせてくれない':'不肯让我高潮','けなかった':'没能高潮','けない':'没法高潮','きたくない':'不想高潮','きそう':'快高潮了','っちゃった':'高潮了','かないで':'别高潮'}
_SENSE=re.compile('(?:行|い|イ)('+ '|'.join(sorted(_VOICE,key=len,reverse=True)) +')(?:よ|わ|んだ|んです|んだよ|なんて)?[。!！]?')
def voice(s,b):
    m=_SENSE.fullmatch(s)
    if not m or not safe(b) or not _CUES.search(b) or _PATH.search(b) or _SHIFT.search(b) or _MOVE.search(b) or _BAD.search(b):return
    if re.search('ないと|ならない|いけません|やめ|たら|なら|[？?]|という|意味|規則|ルール|禁止|ほうが',b):return
    if not s.startswith('イ') and re.search('ない|だめ|ません|嫌だ|ダメ',b):return
    return _VOICE[m[1]]
