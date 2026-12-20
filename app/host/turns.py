"""Conservative adjacent dialogue. Only the preceding Japanese final can license an ellipsis."""
import re
from contextual import clean

def _clause(line):
    if not line or len(line)>52 or any(c in line for c in '「」『』"\n…'):return ''
    s=clean(line)
    if re.search(r'[。?!;.]\s*[^。?!;.]',s) or s.endswith(('、',',')):return ''
    return re.sub(r'[,、\s]','',s).rstrip('。.!')

_INVITE={'キスして':'吻我','抱きしめて':'抱紧我','手を握って':'握住我的手','触って':'碰我',
         'そばにいて':'陪着我','続けて':'继续','抱き寄せて':'抱住我'}
_PACE={'ゆっくり':'慢一点','優しく':'温柔一点','やさしく':'温柔一点','そっと':'轻一点','弱く':'轻一点'}
_OBJECTS={'ゴム':'避孕套','コンドーム':'避孕套','避妊薬':'避孕药','ピル':'避孕药'}
_ANSWER={'うんいいよ':'嗯，可以','いいよ':'可以','うんお願い':'嗯，拜托了','今はだめ':'现在不行',
         'やっぱりやめとく':'还是算了','今日はやめとこう':'今天还是算了吧','まだ早い':'还太早了'}
def reply(line,previous,speech=False):
    s,p=_clause(line),_clause(previous)
    if not s or not p or '?' in s:return
    if not p.endswith('?') and not (speech and p.endswith(('もいい','もいいの','ようか','ていい','くれる','あるの','ってるの','ですか','ていいの'))):return
    p=p.removesuffix('?')
    offer=re.fullmatch(r'(?:ねえ|もう|今)?(.+?)(?:も)?いい(?:の|かな|ですか)?',p)
    if offer and offer[1] in _INVITE:
        if s in _ANSWER:return _ANSWER[s]
        if re.fullmatch(r'(?:うん)?(?:お願い|して|そうして|してほしい|いいよお願い)',s):
            return ('嗯，' if s.startswith('うん') else '')+_INVITE[offer[1]]+'吧'
        if s in ('ううんまだ','ううんまだだめ','まだダメ'):return '现在还不行'
    # Whisper often merges うん and ううん. An explicit request to
    # stop takes priority over the ambiguous filler, without inventing a yes.
    if p in ('続けていい','続けてもいい','続けようか','もう少し続けていい','続けてほしい','やめようか','止めようか'):
        m=re.fullmatch(r'(?:うん|ううん|いや)?(やめて|止めて|やめないで|止めないで)(?:ね|よ|ください)?',s)
        if m:return '别停' if 'ない' in m[1] else '停下吧'
    if p in ('やめようか','もうやめようか','止めようか','ここでやめようか','やめてほしい','止めてほしい'):
        if s in ('ううんまだ','ううんもう少し','まだもう少し','ううんもうちょっと'):return '先别停' if s.endswith('まだ') else '再继续一会儿'
        if s in ('うんお願い','うんそうして','うんやめて','うんもういい'):return '嗯，停下吧'
    if p in ('続けてもいい','もう少し続けていい','続けてほしい','続けようか'):
        if s in ('うんもう少し','うんもうちょっと','うんお願い','うんそうして'):return '嗯，再继续一会儿' if 'もう' in s else '嗯，继续吧'
        if s in ('ううんやめて','もういいやめて'):return '停下吧'
    m=re.fullmatch(r'(?:ちゃんと|ねえ)?(コンドーム|避妊薬|ピル|ゴム)(?:は|を)?(ある|持ってる|持ってきた|持って来た)(?:の|んですか)?',p)
    if m and m[1]!='ゴム':
        obj=_OBJECTS[m[1]]
        sorry=re.match('^(ごめんね|ごめん|すみません)',s)
        if sorry and s[sorry.end():] in ('忘れた','忘れちゃった','持ってきてない','持ってない'):
            return '对不起，我'+('忘带' if '忘' in s else '没带')+obj+('了' if '忘' in s else '')
        if s in ('うんある','あるよ','うんあるよ','ある'):return obj+'有的'
        if s in ('うん持ってきた','持ってきたよ','持って来たよ','ちゃんと持ってきたよ'):return '我带'+obj+'了'
        if s in ('持ってない','持ってきてない','持って来てない','忘れた','忘れちゃった'):
            return ('我忘带' if s.startswith('忘') else '我没带')+obj+('了' if s.startswith('忘') else '')
    if p in ('このままで大丈夫','これで大丈夫','痛い','痛くない','痛かった','痛くなかった','大丈夫','苦しくない'):
        if s in ('ちょっとだけ痛い','少し痛い','ちょっと痛い'):return '有点疼'
        if s in ('全然痛くない','ううん痛くない','平気痛くない'):return '一点也不疼' if s.startswith('全然') else '不疼'
        if s in ('もう平気','うん平気','うんもう大丈夫','うんもう平気'):return '现在没事了' if 'もう' in s else '嗯，没事'
    if p in ('どこが痛い','どこが痛いの','どこが痛む','どこが痛むの'):
        return {'ここ':'这里疼','ここだよ':'这里疼','ここだけ':'只有这里疼','そこ':'那里疼','そこじゃない':'不是那里'}.get(s)

