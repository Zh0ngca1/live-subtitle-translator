"""Small context policy for Japanese subtitles. Never condition on translated text."""
import re
from listening import safe
# Separate actions with several senses. The current utterance needs acoustic
# evidence for a verb, its neighbourhood selects a reading, not a new event.
_BODY=re.compile(r'セックス|アナル|肛門|膣|膣内|陰茎|チン[ポコ]|ちん[ぽこ]|勃起|前戯|愛撫|挿入|子宮|射精|オーガズム|絶頂|イ[っくき]|乳首|喘|クリトリス|ペニス|中出し|精液|性欲|コンドーム|避妊')
_TOUCH=re.compile(r'気持ちいい|感じて|もっと(?:奥|強く|深く)|奥まで|腰を|下半身|疼|きつい|体が|太すぎ|大きすぎ')
_TRAVEL=re.compile(r'場所|旅行|学校|出発|病院|家に|バス|電話|約束|行き先|行きた|駅|店に|ホテル|部屋に|友達|迎え|会社|時間|電車|交通|タクシー|用事|帰る|向こう|映画|どこ|仕事|飯|荷物|先に|公園|出かけ|用意|遅刻|買い物|トイレ|準備|出張|散歩|待ち合わせ|トラック|タクシー|学校|旅行|間に合|歩|走|空港')
_OTHER=re.compile(r'歯|釘|栓|薬|血液|血を|線を|手を抜|髪|文字|原稿|記事|空気|コンセント|水[をがも]|ページ|項目|名簿|手術|お酒|抜き打ち|食事|夕食|朝食|メニュー|ストレス|力を抜|お金|お湯|疲れ|疲労|ほこり|埃|洗濯|仕事|風呂|溜息|宿題|雪|汚れ|ゴミ')
_NAME=r'[一-鿿ァ-ヺー]{1,6}'
_ROLES=re.compile(r'夫(?!婦|丈)|旦那|彼女|彼氏|奥さん|主人|女房|家内|妻|社長|部長|上司|あなた|お前|おまえ|君[にはをが]|あんた|彼[のにがを]|あの人|こいつ|こっち')
_CONNECT=re.compile(r'(?:ては|なのに|ないと|けど|なのは|だけは|だけが|のは|は|だから|なら|ために|さえ|として|一緒に|のに|けれど|を|には|って|私[はがも]?|君[がを]|あなた[がを])$')
_REFER=re.compile('^((?:それ|あれ|このまま|そんな|その|あの|だから|でも|だけど|けど|しかも|だって|じゃあ|私も|僕も|俺も|もっと|まだ|もう)|[はをがにのとで])')
def boundary(line):
    """Restore likely punctuation before MT. Never infer an answer."""
    if not safe(line) or re.search('[。！？?!]',line):return line
    s=re.sub(r'^(?:フッ|フフ|ヘヘ|ああ|あっ)(?=[ぁ-ん一-鿿]{3})','',line)
    s=re.sub(r'^([なで])(?=\1(?:ん|も))','',s)
    s=re.sub(r'^((?:(?:何|なに|なんだ|どうしたの)(?:この|その|あの|こんな|そんな)?[^。！？]{0,10}|(?:何|どう|なんで).{0,6}の))(?=やめて$|待って$|離して$|やめなさい$|やめろ$)',r'\1？',s)
    s=re.sub(r'(やめて|やめろ|やめなさい|離して|待って|助けて)(?=[^。！？]{2,8}か[一-鿿])',r'\1！',s)
    s=re.sub(r'^(?:ちょっと|お願い)?(?:やめて|待って|離して|ダメよ|やめろ|やめなさい)(?=[一-鿿]{2})',lambda m:m[0]+'！',s)
    s=re.sub(r'((?:やめ|待っ|離し|止め|しない|言わない|来ない|触らない|見ない|いかない|行かない|聞かない|泣かない|怒らない|忘れない|笑わない)で?て?)(?=好きに|私[はが]|お前|君[がに]|俺[はも]|僕[はが]|それ|そんな|恥ずかし|怖い|気持ち)',r'\1。',s)
    s=re.sub(r'(下さい|ください|でしょう|だろう|だったよ|ている|ていた|じゃないか|そうだね|ですよ)(?=それ|思っ|私[がはも]|僕[がは]|俺[がは]|どうして|ところで|もう|こんな|次[には]|大丈夫|でも|まさか|これから|本当)',r'\1。',s)
    s=re.sub(r'(?:ですか|ますか|なのか|ないか|だろうか|するか|いいか|[一-鿿]{2,}か)(?=[一-鿿ぁ-んア-ン]{2,}(?:だぞ|するぞ|だよ|だろ|なんだ)$)',lambda m:m[0]+'？',s)
    if re.search(r'(?:てるの|するの|したの|じゃないの|ですか|ますか|ってるの|だと思うの|なのか|んのか|ないのか|ったのか|わかるか|いいかな)$',s):s+='？'
    return s

