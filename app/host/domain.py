"""Built-in terminology. Do not infer an adult scene from tone or video."""
import re
from contextual import clean

# Terms are hints for full sentence translation, never substitutions in the output.
# Longer matches take priority. Shared words like "go", "wet", "come", "inside"
# and "put in" have no mapping on their own.
_TERMS=(
    ('避妊具', '避孕用品'), ('避妊薬','避孕药'), ('避妊','避孕'),
    ('コンドーム','避孕套'), ('スキンシップ','亲密接触'),
    ('性行為','性行为'),('性交渉','性行为'),('セックス','做爱'),
    ('愛撫','爱抚'),('前戯','前戏'),('後戯','事后亲昵'),
    ('オーガズム','高潮'),('射精','射精'),('精液','精液'),
    ('膣内射精','体内射精'),('中出し','内射'),('勃起','勃起'),
    ('オナニー','自慰'),('自慰行為','自慰'),('フェラチオ','口交'),('フェラ','口交'),
    ('クンニリングス','口交'),('アナルプラグ','肛塞'),('アナル','后庭'),
    ('子宮口','子宫口'),('子宮','子宫'),('スケベ','好色'),('イけない','无法高潮'),
    ('バイブレーター','振动器'),('ディルド','假阳具'),
    ('クリトリス','阴蒂'),('乳首','乳头'),('陰茎','阴茎'),
    ('陰部','私处'),('陰核','阴蒂'),('膣','阴道'),('腟','阴道'),
    ('口内射精','口内射精'),('内射','内射'),('イかせて','让对方达到高潮'),
    ('イっちゃう','要高潮了'),('イってる','在高潮'),('イってしまう','要高潮了'),
    ('肛門','肛门'),('尻の穴','后庭'),('ケツ穴','后庭'),('ケツアナ','后庭'),
    ('陰唇','阴唇'),('乳房','乳房'),('股間','下身'),('お尻','屁股'),('尻を','屁股'),
    ('ペニス','阴茎'),('チンポ','阴茎'),('ちんぽ','阴茎'),('陰嚢','阴囊'),
    ('性具','情趣用品'),('挿入','插入'),('精子','精子'),('潮吹き','潮吹'),
    ('愛液','爱液'),('濡れてる','湿了'),('堪能','尽情享受'),('辱め','羞辱'),
    ('一番の性感帯','最敏感的部位'),('性欲','性欲'),('性感帯','敏感部位'),('性器','性器官'),
)
# Do not match transparent compounds, place names or unrelated uses of slang.
_SKIP=re.compile(r'ユニセックス|セックスレス|エセックス|ミドルセックス|サセックス|哺乳瓶|授乳|搾乳|コンクリート|医療機器|膣炎|膣錠|婦人科|泌尿器科|生物学|教科書')
_GLOSS=dict(_TERMS)
_PATTERN=re.compile('|'.join(re.escape(k) for k in sorted(_GLOSS,key=len,reverse=True)))
_PROTECTION=re.compile(r'コンドーム|避妊具|避妊(?:して|しな|する|は|を)|性行為')
_RUBBER=re.compile(r'^(?:(?:ちゃんと|絶対に|必ず|その|じゃあ|でも|ねえ|お願い|今すぐ|いますぐ|すぐに|早く|はやく|先に|もう|自分で|今度は|今日は|今は|まだ|やっぱり)[、, ]?){0,3}ゴム(?:を|は|、)?(?:つけ|付け|着け|使|外|はず|し|持って|ある|ない|忘れ|破れ|取って|取らな)')
_OTHER=re.compile(r'輪ゴム|消しゴム|タイヤ|自転車|髪|ヘアゴム|文房具|手袋|ヘアバンド|ブレーキ|消しごむ|タイア|工具|ゴム管|ゴムべら|ゴム手袋|ゴム製|ゴム紐|ゴムバンド|ゴムボール|ゴム靴|ゴム印|ゴムホース|ゴムシート|ゴムひも|ゴムの木|ゴム風船|ゴムパッキン|ゴムひも')
def hints(line,previous=''):
    src=clean(line)
    if _SKIP.search(src):return ()
    pairs=[]
    for m in _PATTERN.finditer(src):
        term=m[0]
        if term in ('挿入','濡れてる','潮吹き') and not re.search('膣|腟|肛門|性器|陰部|股間|乳首|愛撫|前戯|陰茎|セックス',src):continue
        if term=='アナル' and (re.match('[ァ-ヶー]',src[m.end():]) or re.search(r'[ァ-ヶー]$',src[:m.start()])):continue
        if term in ('チンポ','ちんぽ','ケツアナ') and re.match('[ァ-ヶー]',src[m.end():]):continue
        if term=='尻を' and re.search('目尻|口尻|帳尻|言葉尻|尻を拭',src):continue
        if term=='フェラ' and not re.match('を|し|が|の|で|は|に|だ|[、。!?]|$',src[m.end():]):continue
        if term=='スキンシップ' and not re.search('性行為|愛撫|前戯|セックス',src):continue
        if term=='バイブレーター' and not re.search('性具|大人のおもちゃ|クリトリス|自慰|愛撫|性感帯',src):continue
        if term=='乳首' and re.search('赤ちゃん|赤ん坊|母乳|育児',src):continue
        pair=(term,_GLOSS[term])
        if pair not in pairs:pairs.append(pair)
        if len(pairs)==3:break
    if not pairs and _RUBBER.match(src) and not _OTHER.search(src):
        prior=clean(previous)
        if _PROTECTION.search(prior) and not _OTHER.search(prior) and not _SKIP.search(prior):
            pairs.append(('ゴム','避孕套'))
    return tuple(pairs)

