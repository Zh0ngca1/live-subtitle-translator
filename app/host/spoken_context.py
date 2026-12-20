"""Small, deterministic checks for fragmented dialogue. Source-language evidence only."""
from collections import deque
import re
from listening import safe

# A repeated short utterance can be meaningful after a pause. Evidence must
# come from an independent ordinary turn; no propagation from rescued words.
_KEY=re.compile(r'(?:大丈夫|大変だ|大好き|お願い|放して|離して|待って|ありがとう|ごめん|好きだ|危ない|助けて|やめて|やめろ|いらない|やめないで|何でもない|平気だ|できない|知らない|無理だ|わかった|分かった|気持ちいい|痛いよ|行かないで|嫌だよ|心配ない|落ち着いて)')
class Echo:
    def __init__(self):
        self.recent=deque(maxlen=5)
    def record(self,j,text,p):
        if (j.get('rescue') or j.get('partial') or j['voice']<8 or j['confidence']<.53 or p<-.27
            or not text or len(text)>25 or not safe(text)):return
        # A question or explicit negative cannot corroborate an affirmative.
        if re.search('ないでほしい|よくない|じゃない|ではない|じゃな|くない|なんて|だめ|[？?]|って言',text):return
        match=_KEY.search(text)
        if not match or re.sub(r'[ねよだわぞな。！!]+$','',text[match.end():]):return
        self.recent.append((j['gen'],j['end'],match[0]))
    def accept(self,j,t,p):
        if not (j.get('weak_turn') and j['voice']>=3 and j['confidence']>=.23 and
                p>=-.55 and _KEY.fullmatch(t) and not j.get('partial')):return False
        return any(g==j['gen'] and 1.5<j['begin']-end<=12. and w==t for g,end,w in self.recent)

