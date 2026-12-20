"""Only a *complete* case frame may specialize an action. Keep method,
destination, patient, experiencer and permission as separate variables."""
import re
from syntax_ja import _PERSON,person,alt
from spoken_slots import _LOC,context
from bound_predicate import _MOVE
from listening import safe
from intent_frame import _SHIFT
from continuity import eligible
# Finite forms can bind either a recipient (に ... てもらう) or the
# patient of an action (を ... てくれる). Never pivot on gender.
_ACTIVE={'抱いた':'抱了','抱きしめた':'抱紧了','助けた':'帮了','支えた':'支持了','守った':'保护了','慰めた':'安慰了','かばった':'袒护了','触った':'摸了','キスした':'亲了','愛した':'爱过','好きになった':'喜欢上了','誘った':'邀请了','騙した':'骗了','責めた':'责怪了','許した':'原谅了','裏切った':'背叛了'}
_PASSIVE={'抱かれ':'抱','抱きしめられ':'抱住','助けられ':'帮','守られ':'保护','支えられ':'支持','慰められ':'安慰','触られ':'摸','キスされ':'亲','誘われ':'邀请','騙され':'骗','愛され':'爱','責められ':'责怪','裏切られ':'背叛','見られ':'看见','知られ':'发现'}
_PATIENT=re.compile('('+_PERSON+')[はが]('+_PERSON+')に('+alt(_PASSIVE)+')(た|てた|ている|てる|ちゃった|たくない|たくなかった)(?:よ|んだ|わ|んです|のよ)?')
_TRANSITIVE=re.compile('('+_PERSON+')[はが]('+_PERSON+')を('+alt(_ACTIVE)+')(?:よ|わ|んだ|んです|のよ)?')
def roles(s):
    m=_PATIENT.fullmatch(s) or _TRANSITIVE.fullmatch(s)
    if not m:return
    a,b=person(m[1]),person(m[2])
    if not a or not b or a==b or '自己' in a+b:return
    if m.re is _TRANSITIVE:return a+_ACTIVE[m[3]]+b
    v=_PASSIVE[m[3]]
    if m[4] in ('たくない','たくなかった'):
        return a+('当时' if m[4].endswith('かった') else '')+'不想被'+b+v
    if v in ('看见','发现') and m[4].startswith('て'):return
    return a+('正被' if m[4].startswith('て') else '被')+b+v+('着' if m[4].startswith('て') else '了')

_ACTION={'射精':'射精','膣内射精':'射进阴道','体外射精':'射在外面','中出し':'内射','避妊':'避孕','挿入':'插入','絶頂':'高潮'}
_MODE={'した':'{}了','しなかった':'没{}','してない':'没{}','していない':'没{}','してません':'没{}','していません':'没{}',
       'できなかった':'没能{}','できない':'没法{}','しちゃった':'{}了','しちゃいそう':'快要{}了','したくなかった':'当时不想{}',
       'してしまった':'{}了','させてほしい':'希望能让我{}','したかった':'当时想{}','するつもりはない':'没打算{}',
       'しなきゃいけなかった':'当时必须{}','しなくちゃいけない':'必须{}','しなくてよかった':'幸好没{}','したことがない':'从没{}过',
       'する前に':'在{}之前……','した後で':'{}之后……','するわけにはいかない':'不能{}','しないほうがいい':'最好别{}'}
_ACTION_FULL=re.compile('(?:('+_PERSON+')[はが])?(もう|まだ|また|一度も|二度も|何度も|)(?:('+alt(_LOC)+')(?:に|で))?('+alt(_ACTION)+')を?('+alt(_MODE)+')(?:よ|わ|ぞ|んだ|んです|のよ|んだよ)?')
def inflect(s):
    m=_ACTION_FULL.fullmatch(s)
    if not m:return
    actor,adv,where,v,stem=m.groups()
    if where and (v!='射精' or where=='口' and '口で' in s):return
    if actor and (not person(actor) or stem.startswith('させ')):return
    neg=stem in ('してない','していない','しなかった','してません','していません','できなかった','したことがない')
    if adv and not (adv in ('まだ','一度も') and neg and stem!='したことがない'
                 or adv in ('もう','また','二度も','何度も') and stem in ('した','しちゃった','してしまった')):return
    obj=_LOC[where] if where else _ACTION[v]
    return person(actor)+{'まだ':'还','一度も':'一次都','もう':'已经','何度も':'好几次都','二度も':'两次都','また':'又','':''}[adv]+_MODE[stem].format(obj)

