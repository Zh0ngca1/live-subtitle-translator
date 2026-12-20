"""Intimate-dialogue speech profile. Text tracks retain their source semantics."""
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


# Explicit argument + finite predicate. Bare direction words and isolated
# homophones never license a sexual interpretation or an inferred speaker.
_PLACE=re.compile(r'(?P<loc>中|なか|外|そと|口の中)(?:に|で)(?P<act>出す|出した|出して|出さないで|出してない|出していない|出さなかった|射精して|射精した|射精しないで|射精してない|射精しなかった)(?P<end>の|のか|よ|ね|ください|ほしい|欲しい|ってば|ないで)?')
_PROTECT_ACT=re.compile(r'(ゴム|コンドーム)(?:を|は)?(つけ|付け|着け|外し|はずし|使っ)(た|て|てない|ていない|てください|たの|たのか|てね|てよ|てる|ている|てるの)')
def intimate_predicate(s,previous,active=False):
    if not s or len(s)>28 or not re.search(r'出|射精|ゴム|コンドーム',s):return
    question=s.endswith(('?','？'))
    text=s.rstrip('。！!?？')
    if _OTHER.search(text+previous) or _SKIP.search(previous) or _SKIP.search(text) or topic(previous)<0:return
    related=topic(previous)>0 or bool(_PROTECTION.search(previous))
    m=_PLACE.fullmatch(text)
    if m:
        f,t=m['act'],m['end'] or ''
        if not related and not f.startswith('射精'):return
        if re.search('荷物|洗濯|郵便|財布|車|ごみ|ゴミ|箱|宿題|料理|注文|お金|書類|鍵|水|道具|カバン|鞄|飲み物|写真|手紙',previous):return
        verb={'中':'内射','なか':'内射','外':'射在外面','そと':'射在外面','口の中':'射在嘴里'}[m['loc']]
        q=question or t in ('の','のか')
        if f.endswith('ないで'):
            if q or t not in ('','ね','よ','ください','ってば'):return
            return ('请' if t=='ください' else '')+'别'+verb
        if f.endswith('て'):
            if q or t not in ('','ね','よ','ください','ほしい','欲しい'):return
            return ('想让你' if t in ('ほしい','欲しい') else '请' if t=='ください' else '')+verb+('吧' if t=='ね' else '')
        if t not in ('','の','のか','よ','ね'):return
        neg=f.endswith(('ない','なかった'))
        if neg:verb='没'+verb
        elif f=='出す':verb='要'+verb
        elif f.endswith('た'):verb=verb+'了' if verb=='内射' else verb.replace('射在','射在了')
        return verb+('吗？' if q else '')
    m=_PROTECT_ACT.fullmatch(text)
    if not m or (m[1]=='ゴム' and not related):return
    op='摘' if m[2] in ('外し','はずし') else '用' if m[2]=='使っ' else '戴'
    end=m[3]
    if end.startswith('て') and end in ('て','てください','てね','てよ'):
        if question:return
        return ('请' if end=='てください' else '')+('记得' if end=='てね' else '')+op+('上' if op=='戴' else '下' if op=='摘' else '')+'避孕套'
    if op!='戴' and end in ('てる','ている','てるの'):return
    q=question or end.endswith(('の','のか'))
    neg=end.endswith('ない')
    action='没'+op if neg else op+('了' if end.startswith('た') else '着')
    return action+'避孕套'+('吗？' if q else '')

# Short, immediately adjacent morphological continuations only. A negative
# response to a complete question remains its own turn.
_STEM=re.compile(r'(?:気持ち(?:よ|良)く|きもちよく|気持ちよくなんか|[い行イ]くわけ(?:が)?|[い行イ]ってい|(?:中|外|なか|そと|口の中)(?:に|で)出さ|(?:ゴム|コンドーム)を?(?:つけ|付け|使っ|外し)てい)$')
_NEGATIVE=re.compile(r'(?:なんか|なんて|は)?(?:ない|なかった|ません|ないで)(?:よ|わ|の|です|じゃん|んですか|ってば|わよ|ください|ね)?[!?！？。]?')
def pending_form(text):
    if not text or len(text)>24:return False
    return bool(_STEM.search(text) or _VERB.fullmatch(text.rstrip('。!?！？')))

