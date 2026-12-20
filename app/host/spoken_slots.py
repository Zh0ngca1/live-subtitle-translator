"""Source-side decisions for complete spoken predicates. No carry-over of an implicit actor."""
import re
from intent_frame import evidence, related, _SHIFT, _FOOD, _ART, _MEDICAL, _OBJECT, NON_RUBBER
from listening import safe
from dialogue import _TRAVEL

# Material, mouth or skin, a negated request, and an absent argument are
# separate fields. A method is never inferred from an anatomical target.
_BAN=re.compile('わけ|はず|と言|って言|引用|と聞|かどうか|なんて|じゃなく|なくも|ないこと|なくてはなら|限らない|別の|ではなく|について|って意味|じゃないの|のに')
_SPILL=re.compile('水|飲み物|涙|汗|血|尿|荷物|信号|注文|お金|薬|袋|カバン|かばん|ニュース|撮影|学校|箱|財布|車|部屋|教室|玄関|出かけ|声|窓|映像|放送|配信|収録|演奏|ライブ|料理|材料|写真|ゲーム|音楽|会議|風呂|電車|病気|自転車|風船|消しゴム|髪|輪ゴム|手袋|意味')
_FERT=re.compile('妊[娠活]|ピル|避妊|コンドーム|精子|精液|射精|中出し|子種|体外|膣内|孕[ませむ]|排卵|受精')
_DURING=re.compile('性行為|セックス|性交|挿入|陰茎|ペニス|フェラ|射精|精液|中出し|膣|勃起|妊娠|避妊|コンドーム|精子|孕[ませむ]|愛撫')
def context(s,b,c=''):
    if not s or not safe(s) or _SHIFT.search(s) or _BAN.search(s) or _SPILL.search(s) or _FOOD.search(s):return ''
    if not b or not safe(b) or _SHIFT.search(b) or _FOOD.search(b) or _SPILL.search(b) or _TRAVEL.search(b):
        b=c=''
    if not safe(c) or _SHIFT.search(c) or _SPILL.search(c) or not b or len(b)>10 or not re.fullmatch('(?:うん|そう|お願い|ねえ|よし|でも|それなら|それで|まだ|わかった|本当|ほんと|じゃあ|はい|ええ|いや|だめ)[。、？?！!]*',b):c=''
    recent=c+' '+b+' '+s
    if _MEDICAL.search(recent) or NON_RUBBER.search(recent) or _ART.search(recent):return ''
    return recent if _DURING.search(recent) or _FERT.search(recent) else ''

def normalize(s,b='',c=''):
    nearby=context(s,b,c)
    if not nearby:return s
    if re.search('挿|入[れっ]|膣|響|奥|触|当た|刺激|突[きい]|痛|なめ|舐',s):
        if not re.search('宇宙|惑星|環境|温暖|太陽|世界|野球|天体|野球|学校|校舎|校庭|高校|登校|中学|医師|病院|診察|門を開',nearby):
            s=re.sub(r'(?<![一-鿿])(?:ちきゅう|チキュウ|しきゅう|シキュウ|地球|死球)(?=口|を|の|に|が|まで|も)', '子宮',s)
            s=re.sub('(?:こうもん|コウモン)(?=[をのにがも])','肛門',s)
    if _FERT.search(nearby) and not re.search('選手|子供|子ども|男の子[がは]|お金|硬貨|貸し|小銭|紙幣|貯金|小遣い|金貨|小金持ち|金持ち|財産|動画|生死を分|事故',nearby):
        # Avoid reinterpreting the copula "だね" or a subject introducing a child.
        s=re.sub('(?<=の)(?:こだね|コダネ|子だね|子種)(?=を|が欲し|で妊娠|ではら|で孕|で受精)','子種',s)
        s=re.sub('(?<=の)(?:せいし|セイシ|生死)(?=を|が|で|に|$)','精子',s)
    if re.search('夫|妻|彼女|恋人|彼氏|付き合|関係|セックス|妊娠|精子|子種|孕|愛人',nearby) and not re.search('セグレガ|会社|社名|製品|ブランド|という名',nearby):
        s=re.sub(r'(?<![ァ-ヺ])(?:せふれ|セグレ|せぐれ)(?=関係|に|の|として|と[はも]|だ|なん|が|を|$)','セフレ',s)
    if not _OBJECT.search(s):
        s=re.sub('^(お願い|まだ|今度は|絶対に|早く|もう|次は|どうか|ちゃんと|今日は|)(くちのなか|なか|そと)(?=[にでへ](?:は|だけ|も)?(?:出|だ)[しさすせ])',lambda m:m[1]+{'くちのなか':'口の中','なか':'中','そと':'外'}[m[2]],s)
    return s
