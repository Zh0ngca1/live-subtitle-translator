"""Local lexical disambiguation for speech. All evidence is Japanese, never a transcript table.

An event has a manner, a target and a predicate. Do not infer any one from
another: protection, anatomical site, orgasm and emission are independent.
"""
import re
from listening import safe
from domain import _OTHER as NON_RUBBER
from spoken_context import _ART
from dialogue import _TRAVEL

_RISK=re.compile('避妊|コンドーム|妊娠|受精|孕[ませんむ]|膣|性行為|セックス|性交|射精|精液|精子|子種|中出し|勃起|陰茎|性器|愛液|性欲|性処理|オーガズム|性感帯|アナル|肛門|前戯|フェラ|チン[ポコ]|ちん[ぽこ]|ペニス|子宮|絶頂|愛撫|クリトリス|ゴム(?:なしで(?:や|す)|無しで(?:や|す))|犯され|犯して(?:くれ|ください|ほし|下さ)|イ[っく]|マンコ')
_SHIFT=re.compile('ところで|話を変|翌日|もしもし|場面|別の話|突然だけど|という言葉|という意味|辞書|発音|読み方|翻訳|用語|説明|[<>｜〖〗「」『』]')
_FOOD=re.compile('生放送|生配信|ライブ|放送|中継|配信|録音|録画|演奏|生地|映像|動画|舞台|生肉|刺身|魚|料理|食べ|食う|飲[むんみ]|酒|ビール|果物|卵|野菜|加熱|焼く|煮る|冷凍|素材|鮮度|生で見|音楽|演技|生で聞|寿司|牛乳|サラダ|味見')
_OBJECT=re.compile('薬[をが]|声|音[をが]|手[をが]|舌|足[をが]|頭[をが]|顔を|口を|金[をが]|涙|ゴミ|鍵|荷物|お金|料理|水[をが]|商品|電車|窓|玄関|財布|書類|レポート|提出|印刷|郵便|手紙|机|車|会社|写真|切手|宿題|メール|店|会議|仕事|テスト|箱|外出|散歩|散ら|部屋|家の|ゴール|選手|作品|学校|場所|場の|公園|教室|課題|電話|尿|血[をが]|息を|吐き|口から|力を')
_WEAK=re.compile('敏感|快感|感じ[てる]|刺激|腰を|体の奥|好きにして|欲情|喘|エロ|いやらし|スケベ|濡れ[てた]|すけべ|興奮|下着|裸|抱かれ')
_LOC=re.compile(r'(膣内|腟内|口内|体内|体外|口の中|膣の中|中|外)(に|で|へ)(?:は|だけは|も)?(?=(?:射精|出[しさすせそ]|だ[しさすせそ]|出ちゃ))')
_RAW=re.compile(r'(?<![一-鿿々ァ-ヺー])(?:生|ナマ|なま)(?=で|挿入|セックス|中出し|ハメ|でする|のまま)')
_BLOCK=re.compile(r'禁止|わけ|ことは|と言|って言|じゃない|ではない|かどうか|言ってない|なんて言|しなくても|とは限ら|とは言|ってこと')
_PLACE={'膣内':'膣内','腟内':'膣内','口内':'口内','体内':'体内','体外':'体外','口の中':'口内','膣の中':'膣内','中':'体内','外':'体外'}
_CN={'膣内':'射进阴道','口内':'射在嘴里','体内':'内射','体外':'射在外面'}
# Alternative spellings must share a pronunciation. Phrase boundaries and
# the predicted word class exclude common unrelated senses of the same sound.
_SEI=r'(?:セイ|せい|正|生|性|聖|精)'
_KAN=r'(?:カン|かん|感|艦|還|官)'
_TAI=r'(?:タイ|たい|帯|体|隊)'
_PARTICLE=r'(?=は|が|も|を|に|だ|と|の|で|な|しか|まで|[、。！？]|$)'
_CUES=re.compile('性感|刺激|敏感|触|弱[い点]|感じ|反応|乳首|開発|快感|舐め|一番|最も|最大|意外|弱み')
_SEA=re.compile('艦|軍|戦争|提督|兵士|海上|宇宙|陸上|地球|部隊|無事|帰還|生還者|生存|冒険|救助|救出|野球|登山|隊員')
_ZONE=re.compile(_SEI+_KAN+_TAI+_PARTICLE)
_MEDICAL=re.compile('罪|無実|疑惑|供述|嫌疑|弁護|裁判|法廷|判決|事件|捜査|逮捕|犯行|容疑|責任|証拠|犯罪|主張|尋問|事実|手続き|税務|契約書|認定|審査|被告')
_SKETCH=re.compile(r'(?:写生|シャセイ|しゃせい)(?=を|し|す|さ|で|の|は|が|直前|寸前|後|前|感|でき|せず|だ|と|[、。！？]|$)')
_DENY=re.compile(r'(?:否認|ひにん|ヒニン)(?=薬|具|し|を|と|は|が|す|せず|無し|なし|法|方法|[。、]|$)')
_LIFE=re.compile(r'(?:生死|静止|製紙|セイシ|せいし)'+_PARTICLE)
_CARE=re.compile('政治|戦|軍|天気|台風|低気圧|地域|領土|党|拡大|会社|組織|派閥|宗教|反対|業界|地図|暴力|支持|抵抗|反乱|与党|野党|選挙')
_PHYS=re.compile('男|女|絶倫|回復|体力|衰え|若い|元気|旺盛|何度|強すぎ|持続|持久|体が')
def evidence(s):
    return bool(s and safe(s) and not _SHIFT.search(s) and _RISK.search(s))
