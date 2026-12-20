"""Built-in Japanese dialogue constructions. Never use an earlier translation.
A match must consume the whole utterance. A quote, split turn or extra clause
outside the supported grammar belongs to the existing translator.
"""
import re
from contextual import clean

# The Japanese verbal stem determines the action, the ending determines the
# speaker's intention. Do not turn a negated quotation into an imperative.
_ACTION = {'キスし':'接吻', 'セックスし':'做爱', '避妊し':'避孕',
           '一緒に寝':'一起睡'}
_NOUN = {'キス':'接吻', 'セックス':'做爱', '性交渉':'发生性关系',
         '性行為':'发生性关系', 'ハグ':'拥抱'}
_ONLY = {'キス':'接吻', 'ハグ':'抱一抱', '一緒に寝る':'一起睡觉',
         '抱き合う':'抱一抱','手をつなぐ':'牵手','手を繋ぐ':'牵手'}
_TIME = {'':'','今日は':'今天','今夜は':'今晚','今は':'现在','今回は':'这次'}
_IF = {'嫌なら':'不愿意','いやなら':'不愿意','嫌だったら':'不愿意','いやだったら':'不愿意',
       '嫌ならば':'不愿意','痛かったら':'疼','痛いなら':'疼','怖かったら':'害怕',
       '怖いなら':'害怕','苦しかったら':'难受','つらかったら':'难受','辛かったら':'难受'}
_PROMISE = {'やめる':'停下','やめます':'停下','止める':'停下','やめるから':'停下',
            'やめるからね':'停下','やめるよ':'停下','やめるね':'停下',
            'やめよう':'停下来吧','やめようね':'停下来吧'}
_SAY = {'言って':'告诉我','言ってね':'告诉我','言ってください':'告诉我','教えて':'告诉我','教えてね':'告诉我'}
_ADVERB = {'':'','すぐ':'马上','すぐに':'马上','いつでも':'随时','ちゃんと':'一定要','遠慮なく':'尽管'}
_OBJECT = {'コンドーム':'避孕套','ゴム':'避孕套'}
_PROTECT = {'避妊しない':'不避孕'}
for obj in _OBJECT:
    for verb in ('つけない','着けない','付けない','使わない'):
        for particle in ('','を'):
            _PROTECT[obj+particle+verb]='不戴避孕套' if verb!='使わない' else '不用避孕套'
_APODOSIS = {'やめよう':'算了吧','やめておこう':'算了吧','やめとこう':'算了吧',
             'したくない':'我不想做','しない':'不做了','無理':'我不行','嫌だ':'我不愿意'}
_QUOTE = {'って言った覚えはない':'我不记得说过','と言った覚えはない':'我不记得说过',
          'って言ってない':'我没说过','なんて言ってない':'我没说过','とは言ってない':'我没说过',
          'って言ったわけじゃない':'我没说过','とは言っていない':'我没说过'}
_END = r'(?:よ|ね|んだ|んだよ|んです|のよ)?'
def _split(s,values):
    for prefix in sorted(values,key=len,reverse=True):
        if prefix and s.startswith(prefix):
            return values[prefix],s[len(prefix):]
    return '',s

def _limits(s,terms):
    # Stay literal when the speaker specifies a limit. The condition must
    # be complete and the consequence explicit.
    when,body=_split(s,_TIME)
    act,rest=_split(body,_ONLY)
    if act:
        if re.fullmatch(r'だけにし(?:よう|ましょう|ようね)',rest):
            return when+('我们就只睡觉吧' if act=='一起睡觉' else '就只'+act+'吧')
        if re.fullmatch('だけにしたい'+_END,rest):return '我'+when+'只想'+act
    if re.fullmatch('抱きしめて(?:ほしい|欲しい)だけ(?:なの|なんだ|です|だよ|よ)?',body):
        return '我'+when+'只想让你抱抱我'
    # Requests for a slower pace do not assert a refusal.
    m=re.fullmatch(r'(前戯|キス)(?:は|を)?(?:そんなに)?急がないで(?:ほしい|欲しい|ください)?(?:よ|ね)?',body)
    if m:return when+('前戏' if m[1]=='前戯' else '接吻')+'时'+('请' if 'ください' in body else '')+'别那么急'
    if body.startswith('ゴム') and ('ゴム','避孕套') not in terms:return
    protection,rest=_split(body,_PROTECT)
    if protection and rest.startswith(('なら','んだったら')):
        rest=rest.removeprefix('なら') if rest.startswith('なら') else rest.removeprefix('んだったら')
        later,outcome=_split(rest,_TIME)
        if outcome in _APODOSIS and not (when and later):
            join='就' if outcome.startswith('やめ') else ''
            return when+protection+'的话，'+later+join+_APODOSIS[outcome]
    obj,rest=_split(body,_OBJECT)
    if obj and re.fullmatch('を?(?:外さ|はずさ|取ら|とら)ないで(?:ください|ね|よ)?',rest):
        return when+('请' if 'ください' in rest else '')+'别摘下'+obj
    # Only the explicit product can identify a tear or a slip. An isolated
    # rubber, a question and a negative all need the model.
    m=re.fullmatch(r'(途中で|途中に)?コンドーム(が|は)?(破れた|やぶれた|外れた|はずれた)(みたい|らしい|かも|かもしれない)?(?:だよ|だ|です|よ)?',body)
    if m:
        event='破了' if m[3] in ('破れた','やぶれた') else '脱落了'
        uncertainty={None:'','みたい':'好像','らしい':'好像','かも':'可能','かもしれない':'可能'}[m[4]]
        return when+'避孕套'+uncertainty+('中途' if m[1] else '')+event

