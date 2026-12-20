"""A bounded fast path for stand-alone Japanese function words.
Never predict an action, a name, a direction or an omitted predicate.
"""
import re
from syntax_ja import person
from contextual import fixed
from listening import safe
_JOIN={'だから':'所以','それで':'于是','それから':'然后','その後':'之后','それに':'而且',
       'だけど':'不过','でも':'可是','けど':'不过','しかし':'但是','ところが':'然而',
       'それでも':'即便如此','なのに':'可是','しかも':'而且','じゃあ':'那就','では':'那么',
       'もしも':'如果','ただし':'不过','つまり':'也就是说','それにしても':'话虽如此',
       'ただ':'只是','だからこそ':'正因为这样','だって':'因为','なぜなら':'因为'}
_REPLY={'はい':'嗯','そう':'这样啊','そうだ':'是啊','そうです':'是的','その通り':'没错',
        '分かった':'知道了','分かりました':'明白了','なるほど':'原来如此','本当':'真的',
        'もちろん':'当然','勿論':'当然','あれ':'咦','えっ':'诶','いや':'不','いいえ':'不',
        'うそ':'不会吧','まさか':'不会吧','駄目':'不行','ダメ':'不行','だめ':'不行'}
_TIME={'今':'现在','今度':'下次','今回':'这次','今日':'今天','明日':'明天','昨日':'昨天',
       '今夜':'今晚','明後日':'后天','来週':'下周','毎日':'每天','翌日':'第二天','それから':'那以后','あれから':'那以后'}
_MOD={'は':'','も':'也','こそ':'才','だけ':'而已','には':'','でも':'也','なら':'的话'}
def short(s,prev):
    if len(s)>9 or not safe(s) or re.search(r'[?？!！<>｜「」。、]',s):return
    if s in _JOIN and not (prev and s in ('でも','では','ただ','だって') and prev.endswith(('の','もの','だけ','人'))):
        return _JOIN[s]+'……'
    if s in _REPLY:
        if s=='あれ' and prev.endswith(('は','の','が','って','どれ')):return
        return _REPLY[s]
    if s.endswith(('ね','よ')) and s[:-1] in ('そうだ','駄目','ダメ','だめ','本当','その通り','もちろん','そうです'):
        return _REPLY[s[:-1]]+('啊' if s[:-1] in ('駄目','ダメ','だめ') else '')
    if s.endswith(('よ','ね')) and s[:-1].endswith(('ないで','なくていい','ません','大丈夫')):
        return fixed(s[:-1])
    if s.endswith('の') and person(s[:-1]):return person(s[:-1])+'的……'
    if len(s)>1 and s[-1] in ('は','が','も') and person(s[:-1]):
        return person(s[:-1])+_MOD.get(s[-1],'')+'……'
    for suffix in ('には','なら','でも','だけ','は','も'):
        if s.endswith(suffix) and s[:-len(suffix)] in _TIME:
            return _TIME[s[:-len(suffix)]]+_MOD[suffix]+'……'
