"""Scoped spoken Japanese inflection & case frames. No subtitles or speaker identities."""
import re
from listening import safe

_WHO={'僕':'我','ぼく':'我','俺':'我','オレ':'我','私':'我','あたし':'我','わし':'我','儂':'我','あなた':'你','君':'你','あんた':'你','おまえ':'你','お前':'你','彼女':'她','彼':'他','あの人':'那个人','この人':'这个人','自分':'自己','うち':'我','あいつ':'那家伙'}
_REL={'夫':'丈夫','旦那':'老公','主人':'丈夫','妻':'妻子','奥さん':'太太','嫁':'老婆','女房':'老婆','彼氏':'男朋友','恋人':'恋人','姉':'姐姐','兄':'哥哥','父':'父亲','母':'母亲','弟':'弟弟','妹':'妹妹','友達':'朋友','親友':'好友','上司':'上司','社長':'社长','先輩':'前辈'}
_P='(?:'+'|'.join(sorted(_WHO,key=len,reverse=True))+')'
_R='(?:'+'|'.join(sorted(_REL,key=len,reverse=True))+')'
_PERSON='(?:(?:'+_P+'の)?'+_R+'|'+_P+')'
# grammatical forms with different recipients; no generic subject replacement
_TE={'抱きしめて':'抱住','抱いて':'抱','助けて':'帮','守って':'保护','かばって':'袒护','庇って':'袒护','慰めて':'安慰','支えて':'支持','手伝って':'帮','キスして':'亲','許して':'原谅','触って':'摸','触れて':'碰','愛して':'爱','信じて':'相信','見て':'看','待って':'等','撫でて':'抚摸','なでて':'抚摸','満足させて':'满足','喜ばせて':'让{}开心','励まして':'鼓励','離して':'放开','連れて行って':'带{}走'}
_PASS={'抱きしめられた':'抱住了','抱かれた':'抱了','助けられた':'帮了','守られた':'保护了','触られた':'摸了','キスされた':'亲了','慰められた':'安慰了','見られた':'看见了','知られた':'发现了'}
_A={'言わ':'说','伝え':'告诉','話さ':'说','助け':'帮','守ら':'保护','支え':'支持','励まさ':'鼓励','かばわ':'袒护','庇わ':'袒护','会わ':'见','避妊し':'避孕','我慢し':'忍住','頑張ら':'努力','がんばら':'努力','やめ':'停下来','止め':'停下来','謝ら':'道歉','帰ら':'回去','行か':'去','来':'来','し':'做','隠さ':'藏好','逃げ':'逃走','離れ':'离开','黙ら':'闭嘴','離さ':'松开','待た':'等','確認し':'确认','外さ':'取下','教え':'告诉','見せ':'给人看','抱きしめ':'抱住','抱か':'抱','触ら':'碰','触れ':'碰','信じ':'相信','許さ':'原谅','見':'看','怒ら':'生气','動か':'动','泣か':'哭','押さえ':'按住','急が':'赶快','愛さ':'爱','休ま':'休息','入れ':'放进去','入ら':'进去','忘れ':'忘记','無理し':'勉强自己','続け':'继续','我慢でき':'忍住','誘わ':'邀请','抜か':'拔出来','出さ':'拿出来','連絡し':'联系','戻ら':'回去'}
def alt(d):return '(?:'+'|'.join(sorted(d,key=len,reverse=True))+')'
def person(x):
    if not x:return ''
    if 'の' in x and x not in _WHO:
        a,_,b=x.rpartition('の')
        if a in _WHO and b in _REL:return _WHO[a]+'的'+_REL[b]
    return _WHO.get(x,_REL.get(x,''))
def act(v,obj):
    return v.format(obj) if '{}' in v else v+obj