def _condition(s):
    feeling,tail=_split(s,_IF)
    if not feeling:return
    adv,pred=_split(tail,_ADVERB)
    if pred in _PROMISE and adv in ('','马上'):
        if pred.startswith('やめよう'):return '要是'+feeling+'，我们就'+adv+'停下来吧'
        return '要是'+feeling+'，我'+('就' if not adv else adv)+'停下'
    if pred in _SAY:
        return '要是'+feeling+'，'+('请' if pred.endswith('ください') else '')+adv+_SAY[pred]

def _scope(s,question):
    when,body=_split(s,_TIME)
    action,end=_split(body,_ACTION)
    if not action:return
    for jp,zh in [('たくない','不想'),('たい','想')]:
        if not end.startswith(jp):continue
        rest=end[len(jp):]
        if not question and re.fullmatch(_END,rest):
            return '我'+when+zh+action
        if not question and rest in _QUOTE:return _QUOTE[rest]+when+zh+action
        if not question and re.fullmatch('わけ(?:じゃ|では)ない'+_END,rest):
            return '我'+when+('也不是' if zh=='不想' else '并不是')+zh+action
        if question and rest in ('','の','んですか','ですか'):
            return '你'+when+zh+action+'吗？'

# Only the complete object + predicate + response can disambiguate a
# misheard 立っ. A statement about standing or a direction of movement
# is not a refusal. Never apply the acoustic alternative to text tracks.
_I = ('私が','わたしが','僕が','ぼくが','俺が','あたしが')
_EMOTION = {'怒ってる':'生气','怒っている':'生气','不機嫌な':'不高兴','すねてる':'闹别扭',
            'がっかりした':'失望','悲しい':'难过','傷ついた':'受伤'}
_REQUEST = {'怒ら':'生气','責め':'怪我','嫌いになら':'讨厌我','無理強いし':'强迫我'}
def _refusal(s,question,speech):
    if not question:
        m=re.fullmatch(r'断られても(気まずくなら|落ち込ま|怒ら|自分を責め|しつこくし)ないで(ください|ね|よ)?',s)
        if m:
            verb={'気まずくなら':'觉得尴尬','落ち込ま':'灰心','怒ら':'生气','自分を責め':'自责','しつこくし':'纠缠对方'}[m[1]]
            return '就算被拒绝，也'+('请' if m[2]=='ください' else '')+'别'+verb
        if re.fullmatch('断っても(?:いい|大丈夫)(?:んだ|んです)?'+_END,s):
            return '你可以拒绝的'
        m=re.fullmatch(r'断られた(?:からって|からといって|からといっても)(責め|攻め|怒ら|しつこくし)ないで(ください|ね|よ)?',s)
        if m and (m[1]!='攻め' or speech):
            action={'責め':'怪对方','攻め':'怪对方','怒ら':'生气','しつこくし':'纠缠对方'}[m[1]]
            return '被拒绝了也'+('请' if m[2]=='ください' else '')+'别'+action
    subject=next((x for x in _I if s.startswith(x)),'')
    obj,rest=_split(s[len(subject):],_NOUN)
    if not obj:return
    marked=rest.startswith('を')
    if marked:rest=rest[1:]
    if speech and marked and rest.startswith('立っ'):rest='断'+rest[1:]
    if not rest.startswith('断'):return
    if question or (speech and rest.endswith('の')):
        if subject and rest.startswith('断ったから'):
            tail=rest[len('断ったから'):].removesuffix('の')
            if tail in _EMOTION:return '你是因为我拒绝'+obj+'才'+_EMOTION[tail]+'的吗？'
        return
    if not subject and re.fullmatch('断ってもいい(?:んだ|んです)?'+_END,rest):
        return '你可以拒绝'+obj
    if re.fullmatch('断るつもり(?:は|じゃ|では|も)?なかった'+_END,rest):
        return '我本来没打算拒绝'+obj
    if not rest.startswith('断っても'):return
    after=rest[len('断っても'):]
    after=re.sub('^(?:私|僕|俺|わたし)を(?=責め|嫌いになら)','',after)
    for verb,zh in _REQUEST.items():
        if re.fullmatch(verb+'ないで(?:ください|ね|よ)?',after):
            return '就算我拒绝'+obj+'，也'+('请' if 'ください' in after else '')+'别'+zh

