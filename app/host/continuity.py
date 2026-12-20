"""Causal source-side context. No file IDs, Chinese predictions or session persistence."""
import re
from listening import safe
from dialogue import _BODY, _TRAVEL
_BREAK=re.compile(r'[<>｜〖〗「」『』]|ところで|場面|翌日|後日|一方|もしもし|それからは|話を変')
_SPEAKER=re.compile(r'(?:僕|私|俺|あたし|わたし|あなた|君|お前|彼女|彼)(?:が|は|も)')
_DEPENDENT=re.compile(r'(?:のは|のが|なのに|だけは|だけが|なら|ないと|なくて|けど|けれど|[をにがは])$')
_LINK=re.compile('^(?:そんな|あんな|これ|それ|でも|だから|だけど|さっき|また|まだ|もう|もっと|同じ|やっぱり|その|じゃ|では|むしろ|[がにはを])')
def eligible(s):
    return bool(s and safe(s) and not _BREAK.search(s) and len(s)<=60)

class Continuity:
    """Keep only Japanese for two nearby finals, across at most one nonverbal."""
    def __init__(self):
        self.clear()
    def clear(self):
        self.last=None
        self.pair=()
        self.skipped=False
    def silence(self,j):
        if (self.skipped or not self.last or j['kind']!='asr' or j['gen']!=self.last[0]
            or j['key']!=self.last[3]+1 or j['end']-self.last[1]>1.5
            or j.get('gap') or j.get('weak_turn') and j.get('masked')):
            self.clear()
        else:self.skipped=True
    def history(self,j,s):
        if not self.last:return None
        g,end,kind,key=self.last
        if g!=j['gen'] or kind!=j['kind']:return None
        if kind!='asr':return (self.pair[-1],'') if -.3<=j['begin']-end<=3 else None
        # Pre-roll may extend a previously filtered job back across a boundary.
        gap=j['begin']-end
        # An acoustically weak but clearly decoded contrastive answer may
        # borrow the question's lexical sense, never its speaker or object.
        # No joining and no Chinese history. An actual gap clears the chain.
        if (j.get('uncovered') and not self.skipped and j['key']==key+1
            and -.12<=gap<=.65 and 0<j['end']-end<=4.5 and not j.get('partial')
            and j.get('response_clear') and eligible(s) and len(s)<=14
            and not _TRAVEL.search(s) and not _SPEAKER.search(s)
            and re.search(r'(けど|けれど|けれども|のに|んだけど|けどね)$',s)
            and re.search(r'(?:か|かな|ますか|ですか|の|[?？])$',self.pair[-1])
            and re.search('欲し|ほし[いく]|いら[なぬん]|要[るら]|望[むん]|したい|したく',self.pair[-1])):
            return '', '', '', False, self.pair[-1]
        # A VAD-only gap can contain a direct response. Allow lexical
        # disambiguation only: no joining, speaker inference or prompt history.
        if (eligible(s) and not j.get('partial') and not j.get('uncovered')
            and not j.get('weak_turn') and -.12<=gap<=1.3 and 0<j['end']-end<=5.
            and ((j.get('gap') and not self.skipped and j['key']==key+1)
                 or self.skipped and key+2<=j['key']<=key+3)
            and re.search('万個|惜し|欲し|好[きい]|嫌い|ひにん|写生|否認|なま|生で|妊娠|射精',s)
            and not _TRAVEL.search(s) and not _SPEAKER.search(s)):
            return '', '', '', False, self.pair[-1]
        if (not eligible(s) or j.get('gap') or j['key']!=key+1+int(self.skipped)
            or not -.3<=gap<=(1.9 if self.skipped else 3) or j['end']-end>7.):return None
        prev=self.pair[-1]
        if self.skipped and (not _LINK.search(s) or _TRAVEL.search(s)
                             or not _DEPENDENT.search(prev) or _SPEAKER.search(s)):return None
        older=self.pair[0] if len(self.pair)>1 and gap<1.25 and not self.skipped else ''
        adjacent=bool(j.get('cut') and not self.skipped and -.25<=gap<.4 and
                      not j.get('rescue') and not j.get('partial') and j['end']-end<=4.)
        return prev,'',older,adjacent
    def commit(self,j,s,ctx):
        if j['kind']=='asr' and (not eligible(s) or j.get('gap') or j.get('weak_turn')):
            self.clear()
            return
        short=ctx and self.last and j['end']-self.last[1]<=4.5 and not self.skipped
        self.pair=(ctx[0],s) if short else (s,)
        self.last=(j['gen'],j['end'],j['kind'],j['key'])
        self.skipped=False