# A few kana transcription variants have a distinctive sound and spelling.
# Enable these only on ASR output, never on a supplied Japanese text track.
# Never make unconditional replacements for common sound-alikes.
_CONFIRM=re.compile(r'^(?:(?:もう|さっき)[、, ]?)?(?:オーガズム(?:を|に)(?:感じた|達した)|イ[ッっ]た|イクことができた)(?:の|んですか)?[?？]?$')
def speech_terms(line,previous=''):
    if _SKIP.search(line):return line
    # No general mapping of 言う or 行く. Only a direct response to a
    # preceding unambiguous question can license the colloquial reading.
    if previous and _CONFIRM.fullmatch(clean(previous)) and re.fullmatch(r'まだ(?:言|行|い)って(?:い)?ない(?:よ|んだ|です)?[。.!！]?',line):
        line=re.sub('まだ(?:言|行|い)って','まだイって',line)
    line=re.sub(r'(?:オー?|オル|防)ガ[ズス]ム(?=を|が|の|は|に|で|だ|[、。！？!?]|$)', 'オーガズム',line)
    line=re.sub(r'(?:ヒニン|ひにん)(?:グスリ|クスリ|ぐすり|くすり|ヤク)(?:オ|ヲ|を)(?=飲|のみ|のむ|のん|処方|服用)','避妊薬を',line)
    return line

# Source-side sense selection. A recent topic licenses only a grammatical
# alternative, never a new speaker, direction, consent or an invented event.
_TOPIC=re.compile(r'オーガズム|絶頂|前戯|愛撫|快感|乳首|クリトリス|膣|性器|セックス|中出し|射精|チン[ポコ]|まんこ|マンコ|ペニス|性感帯|イ[ッっ][たてち]|イ[くきけか]|イク(?:よ|ぞ|の|$)|イキそう')
_RESET=re.compile('旅行|列車|学校|仕事|授業|ホテル|会社|駅|空港|家[へに]|店[にへ]|バス|公園|車[でに]|出発|外出|出かけ|買い物|帰[るりろっ]|どこ|いつ行|場所|目的地|会議|台詞|セリフ|言葉|名前|話し|何て|なんて言|何を|電話|母乳|医者|薬局|病院|友達|予定|約束|時間|ところで|翌日|後日|別の話|ニュース|先生|レッスン|電車|先に行|散歩|出張|映画|明日|伝え|説明|発言|言い方|聞い|教え|お風呂|トイレ|パーティ|ゲーム|ゴール|飲み会|もう一度|食べに|迎え')
def topic(s):
    if not s:return 0
    if _SKIP.search(s) or _RESET.search(s) or re.search('[「」『』<>｜]|と言|って言',s):return -1
    return int(bool(_TOPIC.search(s)))

# The negative may modify a sensation, deny a claim, or negate a negative.
# Restrict this to a complete inflected predicate, leaving 気分/機嫌 alone.
_FEEL=re.compile(r'(?P<head>ううん|いや|違う|別に|全然|ぜんぜん|少しも|ちっとも|そんなに|あまり|あんまり|全く|まったく|すごく|すっごく|とても|本当に|ほんとに|もっと)?'
                 r'(?:気持ち|きもち|キモチ|気持)(?P<body>良|よ|い|(?=く))(?P<form>い|かった|く(?:は|なんか|なんて|も)?(?:ない|なかった|ありませんでした|ありません)|くない(?:わけじゃない|わけではない)|すぎる|過ぎる|くてたまらない)'
                 r'(?P<tail>んですか|ですか|のか|の|です|んだ|んだから|ってば|わよ|ですよ|よね|よ|わ|ね|ぞ|か|んだよ|んだってば)?')