def next_part(job,line,other,nxt):
    if (not nxt or other['kind']!='asr' or job['gen']!=other['gen'] or job['key']+1!=other['key']
            or job.get('timeline')!=other.get('timeline')
            or any(other.get(k) for k in ('weak_turn','partial','gap','rescue','cancelled','masked','confirmed_method'))
            or not -.085<=other['begin']-job['end']<.58 or other['end']<=job['end']
            or other['end']-job['end']>2.6 or not other.get('lead')):return ''
    if _STEM.search(line) and _NEGATIVE.fullmatch(nxt) and other['begin']-job['end']<=.12:return 'suffix'
    if (_VERB.fullmatch(line.rstrip('。!?！？')) and topic(nxt)>0 and
            re.match('^(?:うん|いや|違う|さっき|もう|今|まだ|たった|だって|そう|それ|また|そんな|その|イ|乳首|クリトリス)',nxt)):
        return 'topic'
    return ''

class ReadyTurn:
    """Use available lead only. Preserve nonmatching turns, including stop."""
    _none=object()
    def __init__(self,engine):
        self.engine=engine
        from continuity import Reconsider
        self.review=Reconsider(engine)
        self.pending=self._none
    def get(self):
        import queue,time
        e=self.engine
        item=self.pending if self.pending is not self._none else e.decoded.get()
        self.pending=self._none
        if item is None:return
        j,line,t,r=item
        self.review.check(j,line)
        if (not j.get('lead') or not (consider(line) or pending_form(line) and
                not re.search('^(?:そろそろ|[い行イ]けなかった|[い行イ]けないから|どうしても)',line)) or j['gen']!=e.generation or j['kind']!='asr'
            or any(j.get(k) for k in ('partial','weak_turn','gap','rescue','cancelled','confirmed_method','extended'))):return item
        # Aim for the first spoken syllable, not the acoustic pre-roll.
        deadline=min(time.monotonic()+2.15,j['submitted']+j['lead']-(j['end']-j.get('onset_at',j['begin']))-.85)
        # Give complete ambiguous verbs a short opportunity to see an already
        # queued reply. Do not wait seconds merely to settle a lexical sense.
        if not _STEM.search(line) and not _EDGE.search(line) and not re.fullmatch('[一-鿿]',line) and '言' not in line:
            deadline=min(deadline,time.monotonic()+.16)
        start=time.monotonic()
        while not e.stopping and j['gen']==e.generation:
            left=deadline-time.monotonic()
            if left<=0:break
            try:self.pending=e.decoded.get(timeout=min(.075,left))
            except queue.Empty:continue
            if self.pending:
                other,nxt,*_=self.pending
                reason=next_part(j,line,other,nxt) if not j.get('masked') else ''
                if reason!='topic':preview(e,j,line,other,nxt)
                if j.get('union'):reason=''
                if reason:j[reason+'_part']=nxt
            break
        j['planning']=time.monotonic()-start
        return item


# Local speech only. Right context is bounded by the current playback clock.
from collections import deque
import threading,time

class Window:
    """Bounded PCM from the active web timeline. No copies for idle/realtime."""
    def __init__(self):
        self.cv=threading.Condition()
        self.frames=deque()
        self.gen=None
        self.edge=0
        self.serial=0
    def clear(self):
        with self.cv:
            self.frames.clear()
            self.gen=None
            self.serial+=1
            self.cv.notify_all()
    def feed(self,g,at,x):
        edge=round(at*16000)
        with self.cv:
            if self.gen!=g or abs(self.edge+len(x)-edge)>8:
                self.frames.clear()
                self.serial+=1
            self.gen=g
            self.edge=edge
            self.frames.append((edge,x))
            while self.frames and self.frames[0][0]<=edge-32000:self.frames.popleft()
            self.cv.notify_all()
    def after(self,e,j,n,deadline):
        with self.cv:
            first=j['input_edge']
            while self.gen==j['gen']==e.generation and self.serial==j['timeline'] and not e.stopping:
                if self.edge>=first+n:
                    parts=[];cur=first
                    for edge,x in self.frames:
                        if edge<=cur:continue
                        pos=cur-edge+len(x)
                        if pos < -8:return
                        part=x[max(0,pos):][:n+first-cur]
                        parts.append(part)
                        cur+=len(part)
                        if cur>=first+n:
                            import numpy as np
                            return np.concatenate(parts)
                    return
                left=deadline-time.monotonic()
                if left<=0 or e.tasks.qsize()>1:return
                self.cv.wait(min(.08,left))