def background(s,prev,older,terms,original):
    # Never fill missing dialogue. Keep the second antecedent only for a
    # linked phrase, with no change of subject or quoted text.
    if terms or not (eligible(s) and eligible(prev)) or len(s)>38:return original
    linked=_DEPENDENT.search(prev) and (len(s)<=12 or _LINK.search(s))
    if not original and (not linked or not _LINK.search(s)):return ''
    if _SPEAKER.search(s) or re.search('[？?！!]$',prev) or _TRAVEL.search(s):return original
    if (eligible(older) and len(older)<=16 and len(prev)<=14 and _DEPENDENT.search(older)
        and not _SPEAKER.search(prev) and (linked or _LINK.search(prev))
        and not _TRAVEL.search(older+prev)):
        return older[-16:]+'、'+prev
    return original or prev[-24:]

# Sense tags describe lexical units, never substitute translated text.
_KIN=re.compile('父親|お父|実家|両親|家族|母さん|親子|父さん|義父|親戚|息子|娘|(?:俺|あたし|私|僕|うち|彼|彼女)の(?:[ぁ-ン一-鿿]{0,6})(?:親父|おやじ|オヤジ)')
_SLANG=re.compile('(?:スケベ|すけべ|エロ|変態|助平|いやらしい)(?:な)?(?:親父|おやじ|オヤジ)')
_PAIN=re.compile('苦し|辛い|つらい|耐え|痛|嫌|不快|怖|吐き|困る|やめ|腹が立|気持ち悪|なんて|よくな|良くな|いけな|たまらな[いく]わけ')
_PLEASURE=re.compile('快感|気持ち[いよ良]|心地|性感|感じ[るて]|感度|興奮|色気|たまんない|最高|絶頂|魅力|エロい|うっとり')
_POLITICS=re.compile('政|力関係|支配|台風|風速|組織|集団|戦|大陸|地域|党|派閥|企業|暴力|組合|勢力図|一派|反対|拡大|軍|敵|商圏|領土')
def senses(s,prev):
    if not eligible(s):return ()
    ctx=(prev[-32:] if eligible(prev) else '')+' '+s
    pairs=[]
    def add(k,v):
        if k in s:pairs.append((k,v))
    if not _KIN.search(ctx) and not re.search('家の|兄弟|うちの|母親|父ちゃん|父と|父が|お父さん|養父|親父のこと',ctx):
        for m in _SLANG.finditer(s):add(m[0],'色老头')
    if _PLEASURE.search(s) and not _PAIN.search(s) and not re.search('嫌|痛|怖|つら|辛|苦し|恥ずかし|発作|怒|悲し|腹が|生理的|地獄',prev[-18:]):
        for k in ('たまらない','たまらん','たまんない'):add(k,'让人欲罢不能')
    if not re.search(r'業務|情報|工場|廃棄|事務|化学|物性|耐性|特性|活性|毒性|陰性|陽性|酸性|アルカリ性|放射性|安全性',s):
        add('性処理','满足性欲')
    if not _POLITICS.search(ctx) and re.search('性欲|勃起|射精|絶倫|精力|体力|セックス|性行為|性機能',ctx):
        add('勢力','精力')
    if not re.search('医者|医療|授業|病気|治療|辞書|医学|婦人科',ctx):
        for m in re.finditer('(?<![ァ-ヺー])(?:マンコ|まんこ)(?![ァ-ヺー]|う|と|ろ|つ)',s):
            if m[0]=='マンコ' or (_BODY.search(ctx) and re.search('^(?:を|に|が|は|の|で|だ|[。！、]|$)',s[m.end():])):add(m[0],'小穴')
    if (re.search(r'いいように.{0,6}(?:され|られ|操ら|振り回さ|利用さ)',s) and not re.search('どうでも|良いように|都合の|言った|ようにし|ならない|てもいい|なくていい|ていいよう',s)):
        add('いいように','任意摆布')
    if not re.search('性格|人生|経験|仕事|勉強|習慣|自立|育て|学校|教育|調教|車|動物|ペット|犬|猫',ctx) and _BODY.search(ctx) and not re.search('学校|出かけ|地図|早く行|旅行|仕事|生き方|経験|続き|能力|活用|薬|医師|患者',ctx):
        for k,v in [('慣らされ','被慢慢弄习惯了'),('いかされ','被弄到高潮'),('イかされ','被弄到高潮')]:
            if k in s and not re.search('生き|生か|活か|仕事|旅行|学校|行か|[な無]い|ません|ずに',s) and not _TRAVEL.search(ctx):
                add(k,v)
    # Distinguish object-like の in deverbal nouns from ownership.
    # No decision when it could instead name the subject of a predicate.
    for m in re.finditer(r'(私|僕|俺|彼女|彼|君|あなた|お前|あたし)の(心配|世話|応援|看病|介護|救助|保護|監視|尾行|捜索)(?=を(?:して|する|しな|した|しろ)|なんか|なんて)',s):
        from syntax_ja import person
        v={'心配':'担心','世話':'照顾','応援':'支持','看病':'照顾','介護':'照护','救助':'营救','保護':'保护','監視':'监视','尾行':'跟踪','捜索':'寻找'}
        if not re.search('気持ち|伝わ|わか|理解|無駄|知[らっ]|よそに|理由|余計|いらな',s):
            add(m[0],v[m[2]]+person(m[1]))
    return tuple(pairs)

