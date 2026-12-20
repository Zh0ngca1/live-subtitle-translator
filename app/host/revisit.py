"""One optional re-decode of an uncertain *final* utterance. No persistent text."""
import re,unicodedata
from difflib import SequenceMatcher
import numpy as np
from domain import hints
from intimate import dialogue
from contextual import fixed
from turns import colloquial

def simple(s):
    return re.sub('[^ぁ-ヿ一-鿿0-9a-zA-Z]','',unicodedata.normalize('NFKC',s))

def muffled(x,limit=.012):
    high=np.diff(x,n=2)
    return np.dot(high,high)<limit*np.dot(x,x)

def clean_result(txt,score,quiet,data,soft):
    if score<-.85 and not soft and muffled(data):return ''
    if soft:
        if score<=-.90 or quiet>=.58:return ''
    elif not ((score>-1.30 and quiet<.65) or (score>-.80 and quiet<.90)):return ''
    txt=txt.split('�')[0]
    text=simple(txt)
    if not text or re.search(r'ご視聴ありがとうございました|チャンネル登録|字幕提供|字幕作成|視聴いただきありがとう',text):return ''
    if re.search(r'(.{2,10})\1{3,}',text):return ''
    if soft and (len(text)<2 or not re.search('[ぁ-ヿ]',text)):return ''
    if len(text)==1 and score<-.6:return ''
    return txt[:160]

def known(s):
    return bool(s and (fixed(s) or hints(s) or dialogue(s,speech=True) or colloquial(s,True)))
def eligible(job,first,score,quiet):
    if job['partial'] or job.get('cancelled') or 'confirmed' in job:return False
    if job['voice']<14 or job['confidence']<.80 or quiet>=.46:return False
    if not (-1.15<=score<=-.36) or not (12800<=job['data'].size<=72000):return False
    if first and (known(first) or len(simple(first))<4):return False
    return not muffled(job['data'],limit=.08**2)

def alternate(data,first):
    # Change the alignment of short, clipped katakana clusters relative
    # to Whisper's frame grid. Keep every original sample in both cases.
    longer=re.search('[ァ-ヶー]{3,}(?:ほし|欲し|たく|ないで)',first)
    return np.pad(data,(4800,1600) if longer else (2048,3072))

def polarity(s):
    return (bool(re.search('ない|なく|ぬ$|ません|だめ|ダメ|嫌|いや|やだ|断|拒|無理',s)),
            bool(re.search('ないで|なくて|じゃない|たくない|てない|ていない|ないです|くない|らない',s)),
            bool(re.search('やめ|止め|やだ|いや|嫌|待って|だめ|ダメ|断|無理',s)))
def prefer(first,p,second,p2,q2):
    if not second or p2<p+.105 or q2>.35:return False
    x,y=simple(first),simple(second)
    if not x:return p2>-.50 and known(second)
    if x==y or known(first):return False
    if not .68<=len(y)/len(x)<=1.32 or polarity(x)!=polarity(y):return False
    if first.endswith(('?','？')) and not second.endswith(('?','？')):return False
    if re.findall(r'\d+',x)!=re.findall(r'\d+',y):return False
    if re.findall(r'(?:私|僕|俺|君|あなた|彼女|彼)(?:を|が|は|に)',x)!=re.findall(r'(?:私|僕|俺|君|あなた|彼女|彼)(?:を|が|は|に)',y):return False
    similarity=SequenceMatcher(None,x,y,autojunk=False).ratio()
    # Prefer the first transcript unless the alternate restores a supported
    # phrase or a very similar, clearly higher-confidence reading.
    return (known(second) and similarity>=.56) or (similarity>=.86 and p2>-.27 and p2>p+.18)

def preview_safe(s,score,quiet):
    if not s or score<-.34 or quiet>.35:return False
    if not re.search(r'[。?？!！]$|(?:ですよ|ますよ|ください|だよね|だよ|だね|からね|よね)$',s):return False
    return not re.search(r'(けど|けれど|のに|わけ|って|とは|たら|ても|なら|ので|たり|ずに|しながら|だけど|てから|つもり|から)[。?？!！]*$',s)