def normalize(line,prev):
    if not safe(line):return line
    ctx=prev[-40:]+' '+line
    # Japanese stammer: only collapse a kana followed by its own kanji reading.
    line=re.sub(r'^(?:く(?=苦し)|い(?=痛[いく])|な(?=何)|ま(?=待っ)|と(?=止め)|だ(?=駄目)|は(?=恥ずか)|こ(?=怖い)|き(?=気持ち)|す(?=好き))','',line)
    if not re.search('事件|探偵|映画|裁判|戸籍|犯人|名簿',ctx):
        line=re.sub(r'^(?:ああ|あっ)?(許して|ごめんね|ごめんなさい|ごめん|すまない)('+_NAME+r'(?:さん|くん|ちゃん)?)$',r'\1、\2',line)
    # Repair a dropped onset only for the interrogative ～てもらえなかったな.
    if re.match(r'^(?:さては|ては)(?:夫|妻|彼氏|彼女|旦那|奥さん|主人)に.+てもらえなかった(?:んだ)?な$',line):
        line=re.sub('^(?:さては|ては)','さては、あなたの',line)
    if not re.search('地球儀|地理|太陽|大気|惑星|宇宙|星|温暖|世界|自然|環境|クイズ|軌道|地震|人類|大陸|地底|科学|学校|探検|冒険|映画|漫画|作品|アニメ',ctx):
        if re.search('叩|突|押し|擦|刺激|こす|当た|届|ノック',line) and re.search('体|お腹|奥|下腹|揺|股|胸|腰|気持ち|入口|入り口',ctx):
            line=re.sub(r'地球の(?:入口|入り口)(?=[がにを])','子宮口',line)
    if not _OTHER.search(ctx) and (re.search(r'射精|勃起|チンポ|ちんぽ|性欲|ヌイて|ペニス',ctx) or re.search(r'溜まっ|たまっ',ctx) and re.search(r'いて(?:あげ|やる|ほしい|くれ)',line)):
        line=re.sub(r'^と(?=(?:抜|ぬ)いてあげ)','',line)
        line=re.sub(r'(?:抜|ぬ)いて(?=あげ|や[るろ]|くれ|ほしい|欲しい|もら)','ヌいて',line)
    if not re.search('大学|食べ|農業|品種|栽培|種まき|ゲーム|音楽|植物|花の|種子',ctx) and re.search('子種|子供|妊娠|赤ちゃん|子ども|精子|精液|子作り',ctx):
        line=re.sub(r'はら(?=む|ませ|んで|んだ|みた)','孕',line)
        line=re.sub(r'(?<=[一-鿿])の子だね(?=で|を|が)','の子種',line)
    if not _TRAVEL.search(ctx) and not re.search('言い|言って|いかないで|ちゃいけ|てはいけ|ではいけ|なきゃいけ|なければいけ|わけには|ないといけ|気がし|いけないこと',ctx):
        if (_BODY.search(ctx) or _TOUCH.search(prev) or
            re.search('(?:男|女|人)のじゃないと(?:私|僕|俺)?$',prev) and re.search('愛して|抱|好き|身体|体が|気持ち',prev) or
             (re.search('(?:我慢|耐え|堪え)(?:でき|られ)ない',line) and _TOUCH.search(ctx))):
            line=re.sub(r'((?:もう|そろそろ|私も|俺も|すぐ|一緒に|早く|もっと|また|まだ|今にも|先に)?)(?<![へにをで])(?:行|い)(?=く(?:ぞ|よ|わ|ね|から|っ|ぅ|の)?$|きそう|けそう|っちゃう|けない(?:よ|から|の|わ)?$)',r'\1イ',line)
    return line

