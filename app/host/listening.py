"""Conservative Japanese speech disambiguation. Never read subtitles, a clock or translations."""
import re
from spoken import _LAW

_QUOTE=re.compile('[「」『』“”"\\n]|って言|と言[わいうえおっ]|発言|引用')
_NAVY=re.compile('戦艦|帝国|艦長|海軍|軍事|星間|艦船|軍艦|宇宙軍|ゲーム|提督|軍港|艦隊の|艦隊を率い|部隊|宇宙|艦隊戦|出撃|攻撃|戦争|空母|駆逐|作戦|提督|敵|艦船|船団|連合|軍隊')
_BODY=re.compile('敏感|性感帯|感じ|弱い|弱点|気持ち|触|撫で|乳首|胸|体|お尻|肛門|愛撫|下半身|股間|舐め|揉[むみまん]|裸|太もも|お腹|背中')
_PROTECT=re.compile('避妊|妊娠|ゴムを|コンドーム|ピル|性行為|セックス|中出し')
_CONDITION=re.compile('条件|約束|絶対|必ず|きちんと|ちゃんと|忘れず')
_DIALOGUE=re.compile('伝え|話[しすせさそ]|説明|言葉|セリフ|答え|質問|名前|どこ|何を|電話|聞[いく]|駅|病院|学校|仕事|先に|帰[ろるっ]|出発|向こう|トイレ|行き|旅行|車|店|会社|家に|公園|場所|部屋|歩いて|走って|目的地')
_STRONG=re.compile('射精|絶頂|オーガズム|イっ|イく|精液|中出し|陰茎|セックス|性器|クリトリス|フェラ|チン[ポコ]|ペニス')
_KANA={'オシリ':'お尻','シリ':'尻','チクビ':'乳首','ムネ':'胸','カラダ':'体','ヒザ':'膝','コシ':'腰','アシ':'脚','マタ':'股','クチ':'口','オナカ':'お腹'}
_VERB=r'(?:開[けきい]|閉じ|見せ|隠[しす]|触[れらっ]|舐め|揉[みんめ]|上げ|下げ|動か|押さえ|拭[いけ]|洗[えっ])'
def safe(s):
    return bool(s) and len(s)<110 and not _QUOTE.search(s)
def base(line,prev=''):
    """Use grammatical slots and topical exclusions, never global homophone swaps."""
    if not safe(line):return line
    ctx=(prev[-60:] if safe(prev) else '')+' '+line
    if not _NAVY.search(ctx):
        if _BODY.search(ctx) or re.search(r'(?:一番|最大|最も|いちばん|新しい|意外な|本当)の?(?:聖艦隊|正艦隊|性感体|セイカンタイ)(?:は|が|を|で|に)',line):
            line=re.sub(r'(?:聖艦隊|正艦隊|性感体|性感隊|セイカンタイ|せいかんたい)(?=[はがものをでにだと、。!?？…]|$)','性感帯',line)
    if not _LAW.search(ctx) and not re.search('容認|認定|認可|申請|不正|嫌疑|証拠|責任|税務|経費|契約|承認|許可',ctx):
        if _PROTECT.search(ctx) or (_CONDITION.search(ctx) and re.search('(?:否認|ヒニン|ひにん)を(?:する|して|忘れ|ちゃんと)',line)):
            line=re.sub('(?:否認|ヒニン|ひにん)(?=を|し|する|は|が|具|薬|のため)','避妊',line)
    if _BODY.search(ctx) or '性感帯' in line:
        line=re.sub(r'(?:ケツアナ|ケツアノ|ケツ穴|けつあな|けつ穴|尻の穴|お尻の穴|ケツアの)(?:ット|ットー)(?=は|か|も|言)','肛門と',line)
        line=re.sub(r'(?:血穴|ケツアの)(?=とは|だと|なんて|が|を)','肛門',line)
    if not re.search('映画|キャスト|選手|氏|さん|くん|様|名前|シリコン|シリウス|監督|撮影',ctx):
        line=re.sub(r'(?<![ァ-ヶー])('+'|'.join(_KANA)+r')[オヲ](?=\s*'+_VERB+')',lambda m:_KANA[m[1]]+'を',line)
    if re.search('満足|十分|しっかり|じっくり|たっぷり|存分|ゆっくり|思う存分',ctx) and not re.search('担当者|役割|担当医|病院|業務|責任|仕事|保健|管理|解剖|任務',ctx):
        line=re.sub(r'((?:身体|体|肌|唇|味|香り|景色|温泉)を)担当(?=し|させ|する|でき)',r'\1堪能',line)
    line=re.sub('恥ずかし目(?=を|も|に|は|が|だ|[、。]|$)','辱め',line)
    line=re.sub(r'(?:また|マタ)を(?=開[いけき]|広げ|閉じ)','股を',line)
    if re.search('足|脚|胸|尻|股|裸|下着',line):
        line=re.sub(r'(?<![ァ-ヶー])しりを(?=見せ|隠し|向け|上げ)','尻を',line)
    return line