_END=r'(?:のよ|のに|です|なの|んだ|わよ|よ|な|ね|の|わ|ぞ|から|けれど|けど|んだけど)?'
def _case(s,prev):
    m=re.fullmatch(r'(?:('+_PERSON+r')[はが])?(?:('+_PERSON+r')(を|に))?('+alt(_TE)+r')(くれた|くれてる|くれました|くれなかった|くれないかな|くれませんか|くれる|もらった|もらえなかった|あげた|あげる|やる|ほしい|欲しい|ほしくない|欲しくない|くれ|ください)?('+_END+')',s)
    if m:
        subj,obj,part,stem,side,tail=m.groups()
        a,b,v=person(subj),person(obj),_TE[stem]
        # に with e.g. もらった indicates the giver. を always stays the object.
        if part=='に' and stem not in ('触れて','キスして') and side not in ('もらった','もらえなかった','ほしい','欲しい','ほしくない','欲しくない'):return
        if side in ('くれた','くれなかった','くれてる','くれました') and (a or b):
            if a=='我' or part=='に' and b not in ('我','你'):return
            result=a+('没' if side=='くれなかった' else '在' if side=='くれてる' else '')+act(v,b or '我')
            if side in ('くれた','くれました') and '{}' not in v:result=a+v+'了'+(b or '我')
            return ('虽然' if 'け' in tail else '')+result+('，可是……' if tail=='のに' else '')
        if side in ('もらった','もらえなかった') and part=='に' and b and a in ('我',''):
            return (b+v+'了我' if side=='もらった' else '没能让'+b+act(v,'我')) if '{}' not in v else None
        if side in ('ほしい','欲しい','ほしくない','欲しくない') and a in ('我',''):
            if part=='に' and b=='我':return
            return '我'+('不' if 'ない' in side else '')+'想让'+(b if part=='に' else '你')+act(v,b if part=='を' else '我')
        if side in ('あげる','やる','あげた') and a in ('','我') and b!='我':
            if side=='あげた':return '我'+v+'了'+b if b and '{}' not in v else None
            if b or stem in ('抱きしめて','抱いて','触って','キスして','撫でて','慰めて','満足させて'):
                return '我来'+act(v,b or '你')+'吧'
        if side in ('くれないかな','くれませんか','くれる') and (not a or a=='你') and tail in ('','の') and (part!='に' or b=='我'):
            return '能'+act(v,b or '我')+'吗？'
        if side in ('くれ','ください') and a in ('','你') and b!='你':
            return ('请' if side=='ください' else '')+act(v,b or '我')
        if not side and a=='你' and b=='我':return '你'+act(v,'我')+'吧'
    m=re.fullmatch(r'(?:('+_PERSON+r')[はが])?(?:('+_PERSON+r')に)?('+alt(_PASS)+r')'+_END,s)
    if m:
        who=person(m[1]);by=person(m[2])
        if not by and not who:
            prevcase=re.fullmatch('('+_PERSON+')に',prev)
            if prevcase:by=person(prevcase[1])
        if by and by!=who:return by+_PASS[m[3]]+(who or '我')
    m=re.fullmatch(r'('+_PERSON+r')[はが]('+_PERSON+r')を(抱きしめる|守る|愛してる|助ける|支える|信じる|抱く)'+_END,s)
    if m:return person(m[1])+{'抱きしめる':'会抱住','守る':'会保护','愛してる':'爱','助ける':'会帮','支える':'会支持','信じる':'相信','抱く':'会抱'}[m[3]]+person(m[2])