def fragments(s,prev):
    if not eligible(s):return s
    # Repair a small kana at a clipped boundary only on an actual source
    # overlap. Do not invent the omitted syllable from a fixed expression.
    if eligible(prev) and s[0] in 'ゃゅょャュョァィゥェォ':
        for n in range(min(12,len(prev)-1,len(s)-1),2,-1):
            if prev.endswith(s[:n]) and re.fullmatch('[ぁ-んァ-ヶ]',prev[-n-1]):
                s=prev[-n-1]+s
                break
    # A final topic without a predicate must not sound like a declaration.
    if len(s)<=10 and re.search('(?:これ|それ|あれ|こちら|そちら|あちら|この件|その件|その話)(?:は|が)$',s):
        s+='……'
    return s

# Kana vocative fallback only if neural translation and its retry both failed.
# Approximate the sound. Never infer a surname, gender or family relationship.
_SYLLABLES=dict(zip(
 'あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをんがぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽ',
 '阿伊优绘欧香纪久惠子纱诗铃濑索太千津蒂富奈妮努音乃羽希芙惠穗麻美睦芽茉亚优代拉莉露蕾洛和绪恩伽纪古格吾扎吉铃泽佐达吉津迪多芭碧布贝波帕皮普佩波',strict=True))
def vocative(s):
    kana=''.join(chr(ord(c)-96) if 'ァ'<=c<='ヶ' else c for c in s)
    m=re.fullmatch('([ぁ-ん]{2,4})(ちゃん|くん)[？?！!。]?',kana)
    if (not m or any(t not in _SYLLABLES for t in m[1]) or
        re.search('^(?:お?[にねじば][いえあ]|お?[かと]う|かあ|おかあ|あか|ぼっ|おっ|いとこ|ぱぱ|まま|おじ|おば|わん|ねこ|みな|ぼう|おじい|おばあ|にぃ|ねぇ|ばあ|とう|おに|おね|いもうと|おとうと|あね|あに|ちち|はは|おや|みんな|おとな|こども|だんな|おく|ぼく|おれ|あたし|わたし|ねえ|あんた)',m[1])):return ''
    return ''.join(_SYLLABLES[t] for t in m[1])+('酱' if m[2]=='ちゃん' else '君')