def lexical(s,prev):
    ctx=prev[-36:]+' '+s
    if not safe(s):return ()
    extra=[]
    def add(k,v):
        if k in s:extra.append((k,v))
    if not re.search(r'犯罪|罪を|法を|過ち|過失|ミス|誤り|禁忌|禁を|法律|規律|規則|条約|違反|違法|反則|戒律|危険|タブー|失敗|権利',ctx):
        if _BODY.search(ctx) or re.search('(?:君|あたし|私|女|彼女|相手|おまえ|お前|人)を犯|犯し(?:てや|てく|て下|てほ|ちゃ|たい)|犯され',s):
            add('犯され','被侵犯')
            if '犯され' not in s:add('犯し','侵犯')
            add('犯す','侵犯')
    if re.search(r'(?:私|僕|俺|わし|自分|あなた|君|お前|彼女|彼)の(?:夫|旦那|妻|奥さん|女房|彼氏)',s):
        owner=re.search(r'(私|僕|俺|わし|自分|あなた|君|お前|彼女|彼)の(夫|旦那|妻|奥さん|女房|彼氏)',s)
        who={'私':'我','僕':'我','俺':'我','わし':'我','自分':'自己','あなた':'你','君':'你','お前':'你','彼女':'她','彼':'他'}[owner[1]]
        relation={'夫':'丈夫','旦那':'丈夫','妻':'妻子','奥さん':'妻子','女房':'妻子','彼氏':'男朋友'}[owner[2]]
        add(owner[0],who+'的'+relation)
    if 'お前を' in s and len(s)>=12 and '私' not in s and '俺' not in s:add('お前を','把你')
    if re.search('好きになっちゃ|好きになる|惚れちゃ',s) and re.search('言わないで|言うな|優しくしないで|見ないで|抱きしめないで',s):
        add('好きになっちゃう','我会喜欢上你的')
    if re.search('犯して(?:下さい|ください|くれ|ほしい)',s) and ('犯し','侵犯') in extra:
        extra.remove(('犯し','侵犯'))
        add('犯して','侵犯我')
    if 'ヌいて' in s:add('ヌいて','用手帮忙释放')
    if 'イく' in s:add('イく','要高潮了')
    if 'イ' in s:add('我慢できない','忍不住了')
    if 'イきそう' in s:add('イきそう','快高潮了')
    if 'イけそう' in s:add('イけそう','快能高潮了')
    if 'イけない' in s:add('イけない','无法高潮')
    if re.search('子宮|下腹|腰|お腹|胸|体の奥|骨盤',s):
        for word in ('ひびく','響く','響いて','ひびいて'):add(word,'震得发颤')
    if not re.search('歴史|時代|事業|植物|園芸|農業|種まき',ctx):
        add('孕む','怀上孩子')
        add('子種','精子')
        add('身ごもる','怀孕')
    if 'セクハラ' in s:add('セクハラ','性骚扰')
    if re.search('好き|抱|気持ち|気分|体|からだ|人|男|女|おまえ|お前|君|私',ctx):
        for w in ('みたされぬ','満たされぬ','満たされない','みたされない'):add(w,'得不到满足')
    add('すけべ','好色')
    add('気の強い','性格要强的')
    for w in ('来る日も来る日も','くる日もくる日も'):add(w,'日复一日')
    return tuple(extra[:2])

def background(s,prev,terms):
    # Source only. Suppress the whole context on topic shifts, unrelated
    # references and snippets containing characters from the chat template.
    if terms or not safe(s) or not safe(prev) or len(s)>48 or len(prev)>65:return ''
    if any(c in s+prev for c in '<>｜〖〗') or re.search('ところで|場面|それでは|それから|後日|その後|一方|翌日|もしもし',s):return ''
    if re.search('全然|やっぱり|もう|けど|でも|だから|また|そんな|もっと|ないと|まで|だけ|なら|だけは|わけ|なのに|できない|気持ち',s) and (
            _CONNECT.search(prev) or _REFER.search(s) and (_ROLES.search(prev) or _BODY.search(prev) or _TOUCH.search(prev))):
        return prev[-24:]
    if _CONNECT.search(prev) and (len(s)<=12 or _REFER.search(s)):return prev[-24:]
    return ''