_ADV={'':'','お願い':'拜托，','どうか':'请','絶対に':'绝对','絶対':'绝对','今度は':'这次','今日は':'今天','次は':'下次','ちゃんと':'记得','必ず':'一定要','早く':'快','やっぱり':'还是','まだ':'先','もう':'','すぐ':'马上'}
def choices(d):return '(?:'+'|'.join(sorted(d,key=len,reverse=True))+')'
_PRE='('+choices(_ADV)+')[、 ]?'
_TAIL='(?:よね|よ|ね|ぞ|なあ)?([!！?？]?)'
_LOC={'口の中':'射在嘴里','口内':'射在嘴里','口':'射进嘴里','中':'内射','体内':'内射','膣内':'射进阴道','腟内':'射进阴道','外':'射在外面','体外':'射在外面'}
_WHERE=re.compile(_PRE+'('+choices(_LOC)+')([にでへ])(だけは|だけ|は|も|)((?:出|だ)[ぁ-んァ-ン一-鿿]+?)'+_TAIL)
_ELSE=re.compile(_PRE+'((?:出|だ)[ぁ-んァ-ン一-鿿]+?)'+_TAIL)
_FORMS={'してほしくない':'不想让你{}','して欲しくない':'不想让你{}','してほしい':'想让你{}','して欲しい':'想让你{}','さないでほしい':'希望你别{}','さないで欲しい':'希望你别{}','さないでくれ':'别{}','さないでください':'请别{}','してくれ':'请{}','せない':'没法{}','しちゃいけません':'不能{}','してはいけない':'不能{}','してはいけません':'不能{}','しちゃ駄目':'不能{}','しちゃダメ':'不能{}','しちゃだめ':'不能{}','していい':'可以{}','してもいい':'可以{}','して':'{}','したい':'想{}','したくない':'不想{}','さないで':'别{}','すな':'别{}','しそう':'快要{}了','さない':'不{}','していいの':'可以{}吗','してもいいの':'可以{}吗','しません':'不{}','さなかった':'没{}','しました':'已经{}了'}
_NEG=re.compile('嫌|無理|な[いか]|ません|ダメ|駄目|だめ|すな|禁止|いけな|やめ|止め')
_GUARD=re.compile(_PRE+'(ゴム|コンドーム|避妊具)(?:を|は|だけは|も|)(絶対に|絶対|ちゃんと|必ず|まだ|)((?:付|着|つ)け|外し|取っ|はずし|とっ|外さ|取ら|はずさ|とら)([ぁ-んァ-ヺ一-鿿]+?)'+_TAIL)
_RAW=re.compile(_PRE+'(生|なま|ナマ|ゴムな[しシ]|ゴム無し|コンドームなし|コンドーム無し)([ぁ-んァ-ン一-鿿]+?)'+_TAIL)
_RFORMS={'は嫌':'不想无套','は嫌だ':'不想无套','じゃ無理':'不戴套不行','じゃだめ':'必须戴套','じゃダメ':'必须戴套','じゃ駄目':'必须戴套','はダメ':'必须戴套','はだめ':'必须戴套','でいい':'可以不戴套','でもいい':'不戴套也可以','ではしない':'没戴套就不做','はやめて':'别无套做','でやらないで':'别无套做','でしたくない':'不想无套做','は怖い':'怕不戴套','だと困る':'不戴套可不行'}
def render(s,b='',c=''):
    ctx=context(s,b,c)
    if not ctx and not (re.fullmatch(_PRE+'(?:コンドーム|避妊具).{2,22}',s) and safe(s) and not _BAN.search(s)):return
    if not ctx and not s.startswith(('コンドーム','避妊具')):return
    m=_RAW.fullmatch(s)
    if m and m[3] in _RFORMS and m[1] not in ('まだ','もう','絶対','絶対に','早く','すぐ','必ず'):
        z=_ADV[m[1]]+_RFORMS[m[3]]
        if m[4] in ('?','？'):z+=('吗？' if '可以' in z else '？')
        return z
    m=_GUARD.fullmatch(s)
    if m:
        head,thing,extra,act,tail,mark=m.groups()
        if head and extra:return
        head=head or extra
        put=act.endswith('け')
        if put:
            z={'て':'戴套','てください':'请戴套','てほしい':'想让你戴套','なきゃ':'得戴套','ないと':'得戴套','てくれ':'戴上套','なさい':'戴套','るのを忘れないで':'别忘了戴套','なくていい':'不用戴套','ないで':'别戴套','ないでください':'请别戴套','てから':'先戴好套'}.get(tail)
        elif act.endswith(('さ','ら')):
            z={'ないで':'别摘套','ないでください':'请别摘套','ないでほしい':'别摘套','ないでくれ':'别摘套'}.get(tail)
        else:
            z={'て':'摘掉套','てください':'请摘掉套','てくれ':'摘掉套','てほしい':'想让你摘掉套','ちゃだめ':'不能摘套','ちゃダメ':'不能摘套','ちゃ駄目':'不能摘套','てはいけない':'不能摘套'}.get(tail)
        if not z or head=='まだ' and not _NEG.search(tail) or head=='必ず' and _NEG.search(tail):return
        if head in ('早く','すぐ','ちゃんと','もう') and _NEG.search(tail):return
        return _ADV[head]+z+('？' if mark in ('?','？')else '')
    m=_WHERE.fullmatch(s)
    if m:
        head,place,prep,part,action,mark=m.groups()
        if place=='口' and prep!='に' or part=='も':return
        word=_LOC[place]
    else:
        m=_ELSE.fullmatch(s)
        if not m or not re.search('精液|射精|中出し|膣内|体外|口内',ctx):return
        head,action,mark=m.groups()
        word='射';part=''
    stem=action[1:]
    if stem not in _FORMS:return
    negative=bool(_NEG.search(stem) or stem=='すな')
    if head=='まだ' and stem not in ('さないで','すな','さないでください','しちゃだめ','しちゃダメ'):return
    if (head in ('もう','必ず','早く','すぐ','ちゃんと') and negative) or (head in ('絶対','絶対に') and not negative):return
    if part.startswith('だけ') and (negative or stem not in ('して','してくれ','したい')):return
    if not part and head!='まだ' and word not in ('射','射进嘴里') and stem in ('して','すな','さないで','してもいい','しちゃダメ','しちゃだめ','さないでください'):return
    ans=_ADV[head]+_FORMS[stem].format(('只' if part in ('だけ','だけは') else '')+word)
    return ans+(('吗？' if '可以' in ans and '吗' not in ans else '？') if mark in ('?','？') or ans.endswith('吗')else '')

