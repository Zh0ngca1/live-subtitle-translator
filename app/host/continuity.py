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