def inc(e,k):
    e.counters[k]=e.counters.get(k,0)+1

def reclaim_subject(pieces,cut,previous):
    """Reclaim a clipped noun phrase only before its own particle."""
    if not cut or not previous or len(pieces)<4:return False
    pivot=sum(t<cut*.032-.17 for _,t,_ in pieces)
    if pivot<2 or pivot>=len(pieces):return False
    head=''.join(x[0]for x in pieces[:pivot])
    tail=''.join(x[0]for x in pieces[pivot:])
    if (not re.match('^(?:が|は|を|に)(?!い|っ|[。、])',tail) or len(tail)<3
        or not re.fullmatch(r'(?:[一-鿿々ァ-ヺ]{1,5}の)?(?:[一-鿿][ぁ-ん]{0,2})?[一-鿿々ァ-ヺ]{2,6}',head)
        or head in previous or any(head.startswith(previous[-i:]) for i in range(2,len(previous)+1))
        or pieces[pivot][1]<cut*.032-.40 or pieces[pivot-1][1]<cut*.032-.85
        or sum(x[2]for x in pieces[:pivot])/pivot<-.34):return False
    return True

def extend(e,j,ja,raw,wait):
    """One small re-decode for a likely clipped clause. Share the normal retry budget."""
    if (not j.get('lead') or not ja or ja!=raw or j.get('partial') or j.get('gap')
        or j.get('weak_turn') or j.get('rescue') or j.get('retry') or j.get('acoustic_choice') or j.get('confirmed_method')
        or j['confidence']<.47 or j['voice']<9 or wait>.05 or 'input_edge' not in j):return ja
    # A dangling case marker, adverb, or a lone high-confidence lexical token.
    open_end=bool(len(ja)<=10 and (re.search('(?:[^にでは]が|[一-鿿ァ-ヶ]を|また|まだ|もっと|ずっと|今度も|もう一度|どうしても|やっぱり|なかなか)$',ja)
                    or len(ja)==1 and re.match('[一-鿿]',ja) and j['voice']>=17))
    if not open_end or len(e.retry_limit.spent)>=4 and time.monotonic()-e.retry_limit.spent[0][0]<60:return ja
    onset=j.get('onset_at',j['begin'])
    slack=j['lead']-(j['end']-onset)-(time.monotonic()-j['submitted'])-.97
    n=round((1.16-j.get('end_pad',0)*.032)*16000)
    if n<=0 or slack<n/16000+.13:return ja
    if (e.stopping or not e.tasks.empty() or not e.decoded.empty() or e.mt_busy.is_set()
        or e.budget.load>.60 or e.budget.sample() not in ((0,1),(0,2))):return ja
    x=j['data']
    count=min(len(x),round((j['end']+j.get('end_pad',0)*.032-onset+.72)*16000))
    if count<7200 or count+n>62000:return ja
    now=time.monotonic()
    if not e.retry_limit.take(count+n,now,optional=True):return ja
    inc(e,'tail_requests')
    add=e.future.after(e,j,n,now+min(slack-.11,n/16000+.12))
    j['audio_wait']=time.monotonic()-now
    if add is None or e.stopping or j['gen']!=e.generation or e.tasks.qsize()>1:return ja
    try:
        inc(e,'tail_decodes')
        import numpy as np
        new,p,_=e.model.decode(np.concatenate((x[-count:],add)))
        if p<-.31 or j['gen']!=e.generation or not new or len(new)>32:return ja
        stem=ja.lstrip("あっ")
        if stem and new.startswith(stem) and 2<=len(new)-len(stem)<=11:
            suffix=new[len(stem):]
            # Only complete morphology. Don't infer a negative, direction,
            # speaker, protection choice or consent from an unfinished phrase.
            if re.search('^(?:でも|いや|うん|別に|違う|ねえ|はい)|私|俺|お前|君|中出|外に|中に|ゴム|な[いか]|ません|やめ|だめ|くれ|ほしい|しろ',suffix):return ja
            if not re.search('(?:[させられ]る|かける|ちゃう|てる|だった|できた|ました|した|いった|イった|行った|どこ[だか]|ですか|たんだ|ていた|わかる|かった|なった)$',suffix):return ja
            if len(ja)==1 and not re.search('(?:どこ[だか]|ですか|ました)$',suffix):return ja
            if len(ja)>1 and re.search('(?:か|の|けど|から|って)$',suffix):return ja
            j['extended']=suffix
            inc(e,'tail_completed')
            return new
        return ja
    finally:
        e.model.frameset=None
        e.model.probe=None