# Only explicit emission vocabulary may license this interpretation of
# colloquial iku. Never infer a target location or who is acting.
_FLOW=re.compile(r'(?:射精|精液|中出し|膣内射精|外出し)(?:しそう|しちゃいそう|してほしい|しそうだ|したい|が出そう|していい|するの|するぞ|するよ|を出して|してね|してくれ|しちゃう|して|が出る|が出ちゃう)(?:よ|の|ね|か|ぞ|な|かな|んだ)?[。！!？?]?$')
_TRIP=re.compile('電車|飛行機|外出|急いで|先に|待ち合わせ|向かう|帰|連れ|学校|会社|駅|どこ|そっち|あっち|一緒|遅|席|場所|自由|明日|彼女|女の人|[私俺僕彼君]は|お前が|部屋|話す|意味|教え|行き先')
def euphemism(s,b):
    if not b or not _FLOW.search(b) or not context(s,b) or _TRIP.search(b+s) or _NEG.search(b):return
    m=re.fullmatch(r'(早く|まだ|もう|お願い|このまま|そろそろ|)(?:い|イ|行)(っていい|ってもいい|きそう|くぞ|くよ|って|かないで|っちゃう|かせて)([？！!?]?)',s)
    if not m:return
    head,end,q=m.groups()
    if head=='まだ' and end!='かないで':return
    if head=='もう' and end=='かないで' or head=='早く' and end!='って':return
    if end=='って' and head not in ('早く','お願い','このまま'):return
    if end=='かないで' and head!='まだ':return
    if end=='かせて':return
    if q in ('?','？') and end not in ('っていい','ってもいい'):return
    v={'っていい':'可以射了','ってもいい':'可以射了','きそう':'快要射了','くぞ':'要射了','くよ':'要射了','って':'射吧','かないで':'别射','っちゃう':'要射了'}[end]
    return {'早く':'快','お願い':'拜托，','このまま':'就这样','まだ':'先','そろそろ':'差不多','もう':'','':''}[head]+v+('吗？'if q in ('?','？')else '')