def related(s,prev,older=''):
    if not safe(s) or _SHIFT.search(s) or not safe(prev) or _SHIFT.search(prev):return False
    if _TRAVEL.search(s) or _FOOD.search(s) or NON_RUBBER.search(s):return False
    if evidence(prev):return True
    # A brief connecting turn may bridge a single previous explicit topic.
    return bool(len(prev)<=22 and not _TRAVEL.search(prev) and not _FOOD.search(prev)
        and not _OBJECT.search(prev) and not re.search('[？?!！]|(?:僕|俺|あなた|君|彼女|彼)[がは]',prev)
        and evidence(older) and (_WEAK.search(prev+s) or _LOC.search(s) or _RAW.search(s)
        or _SKETCH.search(s) or _DENY.search(s)))
def sense(s,prev='',older=''):
    """Canonicalize only a supported source unit. Never manufacture a destination."""
    if not safe(s) or _SHIFT.search(s):return s
    prev=prev[-48:] if safe(prev) and not _SHIFT.search(prev) else ''
    local=prev+' '+s
    live=evidence(s) or related(s,prev,older)
    if (live or _CUES.search(local)) and not _SEA.search(local.replace('艦隊','')) and not re.search('率い|出撃|戦闘|出航|司令|所属|攻撃|作戦|司令官|空母|艦長|海域|軍艦',local):
        s=_ZONE.sub('性感帯',s)
    if not _MEDICAL.search(local) and (live or re.search('ピル|子作り|産婦人科|妊[婦娠]|妊活',local)):
        s=_DENY.sub('避妊',s)
    if (live or re.search('体内|口内|膣内|口の中|体外|(?:中|外)[にで]写生',s)) and not _ART.search(local):
        s=_SKETCH.sub('射精',s)
    if live and not re.search('医師|ニュース|停止|動画|危篤|安否|事故|病院|災害|行方|映像|画面|紙|写真|生死を分|生死に|生き|不明',local):
        if re.search('受精|妊娠|卵子|子種|精液|射精|子宮|妊活|孕[まむん]|遺伝子',local):s=_LIFE.sub('精子',s)
    if live and _PHYS.search(local) and not _CARE.search(local):
        s=re.sub('勢力'+_PARTICLE,'精力',s)
    if live and not NON_RUBBER.search(local):
        s=re.sub(r'(?<![ァ-ヺー一-鿿])ゴム(?=なし|無し|抜き|を?(?:はず|外|付け|着け|つけ|忘れ|使|取る)|が?(?:破れ|切れ))','コンドーム',s)
    if not (_FOOD.search(local) or _OBJECT.search(s)) and (live or re.search('(?:生|ナマ|なま)(?:挿入|セックス|ハメ|中出し)',s)):
        s=_RAW.sub(lambda m:'コンドームなし' if s[m.end():].startswith(('で','の')) else 'コンドームなしで',s)
    if not (live or evidence(s)) or _OBJECT.search(s) or re.search('(?:箱|車|建物|服|店|風呂|家|容器|バッグ|カバン|かばん|袋|屋|窓|戸|庭|敷地)の?(?:中|外)',s):return s
    # Replace only the verb stem. The Japanese ending carries volition,
    # refusal, negation and tense. It must remain attached to the same verb.
    def loc(m):
        stem={'出し':'し','だし':'し','出す':'する','だす':'する','出さ':'し','ださ':'し',
              '出せ':'して','だせ':'して','出そう':'しよう','だそう':'しよう'}[m[4]]
        return _PLACE[m[1]]+'で'+m[3]+'射精'+stem
    return _DEST.sub(loc,s)