# Only request right context for incomplete clauses or a lexical decision.
# The next answer remains a separate cue except at a grammatical seam.
_EDGE=re.compile(r'(?:ていいか[らな]|てい[いな]|ては|わけが|しか|だけで|(?:中|外|口内|体内|ゴム|コンドーム)[をにでへ]|出さ|てはい|ちゃい|じゃ|では)$')
_ASK_RIGHT=re.compile(r'(?:ゴム|コンドーム|避妊具)(?:を|は)?(?:つけ|外し|使っ)(?:てい|て)?$|^(?:中|外|口の中)[にで](?:出して|出した|出す|出さ)$|^(?:生|なま|ナマ)で(?:いいの|いい|できる)$')
def consider(s):
    if not s or len(s)>24:return False
    return bool(_EDGE.search(s) or _ASK_RIGHT.search(s) or re.fullmatch('[一-鿿]',s))

def preview(e,j,s,k,u):
    if (k['kind']!='asr' or k['gen']!=j['gen'] or j['gen']!=e.generation or k['key']!=j['key']+1
        or not k.get('lead') or j.get('timeline')!=k.get('timeline') or k['end']<=j['end']
        or k['end']-j['end']>3.55 or not -.32<=k['begin']-j['end']<=.85
        or any(k.get(z) for z in ('partial','cancelled','gap','weak_turn','confirmed_method'))):return
    adjacent=bool(k.get('cut') and k['begin']-j['end']<=.13)
    bridge=k.get('overlap_phrase','')
    if adjacent and not u and len(s)<=2 and bridge.startswith(s) and len(bridge)>len(s)+2:
        j['union']=bridge
        return
    if not u or len(u)>40:return
    if k.get('rescue'):
        # A short repeat of the same phonetic imperative supplies a clue,
        # never a complete clause or an argument.
        if not re.fullmatch('(お願い|もっと|早く|はやく)?[言行いイ]って[よね]?',u):return
    inc(e,'right_available')
    if not k.get('rescue') and not re.search('[。？！!?]$',s) and k['begin']-j['end']<=.12:
        piece=s+u
        if (_STEM.search(s) and _NEGATIVE.fullmatch(u)
            and (sense_event(piece,active=True) or intimate_predicate(piece,'',True)
                 or _DIRECTION.fullmatch(piece) or _METHOD.fullmatch(piece))):
            j['union']=piece
            return
        # Only repair a low-confidence permission ending when the next
        # overlapping audio independently contains the interrogative inflection.
        if (adjacent and s.endswith(('ていいから','てもいいから')) and j.get('unclear_end')
            and re.fullmatch('い?かな[ぁね]?[？?]?',u) and k.get('overlap_permission')):
            j['union']=s[:-2]+'かな？'
            return
        if (adjacent and not re.match('^(?:いや|違う|でも|けど|はい|いいえ|だめ|ダメ|やめ)',u)
            and not re.search('[?？!！。]',s+u)):
            # Split finite predicate, including explicit negative / prohibition.
            if (re.search('(?:てはい|ちゃい|ては|ちゃ|なく|くは|じゃ|では|をつけ|を外し|出さ|しか|わけが)$',s)
                and re.fullmatch('(?:いけない|けない|ない|なかった|ないで|ません|駄目|だめ|ダメ|てない|できない)(?:です|よ|ね|ってば)?',u)):
                j['union']=piece
                return
            if (re.search('(?:ゴム|コンドーム|精液|精子|避妊具|避妊薬|膣内|体内|口内|中|外)(?:に|で|を|は|が)$',s)
                and (_DIRECTION.fullmatch(piece) or _METHOD.fullmatch(piece))):
                j['union']=piece
                return
    j['next_ja']=u

def bind(e,up,j,s):
    if not j.get('union') or up.pending is up._none or not up.pending:return j,s
    k=up.pending[0]
    if k['gen']!=j['gen'] or k['gen']!=e.generation or k.get('cancelled'):return j,s
    up.pending=up._none
    inc(e,'right_joins')
    return dict(j,end=k['end'],key=k['key']),j['union']