def resolve(line,previous):
    prior=base(previous) if safe(previous) else ''
    line=base(line,prior)
    if not safe(line):return line
    ctx=prior+' '+line
    # K2 emits kana and news-domain homophones. Only resolve when the
    # grammatical object and verb constrain the reading. Never edit a track.
    line=re.sub(r'((?:キス|セックス|誘い|交際|求婚|デート|申し込み|要求|依頼)を)裁(?=っ|る|り|ら|れ)',r'\1断',line)
    if not re.search('インド|中央アジア|湖|海域|砂漠|地図|化学|鎮痛|分析|製品|地域|街|地名',ctx):
        line=re.sub(r'(?<![ァ-ヶー])(?:アラル|アナロ)(?=を(?:いじ|弄|触|舐|なめ|責め|開)|に(?:入れ|挿|指|突っ込))','アナル',line)
    intimate=re.search('アナル|膣|肛門|ペニス|チンポ|セックス|避妊|性器|コンドーム|中出し|陰茎|精液|挿入|射精|イっ|イく|オーガズム|絶頂',prior+' '+line)
    if intimate and not re.search('魚|刺身|肉を|食べ|放送|配信|ライブ|録画|卵|野菜|原稿|火を|演奏|水を|麦酒|ビール|お酒|傷',ctx):
        line=re.sub(r'生で(?=し(?:た|て|ま|よ)|や[ろりるっ]|入れ|挿入)','コンドームなしで',line)
        line=re.sub(r'おかし(?=て(?:くださ|下さ|ほし|欲し|くれ))','犯し',line)
    if not re.search(r'宇宙|惑星|世界|環境|地球儀|銀河|地球人|太陽|衛星|地震|地球上|温暖|月面|大気|人類|平和|星の|音楽',ctx):
        if intimate or re.search('奥まで|下腹|深く|深い|生理|お腹|膣|妊娠|胎児|産婦人科|出産',ctx):
            line=re.sub(r'(?:地球|シキュウ)(?=が(?:疼|うず|震|きゅ|喜|よろこ|痛|痙攣)|に(?:響|ひび|届|当た|あた)|の(?:入口|入り口|奥))','子宮',line)
    if not _DIALOGUE.search(ctx) and re.search('絶頂|オーガズム|射精|イっ|イく|アナル|陰茎|チンポ|挿入',prior):
        line=re.sub(r'^(もう|まだ|一緒に|私も|すぐ)?(?:行|い)けない(?=よ|わ|の|ん|から|$)',r'\1イけない',line)
    # Do not turn an unqualified directive to leave or speak into an intimate one.
    if not _DIALOGUE.search(ctx) and (_STRONG.search(ctx) or
          re.search(r'(?:早く|さっさと|一気に)(?:行|い|イ)かせて(?:すぐ|早く)?終わ',line)):
        line=re.sub(r'(?<![へにをが])(?:行|い)かせ(?=て|た|る|ない)','イかせ',line)
        line=re.sub(r'((?:もう|早く|はやく|一緒に|まだ|すぐに?)[、 ]?)(?:い|行)っ(?=て|た|ちゃ)',r'\1イっ',line)
    return line
def filler(s):
    # Keep short affirmative and negative replies (うん, ううん, いいえ, いや).
    w=re.sub(r'[.。・…〜ー!！、,\s]','',s)
    return bool(re.fullmatch(r'(?:[んン]{2,}|[ぁァぅゥぉォっッ]{2,}|[あアぁァ]{3,}|[はハ][ぁァ]{2,})',w))