_DEST=re.compile(r'(膣内|腟内|口内|体内|体外|口の中|膣の中|中|外)(に|で|へ)(だけは|は|も|)'
                 r'((?:出|だ)(?:し(?=て|た|ま[すせし]|ちゃ|そう|なさい)|す(?=な|よ|ね|ぞ|わ|の|か|から|ん|$)|さ(?=な[いかく]|ず)|せ(?=[よ！。]|$)|そう(?=よ|か|$)))')
# Finite-state treatment of a complete predicate. Bare locatives are never
# a predicate. No direction is emitted if the Japanese omits it.
_HEAD={'お願い':'拜托，','頼む':'求你了，','今度は':'这次','次は':'下次','もう':'','まだ':'还','絶対に':'绝对','絶対':'绝对','どうか':'请','早く':'快','はやく':'快','すぐ':'马上','ちゃんと':'好好','俺は':'我','私も':'我也','僕は':'我','私は':'我','そろそろ':'差不多'}
_PRED={'しないで':'别{}','しないでください':'请别{}','しないでほしい':'我不想让你{}',
       'しないでくれ':'别{}','しない':'不{}','しなかった':'没{}','しません':'不会{}',
       'するな':'别{}','しちゃだめ':'不能{}','しちゃダメ':'不能{}','しちゃ駄目':'不能{}',
       'してはだめ':'不能{}','してはいけない':'不能{}','しちゃいけない':'不能{}',
       'して':'{}吧','してくれ':'{}吧','してください':'请{}','してほしい':'我想让你{}',
       'したい':'我想{}','してもいい':'可以{}','すれば':'如果{}的话','する':'要{}了',
       'しちゃう':'要{}了','しそう':'快{}了','した':'{}了','しちゃった':'已经{}了',
       'するの':'要{}吗？','していい':'可以{}','してもいいの':'可以{}吗？','してもいいですか':'可以{}吗？'}
def _alts(items):return '(?:'+'|'.join(map(re.escape,sorted(items,key=len,reverse=True)))+')'
_EMIT=re.compile(r'('+_alts(_HEAD)+r')?[、 ]?((?:膣内|体内|体外|口内)で?)?(?:は)?(射精|中出し|外出し)('+_alts(_PRED)+r')(よ|ね|ぞ|わ|よね|んだ|のよ)?([。！!？?]?)')
# Preserve an explicit owner of a concrete noun. Neither a dropped subject
# nor the owner of an action can be recovered from this construction.
_DET={'この':'这个','その':'那个','あの':'那个','こんな':'这种','そんな':'那种','あんな':'那种'}
_ROLE={'男性':'男人','女性':'女人','男':'男人','女':'女人','人':'人','方':'人','夫':'丈夫','妻':'妻子','恋人':'恋人','友人':'朋友','客':'客人','同僚':'同事','上司':'上司'}
_POSSESSION={'精子':'精子','子種':'精子','精液':'精液','愛液':'爱液','体液':'体液','コンドーム':'避孕套',
             '子宮':'子宫','身体':'身体','指':'手指','乳首':'乳头','性器':'私处','乳房':'乳房',
             '陰茎':'阴茎','膣':'阴道','声':'声音','手':'手','体':'身体','下着':'内衣','顔':'脸',
             '髪':'头发','匂い':'气味','名前':'名字','鍵':'钥匙','携帯':'手机','財布':'钱包'}