_REQ=r'(?:ないと(?:いけない|いけません|だめ|ダメ|駄目|ならない)?|なくては(?:いけない|ならない|だめ|ダメ)?|なきゃ(?:いけない|だめ|ダメ)?|なくちゃ(?:いけない|だめ|ダメ)?|なければ(?:いけない|ならない|なりません))'
_OBL=re.compile(r'('+alt(_A)+r')('+_REQ+r')(?:なあ?|ね|よ|の|わ|んだ|のよ|んです|から)?$')
def _modal(s,prev):
    m=re.fullmatch(r'(?:やっぱり|やはり)?('+_PERSON+r')(?:じゃ|で)ないと(?:だめ|ダメ|駄目|いけない)?(?:な|よ|なの|ね|んだ)?',s)
    if m:return '非'+person(m[1])+'不可'
    m=re.fullmatch(r'(?:もう|そんなに|そこまで)?('+alt(_A)+r')(?:なくて(?:も)?いい|なくたっていい|なくても大丈夫|なくて大丈夫)(?:よ|わ|んだ|から)?',s)
    if m and m[1] not in ('出さ','抜か','入れ','見せ','我慢でき','し'):return '不用'+_A[m[1]]
    m=re.fullmatch(r'(?:別に|決して|べつに)?(嫌な|嫌いな|嫌いだという|好きじゃない|したくない|気持ちよくない|痛くない|できない|知らない|愛してない)わけ(?:じゃ|では)ない(?:よ|の|んだ|けど|のよ)?',s)
    if m:return '我并不是'+{'嫌な':'不愿意','嫌いな':'讨厌','嫌いだという':'讨厌','好きじゃない':'不喜欢','したくない':'不想做','気持ちよくない':'不舒服','痛くない':'不疼','できない':'做不到','知らない':'不知道','愛してない':'不爱'}[m[1]]
    m=_OBL.search(s)
    if not m or m[1] in ('我慢でき','出さ','抜か','入れ','見せ','し'):return
    pre=s[:m.start()]
    # Mark a restated object as a pause. Avoid swallowing an explicit new speaker.
    obj=re.fullmatch(r'(でも|だけど|だから|じゃあ)?(?:([^、。]{1,8}の)?('+_P+r')[がは])?(?:今|もう|ちゃんと|必ず|早く|絶対に|先に|すぐに?|しっかり)?(?:('+_PERSON+r')(を|に))?',pre)
    if not obj:return
    conj,qual,subject,target,case=obj.groups()
    if qual and not re.fullmatch('(?:年上|年下|大人|先輩|後輩|夫|妻|母親|父親|上司|年長者)の',qual):return
    who=person(subject)
    if qual:
        role=qual[:-1]
        modify={'年上':'年纪更大','年下':'年纪更小','大人':'成年人','年長者':'年长者'}.get(role,person(role) or role)
        who=((who or '我')+'年纪更大，' if role=='年上' else '作为'+modify+'，'+(who or '我'))
    if target and not person(target):return
    adv='先' if '先に' in pre else '马上' if 'すぐ' in pre else '赶紧' if '早く' in pre else '好好' if 'ちゃんと' in pre or 'しっかり' in pre else ''
    action=_A[m[1]]
    if case=='に':
        if m[1] in ('話さ','言わ','伝え','教え'):action='告诉'+person(target)
        elif m[1]=='会わ':action='见'+person(target)
        else:return
    elif target:action+=person(target)
    return {'でも':'不过','だけど':'但是','だから':'所以','じゃあ':'那'}.get(conj,'')+who+'得'+adv+action

def _private(s,prev):
    # Speech-specific short turns. Do not recover a name or a response from a moan.
    m=re.fullmatch(r'(?:このことは|それは|今のことは)?('+_PERSON+r')に(?:は|も)?(?:絶対に?)?(内緒|秘密|言わないで|教えないで|話さないで|黙ってて|言うな)(?:だよ|よ|ね|にして|にしてね|ください|ほしい|くれ)?',s)
    if m:
        to=person(m[1])
        if m[1]=='奥さん':to='你太太'
        return ('千万' if '絶対' in s else '')+'别告诉'+to
    m=re.fullmatch(r'(?:(こんな|そんな|あんな|この|その|あの)?(顔|姿|格好|ところ|所|写真|動画|体|身体|表情)(?:を|は)?)?('+_PERSON+r')に(?:は|も)?(見せられない|見せたくない|見せないで|見られたくない)(?:わよ|よ|わ|から|の|んだ|です)?',s)
    if m:
        to=person(m[3])
        lead={'見せられない':'不能让','見せたくない':'不想让','見せないで':'别让','見られたくない':'不想被'}[m[4]]
        what={'顔':'表情','表情':'表情','格好':'样子','姿':'样子','所':'一幕','ところ':'一幕','写真':'照片','動画':'视频','体':'身体','身体':'身体'}.get(m[2],'')
        how={'こんな':'这种','そんな':'那种','あんな':'那种','この':'这','その':'那','あの':'那'}.get(m[1],'')
        return how+what+lead+to+'看到'
    if re.fullmatch(r'(?:まだ|今は|絶対に?)?(?:中に|中で)?出さないで(?:ね|よ|ください)?',s) and (re.search('中[にで]',s) or re.search('避妊|挿入|セックス|気持ちいい|射精|コンドーム|膣内',prev)) and not re.search('仕事|宿題|手紙|提出|料理|部屋|荷物|会議|発表|車|料理|学校|鞄|バッグ|書類|財布',prev):
        return ('先' if 'まだ' in s or '今' in s else '千万' if '絶対' in s else '')+'别'+('射在里面' if '中' in s else '射')
    if re.fullmatch(r'中に出して(?:も)?いい(?:なんて|と|って)言って(?:い)?ない(?:よ|わ)?',s):return '我可没说可以射在里面'
    if re.fullmatch('(?:おしり|お尻|尻)の(?:穴|あな)',s):return '后庭'
    if re.fullmatch('(?:まだ|もう)?(?:行|い|イ)けない(?:よ|の|わ|から)?',s) and re.search(r'(?:(?:人|男|女|あなた|お前|君|彼|夫)(?:の)?じゃないと|満足できない|満たされない|絶頂|射精|気持ちいい)',prev) and not re.search('旅行|会社|同行|仕事|交通|学校|病院|店|道|駅|ホテル|出かけ|出張|間に合|買い物|予約|明日|予定|一緒に行|旅行',prev):
        return ('因为' if s.endswith('から') else '')+('还' if s.startswith('まだ') else '')+'没法达到高潮'
    if re.fullmatch('(?:もう)?(?:だめ|ダメ|駄目)(?:よ|だよ|だ)?(?:私の|僕の|俺の)?(?:体|身体|からだ)が',s):
        return '不行，我的身体……'
    if re.fullmatch(r'(?:そば|傍)にい'+_REQ+'(?:ね|よ|な)?',s):return '得陪在身边'
    if re.fullmatch(r'(?:ちゃんと|ずっと)?黙ってないと(?:バレ|ばれ|知られ|見つか)る(?:よ|ぞ)?',s):return '不保密就会被发现的'
    if re.fullmatch(r'(?:ここ|そこ)で(?:やめ|止め)'+_REQ+'(?:ね|よ|な)?',s):return '现在得停下了'
    if re.fullmatch('(?:もう|まだ)?(?:待って|ちょっと待って)(?:だめ|ダメ|駄目)(?:だよ|よ)?',s):return '等一下，不行'
    if re.fullmatch(r'よくしてくれた(?:の|よ|わ|んだ)?',s):return '对我很好'
    if re.fullmatch('(?:あなた|君|彼|彼女)じゃなくてもいい(?:よ|の)?',s):
        m=re.search('(あなた|君|彼女|彼)じゃ',s)
        return '不一定非得是'+person(m[1])