# Combine a hanging topic and a bare finite predicate at a verified ASR
# overlap. The earlier cue stays on screen until the second is ready.
_NOUN_END=re.compile(r'^[一-鿿々ぁ-んァ-ヺー0-9]{1,15}[一-鿿々ァ-ヺー](?:は|が|を)$')
_VERBAL=re.compile(r'^(?:[一-鿿]{2,4}(?:し(?:た|ている|ていた|ます|ました|ない|なかった|ません)|する|された|される|されている|できた|できない)|[一-鿿](?:けた|れた|った|わった|られた|めた|じた|た|ていた|えた|んだ|んでいる))(?:よ|ね|んだ|んです)?$')
def joined(s,prev):
    if not (eligible(s) and eligible(prev)) or len(s)+len(prev)>49:return ''
    # Rejoin an interrupted noun phrase only at an actual shared
    # lexical span and a binding particle/relative clause, never just
    # because a name or an instruction was repeated.
    if not re.search('[。！？?!、…]|やめ|ないで|だめ|嫌|待って|言っ|ではなく',s+prev):
        for k in range(min(15,len(prev)-2,len(s)-2),3,-1):
            if (prev.endswith(s[:k]) and re.search('[一-鿿ァ-ヺ]',s[:k])
                and re.search('(?:こと|もの|相手|人|場所|気持ち|関係|[一-鿿ァ-ヺー])$',s[:k])
                and re.match('^(?:しか|だけ|なんて|くらい|さえ|について|に対し|まで|だから|には|では|から|を|こそ)',s[k:])):
                return prev+s[k:]
        # A short hanging nominal with an overt particle in the next
        # segment, or a clipped predicate. Require a lexical complement.
        if (len(prev)<=17 and 3<=len(s)<=18 and
            (re.search('(?:のは|のが|という|との|っていう|について|なぜなら|だけは)$',prev)
             and re.search('(?:だから|だよ|です|した|だった|んだ|でした|のに|なんだ|かった)$',s)
             or re.search('[一-鿿ぁ-ん]{2,}[がはを]$',prev) and s.startswith(prev[-1])
             and re.match('^[をがは][一-鿿]{2,}(?:した|できた|された|している|する|だった|です)',s))
            and not _SPEAKER.search(s) and not re.search('(?:のだから|のですから|行け|いけ|来られ|[な無]いで)',s)):
            return prev+s[1:] if prev[-1]==s[0] and prev[-1] in 'がはを' else prev+s
    # A compound conjunctive split at an adjective boundary should be
    # translated as a unit, with the negative or condition still in scope.
    if (len(prev)+len(s)<=35 and re.search('を(?:いい|良い|悪い|よい)$',prev)
        and re.match('^(?:こと|事)に',s) and not re.search('(?:でも|には|まで|[はのもをでがに])$',s) and not _SPEAKER.search(s)
        and not re.search('[。！？?!、…]',prev+s)):
        return prev+s
    # An overlap beginning with a small kana cannot start a new Japanese
    # word. Keep the whole left clause once, including its original polarity.
    # Only a genuine incomplete connective can license this across a pause.
    if (s[0] in 'ゃゅょャュョァィゥェォ' and not re.search('[。！？!?…]',prev+s)
        and re.search(r'(?:けれど|けど|のに|ないで|ずに|なくて|ながら|なので|ので|から|くて|なら|なのに|だけど|たり|てから|うちに)$',prev)):
        for n in range(min(12,len(prev)-2,len(s)-2),2,-1):
            if prev.endswith(s[:n]) and re.fullmatch('[ぁ-んァ-ヺ]',prev[-n-1]):
                return prev+s[n:]
    if re.search(r'[。！…？?!、]|^(?:いや|だが|じゃ|でも|うん|ええ|はい|あのね|待って|だから|それで|違う|ところで)',s):return ''
    if re.search(r'[。！…？?!、]|だけは|なんて|では|って|けど|ながら|なきゃ|くて|なのに|ないと',prev):return ''
    if _NOUN_END.fullmatch(prev) and _VERBAL.fullmatch(s):return prev+s
    return ''

def canonical_name(s):
    """One MT cache key for a phonetic nickname in either kana script.
    Never store a name, a speaker ID or a guessed spelling across sessions.
    """
    if not s.endswith(('ちゃん','くん')) or not vocative(s):return s
    suffix='ちゃん' if s.endswith('ちゃん') else 'くん'
    body=s[:-len(suffix)]
    return ''.join(chr(ord(c)+96) if 'ぁ'<=c<='ん' else c for c in body)+suffix

# Short-lived semantic clues for speech. Only the current and one immediately
# preceding cue can be amended. Never retain audio or use a previous translation
# as a source-side clue.
_TRIP=re.compile(r'出張|旅行|出発|乗り場|改札|空港|新幹線|電車|バス停|タクシー|搭乗|見送り|片道|待ち合わせ|終電|目的地|到着|帰省|出勤|登校|出かけ|駅(?:に|へ|まで|で|から)|迎えに')
_SAY=re.compile(r'何て|何を|(?:と|って)言|伝言|説明|発言|質問|相談|返事|セリフ|台詞|秘密|本音|話し|教え|発音|聞いて|名前')
_MOTION=re.compile(r'(?:行っ(?:た|て(?:い)?る|てた|ていた|ちゃった|てしまった)|行きそう|行く)(?!き|らっしゃ|な[いか])')
_EXPLICIT=re.compile(r'セックス|絶頂|射精|中出し|オーガズム|膣|性器|陰茎|愛撫|勃起|前戯|性行為|アナル|クリトリス|ペニス|チンポ|乳首|避妊|精液|イ[っくき]')
_RESET_TOPIC=re.compile(r'翌日|後日|ところで|それはそうと|話を変|場面|もしもし|その後|それからは|[「」『』<>｜〖〗]')
_EXCLUDED=re.compile(r'へ行|に行|まで行|行ってき|行って来|行ってみ|行ってお|行ってら|行っていら|にいく|先に|学校|仕事|用事|駅|友達|明日|お店|病院|トイレ|家に|会社|帰[ろっる]|買い|遊び|どこ|場所|会議|映画|進行|銀行|様子|予定|歩い|移動|散歩|時刻|信号|信仰|食べ|わけ|なかった|ない|だめ|禁止|じゃな|ません|やめ|なく|ずに|べき|通っ|運動|体育')
_DONE=re.compile(r'もう|すでに|既に|何回|何度|とっく|一度|一緒に|今にも|さっき|まだ|今ので|何遍|先ほど|二度|すぐ')
_GO_FORMS={'行った':'高潮了','行ってる':'高潮了','行っている':'高潮了','行ってた':'高潮了',
           '行っていた':'高潮了','行きそう':'快高潮了','行っちゃった':'高潮了','行ってしまった':'高潮了','行く':'高潮'}
