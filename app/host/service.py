"""Length-prefixed native messaging endpoint. No HTTP listener or transcript files."""
import os, pathlib, struct, sys, json, time, threading, statistics, collections
VERSION='1.25.0'
if sys.platform=='win32' and __name__=='__main__':
    import msvcrt
    for stream in (sys.stdin,sys.stdout):
        msvcrt.setmode(stream.fileno(),os.O_BINARY)
ROOT=pathlib.Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'lib')]
os.environ.update(HF_HUB_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',OMP_NUM_THREADS='3',OPENBLAS_NUM_THREADS='1')
lock=threading.Lock()
def send(obj):
    data=json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()
    with lock:
        sys.stdout.buffer.write(struct.pack('=I',len(data))+data)
        sys.stdout.buffer.flush()

def read_frame(n):
    # Pipe reads can be short (notably with the Windows binary relay).
    data=bytearray()
    while len(data)<n:
        piece=sys.stdin.buffer.read(n-len(data))
        if not piece:return None
        data.extend(piece)
    return bytes(data)

def recv(bridge_start=False):
    head=read_frame(4)
    if not head:return None
    # A .NET Framework StreamWriter can prefix the child pipe with a UTF-8
    # preamble. Only the first Windows frame can have it. It cannot be a
    # valid length within the 64 KiB native message limit.
    if bridge_start and head.startswith(bytes.fromhex("efbbbf")):
        rest=read_frame(3)
        if not rest:return None
        head=head[3:]+rest
    n,=struct.unpack('=I',head)
    if not 0<n<=65536:raise ValueError('size')
    data=read_frame(n)
    if not data:return None
    return json.loads(data)

# Continuous AAC-LC decoding, restricted to local audio packets.
from fractions import Fraction
def decoder_version():
    from importlib.metadata import version,PackageNotFoundError
    try:return version('av')
    except (PackageNotFoundError,OSError,ValueError):return ''

class AacTrack:
    def __init__(self,asc,rate,skip,first=0):
        import av
        if not (isinstance(asc,bytes) and 2<=len(asc)<=12 and 16000<=rate<=48000 and 0<=skip<rate and first>=0):
            raise ValueError
        x=int.from_bytes(asc[:2],'big')
        if (x>>11!=2 or x&7 or x>>3&15 not in (1,2)
           or [96000,88200,64000,48000,44100,32000,24000,22050,16000,12000,11025,8000,7350,0,0,0][x>>7&15]!=rate):raise ValueError
        self.codec=av.CodecContext.create('aac','r')
        self.codec.extradata=asc
        self.codec.thread_count=1
        self.rate=rate;self.skip=skip;self.sequence=first
        self.clock=Fraction(1,rate)
        self.resampler=av.AudioResampler(format='s16',layout='mono',rate=16000)
        self.av=av
    def frames(self,items):
        for raw in items:
            if not 0<len(raw)<8192:raise ValueError
            packet=self.av.Packet(raw)
            packet.time_base=self.clock
            packet.pts=packet.dts=self.sequence*1024-self.skip
            self.sequence+=1
            frames=self.codec.decode(packet)
            if len(frames)!=1:raise ValueError
            frame=frames[0]
            if frame.samples!=1024 or frame.sample_rate!=self.rate or len(frame.layout.channels)>2:raise ValueError
            if packet.pts<0:
                if packet.pts<=-1024:continue
                samples=frame.to_ndarray()[:,-packet.pts:].copy()
                frame=self.av.AudioFrame.from_ndarray(samples,format=frame.format.name,layout=frame.layout.name)
                frame.sample_rate=self.rate;frame.pts=0;frame.time_base=self.clock
            for z in self.resampler.resample(frame):yield z.pts,z.to_ndarray().tobytes()
    def finish(self):
        for z in self.resampler.resample(None):yield z.pts,z.to_ndarray().tobytes()
class LocalSource:
    """One AAC decoder, monotonic sample clock, no file system or network input."""
    def __init__(self,body):
        import base64
        fmt=body['format']
        first=body['index']
        self.decoder=AacTrack(base64.b64decode(fmt['asc'],validate=True),fmt['hz'],fmt['trim'],first)
        self.pos=int(fmt['start'])
        if not 0<=self.pos<=24*3600*16000:raise ValueError
        self.backlog=bytearray()
    def feed(self,body):
        import base64
        raw=base64.b64decode(body['data'],validate=True)
        sizes=body['lengths']
        if (body['index']!=self.decoder.sequence or not 0<len(sizes)<=16 or
            len(raw)>33000 or any(type(n)!=int or not 0<n<8192 for n in sizes) or sum(sizes)!=len(raw)):raise ValueError
        chunks=[];k=0
        for n in sizes:chunks.append(raw[k:k+n]);k+=n
        def collect(seq):
            for at,s in seq:
                next_pos=self.pos+len(self.backlog)//2
                if at>next_pos+1:raise ValueError
                self.backlog.extend(s[2*max(0,next_pos-at):])
        collect(self.decoder.frames(chunks))
        if body.get('last'):
            collect(self.decoder.finish())
            if self.backlog:self.backlog.extend(bytes((-len(self.backlog))%2048))
        while len(self.backlog)>=2048:
            chunk=self.backlog[:2048]
            del self.backlog[:2048]
            self.pos+=1024
            yield dict(type='pcm',gen=body['gen'],at=self.pos/16000.,rate=1,pcm=base64.b64encode(chunk).decode('ascii'))

class Warmup:
    """Keep native messaging responsive while Core ML rebuilds its cache."""
    def __init__(self,load):
        self.done=threading.Event()
        self.failed=False
        self.start=time.monotonic()
        self.notified=0.
        self.loading=False
        def call():
            try:load()
            except Exception:self.failed=True
            finally:self.done.set()
        self.thread=threading.Thread(target=call,name='caption-load',daemon=True)
        self.thread.start()
    def wait(self,timeout):
        self.loading=not self.done.wait(timeout)
        return not self.failed
    def handle(self,msg,send):
        if not self.loading:return 'pass'
        now=time.monotonic()
        if self.failed or now-self.start>150 and not self.done.is_set():
            send(dict(type='error',text='日语识别准备失败，请稍后重试。'))
            return 'end'
        if self.done.is_set():
            self.loading=False
            send(dict(type='warning',text='本机识别已就绪，等待下一句。'))
            return 'pass'
        # Allow stop, reset and heartbeat. Never queue stale audio.
        if not self.notified or now-self.notified>=4:
            send(dict(type='warning',text='正在准备本机识别，请稍候。此时不处理声音。'))
            self.notified=now
        return 'skip' if msg.get('type')=='pcm' else 'pass'

def release_channel():
    """An offline distribution has no publisher. Never accept a URL from a page."""
    import re
    try:
        path=ROOT.parent/'channel.json'
        if not path.is_file() or path.is_symlink() or path.stat().st_size>512:return ''
        repo=json.loads(path.read_bytes())['repository']
        if isinstance(repo,str) and re.fullmatch('[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}',repo):return repo
    except (OSError,KeyError,ValueError,TypeError):pass
    return ''

def latest_release(repo):
    import re,urllib.request,ssl
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    if not repo:return ''
    url='https://api.github.com/repos/'+repo+'/releases/latest'
    ctx=ssl.create_default_context()
    if sys.platform=='darwin' and pathlib.Path('/etc/ssl/cert.pem').is_file():
        ctx.load_verify_locations('/etc/ssl/cert.pem')
    client=urllib.request.build_opener(NoRedirect,urllib.request.HTTPSHandler(context=ctx))
    request=urllib.request.Request(url,headers={'User-Agent':'LiveSubtitleTranslator-Update'})
    with client.open(request,timeout=5) as response:
        raw=response.read(524289)
    if len(raw)>524288:return ''
    data=json.loads(raw)
    tag=data['tag_name']
    if data['draft'] or data['prerelease'] or not re.fullmatch(r'v(?:0|[1-9][0-9]{0,4})(?:[.](?:0|[1-9][0-9]{0,4})){2}',tag):return ''
    url='https://github.com/'+repo+'/releases/download/'+tag+'/LiveSubtitleTranslator.zip'
    if any(a.get('browser_download_url')==url and 0<a.get('size',0)<=12*1024*1024 and
           re.fullmatch('sha256:[0-9a-f]{64}',a.get('digest') or '') for a in data['assets']):
        return tag[1:]
    return ''

# Cross-process ownership is held by the OS, including during model startup.
# An explicit switch asks the incumbent to close its own capture source.
class SessionLease:
    def __init__(self,root=ROOT):
        self.path=root/'.caption-session'
        self.request=root/'.caption-request'
        self.token=os.urandom(16).hex()
        self.stop=threading.Event()
        self.file=None
    def _lock(self):
        if self.path.is_symlink():raise RuntimeError('Invalid session file')
        f=self.path.open('a+b')
        try:
            if os.name=='nt':
                import msvcrt
                f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            f.close()
            return False
        self.file=f
        return True
    def _read(self):
        try:
            if not self.request.is_symlink() and self.request.stat().st_size==32:
                return self.request.read_text(encoding='ascii')
        except (OSError,UnicodeError):pass
        return ''
    def _write(self):
        import tempfile
        with tempfile.NamedTemporaryFile(dir=self.path.parent,prefix='.takeover-',delete=False) as f:
            part=pathlib.Path(f.name)
            f.write(self.token.encode('ascii'))
        try:
            for i in range(6):
                try:part.replace(self.request);return
                except PermissionError:
                    if i==5:raise
                    time.sleep(.02)
        finally:part.unlink(missing_ok=True)
    def acquire(self,callback=None,request=True,timeout=7):
        if callback is None:return self._lock()
        if not request:
            if not self._lock():return False
        self._write()
        deadline=time.monotonic()+timeout
        while self.file is None:
            if self._read()!=self.token or time.monotonic()>=deadline:return False
            if not self._lock():time.sleep(.08)
        if self._read()!=self.token:self.close();return False
        def watch():
            while not self.stop.wait(.32):
                newer=self._read()
                if newer and newer!=self.token:
                    try:callback()
                    except (BrokenPipeError,OSError):pass
                    break
        threading.Thread(target=watch,daemon=True).start()
        return True
    def close(self):
        self.stop.set()
        if self.file:self.file.close();self.file=None
    def __enter__(self):
        if not self.acquire():raise RuntimeError('听译或维护正在进行，停止后重试')
        return self
    def __exit__(self,*args):self.close()

def desktop_status():
    """Check only this installation. Do not enumerate running apps or start models."""
    import platform
    home=ROOT.parent
    win=sys.platform=='win32'
    base=home/'Desktop'
    launcher=base/('Captions.exe' if win else '随声字幕.app/Contents/MacOS/Captions')
    if launcher.is_file():
        try:
            if (base/'version.txt').read_text(encoding='ascii').strip()!=VERSION:return 'upgrade'
        except OSError:pass
        return 'installed'
    if not (home/'setup.py').is_file() or not (home/'SHA256SUMS').is_file():return 'manual'
    if win:
        ok=platform.machine().lower()=='amd64' and sys.getwindowsversion().build>=19045
    else:
        ok=sys.platform=='darwin' and platform.machine()=='arm64' and tuple(map(int,platform.mac_ver()[0].split('.')[:2]))>=(14,2)
    return 'available' if ok else 'unsupported'

def manager():
    import hashlib,runpy
    home=ROOT.parent
    if (home/'.suisheng-update-lock').exists():raise ValueError('updating')
    sums=home/'SHA256SUMS'
    if sums.is_symlink() or not sums.is_file():raise ValueError('Not installed from a release')
    hashes=dict(row.split('  ',1)[::-1] for row in sums.read_text(encoding='utf8').splitlines())
    for name in ('setup.py','install.py','update.py','host/service.py'):
        file=home/name
        if file.is_symlink() or hashlib.sha256(file.read_bytes()).hexdigest()!=hashes[name]:
            raise ValueError('Installation mismatch')
    options=runpy.run_path(str(home/'setup.py'),run_name='caption_setup')
    options['kit'].verify_files()
    if options['kit'].manifest()!=VERSION:raise ValueError('Version mismatch')
    return options

def maintenance(action):
    if action not in ('repair','update'):return dict(type='maintenance',ok=False)
    try:
        options=manager()
        import contextlib,io
        # Only framed JSON can be sent on a native messaging stdout pipe.
        with contextlib.redirect_stdout(io.StringIO()):
            text=options['manage'](action,native=True)
        version=options['kit'].manifest()
        return dict(type='maintenance',ok=True,text=text,version=version)
    except Exception as e:
        text=options['friendly'](e) if 'options' in locals() else '请从原安装目录打开安装程序。'
        return dict(type='maintenance',ok=False,text=text)

def desktop_install(login):
    """Only the bundled setup entrypoint can be selected, with a boolean preference."""
    level=desktop_status()
    if level=='installed':return dict(type='desktop',state=level)
    if level not in ('available','upgrade'):return dict(type='desktop',state=level)
    options=manager()
    with SessionLease():
        was_running=options['idle_desktop']()
        try:options['desktop_build'](VERSION)
        finally:
            if was_running:options['desktop_start'](False)
        if not was_running:options['desktop_start'](login)
    return dict(type='desktop',state='ready')

def run():
    config=json.loads((ROOT/'local.suisheng.captions.json').read_text(encoding='utf-8'))
    if len(sys.argv)<2 or sys.argv[1] not in config['allowed_origins']:return
    hello=recv(bridge_start=sys.platform=='win32')
    if not hello or hello.get('type')!='init':return
    if hello.get('check'):
        if 'maintain' in hello:
            send(maintenance(hello['maintain']))
            return
        if hello.get('desktop')=='install':
            try:result=desktop_install(hello.get('login') is True)
            except Exception as exc:
                result=dict(type='desktop',state='failed',text=str(exc) if 'xcode-select' in str(exc) else '')
            send(result)
            return
        channel=release_channel()
        managed=(ROOT.parent/'setup.py').is_file() and (ROOT.parent/'SHA256SUMS').is_file()
        msg=dict(type='connected',version=VERSION,channel=channel,desktop=desktop_status(),managed=managed)
        if managed:
            if sys.platform=='darwin' and decoder_version()=='18.1.0':msg['decoderUpdate']=True
            try:
                assets=json.loads((ROOT.parent/'assets.json').read_bytes())
                msg['repairNeeded']=any((ROOT/d['file']).stat().st_size!=d['bytes'] for d in assets)
            except (OSError,ValueError,KeyError):msg['repairNeeded']=True
        if channel and hello.get('release') is True:
            try:msg['available']=latest_release(channel)
            except Exception:msg['available']=''
        send(msg)
        return
    engine=worker=warm=None
    lease=SessionLease()
    if not hello.get('test') and not lease.acquire(lambda:send(dict(type='handoff')),request=not hello.get('resume')):
        send(dict(type='error',text='已有另一端在听译或正在维护，请稍后再试'))
        return
    report=ROOT/'active-stats.json'
    session_id=os.urandom(8).hex()
    count=0
    test=bool(hello.get("test"))
    # Stale interrupted writes contain counters only. Never scan media,
    # arbitrary temp files or other directories for cleanup.
    if not test:
        import re
        try:
            for old in ROOT.glob('active-stats.*.tmp'):
                if (re.fullmatch(r'active-stats\.[0-9a-f]{16}\.tmp',old.name)
                    and not old.is_symlink() and old.is_file() and time.time()-old.stat().st_mtime>180):
                    old.unlink(missing_ok=True)
            if (report.is_file() and not report.is_symlink() and time.time()-report.stat().st_mtime>360
                and report.stat().st_size<65536 and re.fullmatch('[0-9a-f]{16}',json.loads(report.read_bytes()).get('session',''))):
                report.unlink(missing_ok=True)
        except (OSError,ValueError,TypeError,AttributeError):pass
    times=collections.deque(maxlen=20)
    since=time.monotonic()
    def event(reason):
        if test:return
        # Keep only lifecycle reasons. Never store media identifiers or content.
        path=ROOT/'session-events.json'
        try:
            entries=json.loads(path.read_text())
            entries=entries[-39:] if isinstance(entries,list) else []
        except (OSError,ValueError):entries=[]
        entries.append(dict(time=int(time.time()),reason=reason,seconds=round(time.monotonic()-since,1),shown=count))
        try:path.write_text(json.dumps(entries))
        except OSError:pass
    event('start')
    last_write=0
    received=nonzero=0
    def status(state):
        nonlocal last_write
        if test:return
        last_write=time.monotonic()
        # Only numbers about the running session. Never persist URLs, text, or audio.
        record=dict(version=VERSION,session=session_id,state=state,budget=list(engine.budget.state) if engine else None,counters=dict(engine.counters,soft_candidates=engine.seg.soft,short_or_weak=engine.seg.rejected,weak_merge=engine.seg.bridged,weak_extra=engine.seg.rescues,acoustic_split=engine.seg.dips,filtered_frames=engine.seg.filtered,**engine.translator.counts) if engine else {},seconds=round(time.monotonic()-since,1),blocks=received,
                    audible=nonzero,displayed=count,dropped=engine.dropped if engine else 0,
                    recent=list(times))
        tmp=report.with_suffix('.'+session_id+'.tmp')
        try:
            tmp.write_text(json.dumps(record,separators=(',',':')))
            tmp.replace(report)
        except OSError:
            try:tmp.unlink(missing_ok=True)
            except OSError:pass
    try:
        from engine import Engine
        engine=Engine(send)
        if hello.get('audio',True):
            warm=Warmup(engine.load)
            if not warm.wait(125 if test else 18):
                send(dict(type='error',text='日语识别启动失败，请检查 K2 模型和运行环境。'))
                return
        try:engine.translator.start()
        except Exception:
            send(dict(type='error',text='请启动 Ollama，并确认已下载腾讯 Hy-MT2 1.8B Q4_K_M。'))
            return
        worker=threading.Thread(target=engine.consume,daemon=True)
        worker.start()
        local_reader=None
        file_enabled=False
        if sys.platform=='darwin' and hello.get('localFile') and warm and warm.done.is_set():
            try:
                import importlib.util
                file_enabled=importlib.util.find_spec('av') is not None and decoder_version() not in ('','18.1.0')
            except (ImportError,ValueError):pass
        send(dict(type='ready',version=VERSION,graceful=True,localFile=file_enabled))
        event('ready')
        while True:
            msg=recv()
            if not msg:
                event('port_closed')
                break
            if msg.get('type')=='stop':
                event(msg['reason'] if msg.get('reason') in ('manual','idle','end','navigation','pagehide','new_video','removed','offscreen','timeout','switch','update','audio_ended','host_error','host_timeout','close','unavailable') else 'close')
                break
            if warm and warm.loading:
                disposition=warm.handle(msg,send)
                if disposition=='skip':continue
                if disposition=='end':break
            if msg.get('type')=='reset':local_reader=None
            if msg.get('type')=='aac':
                if msg.get('gen')!=engine.generation or not file_enabled:continue
                try:
                    if local_reader is None:local_reader=LocalSource(msg)
                    for packet in local_reader.feed(msg):
                        received+=1
                        engine.handle(packet)
                    if time.monotonic()-last_write>6:status('active')
                except Exception:
                    file_enabled=False;local_reader=None
                    send(dict(type='fallback',gen=engine.generation))
                continue
            if msg.get('type')=='buffer':
                if msg.get('gen')==engine.generation:
                    engine.counters['web_segments']=int(msg['segments'])
                continue
            if msg.get('type')=='event':
                if msg.get('reason') in ('source_rebound','element_rebound','host_recovered','audio_resumed','same_page_url','rebuffer','host_restart','audio_lost'):event(msg['reason'])
                continue
            if msg.get('type')=='ping':
                send(dict(type='pong',healthy=worker.is_alive() and (not engine.delivery or engine.delivery.is_alive())))
                continue
            if msg.get('type')=='paint':
                row={k:round(float(msg.get(k,0)),3) for k in ['lag','asr','tr','queue','preview','length','cache','visible']}
                times.append(row)
                count+=int(row['visible'])
                if time.monotonic()-last_write>=6:status('active')
            else:
                if msg.get('type')=='pcm':
                    received+=1
                    nonzero+=int(bool(msg.get('audible')))
                engine.handle(msg)
                if time.monotonic()-last_write>6:status('active')
    except Exception as exc:
        event('failure_'+type(exc).__name__)
        raise
    finally:
        if engine:
            engine.stopping=True
            if worker and worker.is_alive():
                engine.reset(engine.generation+1)
                engine.tasks.put_nowait(None)
                worker.join(timeout=1.5)
            # Never free a context while the worker is still inside whisper.cpp.
            if engine.model and not (worker and worker.is_alive()) and (not warm or warm.done.is_set()):
                engine.model.close()
            engine.translator.close()
        if not test:
            # A quick source switch may already have started another session.
            try:
                if json.loads(report.read_text()).get('session')==session_id:
                    report.unlink(missing_ok=True)
            except (OSError,ValueError,AttributeError):pass

        lease.close()

if __name__=='__main__':
    try:run()
    except (BrokenPipeError,EOFError):pass
    except Exception as exc:
        try:send({'type':'error','text':'字幕服务异常 · '+type(exc).__name__})
        except Exception:pass