_DIRECTION=re.compile(r'(お願い|絶対に?|頼む|まだ|もう|今度は|どうか|ちゃんと)?(中|なか|外|そと|口の中|口内|膣内|体外|体内)(に|で|へ)(?:は|だけは)?(出さないで|出すな|出しちゃだめ|出しちゃダメ|出してはいけない|出していい|出してもいい|出してない|出していない|出さなかった|出した|出して|出す|射精しないで|射精してない|射精した|射精して)(のか|んですか|の|ね|よ|ください|ってば)?')
_METHOD=re.compile(r'(お願い|ちゃんと|絶対に?|まだ|もう|必ず)?(?:ゴム|コンドーム)(?:を|は)?(つけ|着け|付け|外し|はずし|使っ)(ていない|てない|た|て|てる|ている|てください|ちゃだめ|ちゃダメ)(のか|んですか|の|ね|よ|ってば)?')
_ORDINARY=re.compile(r'迎え|[へに]行[っくき]|夕食|昼食|朝ご飯|ご飯|ランチ|ごはん|晩飯|献立|刺し身|食材|メニュー|注文|定食|夕飯|旅行|駅|学校|交通|バス|空港|移動|出掛|出かけ|切符|朝食|公園|会社|仕事|帰[るらっり]|急いで|部屋に|行き先|列車|電車|タクシー|先に行|今から行|行ってき|到着|出発|遊びに|店へ|家[へに]|散歩|出張|買い物|目的地|どこ|会議|買[いうっ]|会いに|人混み|お土産|連絡|相談|電話|発言|発音|伝え|言葉|何て|何を|セリフ|意味|言い方|話して|答え|何時|道具|運動会|書類|書いて|話した|荷物|洗濯|ごみ|ゴミ|財布|容器|冷蔵庫|写真|試合|体育|出勤|水を|お金|手紙|髪|散髪|病院|辞書|遊園地|風呂|トイレ|繰り返し|次の駅|早く帰|港に|明日|昨日|箱|飲み物|自転車|食べ|財布|住所|約束|牛乳|店に|荷造り|宿題|見に行|山に|映画|家を出|ゴール|行きましょう|誰と|片付け|[行い]こう|台詞|乗り|[「」『』<>｜]')
def ordinary(s):
    from intent_frame import _FOOD
    return bool(s and (_ORDINARY.search(s) or _SKIP.search(s) or _OTHER.search(s) or _FOOD.search(s)))

def condition(s,question):
    m=_DIRECTION.fullmatch(s)
    if m:
        intro,where,_,act,tail=m.groups()
        tail=tail or ''
        target={'中':'内射','なか':'内射','体内':'内射','膣内':'射进阴道','口の中':'射在嘴里','口内':'射在嘴里','外':'射在外面','そと':'射在外面','体外':'射在外面'}[where]
        q=question or tail in ('の','のか','んですか')
        request=act.endswith(('て','ないで','すな'))
        forbid=act.endswith(('ないで','すな','だめ','ダメ','いけない'))
        if tail=='ください' and not request:return
        if q and request:return
        h={'お願い':'拜托，','どうか':'请','頼む':'求你了，','ちゃんと':'好好','今度は':'这次','絶対':'绝对','絶対に':'绝对','まだ':'还','もう':'已经'}.get(intro,'')
        if forbid:
            if q:return
            if intro=='まだ':h='先'
            if intro=='もう':h='别再';return h+target
            return h+('请' if tail=='ください' else '')+('别' if request else '不能')+target
        if intro in ('もう','まだ') and request:return
        if act.endswith(('ない','なかった')):z='没'+target
        elif act.endswith('いい'):z='可以'+target
        elif request:z=('请' if tail=='ください' else '')+target+('吧' if tail=='ね' else '')
        elif act.endswith('た'):z=target+'了' if target=='内射' else target.replace('射在','射在了').replace('射进','射进了')
        else:z='要'+target
        return h+z+('吗？' if q else '')
    m=_METHOD.fullmatch(s)
    if m:
        pre,verb,f,tail=m.groups()
        q=question or tail in ('の','のか','んですか')
        action='摘' if verb in ('外し','はずし') else '用' if verb=='使っ' else '戴'
        prep={'お願い':'拜托，','絶対':'一定要','絶対に':'一定要','必ず':'一定要','まだ':'还','もう':'已经','ちゃんと':'好好'}.get(pre,'')
        if f in ('て','てください','ちゃだめ','ちゃダメ'):
            if q or pre in ('まだ','もう'):return
            if f.startswith('ちゃ'):return ('绝对' if pre in ('絶対','絶対に') else '')+'不能'+action+'避孕套'
            return prep+('请' if f=='てください' else '')+action+{'戴':'上','用':'','摘':'下'}[action]+'避孕套'
        if f in ('てる','ている') and action=='摘':return
        return prep+('没'+action if f.endswith('ない') else action+('了' if f=='た' else '着'))+'避孕套'+('吗？' if q else '')