# A later turn must invalidate the *same* sense. A general topic change,
# or a different speaker's unrelated errand, cannot correct a previous line.
_FAMILIES=tuple((re.compile(a),re.compile(b),re.compile(c)) for a,b,c in (
    (r'行[くかきけっ]|いっ[たて]|いく|来る',r'高潮|绝顶|快射|射了|射吧',r'(?:駅|空港|学校|会社|店|公園|家|病院|トイレ|会場|ホテル|職場|バス停|目的地)(?:へ|に|まで|から|だ|$)|(?:電車|バス|飛行機|車|タクシー|新幹線)(?:で|に)|着いた|到着|出発|乗り遅れ'),
    (r'ゴム|ごむ',r'套|避孕',r'髪|ヘア|輪ゴム|消しゴム|手袋|タイヤ|文房具|自転車|パッキン|ゴムひも'),
    (r'生で|ナマ|なま|生じゃ',r'套|避孕',r'刺身|食材|卵|野菜|肉を|焼い|煮て|加熱|魚|食べ|ビール|放送|配信|ライブ|演奏|中継'),
    (r'出[しすさ]|だして',r'射|精液',r'荷物|ごみ|ゴミ|書類|課題|手紙|商品|箱|財布|写真|お金|冷蔵庫|洗濯物|資料|郵便'),
    (r'入れ|挿[しす]|抜[いく]|はめ',r'插|拔|抽|撸|做爱|释放',r'電源|プラグを抜|コンセント|カード|針|歯|本棚|財布|書類|荷物|箱|鍵|電池|指輪|部品|手袋'),
    (r'濡れ|ぬれ',r'湿|湿透',r'雨|水道|洗濯|タオル|傘|天気'),
    (r'気持ち|きもち|感じ',r'舒服|快感',r'気分|機嫌|気持ちの問題|感情|心理|心境|失恋'),
    (r'写生|しゃせい',r'射精|内射',r'絵|美術|スケッチ|鉛筆|風景|画家|デッサン|キャンバス|描く'),
    (r'立[っつ]|た[っつ]',r'勃起|硬了',r'立ち上が|椅子|席を|座って|行列|立ったまま'),
))
def families(s,zh):
    if not s or not zh or _EXPLICIT.search(s) or _RESET_TOPIC.search(s):return ()
    return tuple(i for i,(src,out,_) in enumerate(_FAMILIES) if src.search(s) and out.search(zh))

def counter(indices,nxt):
    if not nxt or len(nxt)>32 or not safe(nxt) or _EXPLICIT.search(nxt) or _RESET_TOPIC.search(nxt):return False
    if re.search('(?:けど|なら|たら|じゃない|ではない|行かない|行ってない|言うな|行くな)|^(?:それで|次は|でも|明日|今度|僕は|私は|俺は|彼は|彼女は|さて|じゃあ)',nxt):return False
    return any(_FAMILIES[i][2].search(nxt) for i in indices)