# Resolve the referent of a repeated bare location only on an immediate
# question/answer boundary. A question about 'where' is not permission.
_Q=re.compile('(?:どこ(?:に|で|へ)|どっち(?:に|で)|どちら(?:に|で))(?:(射精)(?:し|する)|出(?:し|す|せ))(?:たの|ましたか|ばいい|ばいいの|たいの|の|てほしい|て欲しい|ていい|てもいい|のですか|た|んだ|んですか)?[?？]?')
_ANSWER=re.compile('('+alt(_LOC)+')(に|で|へ)(だけ|は|)(お願い|して|しないで|だよ|だ|ね|いや|嫌|嫌だ|だめ|ダメ|駄目|しちゃだめ|)[。！!]?')
def answer(s,prev,older):
    q=_Q.fullmatch(prev)
    if not q or not (q[1] or context(prev,older)) or _MOVE.search(older):return
    m=_ANSWER.fullmatch(s)
    if not m:return
    loc,case,focus,tail=m.groups()
    if (loc=='口' and case!='に') or (focus=='だけ' and tail not in ('','お願い','して')):return
    place={'膣内':'阴道里','腟内':'阴道里','体内':'体内','口の中':'嘴里','口内':'嘴里','口':'嘴里','外':'外面','体外':'体外','中':'里面'}[loc]
    if tail in ('しないで','だめ','ダメ','駄目','しちゃだめ','いや','嫌','嫌だ'):
        return ('不想让你' if tail in ('いや','嫌','嫌だ') else '别')+_LOC[loc]
    if focus=='は':return
    if tail in ('お願い','して'):return ('只' if focus else '')+_LOC[loc]
    return ('只在' if focus else '在')+place
# Recover conditional or unfinished syntax without predicting the next clause.
# One ASR turn and one translation only. No filling in an unknown predicate.
_LINK=re.compile('(?:でも|けど|から|のに|ても|けれど|し|て|じゃ|では|なら|たら|ので)([一-鿿ァ-ヺー]{2,9})(が|を|は)$')
_OPEN=re.compile('(?:[一-鿿々ァ-ヺー]{2,12}|(?:私|僕|俺|彼|彼女|君|あなた)の[一-鿿々ァ-ヺー]{1,8})(は|を|が)$')
def incomplete(s):
    if not eligible(s) or _SHIFT.search(s) or re.search('だが|と言|[？?「」…]|っていう|じゃない|違う',s):return False
    return bool(_LINK.search(s) or _OPEN.fullmatch(s))
def prepare(s):
    if not eligible(s) or re.search('[。？！?！、…]',s):return s
    if incomplete(s):
        # Expand informal restrictive suffix only in a grammatical slot.
        s=re.sub('(?<=[てでたる])ばっか(?:り)?じゃ(?=[一-鿿ァ-ヺー]{2,9}[がはを]$)','ばかりでは、',s)
        return s+'……'
    return s
def finish(s,z):
    if not z:return z
    if s.endswith('……') and incomplete(s[:-2]):
        z=re.sub('(?:就是|的话是|是|的话|[。！!？?，,])?[.…]*$','',z) or z
        if not z.endswith('…'):z+='……'
    if s.endswith('だから') and len(s)>6 and not re.search('だから|所以|因此|既然|因为|于是|才|毕竟|既是',z) and re.search('(?:し|です|た|て|だよ|る|い)だから$',s):
        z=z.rstrip('。…，')+'，所以……'
    return z

# Simple closed conversational units, with productive morphology. Avoid
# generating a clause around a single countersuffix or fragment of a reply.
_SCALE={'日':'天','日間':'天','週':'周','週間':'周','か月':'个月','ヶ月':'个月','カ月':'个月','ヵ月':'个月','年':'年','年間':'年','分':'分钟','時間':'小时','回':'次','度':'次'}
_COUNTER=re.compile('([一二三四五六七八九十百何0-9]{1,4})('+alt(_SCALE)+')(間|も|だけ|しかない|以上|ぐらい|くらい|ほど|以内|なのに|もある|もない|もかかる|もかかった)')
def counter(s):
    m=_COUNTER.fullmatch(s)
    if not m:return
    n,u,tail=m.groups()
    if n.startswith('何') and tail!='も' or u.endswith('間') and tail=='間':return
    if u in ('度','分') or n in ('何','何十') and u not in ('回','年'):return
    qty=n+_SCALE[u]
    if n in ('何','何十'):return '好多'+_SCALE[u]
    return {'間':'这{}里','も':'足足{}','だけ':'只有{}','しかない':'只有{}','以上':'至少{}','ぐらい':'大约{}','くらい':'大约{}','ほど':'大约{}','以内':'{}以内','なのに':'明明才{}','もある':'足有{}','もない':'连{}都不到','もかかる':'得花{}','もかかった':'足足花了{}'}[tail].format(qty)
def direct(s,prev,older,adjacent):
    if not s or not safe(s) or _SHIFT.search(s) or len(s)>40:return
    return roles(s) or inflect(s) or counter(s) or (answer(s,prev,older) if adjacent else None)

