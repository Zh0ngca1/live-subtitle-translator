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