# A passive relative clause split before its governing predicate can otherwise
# generate a fictitious predicate. Preserve the site, count and time separately.
_TIME={'今朝':'今早','朝':'早上','昼':'白天','夜':'晚上','昨夜':'昨晚','夕方':'傍晚','朝方':'清晨','昨日':'昨天','今日':'今天','さっき':'刚才','毎晩':'每晚','今夜':'今晚'}
_NUM={'何度も':'好几次','何回も':'好几次','何度となく':'很多次','一度':'一次','二度':'两次','三度':'三次','一回':'一次','二回':'两次','三回':'三次','繰り返し':'好几次'}
_SITE={'口':'嘴','口の中':'嘴里','舌':'舌头','頬':'脸颊','顔':'脸','胸':'胸口','乳首':'乳头','お尻':'屁股','背中':'后背','手':'手','唇':'嘴唇','首':'脖子','膣':'阴道','お腹':'肚子'}
_PASSIVE={'触られた':'摸','触れられた':'碰','撫でられた':'抚摸','キスされた':'亲','舐められた':'舔','なめられた':'舔','噛まれた':'咬','揉まれた':'揉','射精された':'射精','写生された':'射精'}
def _opt(d):return '('+'|'.join(sorted(d,key=len,reverse=True))+')'
_NOMINAL=re.compile('(?:'+_opt(_TIME)+'(?:には|は|に|も)?、?)?'+_opt(_NUM)+'?'+_opt(_PASSIVE)+_opt(_SITE)+'で[、…]?')
def passive(s,physical,prev):
    m=_NOMINAL.fullmatch(s)
    if not m:return
    when,num,verb,site=m.groups()
    if verb=='写生された':
        from spoken_context import _ART
        if not physical or _ART.search(prev+s):return
    act=_PASSIVE[verb];place=_SITE[site]
    if act=='射精':
        if site in ('口','口の中','膣'):place=place.removesuffix('里')+'里'
        else:place+='上'
        act='射'
    return _TIME.get(when,'')+place+'被'+act+'了'+_NUM.get(num,'')+'……'

class SenseMemory:
    """Store topic times, never names, genders or translated dialogue."""
    def __init__(self):
        self.last=None
        self.signals={}
    def clear(self):
        self.__init__()
    def infer(self,j,s,prev,nxt):
        from domain import ordinary
        g,t,k=j['gen'],j['end'],j['key']
        ident=(g,j.get('timeline'),bool(j.get('web')))
        if self.last:
            route,end,key=self.last
            if route!=ident or not 0<t-end<=7 or not 1<=k-key<=2:self.clear()
        if not safe(s) or _RESET_TOPIC.search(s) or j.get('gap') or j.get('weak_turn'):
            self.clear()
            return
        self.last=ident,t,k
        def recent(name,d=18):
            tt,kk=self.signals.get(name,(-1e6,-999))
            return t-tt<=d and 0<k-kk<=6
        def note(name):self.signals[name]=(t,k)
        if _TRIP.search(s):
            self.signals.clear();note('trip')
        if _SAY.search(s):note('say')
        if _EXPLICIT.search(s):
            self.signals.pop('trip',None);note('body')
        if re.search('(?:体|腰|胸|舌|唇|口|指|股|尻|脚|足|肌)(?:を|が|で|に)|(?:舐め|なめ|触ら|キスさ)れた',s):note('touch')
        physical=recent('body') or recent('touch',6) or bool(j.get('domain_live'))
        out=passive(s,physical,prev)
        if out:return out
        if not recent('trip') and not ordinary(s) and not _SAY.search(s) and re.search(r'(?:イ|行|い)(?:けない|けそう|きそう|っちゃう)',s) and (physical or re.search('快感|気持ち|体|愛し|感じ|抱[かい]|刺激',prev)):note('reaction')
        if _TRIP.search(s) and _MOTION.search(s):j['travel_context']=True
        if _EXPLICIT.search(s) or _SAY.search(s) or _TRIP.search(s):return
        # A clipped farewell can share the exact pronunciation of "say".
        # Never overwrite a quoted utterance, a destination or an explicit object.
        if recent('trip') and not recent('say',9) and not _SAY.search(prev+nxt):
            v=re.fullmatch(r'(?:どうぞ|どうか|気をつけて|気にせず|元気で|安心して|心配せず|遠慮せず|無事に|元気に|そのまま)(?:言|行)って(?:く|き|らっしゃい|きて|くれ|おいで)[ねよ]?',s)
            if v and (j.get('unclear_end') or 'らっしゃい' in s or 'きて' in s):
                return {'気をつけて':'路上小心','元気で':'保重','元気に':'一路顺风','無事に':'一路平安','どうぞ':'请走吧','どうか':'请走吧','そのまま':'直接去吧','遠慮せず':'尽管去吧'}.get(re.split('[言行]って',s)[0],'放心去吧')
        if recent('trip') and _MOTION.search(s):
            j['travel_context']=True
        # Adverbs ending in に are not destination particles.
        scan=re.sub('(?:とっく|すで|既|一緒|今|本当)に(?=行)','もう',s)
        if recent('trip') or recent('say',5) or ordinary(scan) or _EXCLUDED.search(scan) or _SAY.search(prev):return
        # Bound the scope to one finite predicate. Keep the actual actor,
        # modifier and mood intact when sending it to the normal MT pass.
        if (_DONE.search(s) or physical) and len(_MOTION.findall(s))==1 and not re.search('(?<![もど])のに行|[へにをでと]行|を行っ|行ったり|行ったら|行っと|行っていて|行っていたら|行くなら|行くかどうか|行くため|行くらしい|行くという|行くつもり|行くって|行くこと|行くよう|行くべき|行っちゃだめ|行ってる間|行く先|行く道|行く場所|行く時|行く人|行く前|行く予定|行く日|行く途中|[。！？].+',scan):
            if not (ordinary(prev) or ordinary(nxt) or _TRIP.search(prev+nxt) or _SAY.search(nxt)):
                j['sense_term']=_MOTION.search(s)[0]
        # An isolated intransitive exclamation immediately following an
        # established bodily response, not a person arriving.
        if re.fullmatch(r'(?:来る|くる){1,3}[ぞよっ!！]?',s) and recent('reaction',4) and not ordinary(nxt):
            return '要高潮了'