_SEED=re.compile(r'精子|精液|射精|子種|射[しせ]|中出し|勃起|チン[ポコ]|ペニス|陰茎|ちん[ぽこ]|ザーメン|抜いて|出ちゃう')
_GO=re.compile(r'([い行イ]っ[たて]|イく|行く|[行い]けな|いかされ|イかされ|行かせ)')
_ASK=re.compile(r'^(?:もう|早く|お願い|はやく|どうか|もっと)?[い行イ言]って(?:ね|よ)?$')
def interpret(line,prev='',older='',following=''):
    import intent_frame as frame
    if not line or len(line)>52 or re.search(r'[「」『』<>｜]',line):return
    q=line.endswith(('?','？'))
    s=line.rstrip('。!?！？')
    # Current line can supply stronger evidence than stale context.
    local=frame.evidence(s)
    if ordinary(s) or re.search('話して|教えて|何て|(?:と|って)言|[一-鿿]へ行',s):return
    if (not local and (ordinary(prev) or ordinary(following))
        and not (re.search('どこで射精',prev) and not ordinary(following))):return
    adjacent=(prev,following)
    direct=condition(s,q)
    if direct:return direct
    if re.fullmatch('(?:じゃあ|それなら|お願い)?(?:口の中|外|中)(?:に|で)(?:ね|お願い)?',s):
        where=re.search('(口の中|外|中)',s)[1]
        if re.search('どこに(?:出|射精)|どこで射精|射精する場所',prev) and not q:
            return {'口の中':'射在嘴里','外':'射在外面','中':'内射'}[where]
    # A reply can inherit the action being asked about, never an unsolicited
    # actor, an affirmative answer or a specific site from a different turn.
    if re.fullmatch('(?:ううん|いや|まだ)?(?:してない|していない|してません|しなかった|しないで)(?:わ|よ|ね)?',s) and not q:
        m=_DIRECTION.fullmatch(prev.rstrip('。!?！？'))
        if m and not ordinary(prev) and not m[4].endswith(('ないで','なかった','てない','いない','すな')):
            return condition(m[2]+m[3]+('射精しないで' if 'ないで' in s else '射精してない'),False)
    if re.fullmatch(r'(?:まだ)?(?:付けて|つけて|外して|はずして)(?:い?ない|る|た)?(?:の|よ)?',s) and re.search('コンドーム|ゴム|避妊具',prev):
        return condition(('まだ' if s.startswith('まだ') else '')+'コンドームを'+s.removeprefix('まだ'),q)
    if re.fullmatch('(?:生|ナマ|なま)(?:でも|で)(?:いいの|いい|しないで|するな|したい|して|しよう|大丈夫)(?:よ|ね)?',s):
        if re.search('しないで|するな',s):return None if q else '别不戴套就做'
        if 'したい' in s:return '想不戴套做'+('吗？' if q else '')
        if 'しよう' in s:return '不戴套做吧' if not q else '要不戴套做吗？'
        if 'して' in s:return None if q else '不戴套做吧'
        return '不戴套也可以'+('吗？' if q or s.endswith('の') else '')
    if re.fullmatch(r'(?:(?:まだ|全然|少しも|まったく|別に)?(?:気持ち|きもち|キモチ)(?:いい|良い|よく|良く|いく)(?:なんか|なんて|わけ(?:が)?|は)?(?:じゃない|ない|なかった|ありません))(?:し|です|よ|わ|ってば)?',s):
        return ('一点也不舒服' if re.search('全然|少しも|まったく',s) else '才没觉得舒服' if re.search('なん|別に|わけ',s) else '没觉得舒服')+('吗？' if q else '')
    # Default to intimate speech for ambiguous ASR forms, unless a purpose
    # or an ordinary object overrides it. Keep explicit 言う conservative.
    seed=any(_SEED.search(x) for x in adjacent)
    if not seed and not ordinary(older) and len(prev)<=12 and _GO.search(prev):
        seed=bool(_SEED.search(older))
    a=_VERB.fullmatch(s)
    if a:
        if a['stem']=='い' and s.startswith('いい'):return
        if a['case'] and not a['actor']:return
        if a['form']=='って' and a['tail']=='な':return
        if a['stem']=='言' and not (frame.evidence(prev) or frame.evidence(following)):
            if not (_ASK.fullmatch(s) and _ASK.fullmatch(following) and '言' not in following):return
        if a['stem']=='言' and a['form']=='って' and not _ASK.fullmatch(following):return
        if a['form']=='って' and not (a['when'] in ('早く','すぐ') or a['lead']=='お願い' or _ASK.fullmatch(prev) or seed):return
        if a['form']=='って' and not q and not a['actor'] and not a['by'] and not a['deny'] and a['tail'] in (None,'','よ','ね') and a['when'] in ('早く','すぐ',None):
            if a['lead'] not in (None,'お願い','ほら'):return
            return ('拜托，' if a['lead']=='お願い' else '')+('快' if a['when'] else '')+('射吧' if seed else '高潮吧')
        if not a['by'] and a['form'] in ('く','きます') and not a['when'] and not a['tail'] and not seed and not frame.evidence(prev):return
        if a['form'] in ('けない','かない','って') and not (a['when'] or a['by'] or frame.evidence(prev) or frame.evidence(following)):return
        if a['form']=='く' and a['tail'] in ('わよ','な'):return
        # Select the lexical stem only. Reuse the existing inflection parser.
        chosen=s
        if a['stem'] in ('行','い') and a['form']!='って':
            chosen=s[:a.start('stem')]+'イ'+s[a.end('stem'):]
        out=sense_event(chosen+('？' if q else ''),prev,older,True)
        if out and '高潮' in out and seed and not a['by'] and not a['deny'] and a['actor'] not in ('彼女','あたし'):
            if '要高潮了' in out:return out.replace('要高潮了','要射了')
            if '快高潮了' in out:return out.replace('快高潮了','快射了')
        if out:return out
    # Progress, causative/passive voice and residual fragments.
    if re.fullmatch('(?:(?:もう|さっき|今|また|まだ|ああ|あっ|あ|ほら|そんな|このまま|これで|それで|もっと|すぐ)(?:の|は)?){0,4}(?:いか|イか|行か)され(?:る|た|ちゃう|てる|そう)(?:よ|の|わ|なんて)?',s):
        if '行かされ' in s and not (frame.evidence(prev) or frame.evidence(following) or ('また' in s and not ordinary(prev+older+following))):return
        return ('又' if 'また' in s else '')+('被弄到高潮了' if 'された' in s else '要被弄到高潮了')+('吗？' if q else '')
    if re.fullmatch('(?:もう|まだ|どうしても|全然|どうせ)?(?:行|い|イ)けない(?:から|のに|んだ|んです|のよ|けど|からね)',s):
        return ('因为' if 'から' in s else '')+('怎么都' if 'どうしても' in s else '')+'没法高潮'+('吗？' if q else '')
    if re.fullmatch('(?:(?:今度|次|朝|夜|明け方|明日|昼|夕方|最後|限界)まで|何度も|何回も|もっと|ずっと|好きなだけ|たっぷり)?(?:おかし|犯し)て(?:やる|やるから|あげる|ください|下さい|くれ|ほしい|欲しい|やるぞ|くれない)',s):
        if 'おかし' in s and not (re.search('まで|もっと|たっぷり|何度|何回|好きなだけ',s) or frame.evidence(prev) or frame.evidence(older) or frame.evidence(following)):return
        if re.search('間違い|ミス|過ち|罪|犯罪|失敗|勘違い|過失|お菓子',prev+s):return
        if q:return
        if s.endswith(('ください','下さい','くれ','ほしい','欲しい')):return '请侵犯我吧' if s.startswith(('おかし','犯し')) else None
        if 'やる' in s and 'まで' in s:
            z={'朝':'早上','夜':'晚上','昼':'中午','夕方':'傍晚','明け方':'天亮','最後':'最后'}.get(s.split('まで')[0])
            if z:return '我要侵犯你到'+z
    if re.search('(?:セックス|乳首|陰茎|挿入|アナル|愛撫|まんこ|子宮|膣|チンポ|精液|ちんぽ|お尻|後ろ|尻|セフレ|エッチ|スケベ|変態|喘|色っぽい|裸|いやらしい)',prev+older+following):
        m=re.fullmatch('(?:今日|今夜|明日|今度)?(?:も|は)?(もっと|いっぱい|たくさん|何度も|何回も|たっぷり|また)?(?:ハメ|はめ)(る|た|て|たい)(んでしょう|んでしょ|でしょう|でしょ|の|よ|ね)?',s)
        if m and not re.search('指輪|手袋|穴に|罠|わな|パズル|型|枠|鍵|部品|ボタン|マスク',prev+s+following):
            detail={'もっと':'还想多','いっぱい':'尽情','たっぷり':'尽情','何度も':'反复','何回も':'反复','また':'再','たくさん':'多'}.get(m[1],'')
            when=next((v for k,v in [('今日','今天'),('今夜','今晚'),('今度','这次')]if s.startswith(k)),'')
            return when+('也' if 'も' in s[:3] else '')+{'る':'要','たい':'想','た':'','て':''}[m[2]]+detail+'做爱'+('了' if m[2]=='た' else '')+('吧？' if m[3] and 'しょ' in m[3] else '吗？' if q or m[3]=='の' else '')
    if re.fullmatch('(?:あっ|ああ|うっ)?(?:来る|くる){1,3}[よぞ]?',s) and re.search('イけな|行けな|高潮|絶頂|快感|イきそう|射精',prev) and not q:
        return '要高潮了'