def _boundaries(s,question):
    # A quotation/objection and a direct request carry different meanings.
    if question:
        m=re.fullmatch(r'(やめて|止めて|続けて|待って|キスして)(?:ほ|欲)しく(ない|ありません)(?:の|んですか|ですか)?',s)
        if m:return '你不想让我'+{'やめて':'停下来','止めて':'停下来','続けて':'继续','待って':'等一下','キスして':'吻你'}[m[1]]+'吗？'
        return
    m=re.fullmatch(r'(?:いや|嫌)じゃない(?:けど|んだけど|けれど)(まだ|少し|ちょっと|やっぱり)?(怖い|痛い|不安|恥ずかしい|こわい)(?:なの|なんだ|なんです)?'+_END,s)
    if m:
        tone={None:'','まだ':'还是','やっぱり':'还是','少し':'有点','ちょっと':'有点'}[m[1]]
        return '我不是不愿意，就是'+tone+{'怖い':'害怕','こわい':'害怕','痛い':'疼','不安':'不安','恥ずかしい':'难为情'}[m[2]]
    m=re.fullmatch(r'(やめて|やめないで|止めないで|触らないで|離して)(って|と)言ったわけ(?:では|じゃ)ない'+_END,s)
    if m:return '我没说让你'+{'やめて':'停下','やめないで':'别停','止めないで':'别停','触らないで':'别碰我','離して':'放开我'}[m[1]]
    m=re.fullmatch(r'(やめたく|止めたく|痛く|怖く|苦しく|つらく|嫌に)なったら(すぐに|いつでも|すぐ|ちゃんと)?(言って|教えて)(?:ね|よ|ください)?',s)
    if m:
        state={'やめたく':'想停','止めたく':'想停','痛く':'疼','怖く':'害怕','苦しく':'难受','つらく':'难受','嫌に':'不愿意'}[m[1]]
        return '要是'+state+'，'+_ADVERB[m[2] or '']+'告诉我'

def dialogue(line,terms=(),speech=False):
    if not line or len(line)>54:return
    if re.search(r'[「」『』"\n]',line):return
    s=clean(line)
    if re.search(r'[?!.][?!.]',s):return
    q=s.endswith('?')
    s=s.rstrip('。.!?')
    if not s or s.endswith(('、',',')):return
    if re.search(r'[。.!?…「」『』\n/]',s):return
    s=re.sub(r'[、, \u3000]','',s)
    special=_refusal(s,q,speech) or _boundaries(s,q) or _spoken_style(s,q,terms,speech)
    if special:return special
    if q:return _scope(s,True)
    return _limits(s,terms) or _scope(s,False) or _condition(s)