def direct(line,prev):
    if re.fullmatch("待って！(?:やめて|止めて|放して|離して)",line):return _limits(line,prev)
    if not safe(line) or len(line)>65 or re.search(r'[？！!?、。…<>｜]|(?:らしい|だろう|かもしれ|って言|んじゃない|わけには|としたら|と思う|と決め|なきゃよかった|だったら)',line):return
    s=line.strip()
    return _modal(s,prev) or _private(s,prev) or _limits(s,prev) or _case(s,prev)
def prepare(s,prev):
    if not safe(s) or re.search(r'[<>｜]',s):return s
    # Separate topic/beneficiary and finite clauses, keep unfinished turns open.
    s=re.sub(r'^(奥さん|ご主人|旦那さん)(?=に.{1,30}(?:てもらう|てもらえ|てほしい).*(?:どう|ですか|かな))',r'あなたの\1',s)
    s=re.sub(r'(?:^|(?<=、))((?:今から|これから|今度は)?[^。、]{0,8}(?:あなた|君|お前|あいつ|彼女|僕|私|おまえ)を)([^。、]{1,25}しか(?:考え|見|信じ|愛せ|感じ)られ)ん(人|男|女)$',r'\1、\2ない\3に変えて……',s)
    s=re.sub(r'((?:社長|上司|男|女|人|相手|経営者|先輩|先生)(?:らしい|だ|なんだ)?けど)(私|僕|俺)は苦手だ$', r'\1、\2はあの人が苦手だ',s)
    s=re.sub(r'((?:まだ|今は)?(?:待って|やめて|止めて))(?=やめて|よして|止めて|放して|離して|もう|無理)',r'\1！',s)
    s=re.sub(r'^((?:もう|まだ)?(?:行けない|できない|嫌だ|ダメ|だめ|やめて|無理|痛い|苦しい)(?:よ|の|だ|です)?)(?=それ|そっち|でも|どうして|どうする|なんで|どこ|誰|やめて|待って)',r'\1。',s)
    # Self correction, only when both objects have the same grammatical slot.
    s=re.sub(r'(?:この人|あの人|その人)を(?=(?:'+_R+r')を)', '',s)
    s=re.sub('おしりのあな(?=を|が|に|の|は|も|だ|$)','お尻の穴',s)
    if re.search('やめて|やめろ|恥ずかしい|動けない|脚|足を|腰を|縛|四つん|ポーズ|股',s) and not re.search('服|着る|着て|衣装|下着|制服|ドレス|着替|コスプレ|スーツ|おしゃれ',s+prev):
        s=re.sub(r'((?:こんな|そんな|この|その|あんな))格好',r'\1姿勢',s)
    s=re.sub(r'(?<=けど)(?=(?:あの|その|この|私|君|俺|あなた|僕|お前))','、',s)
    s=re.sub(r'(?:^|(?<=、))((?:この|あの|その|他の|ほかの)?(?:男|女|人|相手|彼|彼女|夫|妻)の)じゃないと(私|俺|僕)?$',lambda m:m[1]+'でなければ、'+(m[2]+'は' if m[2] else '')+'……',s)
    s=re.sub(r'(?:ちょ|ちょっ)(?=何|待って|だめ|ダメ|やめて)','ちょっと、',s)
    return s