def resolve(e,j,s,prior):
    prev=prior[0] if prior else ''
    old=prior[2] if prior and len(prior)>2 else ''
    nxt=j.get('next_ja','')
    out=interpret(s,prev,old,nxt)
    if nxt:
        before=interpret(s,prev,old)
        if out!=before:inc(e,'right_changed')
        if not out and ordinary(nxt) and before:
            # Explicit forthcoming travel/speech disambiguates a short verb.
            return e.translator.run(s,None,speech=True)
    if out:
        inc(e,'dialogue_sense')
        return out

def evidence(j,model,s,previous):
    frame=getattr(model,'frameset',None)
    if not frame or not j.get('lead') or j.get('partial'):return
    _,_,drop,all_words=frame
    if s and len(all_words)>=2 and min(t[2] for t in all_words[-2:])<-.55:
        j['unclear_end']=True
    if not drop:return
    lost=all_words[:drop]
    prefix=''.join(x[0] for x in lost)
    if drop>=2 and re.search('(?:て|ても)い$',prefix) and s.startswith('いか'):
        j['overlap_permission']=True
    if (not s and len(previous)==1 and re.fullmatch('[一-鿿]',previous)
        and prefix.startswith(previous) and 4<=len(prefix)<=12
        and re.search('(?:どこ|だれ|誰|何|どう|いつ|なに).{0,3}$|(?:ですか|ますか|だった|ました)$',prefix)
        and sum(x[2] for x in lost)/drop>=-.33):
        j['overlap_phrase']=prefix