_BODY=re.compile('陰茎|精液|射精|膣内|アナル|性器|愛撫|絶頂|オーガズム|イっちゃ|快感|チン[ポコ]|フェラ|避妊|コンドーム|中出し|セックス|勃起|挿入|ペニス')
_TRIP=re.compile('約束|学校|旅行|病院|家に|部屋|タクシー|仕事|待ち合わせ|薬局|会社|迎え|駅|電車|間に合|予定|用事|明日|友達|連絡|会いに|出張|お店|バス|トイレ|映画館|連れて|行き先|欠席|出かけ|参加|勤務|家まで|空港|遅刻')
_ART=re.compile('絵|画家|写真|美術|スケッチ|風景|描|デッサン|学校|授業|用紙|筆|作品|撮影|小説|漫画|キャンバス|カメラ|カメラマン|画材|鉛筆')
_PERSON=r'(?:夫|妻|主人|旦那|彼女|彼|あなた|お前|女房|私|僕|俺|君|家族|恋人|父|母|親|自分|二人|みんな|みんなの幸せ|あの人|この人|子供|子ども|彼氏|奥さん)'
def rewrite(s,prev):
    if not safe(s) or re.search(r'[<>｜]|という意味|語源|言葉の|って何',s):return s
    prev=prev[-42:] if safe(prev) else ''
    nearby=prev+' '+s
    # An ambiguous homophone needs both a compatible action and a domain cue.
    if '写生' in s and not _ART.search(nearby) and re.search('体内|中に|中で|外に|口に|口の中|口で|顔に|お腹に|胸に|膣|肛門|避妊|精液|絶頂|性器|腰|愛撫|射精|セックス|勃起',nearby):
        s=re.sub('写生(?=し|さ|を|が|は|でき|す|寸前|後|前|禁止|感|だ|$)','射精',s)
    if not re.search('体育|ジムで|運動|筋トレ|スポーツ|トレーニング|会費|施設|トレーナー',nearby):
        s=re.sub(r'ジム的(?=[になだ])','事務的',s)
    s=re.sub(r'(?<=スクワット)を?しろ','をしなさい',s)
    if _BODY.search(nearby) and not re.search('薬|注射|病院|医師|検査|健康診断|病気|保健|医学|患者|看護師|産婦人科',nearby):
        for kana,word in (('チクビ','乳首'),('ちくび','乳首'),('こうもん','肛門'),('しきゅう','子宮'),('ぜっちょう','絶頂'),('いんけい','陰茎'),('せいえき','精液'),('しゃせい','射精'),('ひにん','避妊')):
            if kana in s:s=re.sub(kana+'(?=を|の|に|と|で|が|から|まで|さ|し|する|だ|は|$)',word,s)
    if re.search('同意|許可|約束|条件|やめて|やめろ|だめ|ダメ|拒否|嫌だ|嫌な|避妊|コンドーム|ゴムを|触ら|入れ|出し',s):
        s=re.sub(r'(やめて|やめろ|離して|離せ|やめなさい|やめてください)(?:ってば|ってばよ)$',r'\1って言ってるでしょう！',s)
    if re.search('体|身体|声|気持ち|快感|反応|感覚|彼|抱か|セックス|いつの間にか|慣ら|男|刺激',nearby):
        s=re.sub(r'慣らされていた(?=事|こと|のに|んだ|$)','慣れるように仕向けられていた',s)
    if not _ART.search(nearby) and re.search('汗|体|身体|お腹|胸|肌|熱|下着|指先|腰|唇|抱き|裸|恥ずかし',nearby):
        s=re.sub(r'(恥ずかし|気持ちよ|嬉し|悔し|怖|痛|つら|苦し|寂し)くなんかない',r'全然\1くない',s)
    
    if re.search('足|腰|膝|股|椅子|上に|またいで|乗って|しゃが|腿|運動',nearby):
        s=re.sub(r'またいで(?=座|乗|スクワット|腰|動|しゃが|屈伸|立)','跨いで、',s)
    if re.search('毛|剃|脱毛|処理',s):
        s=re.sub(r'^(?:ダ|だ|ムダ|むだ)毛(?=の処理|を剃|を処理|の手入れ|を抜)','ムダ毛',s)
    if not re.search('学校|下品な言葉|買い物|洗濯|干して|干し|スーパー',nearby):
        s=re.sub(r'(?:下品|すけべ|スケベ)な(?=下着|ランジェリー|パンツ|ブラジャー)','いやらしい',s)
    # Split the auxiliary from the noun, and disambiguate なれる (get used to / become).
    s=re.sub(r'((?:セックス|痛み|生活|暮らし|仕事|感覚|刺激|環境|快感|体勢|姿勢|やり方|扱い|におい|匂い|臭い|言葉|毎日)に)なれ(?=た|て|る|ない|ず|ちゃ)',r'\1慣れ',s)
    s=re.sub(r'^ゃなくて(?=慣ら|させ|され|やら|変え|なら|教え|覚え)','じゃなくて、',s)
    s=re.sub(r'^(?:じゃなくて|ではなくて)[、,]?(?=慣らされ|させられ|無理やり|仕込まれ)','むしろ、',s)
    s=re.sub(r'((?:彼氏|彼女|旦那|夫|妻|主人|男性|女性|恋人|二人)と)の?(セックス|キス|デート)なのに$',r'\1の\2なのに……',s)
    return s