# Colloquial clauses can end in bare verbal nouns. If there is a bound object,
# expand only the verb, retaining the original imperative/negative distinction.
# Descriptions, quoted speech, plans and abstract nominal compounds stay intact.
_OBJECT_END=re.compile('([一-鿿ぁ-んァ-ヶー]{1,28}?)(を|だけは|だけでも|だけを|くらいは|ぐらいは)(がまん|我慢|ガマン|辛抱|中断|中止|遠慮|自重|自制|禁止|我慢しなきゃ|我慢しないと)$')
_EXPAND={'がまん':'我慢する','我慢':'我慢する','ガマン':'我慢する','辛抱':'辛抱する','中断':'中断する','中止':'中止する','遠慮':'遠慮する','自重':'自重する','自制':'自制する','禁止':'禁止だ','我慢しなきゃ':'我慢しなければならない','我慢しないと':'我慢しなければならない'}
_OBSTACLE=re.compile('とか|意味|という|言っ|[？?「」]|禁止令|ていい|ではな|なくて|なけれ|かもしれ|と思|ために')
def ellipsis(s):
    m=_OBJECT_END.fullmatch(s)
    if not m or not eligible(s) or _OBSTACLE.search(s):return s
    return m[1]+m[2]+_EXPAND[m[3]]
# Disambiguate transitive control, physiological states and continuation
# through source terms only. Do not supply a missing possessor, or infer an
# event from general arousal. One hint per sentence at most.
_CONTRA=re.compile('せめて|少しは|だけは|だけでも|何とか|なんとか|絶対に')
_BODY_RE=re.compile('快感|肉体|身体|体[がにはをの]|性感|乳首|愛撫|挿入|刺激|感じ[てる]|膣|性欲|セックス|愛液|絶頂')
_EQUIP=re.compile('機械|アンテナ|カメラ|ラジオ|放送|テレビ|録音|画像|電話|機器|マイク|電波|インターネット|設定|受信|測定')
def sense(s,prev):
    if not eligible(s) or _SHIFT.search(s) or _OBSTACLE.search(s):return ()
    if _CONTRA.search(s) and re.search('我慢(?:する|しなければならない)$',s) and not re.search('我慢でき|我慢せず|もう無理|我慢しな[いく]',s):
        return (('我慢','忍住'),)
    if ('感度' in s and _BODY_RE.search(s) and not _EQUIP.search(s+prev)
        and re.search('すご|凄|良|い[いく]|よ[いく]|高|敏感|弱|鈍|上が',s)):
        return (('感度','敏感度'),)
    return ()

# If the prior Japanese sets an object and the next clause consists of a
# bare negative predicate, carry that object only with adjacent sound.
# No subject/carrier inference and no invented change of speaker.
_BOUND_OBJ=re.compile('(?:('+_PERSON+')(?:のこと|の事)(?:を|は)?|('+_PERSON+')を)')
_NEG_FINITE=re.compile('(?:(?:[一-鿿][ぁ-ん]{0,4}|[一-鿿]{2,4}し|[一-鿿]く[一-鿿][わえ]|[一-鿿]{1,2}させ)(?:ないで|ないでください|ないでくれ|ないでほしい|ないで欲しい|ないでよ|ないでね|たくない))')
def join(prev,s):
    if not eligible(prev) or not eligible(s) or not _BOUND_OBJ.fullmatch(prev) or not _NEG_FINITE.fullmatch(s):return ''
    if re.search('やめ|止め|来|行|出[すしさ]|しそう|聞こ|言わないで済|知らず',s):return ''
    return prev+s if prev.endswith(('を','は')) else prev+'を'+s

# K2 may spell colloquial pronouns in katakana. Canonicalize a pronoun only
# at a case boundary. Ambiguous species/material readings require a separately
# identifiable human relationship, concrete possession or an intimate noun.
_PRON={'ワタシ':'私','アタシ':'あたし','アナタ':'あなた','アンタ':'あんた','オマエ':'お前','ボク':'僕','ワシ':'わし','オレ':'俺','キミ':'君','カレシ':'彼氏','カノジョ':'彼女','ダンナ':'旦那','ヨメ':'嫁'}
_HUMAN=re.compile('家族|彼氏|彼女|夫婦|旦那|主人|元妻|結婚|浮気|恋人|彼の|愛情|精液|精子|射精|チンポ|ペニス|陰茎|膣|乳首|ちんぽ|愛液|愛し|恋愛|子種|避妊|コンドーム|離婚|約束|初恋|連絡先|メール|携帯|仕事|上司|部下|同僚|人間|親友|給料|デート')
_AMBIG=re.compile('羽|巣|鳥|動物|卵|鷲|雛|黄身|白身|魚|鋭い|狩り|野生|飛ぶ|植物|種類|名前|料理|牧場|雌|雄|飼|ペット|犬|猫|仮名|呼ん|発音|選手')
_MARKED=re.compile('(^|[、。]|^(?:ねえ|あれ|えっ|じゃあ|ほら|ほう|おい|それなら|本当に|ああ|もう|そんな|もし|でも|これから|今度は|やはり|やっぱり))('+alt(_PRON)+')(?=[はがにをのも])')
def person_forms(s):
    if not eligible(s) or _AMBIG.search(s):return s
    def bind(m):
        if m[2] in ('ワシ','キミ','ボク') and not _HUMAN.search(s):return m[0]
        return m[1]+_PRON[m[2]]
    return _MARKED.sub(bind,s)