def owned(s):
    from syntax_ja import person
    a,sep,b=s.rpartition('の')
    if not sep or b not in _POSSESSION:return
    who=person(a)
    if not who:
        for det in _DET:
            if a.startswith(det) and a[len(det):] in _ROLE:
                who=_DET[det]+_ROLE[a[len(det):]]
                break
    if who:return who+'的'+_POSSESSION[b]

def render(s):
    if not safe(s) or _SHIFT.search(s) or _BLOCK.search(s):return
    name=owned(s)
    if name:return name
    # A possessive marks the thing wanted, not the speaker of the question.
    from syntax_ja import person
    from phrasing import _NOUN
    who=re.fullmatch(r'(?:ねえ|あれ|じゃあ|ほう|もう|それなら|本当に|えっ)?([^。、？！?]{1,7})の([^。、？！?]{1,8})([をはもが])(?:要ら|いら|欲しく)(ない|ん)(のか|のですか|のかな|の|ですか)(?:[？?])?',s)
    if who:
        owner=person(who[1])
        noun=_POSSESSION.get(who[2]) or _NOUN.get(who[2]) or {'ちんぽ':'阴茎','チンポ':'阴茎','コンドーム':'避孕套','キス':'吻','愛情':'感情','助け':'帮助','応援':'支持','助言':'建议','返事':'答复','命令':'命令'}.get(who[2])
        if owner and noun:
            return ('也' if who[3]=='も' else '')+'不想要'+owner+'的'+noun+'了吗？'
    m=_EMIT.fullmatch(s)
    if not m:return
    head,where,verb,ending,tail,punct=m.groups()
    if where and verb!='射精':return
    if verb=='外出し' and not where:return
    if not where and verb=='中出し' and ending.startswith('た'):return
    if head in ('俺は','僕は','私は','私も') and ending not in ('した','しない','しそう','しちゃった','しません','しなかった','する','しちゃう'):return
    if head=='まだ' and ending not in ('しないで','するな','しちゃだめ','しちゃダメ','しないでください'):return
    a=_CN[where.rstrip('で')] if where else '内射' if verb=='中出し' else '射精'
    h=_HEAD.get(head,'')
    if head=='まだ':h='先'
    if head=='もう' and ending.startswith(('しないで','するな')):
        return '别再'+a if ending in ('しないで','するな') and not punct else None
    if head in ('絶対に','絶対') and not ending.startswith(('しない','するな','しちゃダ','しちゃだ')):return
    z=h+_PRED[ending].format(a)
    if punct in ('?','？') or tail=='よね':
        if '吗' not in z:
            if ending in ('してもいい','していい'):z+='吗'
            z+='？'
    return z
def terms(s):
    if not safe(s) or _SHIFT.search(s):return ()
    table=[('コンドームなし','不戴套'),('避妊なし','不避孕'),('避妊せず','没避孕'),
           ('膣内射精','阴道内射精'),('体外射精','体外射精'),('口内射精','口内射精'),
           ('精子','精子'),('精液','精液'),('子種','精子'),('性感帯','敏感带'),
           ('セフレ','炮友'),('ゴムなし','不戴套')]
    if NON_RUBBER.search(s):table=[t for t in table if 'ゴム' not in t[0]]
    for k,v in _CN.items():
        table.extend([(k+'で射精',v),(k+'に射精',v)])
    return tuple((k,v) for k,v in table if k in s)