def complete(s,prev):
    if not safe(s) or re.search('[<>｜？?「」]',s):return
    prev=prev[-42:] if safe(prev) else ''
    ctx=prev+' '+s
    if not re.search('台詞|映画|冗談|説明|言葉の意味',ctx):
        m=re.fullmatch(r'(?:もう|お願い|ねえ)?(やめて|止めて|やめろ|離せ|放して|離して|待って|触らないで|見ないで|しないで|やめないで)(?:ってば|って|って言ってるでしょう！|ってばよ)',s)
        if m:return '都说了，'+{'やめて':'停下','止めて':'停下','やめろ':'住手','離せ':'放开我','放して':'放开我','離して':'放开我','待って':'等一下','触らないで':'别碰我','見ないで':'别看','しないで':'别这样','やめないで':'别停'}[m[1]]+'！'
    if _BODY.search(prev) and not _TRIP.search(ctx) and not re.search('しちゃ|ては|なきゃ|ないと|ことは|いけないこと|わけに|ちゃいけ|しないと',ctx):
        m=re.fullmatch(r'(どうしても|まだ|また|やっぱり|やはり|結局|一度も|全然|なかなか|もう|私だけ|私も)?(?:い|行|イ)(けなかった|けなくなった|けませんでした|きたくない|ってない|かなかった|けなくて|けそうにない|けなかったの|けない)(?:のよ|のに|んだ|よ|わ|の|けど|から)?',s)
        if m:
            prefix={'どうしても':'怎么都','まだ':'还','また':'又','やっぱり':'果然','やはり':'果然','結局':'到头来还是','一度も':'一次也','全然':'完全','なかなか':'怎么也','もう':'已经','私だけ':'只有我','私も':'我也'}.get(m[1],'')
            pred={'けなくなった':'没法再达到高潮了','きたくない':'不想高潮','けない':'没法达到高潮','けそうにない':'好像没法达到高潮'}.get(m[2],'没能达到高潮')
            return ('因为' if s.endswith('から') else '')+prefix+pred+('，可是……' if s.endswith(('けど','のに')) else '')
    m=re.fullmatch(r'(全部|すべて|全て|みんな|何もかも)(?:は|が)?(?:この|その)?('+_PERSON+r')のため(?:に|なんだ|だよ|だ|です|なの|だった|なのよ|だけに)?',s)
    if m:
        from syntax_ja import person
        obj=person(m[2]) or {'家族':'家人','親':'父母','二人':'我们俩','みんな':'大家','みんなの幸せ':'大家的幸福','子供':'孩子','子ども':'孩子'}.get(m[2])
        if obj:return '这一切都是为了'+obj
    if re.fullmatch('(?:この|その|あの)?(?:スケベな|すけべな|いやらしい|エッチな)?腰(?:振り|づかい|使い)(?:も|は|が)?',s):
        return ('还有' if s.endswith('も') else '')+'这'+('下流的' if re.search('な腰',s) else '')+'扭腰动作'
    m=re.fullmatch(r'(?:さあ|ほら|じゃあ|それなら)?(?:ちょっと|少し|ちょいと|もっと)?(運動|休憩|休息|練習|反省|勉強|仕事|我慢|確認|満足|体験|経験|説明)させて(やろう|あげよう|やる|あげる|くれ|ほしい|ください|もらう)(?:よ|ぞ|か|わ|ね|ほら)?',s)
    if m:
        v={'運動':'运动一下','休憩':'休息一下','休息':'休息一下','練習':'练习一下','反省':'反省一下','勉強':'学习一下','仕事':'工作','我慢':'忍一忍','確認':'确认一下','満足':'满足','体験':'体验一下','経験':'体验一下','説明':'解释一下'}[m[1]]
        if m[2] in ('くれ','ほしい','ください','もらう'):return '让我'+v+'吧'
        return ('来，' if s.startswith(('さあ','ほら')) else '')+'让你'+v+('吧' if m[2].endswith('う') else '')+('。来' if s.endswith('ほら') else '')
    if re.fullmatch('(?:ほら|さあ)?(?:跨いで、|跨って、|またがって)?(?:スクワット|屈伸運動|腕立て伏せ|腹筋運動)(?:だ|しろ|をしなさい|して|やれ|だぞ|だよ|です)',s):
        return ('跨坐上来，' if re.search('跨|またが',s) else '')+'做'+('深蹲' if 'スクワット' in s else '俯卧撑' if '腕立て' in s else '仰卧起坐' if '腹筋' in s else '屈伸运动')
    # Explicit direction in a short adjacent exchange. Do not carry over a name.
    if re.fullmatch('(?:ちゃんと)?(?:守って|支えて|助けて|抱きしめて|慰めて|許して|信じて|叱って|手伝って)くれた(?:んだ|の|よ|ね|わ|けど)?',s) and re.search(r'(?:が|は)$',prev):
        from syntax_ja import _case
        return _case(prev+s,'')