class Reconsider:
    """A single deferred decision. A cue keeps its original key and times."""
    def __init__(self,engine):
        self.engine=engine
        self.pending=None
    def remember(self,j,s,zh,msg):
        self.pending=None
        if (not zh or not s or len(s)>48 or j['kind']!='asr' or j.get('partial') or
            any(j.get(x) for x in ('confirmed_method','gap','weak_turn','rescue','cancelled','union','next_ja'))):return
        inds=families(s,zh)
        alt=j.get('pending_noun')
        if inds or alt:self.pending=(j.get('timeline'),s,inds,alt,msg)
    def check(self,j,nxt):
        old,self.pending=self.pending,None
        if not old or not nxt or not safe(nxt) or j.get('partial') or j.get('kind')!='asr':return
        tl,s,inds,alt,m=old
        e=self.engine
        if (j['gen']!=m['gen'] or e.generation!=j['gen'] or tl!=j.get('timeline')
            or j['key']!=m['key']+1 or not -.35<=j['begin']-m['end']<=1.1
            or not 0<j['end']-m['end']<=3.6 or e.stopping
            or any(j.get(k) for k in ('rescue','gap','cancelled','weak_turn','confirmed_method'))):return
        try:
            if alt and j.get('lexical_kept') and len(s)>=6 and s[:-2]==nxt[:-2]:
                from alternatives import _LEX
                # The first word must be acoustically supported on its own.
                # Never copy the next turn's predicate or the next noun.
                if not _LEX.get(alt) or alt==nxt[-2:] or _LEX[alt]!=_LEX.get(nxt[-2:]):return
                changed=e.translator.run(s[:-2]+alt,None,timeout=.85,speech=True)
                reason='noun'
            elif inds and counter(inds,nxt) and not j.get('masked'):
                changed=literal(e,s,inds,nxt,m['text'])
                reason='sense'
            else:return
            if e.stopping or j['gen']!=e.generation or not changed or changed==m['text']:return
            e.send(dict(m,text=changed,amend=True))
            name='adjusted_'+reason
            e.counters[name]=e.counters.get(name,0)+1
        except Exception:
            # Failure of optional review must never drop the next turn.
            e.counters['review_failed']=e.counters.get('review_failed',0)+1