# Colloquial sentence endings. Match the whole request or question, never
# rewrite a mention inside a quotation, denial or longer clause.
def _spoken_style(s,q,terms,speech):
    s=re.sub('^(ねえ|ねぇ|ねー|あのね)','',s)
    # ASR often drops the final question mark. Recover it only for an
    # explicit request for confirmation or a complete question ending.
    m=re.fullmatch(r'(ちゃんと|きちんと)?(避妊|キス|セックス)し(てる|ている|た)(の|んですか|のですか)?',s)
    if m and (q or m[4] in ('んですか','のですか') or (speech and m[4]=='の' and m[1])):
        act={'避妊':'避孕','キス':'接吻','セックス':'做爱'}[m[2]]
        return ('有好好' if m[1] else '有')+act+'吗？'
    m=re.fullmatch(r'性欲が(強い|弱い)(?:ってこと|ということ)(?:なの|ですか)?',s)
    if m and q:return '你是说性欲'+('很强' if m[1]=='強い' else '很弱')+'吗？'
    m=re.fullmatch(r'(?:もう)?(少し|ちょっと)?(優しく|やさしく|ゆっくり|そっと|静かに)して(くれる|くれない|もらえる|ほしい|欲しい|ください|ね|よ)?',s)
    if m:
        action={'優しく':'温柔','やさしく':'温柔','ゆっくり':'慢','そっと':'轻','静かに':'安静'}[m[2]]
        verb=('再' if m[1] else '')+action+'一点'
        if q or m[3] in ('くれる','くれない','もらえる'):return '能'+verb+'吗？'
        return ('请' if m[3]=='ください' else '')+verb
    # A quoted reminder can omit the speaker. Keep the Chinese subject
    # implicit. In requests, てほしい reverses who performs the action.
    m=re.fullmatch(r'(やめて|待って|触らないで|さわらないで|離して|見ないで|やめないで)(?:って|と)(?:言|い)った(?:でしょ|でしょう|じゃん|よね)',s)
    if m:
        req={'やめて':'停下','待って':'等一下','触らないで':'别碰我','さわらないで':'别碰我','離して':'放开我','見ないで':'别看我','やめないで':'别停'}[m[1]]
        return '不是说过'+req+'吗？'
    if q:return
    m=re.fullmatch(r'(もっと|もう少し|もうちょっと)?(ゆっくり|やさしく|優しく|強く|そっと)?(キスして|抱きしめて|手を握って)(?:欲しい|ほしい)(?:な|の|んだ|よ)?',s)
    if m:
        tone={None:'','ゆっくり':'慢','やさしく':'温柔','優しく':'温柔','強く':'用力','そっと':'轻'}[m[2]]
        action={'キスして':'吻我','抱きしめて':'抱紧我','手を握って':'握住我的手'}[m[3]]
        if m[1] and not tone:return
        return '希望你'+action+'时'+('再' if m[1] else '')+tone+'一点' if tone else '我想让你'+action
    m=re.fullmatch(r'(?:もう|そろそろ)?(イ[クく]|イ[キき]そう|イ[ッっ]ちゃう)(?:よ|かも|んだ)?',s)
    if m and not s.endswith('かも'):return '我快到了'
    m=re.fullmatch(r'(?:そんなに|あまり|あんまり)(強く|速く|早く|激しく|きつく)しないで(ください|ね|よ)?',s)
    if m:return ('请' if m[2]=='ください' else '')+'别那么'+{'強く':'用力','速く':'快','早く':'快','激しく':'猛','きつく':'紧'}[m[1]]
    m=re.fullmatch(r'(ごめんね|ごめん|お願い)?(やっぱり|まだ|もう|今は)?(やめないで|止めないで|やめて|待って|触らないで|離して)(ください|ね|よ)?',s)
    if m:
        lead={None:'','ごめん':'对不起，','ごめんね':'对不起，','お願い':'拜托，'}[m[1]]
        when={None:'','やっぱり':'还是','まだ':'先','もう':'','今は':'现在'}[m[2]]
        if m[2]=='まだ' and m[3] not in ('やめないで','止めないで','触らないで'):return
        if m[2]=='もう' and m[3]!='やめて':return
        action={'やめないで':'别停','止めないで':'别停','やめて':'停下','待って':'等一下','触らないで':'别碰我','離して':'放开我'}[m[3]]
        return lead+('请' if m[4]=='ください' else '')+when+action+('吧' if m[2]=='やっぱり' else '')
    m=re.fullmatch(r'(?:まだ)?イ(?:ッ|っ)て(?:い)?ない(?:んだ|よ|の|です)?',s)
    if m:return '我'+('还' if s.startswith('まだ') else '')+'没到高潮'
    m=re.fullmatch(r'(ここ|そこ|あそこ)(?:は|を)?(触って|さわって|触れて)(?:ほしく|欲しく)ない(?:の|んだ|よ|です)?',s)
    if m:return '我不想让你碰'+('这里' if m[1]=='ここ' else '那里')
    m=re.fullmatch(r'(ちゃんと|きちんと|必ず|絶対に)?(ゴム|コンドーム)を?(?:つ|付|着)けて(ください|ね|よ)?',s)
    if m and (m[2]=='コンドーム' or m[1] or ('ゴム','避孕套') in terms):
        return ('请' if m[3]=='ください' else '')+('一定要' if m[1] in ('必ず','絶対に') else '')+('戴好套' if m[1] in ('ちゃんと','きちんと') else '戴套')
    m=re.fullmatch(r'(前戯|キス)(?:は|を)?(?:もう)?(少し|ちょっと)?(長く|短く)して(ください|ほしい|ね|よ)?',s)
    if m:return ('前戏' if m[1]=='前戯' else '接吻')+'时间再'+('长' if m[3]=='長く' else '短')+'一点'