def colloquial(line,speech=False):
    s=_clause(line)
    if not s:return
    q=s.endswith('?')
    s=s.removesuffix('?')
    if q:
        m=re.fullmatch(r'(さっきの話|昨日の話|この話|あの話|このこと|そのこと|私のこと|二人のこと)(?:を|は)?(誰か|だれか|他の人|ほかの人)に(?:言|い)った(?:の)?',s)
        if m:
            topic={'さっきの話':'刚才的事','昨日の話':'昨天的事','この話':'这件事','あの話':'那件事','このこと':'这件事','そのこと':'那件事','私のこと':'我的事','二人のこと':'两个人的事'}[m[1]]
            return topic+'，你跟别人说了吗？'
        offer=re.fullmatch(r'(?:ねえ|もう|今)?(キスして|抱きしめて|触って|続けて|そばにいて|手を握って)(?:も)?いい(?:の|かな|ですか)?',s)
        if offer:
            action={'キスして':'吻你','抱きしめて':'抱紧你','触って':'碰你','続けて':'继续','そばにいて':'陪着你','手を握って':'握住你的手'}[offer[1]]
            return '可以'+action+'吗？'
        if s in ('どこが痛い','どこが痛いの','どこが痛むの'):return '哪里疼？'
        if s in ('このままで大丈夫','これで大丈夫'):return '这样可以吗？'
        m=re.fullmatch(r'(コンドーム|避妊薬)(?:は|を)?持って(?:き|来)た(?:の)?',s)
        if m:return '带'+_OBJECTS[m[1]]+'了吗？'
    # Only written, explicit roles and vocatives. Never infer identity from
    # acoustic pitch, and never bind a speaker across turns.
    m=re.fullmatch(r'(私|わたし|僕|ぼく|俺)が(やめる|止める|つける|付ける|着ける|脱ぐ|言う|決める|する|やる)(よ|ね|から|からね|からさ)?',s)
    if m and not q:
        action={'やめる':'我会停下','止める':'我会停下','脱ぐ':'我自己脱','言う':'我来说','決める':'我来决定','する':'我来','やる':'我来'}.get(m[2])
        if action:return action+('吧' if m[3]=='ね' else '')
    m=re.fullmatch(r'(?:私|僕|俺)が(コンドーム|ゴム)を?(?:つけ|付け|着け)る(?:よ|から|ね)?',s)
    if m and not q:return '我来戴套'
    m=re.fullmatch(r'(先輩|先生|あなた|君)(?:お願い)?(ちょっと待って|待って|待ってください|やめて|やめてください|無理しないで|大丈夫|痛くない|痛い)',s)
    if m:
        who={'先輩':'前辈，','先生':'老师，','あなた':'','君':''}[m[1]]
        if m[2] in ('大丈夫','痛くない','痛い'):
            if q:return who+{'大丈夫':'没事吧？','痛くない':'疼不疼？','痛い':'疼吗？'}[m[2]]
            return
        if not q:return who+{'ちょっと待って':'等一下','待って':'等一下','待ってください':'请等一下','やめて':'停下','やめてください':'请停下','無理しないで':'别勉强自己'}[m[2]]
    m=re.fullmatch(r'(?:ねえ|お願い)?(もうちょっと|もう少し|もっと)?(ゆっくり|優しく|やさしく|そっと|弱く)(?:して)?(くれる|もらえる|くれない|ほしい|欲しい|ください|ね|よ)?',s)
    if m:
        act=('再' if m[1] else '')+_PACE[m[2]]
        if q or m[3] in ('くれる','もらえる','くれない'):return '能'+act+'吗？'
        return ('请' if m[3]=='ください' else '')+act
    if q:return
    m=re.fullmatch(r'(ごめんなさい|ごめんね|ごめん|すみません)(?:うっかり)?(忘れた|忘れちゃった|忘れてた|忘れてしまった|持ってくるのを忘れた|持ってこなかった)(?:よ|んだ|の)?',s)
    if m:return '对不起，'+{'持ってくるのを忘れた':'我忘带了','持ってこなかった':'我没带'}.get(m[2],'我忘了')
    m=re.fullmatch(r'(今は|今日は|今夜は)?(?:まだ)?(脱ぎ|キスし|触られ|抱かれ|続け|会い)たくない(んだ|の|よ|から|です)?',s)
    if m and m[3]!='から':
        when={None:'','今は':'现在','今日は':'今天','今夜は':'今晚'}[m[1]]
        action={'脱ぎ':'脱','キスし':'接吻','触られ':'让人碰我','抱かれ':'被抱','続け':'继续','会い':'见面'}[m[2]]
        return '我'+when+('还' if 'まだ' in s else '')+'不想'+action
    m=re.fullmatch(r'(?:それ以上|もう)(触らないで|さわらないで|近づかないで|しないで|聞かないで)(?:よ|ね|ください)?',s)
    if m:return '别再'+{'触らないで':'碰我','さわらないで':'碰我','近づかないで':'靠近','しないで':'这样','聞かないで':'问了'}[m[1]]+('' if '聞' in s else '了')
    m=re.fullmatch(r'(?:ちょっと|少し)?(待って|やめて|離して|止めて|やめないで)(?:ってば|って言ってるでしょ|って言ってるの|って言ったよね)',s)
    if m:return '我说'+{'待って':'等一下','やめて':'停下','離して':'放开我','止めて':'停下','やめないで':'别停'}[m[1]]
    if re.fullmatch(r'痛くないからって続けて(?:も)?(?:いい|良い)とは(?:言|い)って(?:い)?ない(?:よ|から)?',s):
        return '我说不疼，可没说可以继续'
    if re.fullmatch(r'やめてって(?:言|い)ったのにどうして',s):return '我都说停了，怎么还不停？'
    if re.fullmatch(r'抱きしめるだけでいいからそばにいて(?:よ|ね)?',s):return '陪在我身边，抱着我就好'

def polish(zh):
    """Shorten fillers at sentence boundaries only. Preserve polarity and punctuation."""
    if not zh or any(c in zh for c in '“”「」"\n'):return zh
    zh=re.sub('^(?:请稍等一下|请稍微等一下)(?=[，。！？!?,]|$)','请等一下',zh)
    zh=re.sub('^请不要(?=触碰|碰|离开|再|这样|动|紧张|害怕|着急|勉强|出声|停下)','请别',zh)
    zh=re.sub('^(?:有过感受到|有没有感受过)(?:性)?高潮(?:的经历吗|吗)?[？?]$','体验过高潮吗？',zh)
    zh=re.sub('^你可以先(去|走)也可以([啊呀呢]?)$','你可以先走',zh)
    zh=re.sub('^(?:我)?现在还没有做好心理准备([啊呀呢]?)$',r'我还没做好心理准备\1',zh)
    return zh