def sensation(s,question):
    m=_FEEL.fullmatch(s)
    if not m:return
    head,form,tail=m['head'] or '',m['form'],m['tail'] or ''
    neg=form.startswith('く') and form!='くてたまらない'
    if not neg and head in ('全然','ぜんぜん','ちっとも','少しも','まったく','全く','あまり','あんまり','別に'):return
    q=question or tail.endswith(('の','か','よね'))
    if 'わけ' in form:body='不是不舒服'
    elif head in ('あんまり','あまり','そんなに') and neg:body='没那么舒服'
    elif 'なん' in form or head=='別に' and neg:body='才没觉得舒服'+('' if q else '呢')
    elif head in ('全然','ぜんぜん','ちっとも','少しも','まったく','全く'):body='一点也没觉得舒服'
    elif neg:body='没觉得舒服' if form.endswith(('なかった','ありませんでした')) else '不舒服'
    elif form in ('すぎる','過ぎる','くてたまらない'):body='太舒服了'
    else:body=('刚才' if form=='かった' else '')+('' if q else '好')+'舒服'
    intro={'ううん':'不，','いや':'不，','違う':'不是，','本当に':'真的','ほんとに':'真的','もっと':'更'}.get(head,'')
    return intro+body+('吧？' if tail=='よね' else '吗？' if q else '')

# Japanese いった is indistinguishable in sound from 言った / 行った.
# Parse the entire predicate, including inversion, denials, and questions.
_VERB=re.compile(
    r'(?P<lead>いや|ううん|違う|まさか|でも|お願い|ほら)?'
    r'(?P<actor>私|あたし|俺|僕|君|あなた|お前|彼女|彼)?(?P<case>は|が|も)?'
    r'(?P<when>もう|さっき|今|今の|今ので|また|まだ|とっくに|本当に|ほんとに|一緒に|何回も|何度も|何回|何度|一回も|一度も|早く|すぐ|なかなか|全然|絶対に|絶対|そろそろ)?'
    r'(?:(?P<by>乳首|ちくび|クリトリス|指|舌|口|手|それ|これ|そこ|ここ)(?P<only>だけ)?で)?'
    r'(?P<stem>行|い|イ|言)(?P<form>って(?:い)?(?:なんて|なんか)ない|った|ってる|っている|ってた|ってない|っていない|ってません|っちゃった|っちゃう|ってしまった|ってしまう|く|かない|かなかった|けない|けなかった|きそう|けそう|って|っちゃいそう|きました|きます)'
    r'(?P<deny>わけ(?:が|は)?ない|はず(?:が|は)?ない|なんてありえない|わけじゃない|んじゃない|じゃない|わけないでしょ)?'
    r'(?P<tail>んじゃん|じゃん|んでしょ|んでしょう|でしょ|よね|だろう|だろ|んだよ|んだ|んですか|んです|んだろ|のか|かい|か|の|んだから|ってば|わよ|んだって|よ|ね|わ|ぞ|な|です|なの|よな|ん)?')