# Complement scope, not the number of negative morphemes. Only handle a
# complete, single verb with an explicit destination or protective object.
_OBL={'ないとダメ':'必须{}','ないとだめ':'必须{}','ないと駄目':'必须{}','ないといけない':'必须{}','ないといけません':'必须{}','なきゃだめ':'必须{}','なきゃダメ':'必须{}','なきゃいけない':'必须{}','なくちゃいけない':'必须{}','なくていい':'不用{}','なくてもいい':'不用{}','なくてもいいです':'不用{}','ないでいい':'不用{}','ないと困る':'得{}才行','ない方がいい':'最好别{}','ないほうがいい':'最好别{}'}
_QUOTED=re.compile('(?:も)?(?:いい|良い)(?:と|とは|って|なんて|だなんて)(?:言って|いって)(?:い)?(?:ない|ません)(?:よ|わ|けど)?')
_OBJ=re.compile(r'(?:ゴム|コンドーム|避妊具)(?:を|は|だけは|も)?(つけ|付け|着け|外さ|取ら|はずさ|とら|外し|取っ|はずし|とっ)(.+)')
_AT=re.compile('('+choices(_LOC)+')([にでへ])(?:は)?(?:出|だ)(さ|し)(.+)')
def scope(s,b='',c=''):
    if not s or _SHIFT.search(s) or len(s)>38 or not re.fullmatch(r'[一-鿿ぁ-んァ-ヶー]+[。！!]*',s):return
    x=s.rstrip('。!！よね')
    g=_OBJ.fullmatch(x)
    d=_AT.fullmatch(x)
    if not (d or g):return
    if not (x.startswith(('コンドーム','避妊具')) or context(x[:g.start(2) if g else d.start(4)],b,c)):return
    if g:
        stem,end=g.groups()
        action='戴套' if stem.endswith('け') else '摘套'
        base=stem.endswith(('け','ら','さ'))
        form=stem.endswith(('け','っ','し'))
    else:
        loc,prep,stem,end=d.groups()
        if loc=='口' and prep!='に':return
        action=_LOC[loc]
        base=stem=='さ'
        form=stem=='し'
    if base and end in _OBL:return _OBL[end].format(action)
    if form and end.startswith('て') and _QUOTED.fullmatch(end[1:]):return '我没说可以'+action
