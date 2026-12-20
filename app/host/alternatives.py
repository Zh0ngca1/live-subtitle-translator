"""Rescore at most one two-token spoken noun at a weak emission.
The encoder is never run twice. Independent adjacent evidence is required.
"""
import re
from intent_frame import evidence
from listening import safe

_CLASSES={'material':('子種','精子','精液','体液','愛液'),
          'response':('射精','絶頂','勃起','欲情','性欲','精力'),
          'protection':('避妊','妊娠','受精','排卵'),
          'anatomy':('陰茎','陰部','膣内','子宮','乳首','陰核','肛門')}
_LEX={term:key for key,terms in _CLASSES.items() for term in terms}
_BARRIER=re.compile('言葉|授業|話題|学校|漫画|小説|時代|思い出|学生|絵画|写生会|運動|戦争|事件|罪|映画|スポーツ|政治|ニュース|金額|料金|値段|画像|電話|写真|宇宙|惑星|温暖|天気|会社|経済|組織|条約|病気|病院|仕事|試合|[<>｜〖〗「」『』？！!?]')
_TOPIC={'material':'精液|精子|子種|射精|妊娠|受精|排卵|子宮|愛液|中出し',
        'response':'性欲|精力|絶頂|勃起|セックス|射精|オーガズム',
        'protection':'避妊|コンドーム|妊娠|受精|ピル|ゴムを|中出し',
        'anatomy':'膣|乳首|陰茎|性器|肛門|子宮|性行為|セックス'}
class Alternatives:
    def __init__(self): self.pending=None

    def choose(self,j,text,p,previous,probe):
        last,self.pending=self.pending,None
        if (not probe or p<-.48 or j.get('partial') or j.get('gap') or j.get('rescue')
            or not safe(text) or _BARRIER.search(text+previous) or j.get('voice',0)<10
            or j['confidence']<.52 or not re.search(r'[ぁ-ヺ一-鿿]{1,}の[一-鿿]{2}$',text)):
            return text
        head,source=text[:-2],text[-2:]
        if source in _LEX:return text
        candidate=probe(_LEX)
        if not candidate:return text
        word,margin=candidate
        group=_LEX[word]
        j['lexical_probe']=True
        # A single alternative is not enough. The previous unmodified turn
        # must unambiguously name this domain, or two different acoustic
        # hypotheses must agree in a parallel construction.
        supported=evidence(previous) and re.search(_TOPIC[group],previous)
        paired=(last and last[0]==j['gen'] and last[1]+1==j['key'] and
                -.15<=j['begin']-last[2]<.72 and 0<j['end']-last[2]<4.5 and
                len(head)>=4 and head==last[3] and source!=last[4] and
                last[5]==group and last[6]!=word and previous.endswith(last[4]))
        if (supported and margin<=1.5) or (paired and margin<=2.1):
            j['lexical_kept']=True
            return head+word
        if j.get('lead',0)>0 and margin<=2.1 and len(head)>=4:
            j['pending_noun']=word
        self.pending=(j['gen'],j['key'],j['end'],head,source,group,word)
        return text