def fallback(line):
    if not safe(line) or re.search('言う|言わ|言っ|ない|なく|ぬ|なら|けど|って言|意味|ごめんだ|知ら|でき|必要|かも|なんて|なぜ|どうして|ほしい|なさいよね|嫌|[？?<>｜]',line):return ''
    # When a proper name or a stammer made generation fail, salvage only
    # a complete audible act. Never reconstruct the name from prior turns.
    m=re.fullmatch(r'[ぁ-んァ-ヺー一-鿿]{0,6}(ごめんなさい|ごめんね|ごめん|すみません|申し訳ありません|ありがとう|やめてください|助けてください|待ってください|お願いします)[。！!]*',line)
    if m:
        return {'ありがとう':'谢谢','やめてください':'请停下','助けてください':'请救救我','待ってください':'请等一下','お願いします':'拜托了'}.get(m[1],'对不起')
    return ''

def _limits(s,prev):
    # Distinguish stopping, asking someone not to stop and refusing a specific action.
    if re.fullmatch('(?:ああ|ねえ|お願い)?(?:ちょっと)?待って(?:！|、)?(?:やめて|止めて|放して|離して)(?:よ|ください)?',s):
        return '等一下，'+('放开我' if re.search('離して|放して',s) else '停下')
    if re.fullmatch('(?:もう|ちょっと)?(?:欲しがら|ほしがら)ないで(?:よ|ください|くれ)?',s):return '别再要了' if 'もう' in s else '别想要了'
    m=re.fullmatch(r'(もう|まだ|絶対に|決して|お願い|頼むから|そんなに|今は)?(やめ|やめさせ|放さ|離さ|動か|触ら|触れ|見|聞か|言わ|怒ら|泣か|急が|無理し|忘れ|笑わ|行か|来|帰ら|続け|諦め|がまんし|我慢し|嫌いになら|勘違いし)ないで(?:ほしい|欲しい|くれ|ください|下さい|よ|ね|ほしいの)?',s)
    if m:
        action={'やめ':'停','やめさせ':'让我停下','放さ':'放开','離さ':'松手','動か':'动','触ら':'碰','触れ':'碰','見':'看','聞か':'问','言わ':'说','怒ら':'生气','泣か':'哭','急が':'着急','無理し':'勉强自己','忘れ':'忘了','笑わ':'笑','行か':'走','来':'过来','帰ら':'回去','続け':'继续','諦め':'放弃','がまんし':'忍着','我慢し':'忍着','嫌いになら':'讨厌我','勘違いし':'误会'}[m[2]]
        if m[2]=='聞か' and re.search('音楽|聞いて|音声|ラジオ|歌',prev):return
        if m[2]=='やめ' and not m[1]:return # retain adjacent-turn policy
        return {'もう':'别再','まだ':'先别','絶対に':'千万别','決して':'千万别','お願い':'求你别','頼むから':'求你别','そんなに':'别那么','今は':'现在别'}.get(m[1],'请别' if 'ください' in s else '别')+action+('了' if m[1]=='もう' else '')
    m=re.fullmatch(r'(?:もう|まだ|今は)?(やめて|止めて|触って|離れて|帰って|行って|見て|黙って|言って|怒って|来て|動いて|続けて)(?:ほしくない|欲しくない)(?:よ|の|んだ|です)?',s)
    if m:return '我'+('还' if 'まだ' in s else '现在' if '今は' in s else '')+'不想让你'+{'やめて':'停下','止めて':'停下','触って':'碰我','離れて':'离开','帰って':'回去','行って':'走','見て':'看','黙って':'沉默','言って':'说','怒って':'生气','来て':'过来','動いて':'动','続けて':'继续'}[m[1]]
    if re.fullmatch('(?:もう)?(?:仕方|しかた|しょう)がない(?:の|です|んだ|よ|わ|のよ)?',s):return '这也是没办法的事'