def literal(e,s,indices,nxt='',old=''):
    from contextual import polarity_problem
    if not indices or len(s)>48:return
    # For a single predicate retain the actor, request, polarity and aspect.
    # Avoid a second model call for short turns, particularly on a cold host.
    from domain import _VERB
    motion=_VERB.fullmatch(s.rstrip('。！!？?')) if 0 in indices else None
    if motion and motion['stem']=='行' and not motion['by'] and old.count('高潮')==1:
        return old.replace('高潮','走' if motion['form'].startswith(('った','く','っちゃ','って')) else '去')
    if 1 in indices and re.search('髪|ヘア',nxt):
        if '避孕套' in old:return old.replace('避孕套','发圈').replace('戴上发圈','扎上发圈')
        s=s.replace('ゴム','ヘアゴム')
    if 2 in indices:
        meaning='直播' if re.search('放送|配信|ライブ|演奏|中継',nxt) else '生吃'
        if '不戴套' in old:return old.replace('不戴套',meaning)
    if 3 in indices:
        if '内射' in old and not re.search('了|过|吗',old):return old.replace('内射','放到里面')
        if '射在外面' in old:return old.replace('射在外面','拿到外面')
    if 4 in indices:
        if '拔出来' in old and '撸' not in old:return
        if '插进去' in old:return old.replace('插进去','放进去')
    if 5 in indices and '湿' in old and not re.search('下面|私处|那里|小穴',old):return
    if 6 in indices and '舒服' in old:
        if re.fullmatch(r'気持ち(?:が|は)?(?:よく|良く)ない[よね。！!?？]?',s):
            return '心情不好'+('吗？' if s.endswith(('?','？')) else '')
        return
    if 8 in indices and '硬了' in old:return old.replace('硬了','站着')
    # Use the ordinary translator for longer sentences. Never append the
    # later sentence to the replacement or spend time on an extra ASR pass.
    z=e.translator.translate(s,(),.85)
    if not z or polarity_problem(s,z) or re.search('高潮|绝顶|射精|内射|避孕|做爱|精液|勃起',z):return
    if 0 in indices and not re.search('去|走|出发|到|离开|来',z):return
    if re.search('ないで|するな|出すな|しない|てない|ていない|なかった|ません',s) and not re.search('不|没|别|禁止|勿',z):return
    if s.endswith(('？','?')) and not re.search('[？?吗呢]',z):return
    return z

def neutral_title(src,zh):
    # さん alone does not specify gender. Do not affect an explicit role.
    if ('さん' not in src or src.count('さん')!=1 or
        re.search('奥さん|お[父母兄姉爺婆客医]|父さん|母さん|じさん|ばさん|先生|様|男性|女性|旦那|彼女|お嬢|社長|夫人|医者|看護|店員|運転手|皆さん|みなさん|[「」]',src)):return zh
    m=re.search(r'([一-鿿々]{2,4})さん',src)
    if not m or m[1] not in zh:return zh
    return re.sub('('+m[1]+')(?:先生|小姐|女士)(?!们)',r'\1',zh,count=1)

# Speech only. A missing location stays missing. Do not apply to explicit
# objects, complex negation, uncertain modality or text tracks.
_FREE_VERBS={'入れて':'插进去','挿れて':'插进去','抜いて':'拔出来','はめて':'做吧','ハメて':'做吧',
             '入れないで':'别插进去','抜かないで':'别拔出来','入れた':'插进去了','抜いた':'拔出来了',
             '濡れた':'湿了','濡れてる':'湿了','立ってる':'硬了','勃ってる':'硬了'}
_FREE=re.compile('(もう|まだ|早く|ゆっくり|お願い|もっと)?'+_opt(_FREE_VERBS)+'(ね|よ|の|ください)?([。！!？?]?)')
def short_default(s,prev,nxt):
    from domain import ordinary
    m=_FREE.fullmatch(s)
    if not m or any(ordinary(v) or _RESET_TOPIC.search(v) for v in (prev,nxt)):return
    if any(a.search(s) and (c.search(prev) or c.search(nxt)) for a,b,c in _FAMILIES):return
    prefix,stem,tail,punct=m.groups()
    if prefix in ('まだ','もっと') or tail=='の' and stem.endswith('て'):return
    q=tail=='の' or punct in ('？','?')
    if q and stem.endswith(('て','で')):return
    request=stem.endswith(('て','で'))
    if not request and (prefix in ('早く','お願い','ゆっくり') or tail=='ください'):return
    return ({'早く':'快','ゆっくり':'慢慢','お願い':'拜托，','もう':'已经' if not request else ''}.get(prefix,'请' if tail=='ください' else '')+
            _FREE_VERBS[stem]+('吗？' if q else ''))

def register(s,zh):
    # Keep the neutral form in clinical speech, compounds and mixed registers.
    if not zh or re.search('医学|病院|医師|診察|陰茎|ペニス|手術|治療|検査|解剖|説明|言葉|用語|「|」',s):return zh
    if re.search(r'(?:チンポ|ちんぽ)(?![ァ-ヺー])',s):
        zh=re.sub('阴茎(?!癌|炎|疾病|包皮|损伤)','肉棒',zh)
    if re.search(r'(?:マンコ|まんこ)(?![ァ-ヺー])',s) and not re.search('膣|腟|陰部|子宮',s):
        zh=re.sub('阴道(?!炎|口|壁|疾病|出血)','小穴',zh)
    return zh