def echo(e,j,text,score,stamp,wait):
    # A complete short past form heard twice with different cuts.
    if (not j.get('lead') or j['lead']<2 or not j.get('weak_turn') or j['voice']<7
        or not re.fullmatch('[一-鿿]た',text) or score<-.42 or not e.retry_limit.spent
        or wait>.025 or j['gen']!=e.generation or time.monotonic()-stamp>.22
        or e.mt_busy.is_set() or not e.tasks.empty() or not e.decoded.empty()
        or e.budget.sample() not in ((0,1),(0,2)) or e.budget.load>.55):return ''
    x=j['data']
    if len(x)<14400:return ''
    cut=x[2048:]
    if not e.retry_limit.confirm_same(len(cut),time.monotonic(),e.retry_limit.spent[-1]):return ''
    inc(e,'short_retry')
    try:
        support,p,_=e.model.decode(cut)
        if support==text and p>=-.24 and e.generation==j['gen']:
            inc(e,'short_verified')
            return text
        return ''
    finally:
        e.model.frameset=None
        e.model.probe=None

_DUPLICATE_NOUN=re.compile(r'(避孕套|子宫口|子宫|后庭|阴茎|阴道|乳头|精液|肛塞)\1')
def unique_term(source,translation):
    if not _DUPLICATE_NOUN.search(translation) or re.search(r'(.{2,8})\1',source):return translation
    return _DUPLICATE_NOUN.sub(r'\1',translation)