# Spoken self-repairs, clipped predicates and valence. Never replace a
# personal name or resolve an omitted actor from a prior Chinese translation.
_PERSON=re.compile('(?:俺|私|僕|彼|彼女|あなた|君|お前|あたし|あいつ|男|女|人|夫|妻)の')
_NOT_PERSON=re.compile('数字|数え|合計|個数|注文|販売|生産|出荷|工場|商品|会社|メーカー|作る|単位|売上|在庫|部品|貯金|億|千|百|十|万個の|[0-9０-９一二三四五六七八九〇何数]万')
def inflect(s,prev,older):
    if not safe(s) or _SHIFT.search(s):return s
    ctx=prev[-30:]+' '+s
    # Nominal homophones that need a personal possessor AND physical context.
    if _PERSON.search(s) and not _NOT_PERSON.search(ctx):
        if evidence(prev) or evidence(s) or re.search('裸|触|跨|またが|またいで|股を|腰を|濡れ|下着|舐め',ctx):
            s=re.sub('(?<=の)万個(?=を|は|に|で|が|から|も|$)','マンコ',s)
    if re.search('(?:[男女彼人]|さん|上司|妻|夫|社長)の性処理',s):
        s=re.sub(r'(?<=の)性処理(?:を)?する(?=こと|ため|の|だけ|なら|[。！？]|$)','性欲を満たす',s)
        s=re.sub(r'(?<=の)性処理(?=なんて|など)','性欲を満たす',s)
    if not _CARE.search(ctx) and not re.search('拡張|範囲|地域|政治|競争|権力|影響|組合|チーム|企業|市場|組織|勢力図|一派|率い|リーダー|王|将軍|仲間|社長',ctx):
        if (_PERSON.search(s) and re.search('旺盛|絶倫|体力|持続|衰え|精力|疲れ|限界|底な[いし]|尽き|回復',s)
            and re.search('体力|夜|ベッド|寝[てる]|朝まで|ホテル|抱[きかい]|男|女|恋人|夫|妻',ctx)):
            s=re.sub('勢力'+_PARTICLE,'精力',s)
    # Keep the passive and the subject. Explicitly exclude invasion, disease and law.
    if (re.search('性欲|セックス|精力|性行為|アナル|下着|勃起|ベッド|体を|犯され',ctx) or ('勢力' in prev and _PHYS.search(prev) and re.search('ベッド|朝まで|宿泊|夜|ホテル',older) and not _CARE.search(prev))) and not re.search('病|薬|毒|細菌|ウイルス|癌|がん|国|軍|領|被害|異常|侵入|権利|著作|法律|プライバシー|環境|組織|細胞|脳|神経|心臓|肺',ctx):
        s=re.sub('侵され(?=て|続け|た|ながら|る|まし|そう)','犯され',s)
    if re.search('心|気持ち|愛情|欲求|身体|感情|気分|欲望|性欲|幸せ|満足',ctx):
        s=re.sub(r'みたされ(?=た|て|る|ない|ず|そう|ます)','満たされ',s)
    if re.search('舌|唇|乳首|陰茎|クリトリス|下半身|股間|指先',s) and not re.search('相手|態度|格下|バカ|馬鹿|舐めるな|なめるな|甘く',s):
        s=re.sub('なめ(?=られ|て|た|る|まし)','舐め',s)
    # Address forms after an already complete request or before an
    # apology are vocatives, not further verbs or part of the predicate.
    if not re.search('みんな|どうも|本当に|いつも|ちょっと|ほんと|すごく|なんか|だけ|から|けど|あの|こんな|だった|したら|して|だから|ほんとう|ほんま|とても|ない|それ|ごめんねごめん',s):
        s=re.sub(r'^([ぁ-んァ-ンー]{2,5})(?=ごめん(?:ね|なさい)?$|ありがとう(?:ね)?$|すみません$)',r'\1、',s)
    s=re.sub(r'(ないでいて|ないでくれ|てください|て下さい|ないでよ|なさいよ)(?=[一-鿿ァ-ヺ]{2,4}(?:くん|ちゃん|さん)?$)',r'\1、',s)
    if not re.search('商品|代金|契約書|保険|医療|辞書|小説|登場人物|登山|歴史|時代|負け|試合|大会|チャンス|得点|残念|あと一歩|惜しむ',ctx):
        if re.search('いるの|要る|いらな|要らな|欲し|ほし[いく]|いらん|要らん',prev):
            s=re.sub('^惜しい(?=けど|けれど|よ|んだけど|です|$)','欲しい',s)
        if evidence(s) or related(s,prev,older):
            s=re.sub('(?<![ァ-ヺ])(?:せふれ|セフレ|セフレイ|セグレ|せぐれ)(?=として|関係|にな|にし|を作|だった|じゃ|だよ|しか|です|のまま)','セフレ',s)
            # The owner is outside this noun phrase. Retain it so the
            # inflected predicate still binds the original parent.
            s=re.sub(r'(?<=の)(?:子種|精子)を(?:はら|孕)(?=む|ん|ま|み)','子供を孕',s)
    # Colloquial negative explicitly contrasts wanting with not wanting.
    if not re.search('会議|団体|学校|人数|世帯|件数|組織|会社|社数|グループ|地区|合計|名以上|人以上',s):
        s=re.sub(r'([一二三四五六七八九]十[一二三四五六七八九]?|[2-9][0-9])(?=近い(?:女性|男性|主婦|人妻|男の人|女の人|大人|恋人|独身))',r'\1歳',s)
    if not re.search('いらんこと|いらん世話|イラン|地名|国際',s):
        s=re.sub(r'(?:いらん|要らん)(?=のか|のですか|のだろう|のかな)','欲しくない',s)
    return s

