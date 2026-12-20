"""A single local translation backend. No model downloads or remote API."""
import platform, sys
import functools, json, os, re, time, urllib.request, urllib.error
import subprocess, socket, threading
from contextual import fixed, directive, polarity_problem, check_terms
if os.name=='nt':
    from windows_zh import simplified
else:
    from simplified import simplified
from intimate import dialogue
from turns import reply,colloquial,polish
from domain import hints, speech_terms, sense_event, intimate_predicate
from listening import resolve
from phrasing import phrase
import dialogue as ctx
import syntax_ja
import spoken_context
import continuity
import intent_frame as frame
import spoken_clause,compact_ja
from short_units import short as short_unit

MODEL_NAME='hf.co/tencent/Hy-MT2-1.8B-GGUF:Q4_K_M'

class LocalTranslator:
    def __init__(self):
        self.http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.url='http://127.0.0.1:11434'
        self.proc=None
        self._next_heat=0.
        self._ready=False
        self.eco=False
        self._busy=threading.Lock()
        self._heater=None
        self._closed=False
        self.counts=dict(oral_context=0,case_frames=0,restored=0,mt_context=0,senses=0,turns=0,punctuation=0,preheat=0,heat_failed=0,heat_ms=0,phrases=0,specialized=0,adjacent=0,style=0,clarified=0,grammar=0,neural=0,recheck=0,empty=0)

    def start(self):
        try:
            with self.http.open(self.url+'/api/version',timeout=2) as f: f.read(512)
        except urllib.error.URLError:
            # Only manage a process we launched ourselves. Never restart a user's server.
            with socket.socket() as s:
                s.bind(('127.0.0.1',0))
                self.url='http://127.0.0.1:'+str(s.getsockname()[1])
            candidates=('/usr/local/bin/ollama','/opt/homebrew/bin/ollama','/Applications/Ollama.app/Contents/Resources/ollama')
            if os.name=='nt':
                candidates=tuple(os.path.join(os.environ[key],'Programs','Ollama','ollama.exe')
                                 for key in ('LOCALAPPDATA',) if key in os.environ)
            embedded=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'.tools','ollama','ollama.exe' if os.name=='nt' else 'ollama')
            candidates+=(embedded,)
            exe=next((p for p in candidates if os.path.isabs(p) and os.path.isfile(p) and os.access(p,os.X_OK)),None)
            if not exe:raise FileNotFoundError('Ollama')
            self.proc=subprocess.Popen([exe,'serve'],
                env=dict(os.environ,OLLAMA_HOST=self.url,OLLAMA_NO_CLOUD='1'),
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            for _ in range(40):
                time.sleep(.25)
                try:
                    with self.http.open(self.url+'/api/version',timeout=1) as f: f.read(512)
                    break
                except OSError: pass
        # Check availability without generating dummy text or loading model weights.
        # Wait for sustained speech before requesting a load.
        req=urllib.request.Request(self.url+'/api/show',data=json.dumps({'model':MODEL_NAME}).encode(),
                                   headers={'Content-Type':'application/json'})
        with self.http.open(req,timeout=8) as response:
            response.read(1024)

        self._ready=True

    def _runner_options(self):
        # Use the same runner for the preheat and every actual turn. Leave
        # GPU placement, context capacity, weights and decoding unchanged.
        options={'num_ctx':1024}
        if self.eco and sys.platform=='darwin' and platform.machine()=='arm64':
            options['num_thread']=1
        return options

    def preheat(self):
        """No audio/text, no keep-alive loop. One load at most per cold interval."""
        if (not self._ready or self._closed or time.monotonic()<self._next_heat
                or not self._busy.acquire(blocking=False)):
            return False
        def warm():
            t=time.monotonic()
            try:
                if self._closed:return
                self.counts['preheat']+=1
                body=dict(model=MODEL_NAME,stream=False,keep_alive='30s',options=self._runner_options())
                req=urllib.request.Request(self.url+'/api/generate',data=json.dumps(body).encode(),
                                           headers={'Content-Type':'application/json'})
                with self.http.open(req,timeout=6) as response:
                    response.read(4096)
                self._next_heat=time.monotonic()+30.
                self.counts['heat_ms']=round((time.monotonic()-t)*1000)
            except Exception:
                self.counts['heat_failed']+=1
                self._next_heat=time.monotonic()+45.
            finally:self._busy.release()
        self._heater=threading.Thread(target=warm,name='caption-prepare-mt',daemon=True)
        try:self._heater.start()
        except RuntimeError:
            self._busy.release()
            self._next_heat=time.monotonic()+45.
            return False
        return True

    def run(self,line,prior=None,timeout=12,speech=False,*,scene=False):
        line=line.strip()
        direct=sense_event(line,prior[0] if prior else '',
                           prior[2] if prior and len(prior)>2 else '',scene,speech)
        if not direct and speech:
            direct=intimate_predicate(line,prior[0] if prior else '',scene)
        if direct:
            self.counts['event_sense']=self.counts.get('event_sense',0)+1
            return direct
        if speech:
            prev=prior[0][-60:] if prior and ctx.safe(prior[0]) else ''
            prev=prev if not re.search('[<>｜〖〗]',prev) else ''
            import bound_predicate
            if prior and len(prior)>3 and prior[3] and prev:
                final=bound_predicate.connected(prev,line,prior[2])
                if final:
                    self.counts['bound_rejoined']=self.counts.get('bound_rejoined',0)+1
                    return final
            line=continuity.canonical_name(spoken_clause.person_forms(line))
            if prior and len(prior)>3 and prior[3]:
                merged=continuity.joined(line,prev) or spoken_clause.join(prev,line)
                if merged:
                    self.counts['joined']=self.counts.get('joined',0)+1
                    line,prev,prior=merged,'',None
            older=prior[2] if prior and len(prior)>2 else ''
            clue=prior[4] if prior and len(prior)>4 and continuity.eligible(prior[4]) else prev
            import spoken_slots
            line=spoken_slots.normalize(spoken_clause.ellipsis(line),clue,older)
            compact=(spoken_slots.scope(line,clue,older) or spoken_slots.render(line,clue,older)
                     or spoken_slots.euphemism(line,clue)
                     or bound_predicate.render_bound(line,clue,older)
                     or bound_predicate.voice(line,clue))
            if compact:
                self.counts['slot_render']=self.counts.get('slot_render',0)+1
                return compact
            immediate=bool(prior and len(prior)>3 and prior[3])
            clause=spoken_clause.direct(line,prev,older,immediate) or compact_ja.render(line) or compact_ja.short(line)
            if clause:
                self.counts['structure']=self.counts.get('structure',0)+1
                return clause
            selected=frame.inflect(frame.sense(line,clue,older),clue,older)
            if selected!=line:
                self.counts['sense_selected']=self.counts.get('sense_selected',0)+1
                line=selected
            event=frame.render(line)
            if event:
                self.counts['explicit_event']=self.counts.get('explicit_event',0)+1
                return event
            revised=spoken_context.rewrite(continuity.fragments(line,prev),prev)
            answer=spoken_context.complete(revised,prev)
            self.counts['oral_context']+=int(bool(answer) or revised!=line)
            if answer:return simplified(answer)
            line=speech_terms(revised,prev)
            resolved=resolve(line,prev)
            self.counts['clarified']+=int(resolved!=line)
            line=ctx.normalize(resolved,prev)
            line=syntax_ja.prepare(line,prev)
            resolved=syntax_ja.direct(line,prev)
            if resolved:
                self.counts['case_frames']+=1
                return simplified(resolved)
            direct=phrase(line,prev)
            if direct:
                self.counts['grammar']+=1
                return direct
        # Japanese speech only. Never feed previously generated Chinese back in.
        terms=hints(line,prior[0] if prior else '')
        # Only complete, unambiguous phrases bypass model generation.
        if prior:
            answer=reply(line,prior[0],speech)
            if answer:
                self.counts['adjacent']+=1
                return answer
        direct=dialogue(line,terms,speech=speech)
        if direct:
            self.counts['specialized']+=1
            return direct
        direct=colloquial(line,speech)
        if direct:
            self.counts['style']+=1
            return direct
        # Canonicalize a lone artificial full stop for terminology prompts.
        # Keep questions, pauses, multiple sentences and emphatic punctuation.
        if terms and line.endswith('。') and '。' not in line[:-1]:line=line[:-1]
        background=''
        if speech:
            direct=ctx.short(line,prev)
            if direct:
                self.counts['turns']+=1
                return simplified(direct)
            tiny=short_unit(line,prev) if not terms else None
            if tiny:
                self.counts['function_words']=self.counts.get('function_words',0)+1
                return tiny
            extra=spoken_clause.sense(line,prev)+frame.terms(line)+frame.extras(line,clue,older)+continuity.senses(line,prev)+ctx.lexical(line,prev)
            # Do not let a shorter constituent compete with a compound.
            if extra:
                extra=tuple(t for t in extra if not any(t[0]!=k and t[0] in k for k,_ in extra))
                terms=tuple(t for t in terms if not any(t[0] in k for k,_ in extra))
            if extra:
                self.counts['senses']+=1
                terms=tuple(dict.fromkeys(extra+terms))[:3]
            # Keep the longest supported unit, once. Don't send one
            # lexeme twice with conflicting definitions in the same prompt.
            if terms:
                unique={}
                for k,v in terms:unique.setdefault(k,v)
                terms=tuple((k,v) for k,v in unique.items() if not any(k!=other and k in other for other in unique))[:3]
            normalized=ctx.boundary(line)
            self.counts['punctuation']+=int(line!=normalized)
            line=spoken_clause.prepare(normalized)
            self.counts['open_clause']=self.counts.get('open_clause',0)+int(line!=normalized)
            older=prior[2] if prior and len(prior)>2 else ''
            background=continuity.background(line,prev,older,terms,ctx.background(line,prev,terms))
        out=self.translate(line,terms,timeout,background)
        if not out and speech:
            out=syntax_ja.fallback(line) or continuity.vocative(line)
            self.counts['restored']+=int(bool(out))
        return spoken_clause.finish(line,out) if speech else out

    @functools.lru_cache(maxsize=128)
    def translate(self,line,terms,timeout,background=''):
        direct=fixed(line) or directive(line)
        if direct:
            self.counts['phrases']+=1
            return direct
        self.counts['neural']+=1
        if background:self.counts['mt_context']+=1
        out=self.chat(line,timeout,terms=terms,background=background)
        if not out or polarity_problem(line,out):
            # At most one repair, only for empty or clearly inverted output.
            self.counts['recheck']+=1
            retry=self.chat(line,timeout,verify=True,terms=terms)
            if retry and not polarity_problem(line,retry):out=retry
        if not out:self.counts['empty']+=1
        return polish(check_terms(line,out))

    def chat(self,line,timeout,verify=False,terms=(),background=''):
        # The auto-generated Ollama template for this GGUF loses the user's
        # message. Render the model's own single-user template directly.
        source=re.sub('｜hy_', ' hy_', line).replace('\n',' ').replace('\r',' ')
        prompt='参考下面的翻译：\n'+''.join(ja+' 翻译成 '+zh+'\n' for ja,zh in terms) if terms else ''
        if verify:
            prompt+='翻译时请保留原文的否定和请求语气。\n'
        prompt+='将以下文本翻译为简体中文，注意只需要输出翻译后的结果，不要额外解释：\n'+source
        if background and not verify and not terms:
            prompt=('〖背景信息〗\n前一句日语「'+background+'」\n'
                    '请结合背景信息将以下文本翻译为简体中文。\n〖待翻译文本〗\n'+source)
        body={'model':MODEL_NAME,'raw':True,'stream':False,'keep_alive':'15s' if self.eco else '30s',
              'prompt':'<｜hy_begin▁of▁sentence｜><｜hy_User｜>'+prompt+'<｜hy_Assistant｜>',
              'options':{**self._runner_options(),'temperature':0,'repeat_penalty':1.05,
                         'stop':['<｜hy_place▁holder▁no▁2｜>','<｜hy_place▁holder▁no▁8｜>','<｜hy_User｜>'],
                         'num_predict':min(120,max(24,len(line)*2+8))}}
        req=urllib.request.Request(self.url+'/api/generate',data=json.dumps(body).encode(),
                                  headers={'Content-Type':'application/json'})
        with self._busy:
            if self._closed:return ''
            with self.http.open(req,timeout=timeout) as response:
                result=json.loads(response.read(65536))
            self._next_heat=time.monotonic()+(15. if self.eco else 30.)
        if result.get('done_reason')=='length':return ''
        raw=result['response']
        if '<｜hy_' in raw or '〖背景' in raw or '〖待翻译' in raw or '前一句日语' in raw:return ''
        out=re.sub(r'^(?:翻译|中文翻译|简体中文|译文|中文)\s*[：:]\s*','',raw.strip())
        out=re.sub(r'\s+',' ',out).strip(' “”。"')
        out=re.sub(r'(.{3,12}?[。！？!?，,])\1{2,}',r'\1',out)
        if not re.search('[一-鿿0-9a-zA-Z]',out) or len(out)>max(28,len(line)*3): return ''
        if len(re.findall('[ぁ-ヿ]',out))>2:return ''
        return simplified(out[:110])

    def close(self):
        self._closed=True
        self.translate.cache_clear()
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:self.proc.kill()

