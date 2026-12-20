"""Optional check of a weak acoustic island missed by the ordinary VAD.
No backfilling from subtitle timing. At most one check until the next boundary.
"""
import re
def island(q):
    n=len(q)
    if not 84<=n<=136 or max(q[-8:])>=.09:return
    speech=q[16:-8]
    peak=max(speech)
    if not .15<=peak<.48:return
    points=[i+16 for i,p in enumerate(speech) if p>=.115]
    if len(points)<4 or points[-1]<n-34:return
    # Require one sustained island or two distinct subthreshold bursts.
    if peak<.2 and (points[-1]-points[0]<31 or sum(p>=.145 for p in speech)<4):return
    if sum(p>=.09 for p in speech)<5:return
    return points[-1]
def acceptable(text,score):
    from contextual import fixed
    if 2<=len(text)<=6 and score>=-.23 and fixed(text):return True
    return bool(score>=-.32 and 3<=len(text)<=20 and re.search(r'[一-鿿]',text)
        and re.search(r'[ぁ-ん]',text) and not re.search(r'(.)\1\1|音楽|笑い|拍手|字幕|ご視聴|お疲れ様でした|チャンネル|登録|提供',text)
        and (text.endswith(("めて","って","して","いて")) or not text.endswith(('には','だけ','ので','から','れば','が','の','も','を','に','で','と','は','て'))))


def rescue_reply(text,score,job):
    # The generic rescue filter excludes two-character and all-kanji
    # strings. Permit only a complete discourse unit with a deterministic
    # rendering, once per uncovered gap. Keep the ordinary noise filter.
    if (not job.get('uncovered') or not job.get('rescue') or job.get('partial')
        or score<-.20 or job.get('voice',0)<5 or not 2<=len(text)<=6):
        return ''
    from contextual import fixed
    from jp_asr import clean
    if not fixed(text):return ''
    return clean(text,score,dict(job,rescue=False))

def find(history,seg,end,rate):
    i=seg.frame_no
    span=i-history.edge
    if (not history.edge or not 84<=span<=136 or history.edge==getattr(history,'checked',None)
        or i<history.next_gap or i<getattr(history,'again',0) or not seg.supplement
        or not seg.filter_allowed or seg.candidate):return
    q=list(history.activity)[-span:]
    last=island(q)
    if not last:return
    history.checked=history.edge
    history.next_gap=i+90
    import numpy as np
    data=np.concatenate(list(history.frames)[-span:])
    if np.max(np.abs(data))<.015:return
    seg.seq+=1
    # Do not move the main ASR boundary. A failed probe may not consume
    # pre-roll or authorize a further context-dependent correction.
    return dict(kind='asr',data=data,begin=max(0,end-span*.032*rate),
                end=end-(span-last-1)*.032*rate,key=seg.seq,partial=False,
                confidence=max(q),voice=sum(y>.09 for y in q),rescue=True,weak_turn=True,
                gap=True,uncovered=True,masked=seg.background.active,cut=0,
                boundary=history.edge,edge=history.edge+last+1)

def weak_burst(h,seg,end,rate):
    """Find a short rise and fall where the primary gate never opened.
    No spectral scan during ordinary speech. Require both VAD and modulation.
    Keep time reserved for the standard (longer) gap check.
    """
    i=seg.frame_no
    span=i-h.edge
    if (not h.edge or not 30<=span<81 or not seg.supplement or not seg.filter_allowed
        or seg.candidate or seg.background.active or i<h.next_gap or i<getattr(h,'again',0)
        or i<getattr(h,'burst_after',0) or getattr(h,'scanned',None)==h.edge):return
    q=list(h.activity)[-span:]
    if len(q)<span or q[-9]<.085 or max(q[-8:])>=.085:return
    ix=[k for k in range(max(5,span-48),span-8)if q[k]>=.087]
    if len(ix)<6 or ix[-1]-ix[0]<6 or ix[-1]-ix[0]>34:return
    a,b=ix[0],ix[-1]+1
    if max(q[a:b])<.145 or max(q[a:b])>.48 or sum(v>=.124 for v in q[a:b])<4:return
    if max(q[a-4:a])>=.12:return
    import numpy as np
    start=max(0,a-7)
    data=np.concatenate(list(h.frames)[-span+start:])
    if np.max(abs(data))<.004:return
    energy=np.mean(data.reshape(-1,512)**2,axis=1)
    voice=energy[a-start:b-start]
    floor=max(1.e-9,float(np.median(energy[-6:])))
    if np.sum(voice>floor*2.0)<4 or np.std(voice)<.27*np.mean(voice):return
    # Positive evidence is needed again before any display.
    h.scanned=h.edge;h.burst_after=i+510
    h.again=i+46
    seg.seq+=1
    return dict(kind='asr',data=data,begin=max(0,end-(span-start)*.032*rate),
              end=end-(span-b)*.032*rate,key=seg.seq,partial=False,confidence=max(q[a:b]),
              voice=len(ix),rescue=True,weak_turn=True,gap=True,uncovered=True,burst=True,
              masked=False,cut=0,boundary=h.edge,edge=h.edge+b)