def sense_event(line,previous='',older='',active=False,speech=True):
    if not line or len(line)>42 or not re.search('気持|きもち|キモチ|[いイ行言]',line):return
    question=bool(re.search('[?？]',line[-2:]))
    s=re.sub('[、, 　]','',line.rstrip('？?！!。…'))
    feel=sensation(s,question)
    if feel:return feel
    s=(s.replace('イッ','イっ').replace('イク','イく').replace('イキ','イき')
        .replace('イケ','イけ').replace('イっタ','イった').replace('イっテ','イって'))
    # Spoken instrument phrases may follow the finite verb as an afterthought.
    tail=re.fullmatch(r'(.+?(?:った|ってた|ってる)(?:の|のか|よ|じゃん|んでしょ|んじゃないの|だろ|よね|でしょ)?)(乳首|ちくび|クリトリス|口|舌|指|手)(だけ)?で',s)
    if tail:
        s=re.sub(r'([言い行イ]っ(?:た|てた|てる))',lambda x:tail[2]+(tail[3] or '')+'で'+x[1],tail[1],count=1)
    m=_VERB.fullmatch(s)
    if not m or (m['case'] and not m['actor']):return
    explicit=m['stem']=='イ'
    if not speech and not explicit:return
    if m['stem']=='言' and re.search('言っ|言わ|伝え|返事|[？?]と',previous):return
    near=topic(previous)
    if not explicit and (topic(s)<0 or near<0):return
    keyed=explicit or m['by'] in ('乳首','ちくび','クリトリス')
    adjacent=near>0
    if not (keyed or adjacent or active or topic(older)>0):return
    if not (keyed or adjacent) and m['form'] in ('く','きます','きました','って','けない','かない'):return
    f,d,t,w=m['form'],m['deny'] or '',m['tail'] or '',m['when'] or ''
    # Prohibitions and self-instructions are not positive predictions.
    if f in ('く','って','っちゃう','ってしまう') and t=='な':return
    if f=='かない' and (question or t in ('の','か','んですか')):return
    if m['stem']=='言' and (not (keyed or adjacent) or f not in ('った','ってない','っていない','っちゃった','ってる','ってた','っている')):return
    if not explicit and not keyed and m['lead']=='お願い' and not w:return
    if f=='って' and (m['stem']=='言' or not (explicit or w=='早く' or m['lead']=='お願い')):return
    if f=='かない' and not explicit and not keyed:return
    if w in ('一回も','一度も','全然','なかなか') and not re.search('ない|ません|なかった',f):return
    if d and re.search('ない|ません|なかった',f):return
    actor={'私':'我','あたし':'我','俺':'我','僕':'我','君':'你','あなた':'你','お前':'你','彼女':'她','彼':'他'}.get(m['actor'],'')
    if m['case']=='も':actor+='也'
    lead={'いや':'不，','ううん':'没有，','違う':'不是，','まさか':'难道','でも':'可是','お願い':'求你了，','ほら':'看吧，'}.get(m['lead'],'')
    how={'乳首':'乳头','ちくび':'乳头','クリトリス':'阴蒂','指':'手指','舌':'舌头','口':'嘴','手':'手','これ':'这样','それ':'那样','そこ':'那里','ここ':'这里'}.get(m['by'],'')
    if how:
        how=('光' if m['only'] else '')+('刺激' if how in ('乳头','阴蒂') else '用' if how in ('手','嘴','手指','舌头') else '')+how+'就'
    when={'さっき':'刚才','今':'刚刚','今の':'刚才','今ので':'刚才那下就','また':'又','まだ':'还','一緒に':'一起','何回も':'好几次','何度も':'好几次','何回':'几次','何度':'几次','一度も':'一次都','一回も':'一次都','早く':'快点','本当に':'真的','ほんとに':'真的','すぐ':'马上','とっくに':'早就','全然':'完全','絶対に':'绝对','絶対':'绝对','なかなか':'怎么都'}.get(w,'')
    past=f in ('った','っちゃった','ってしまった','きました')
    check=t in ('じゃん','んじゃん','んでしょ','んでしょう','でしょ','だろ','だろう','んだろ','よね','よな')
    q=question or t in ('の','のか','んですか','か','かい','ん','なの')
    if d.startswith(('わけな','わけが','わけは','はず','なんて')):
        return lead+actor+when+how+'怎么可能高潮呢？'
    if d=='わけじゃない':return lead+actor+'并没有'+when+how+'高潮'
    if d or (check and past):
        if not past and f not in ('ってる','っている','ってた'):return
        return lead+actor+when+'不是'+how+('高潮了' if past else '在高潮')+'吗？'
    if past:body='高潮了'
    elif 'なんか' in f or 'なんて' in f:body='才没高潮呢'
    elif f=='かない':body='不会高潮'
    elif f in ('ってない','っていない','ってません','かなかった'):body='没高潮'
    elif f in ('けない','けなかった'):body='没法高潮' if f=='けない' else '没能高潮'
    elif f in ('ってる','っている','ってた'):body='在高潮'
    elif f in ('きそう','けそう','っちゃいそう'):body='快高潮了'
    elif f=='って':body='高潮吧'
    else:body='要高潮了'
    if w in ('何度','何回','何度も','何回も') and past:body,when='高潮了'+when,''
    if w=='もう' and past and not how:when='已经'
    return lead+actor+when+how+body+('？' if w in ('何度','何回') else '吧？' if check else '吗？' if q else '')