def extras(s,prev,older):
    if not safe(s) or _SHIFT.search(s):return ()
    z=[]
    if re.search('心|愛情|欲望|欲求|感情|性欲|身体|気分|気持ち',s):
        for k in ('満たされている','満たされた','満たされてる'):
            if k in s:z.append((k,'得到了满足'))
    if '欲しくないのか' in s:z.append(('欲しくないのか','不想要了吗'))
    if '欲しいけど' in s:z.append(('欲しいけど','想要，可是'))
    if '子供を孕む' in s:z.append(('子供を孕む','怀上孩子'))
    if '舐められ' in s and re.search('舌|唇|乳首|指',s):z.append(('舐められ','被舔'))
    if '性処理' in s and re.search('(?:[男女彼人]|さん|上司|妻|夫|社長)の性処理',s):
        z.append(('性処理','解决性需求'))
    if '勢力' not in s and '精力' in s:z.append(('精力','精力'))
    if re.search('(?:家|自宅|仕事|旅行|先に|もう|今日は|そろそろ|帰宅|失礼|これで)',prev) and not re.search('おかえり|戻っ|帰ってき',prev+s):
        if s.startswith('帰ります'):z.append(('帰ります','先回去了'))
    if '代わりに' in s and not re.search('身代わり|代理|代行|出席|代役|勤務|交代|料理|材料',s+prev) and (re.search('約束|条件|契約|避妊|しなければ|支払い|引き換え',prev+s) or re.search('(?:す|る|く|ぐ|む|つ|ない)代わりに',s)):
        z.append(('代わりに','作为交换'))
    if re.search('からか|いじわる|嫌い|人|彼|経営者|上司|同僚|友だち|友人',s) and re.search('苦手だ',s) and not re.search('運動|教科|英語|料理|勉強|仕事|水泳|味',s):
        z.append(('苦手だ','不擅长应付'))
    if re.search('好きにな(?:っちゃ|ってしま|りそう)',s) and re.search('あなた|お前|君|好き|嬉し|うれし',prev+older) and not re.search('音楽|作品|食べ|花|料理|歌|旅行|ゲーム|映画|買|番組|猫|犬|趣味',prev+older+s):
        for k in ('好きになっちゃう','好きになってしまう','好きになりそう'):
            if k in s:z.append((k,'我会动心的'))
    return tuple(z)