def short(s,prev):
    if not safe(s) or len(s)>45 or re.search('言わ|って言|わけ|なかった|たくない|ほしくない|かも|じゃないか|たら|はず|なんて|けれど',s):return
    # Dialogue acts with very little lexical content. Keep refusals intact.
    if s in ('ひどい','ひどいよ','酷いよ'):return '太过分了'
    if s in ('許して','許してよ','許してお願い','お願い許して','許してください') and not re.search('許可|自由|認め|承認|やらせて',prev):return '请原谅我'
    if re.fullmatch('(?:そう|そんなに|あまり|あんまり)?がっつくな(?:よ)?',re.sub('^(ヘヘ|へへ|フフ)','',s)):return '别这么心急'
    m=re.fullmatch(r'(さっき|いつも|前|さっきまで|今まで)より(もっと)?(深い|浅い|強い|弱い|大きい|小さい|太い|速い|熱い|痛い)(?:よ|ね|な|わ)?',s)
    if m and not re.search('意味|考え|料理|関係|仲|愛情|味|歴史|学問',prev):
        return '比'+{'さっき':'刚才','さっきまで':'刚才','いつも':'平时','前':'以前','今まで':'之前'}[m[1]]+'更'+{'深い':'深','浅い':'浅','強い':'强','弱い':'弱','大きい':'大','小さい':'小','太い':'粗','速い':'快','熱い':'烫','痛い':'疼'}[m[3]]+'了'
    m=re.fullmatch(r'(?:もう|なんだか|ああ)?(子宮|下腹部?|お腹|腰|胸|体の奥|骨盤)(?:に|まで)(?:響く|ひびく|響いてる|ひびいてる)(?:よ|わ|の)?',s)
    if m and not re.search('演奏|ピアノ|音楽|太鼓|歌|言葉|地震|声',prev):
        return '震得'+{'子宮':'子宫','下腹部':'小腹','下腹':'小腹','お腹':'肚子','腰':'腰','胸':'胸口','体の奥':'身体深处','骨盤':'骨盆'}[m[1]]+'都在发颤'
    # Explicit beneficiary or direction of an intimate verb. Only after
    # semantic disambiguation. No split on a negative or quoted directive.
    m=re.fullmatch(r'(?:今日は|じゃあ|今度は|それなら|今から|とりあえず)?(?:私が|俺が|僕が)?(?:さっさと|すぐに?|早く)?ヌいて(あげる|やる|くれ|ほしい|くれる)(?:わよ|から|ね|ぞ|よ|わ|か|？)?',s)
    if m:
        return {'あげる':'我来帮你用手弄出来吧','やる':'我来帮你用手弄出来','ほしい':'我想让你用手帮我弄出来','くれ':'用手帮我弄出来吧','くれる':'能用手帮我弄出来吗？'}[m[1]]
    m=re.fullmatch(r'(?:ほかの|他の|別の)(人|男|女|相手)(?:じゃ|では)(?:満た|みた)され(?:ない|ぬ)(?:よ|わ|んだ)?',re.sub('^(?:フッフッ|フフ|やはり|やっぱり)+','',s))
    if m:return '别的'+{'人':'人','男':'男人','女':'女人','相手':'对象'}[m[1]]+'满足不了我'
    m=re.fullmatch('(もう|そろそろ|私も|俺も|一緒に|まだ|すぐ)?イ(く|けそう|きそう|けない)(?:ぞ|よ|から|の|わ|ね)?',s)
    if m:return {'一緒に':'一起','私も':'我也','俺も':'我也','まだ':'还'}.get(m[1],'')+{'く':'要高潮了','きそう':'快高潮了','けそう':'快能高潮了','けない':'没法高潮'}[m[2]]
    m=re.fullmatch(r'(?:(?:ああ|もう|お願い)[、 ]?)?許して[、， ]('+_NAME+r'(?:さん|くん|ちゃん)?)',s)
    if m and not re.search('許可|認め|禁止|承認|会社|仕事',prev) and not re.search('今度|一度|今日|絶対|今回|最後|私|自分|次|お願い|欲|許|神様',m[1]) and re.fullmatch('[一-鿿]{2,4}(?:さん)?',m[1]):return '原谅我吧，'+m[1].removesuffix('さん')
    # Very short commands attached to a previous topic by the recognizer.
    if re.fullmatch(r'(?:こんな|そんな|あんな)(?:の|こと|もの|程度)(?:は|なら)?(?:全然|ぜんぜん|まったく|全く)',s):return '这点程度根本就……'
    if re.fullmatch(r'(?:もう|本当に|絶対に)?(?:我慢できない|耐えられない|たまらない)から(?:もう|すぐ)?イく(?:よ|ぞ|わ|ね)?',s):return '忍不住了，要高潮了'
    if re.fullmatch('(?:もう|あと)?少しでイ(?:けそう|きそう)(?:だよ|よ|です)?',s):return '差一点就要高潮了'
    if s in ('にしてやる','にしてみせる','にしてあげる') and re.search('お前を|君を|あなたを|おまえを',prev):
        return '我会让你变成那样的'
    if s in ('がないの','がない','はない') and re.search('仕方|しょう|方法|手段',prev):return '没有办法'
