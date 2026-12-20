"""Narrow Japanese ASR cleanup. No Chinese text, transcript history or network."""
import re
# Restrict sound-alikes to complete lexical units and compatible contexts.
_TECH=re.compile('システム|回路|車両|機械|設備|制御|電源|自動|装置|信号|速度|温度|コントローラ|出力|リモコン|センサー|モーター|ロボット|プログラム|エンジン')
_MEETING=re.compile('会の前議|会での前議|打合|総会|懇談|会場|会合|議会|議員|議案|会議|議論|国会|議事|評議|決議|審議|採決|委員|役員|討議|草案|稟議|動議|法案|書類|打合せ|打ち合わせ|承認|手続')
_CAR=re.compile('自動車|車両|中古|トラック|タイヤ|ワゴン車|ガソリン|運転|レンタ|軽バン|商用|荷物|駐車|バン車|ディーラー')
def finish(text,flags,adult):
    if flags&1:
        # Only the first token was re-ranked. Never keep a similar sounding
        # technical term with a changed initial character.
        prefix='「' if text.startswith('「') else ''
        s=text[len(prefix):]
        if s.startswith('性') and (not adult or not s.startswith('性欲') or _TECH.search(s)):
            text=prefix+'制'+s[1:]
    if flags&2 and not _CAR.search(text):
        text=re.sub(r'(?<![ァ-ヶー])バン(?=(?:を|も|は|、)?(?:買って(?:き|来)|食べ|焼い|焼く|ちぎ|切って|温め|トースト|一斤|の耳))','パン',text)
    if flags&4:
        text=re.sub(r'腕(?:立|た)て防(?=じゃ|では|を|が|と|で|は|[、。]|$)','腕立て伏せ',text)
    text=re.sub(r'(?<![ァ-ヶー])ワゴム(?=を|で|は|が|に|と|の|[、。]|$)','輪ゴム',text)
    text=re.sub(r'ゴムテ袋','ゴム手袋',text)
    if '手袋' in text or '料理' in text or '食器' in text or 'キッチン' in text:
        text=re.sub('来どころ(?=に|で|の|へ|から)','台所',text)
    if not adult:return text
    if any(x in text for x in '「」『』"\n'):return text
    if not _MEETING.search(text) and not re.search('儀式|式典|神社|祭り|祭典|祭礼|葬|典礼',text):
        text=re.sub(r'(?:前議|前儀)(?=を(?:もう|あと)?(?:少し|ちょっと)?(?:急|し|飛ば|省|長|短|丁寧|大事)|(?:が|は)(?:長|短|好き|必要|欲し)|の(?:時間|長さ|あと|後|時|やり方))','前戯',text)
    # The name of a medicine must be accompanied by an intake verb.
    if re.search('飲[まみむめもん]|服用|処方|のみ忘れ',text):
        text=re.sub(r'(?<![ァ-ヶー])(?:ヒ|キ)ニングスリー?(?=は|を|が|の|も|、)','避妊薬',text)
    return heard(text)

# Restrict alternatives to a grammatical predicate and a compatible response.
_DECLINE=re.compile(r'((?:セックス|性行為|性交渉|キス|ハグ)を)立っ(?=たから[、, ]?(?:怒|すね|がっかり|不機嫌|悲し|傷つ)|ても[、, ]?(?:(?:私|僕|俺|わたし)を)?(?:怒ら|責め|攻め|嫌いになら|無理強いし)ないで)')
_BLAME=re.compile(r'((?:セックス|性行為|性交渉|キス|ハグ)を断っても[、, ]?(?:私|僕|俺|わたし)を)攻め(?=ないで)')
_PROTECT=re.compile(r'^((?:(?:今日は|今夜は|今回は|絶対に|ちゃんと|きちんと|ねえ)[、, ]?)*)'
                    r'(?:否認|ひにん|ヒニン)(?=し(?:ない(?:なら|んだったら)[、, ]?(?:今夜は|今日は|今回は)?(?:やめ|したくない|無理|しない)|'
                    r'(?:て|てる|ている|た)(?:の|よね|よ|ね|ください)?[。.!！?？]*$))')
_LAW=re.compile('疑|罪|犯|警察|裁判|証言|事件|法廷|供述|調書|告発|逮捕|主張|事実|弁護|調べ')
def heard(text):
    # Require a feeling + adverb + standalone request. A destination or
    # additional predicate makes movement the more plausible reading.
    text=re.sub(r'^((?:痛|怖|苦し|辛|つら|恥ずかし)かったら[、, ]?(?:ちゃんと|すぐに?|遠慮なく|いつでも|正直に))行って(?=(?:ね|よ|ください)?[。！!.]*$)',r'\1言って',text)
    # Split foreign loanwords and dropped consonants. Require a verb
    # appropriate to the object, with an explicit competing-domain guard.
    if not re.search('オムレツ|卵|料理|食事|食べ|飛行|空港|航空|翼機|飛ぶ|機体|主翼|旅客|戦闘|軍用|風速|気流',text):
        text=re.sub(r'(?<![ァ-ヶー])(?:今度オム|コンドオム|コンドウム|コンドム)(?=[はがを]?(?:外れ|はずれ|破れ|やぶれ|つけ|付け|着け|使|避妊))','コンドーム',text)
        text=re.sub(r'^(?:定翼|制欲|セイヨク)(?=(?:が|は)(?:強|弱|な[いく]|高ま|抑え))','性欲',text)
    text=re.sub(r'(?<![ァ-ヶー])セッス(?=し(?:たい|たく|よう|ない|ません)|を(?:断|立っ))','セックス',text)
    text=_BLAME.sub(r'\1責め',_DECLINE.sub(r'\1断っ',text))
    if not _LAW.search(text):
        m=_PROTECT.match(text)
        if m and (text[m.end():].startswith('しない') or re.search('ちゃんと|きちんと|今夜|絶対に',m[1])):
            text=m[1]+'避妊'+text[m.end():]
    return text
