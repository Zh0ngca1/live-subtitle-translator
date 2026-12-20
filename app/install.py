"""Install the private, local caption host. No launch-at-login or browser edits."""
import argparse, ast, base64, hashlib, json, os, pathlib, platform, shlex, shutil
import struct, subprocess, sys, tempfile, urllib.request, zipfile

Path = pathlib.Path
ROOT = Path(__file__).resolve().parent
HOST = ROOT/'host'
WIN = sys.platform=='win32'
PYTHON = ROOT/'.venv'/('Scripts/python.exe' if WIN else 'bin/python3.11')
NAME = 'local.suisheng.captions'
CFG = HOST/(NAME+'.json')
EXE = HOST/('bridge.exe' if WIN else 'launch')
MODEL = 'hf.co/tencent/Hy-MT2-1.8B-GGUF:Q4_K_M'
# Reference GGUF from Tencent, revision 6c541cd9ceb0f6ae60efb2c29fb597a498203db1.
# The Ollama manifest also contains a template and can vary across releases.
REFERENCE_GGUF = 'dc5f44fcf1fa496ee7ad725982c0c8c553a4de00259b53af84c4b89fb0c06699'
REFERENCE_MANIFEST = '33a3a4ab0f4e2da0599a30ca3bd1442048313218c8aeb80ebe5f5561bd5a9434'
ORIGIN = 'chrome-extension://ccmoabknaggkdaekphicedipnolfafkj/'
MAC = {'115':'115Browser','chrome':'Google/Chrome','edge':'Microsoft Edge',
       'chromium':'Chromium','edge-dev':'Microsoft Edge Dev'}
WINDOWS = {'chrome':r'Google\Chrome','edge':r'Microsoft\Edge','chromium':'Chromium'}

def ensure(cond, msg):
    if not cond: raise RuntimeError(msg)

def read(p): return json.loads(p.read_text(encoding='utf-8'))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def manifest():
    m = read(ROOT/'extension/manifest.json')
    h = hashlib.sha256(base64.b64decode(m['key'])).hexdigest()
    eid = ''.join('abcdefghijklmnop'[int(c,16)] for c in h[:32])
    ensure('chrome-extension://'+eid+'/'==ORIGIN,'Unexpected extension ID')
    st = ast.parse((HOST/'service.py').read_text(encoding='utf-8'))
    v, = [ast.literal_eval(x.value) for x in st.body if isinstance(x,ast.Assign)
          and any(getattr(t,'id','')=='VERSION' for t in x.targets)]
    ensure(v==m['version'],'Mixed releases')
    return v

def verify_files():
    for line in (ROOT/'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        h,name = line.split('  ',1)
        p = ROOT/name
        ensure(p.resolve().is_relative_to(ROOT) and sha(p)==h,'Package changed: '+name)

def fetch(url,out,limit):
    ensure(url.startswith('https://'),'HTTPS required')
    curl = str(Path(os.environ['SystemRoot'])/'System32/curl.exe') if WIN else '/usr/bin/curl'
    subprocess.run([curl,'-q','--progress-bar','--fail','--location','--proto','=https','--proto-redir','=https',
                    '--retry','2','--connect-timeout','20','--max-time','1200',
                    '--max-filesize',str(limit),'--output',str(out),url],check=True)
    ensure(out.stat().st_size<=limit,'Download too large')

def assets(download=False,repair=False):
    for item in read(ROOT/'assets.json'):
        dest=HOST/item['file']
        ensure(dest.resolve().is_relative_to(HOST),'Invalid path')
        ensure(not dest.is_symlink(),'Refusing linked model')
        if dest.exists():
            ensure(dest.is_file(),'Check the model path')
            if dest.stat().st_size==item['bytes'] and sha(dest)==item['sha256']:continue
            ensure(download and repair,'Existing model mismatch: '+str(dest))
        ensure(download,'Missing model: '+dest.name)
        print('Downloading',dest.name,flush=True)
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as work:
            tmp=Path(work)/'model'
            if 'wheel' in item:
                whl=Path(work)/'vad.whl'
                fetch(item['url'],whl,5000000)
                ensure(sha(whl)==item['wheel'],'Unexpected VAD source')
                with zipfile.ZipFile(whl) as z:
                    tmp.write_bytes(z.read('faster_whisper/assets/silero_vad_v6.onnx'))
            else:fetch(item['url'],tmp,item['bytes']+1024)
            ensure(tmp.stat().st_size==item['bytes'] and sha(tmp)==item['sha256'],'Invalid model: '+dest.name)
            tmp.replace(dest)

def hardware():
    """Local estimate only. Never select a different model from RAM size alone."""
    chip=platform.machine()
    gib=None
    try:
        if WIN:
            import ctypes
            # MEMORYSTATUSEX has two DWORDs followed by seven DWORDLONGs.
            class Memory(ctypes.Structure):
                _fields_=[('size',ctypes.c_uint32),('load',ctypes.c_uint32),
                          ('physical',ctypes.c_uint64),('rest',ctypes.c_uint64*6)]
            info=Memory()
            info.size=ctypes.sizeof(info)
            if ctypes.WinDLL('kernel32').GlobalMemoryStatusEx(ctypes.byref(info)):
                gib=info.physical/2**30
            chip=os.environ.get('PROCESSOR_IDENTIFIER',chip)
        else:
            def prop(key):
                return subprocess.check_output(['/usr/sbin/sysctl','-n',key],text=True,
                                               stderr=subprocess.DEVNULL,timeout=3).strip()
            gib=int(prop('hw.memsize'))/2**30
            chip=prop('machdep.cpu.brand_string')
    except (OSError,ValueError,subprocess.SubprocessError,AttributeError):
        pass
    ram='unknown' if gib is None else f'{gib:.1f} GiB'
    free=shutil.disk_usage(ROOT).free/2**30
    print(f'Hardware: {platform.system()} / {chip} / RAM {ram} / free disk {free:.1f} GiB')
    if free<4:print('Storage: check free space on both the package and Ollama volumes before downloading.')
    if gib is None or gib<15.5:
        print('Trial: prefer an existing Chinese track. For speech, use one session at 1x and monitor memory.')
    else:
        print('ReazonSpeech K2 INT8 + Hy-MT2 1.8B Q4_K_M, one session at 1x.')
    print('Local mode. Use the sample at any time from the player.')
    return round(gib,1) if gib is not None else None

def compare_translation(entry,verify_bytes):
    """Link the active Ollama manifest to the local GGUF before claiming parity."""
    digest=str(entry.get('digest','')).lower().removeprefix('sha256:')
    same=digest==REFERENCE_MANIFEST
    print('Hy-MT2 manifest:', 'REFERENCE' if same else 'OTHER OR UNKNOWN')
    store=Path(os.environ.get('OLLAMA_MODELS') or (Path.home()/'.ollama/models')).expanduser()
    repo,tag=MODEL.rsplit(':',1)
    meta=store/'manifests'/repo/tag
    blob=store/'blobs'/('sha256-'+REFERENCE_GGUF)
    try:
        # Do not trust a similarly named file from a different Ollama instance.
        raw=meta.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=digest:
            print('GGUF UNVERIFIED: active manifest differs from local storage. Check OLLAMA_MODELS.')
            return False
        layers=[x['digest'] for x in json.loads(raw)['layers']
                if x.get('mediaType')=='application/vnd.ollama.image.model']
        if len(layers)!=1:
            print('GGUF UNVERIFIED: cannot identify one model layer.')
            return False
        ensure(layers==['sha256:'+REFERENCE_GGUF],'Different Hy-MT2 weights. Keep existing model and report the mismatch.')
        if not verify_bytes:
            print('GGUF reference layer found. Run check to verify the file.')
            return False
        ensure(sha(blob)==REFERENCE_GGUF,'GGUF checksum mismatch. No file has been replaced.')
    except (OSError,KeyError,TypeError,ValueError,AttributeError):
        print('GGUF UNVERIFIED: local weights not readable. Check the Ollama model directory.')
        return False
    print('GGUF MATCH:',REFERENCE_GGUF)
    return True

def model(pull=False):
    http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def lookup():
        try:
            with http.open('http://127.0.0.1:11434/api/tags',timeout=8) as resp:
                return next((m for m in json.load(resp)['models'] if m['name'].lower()==MODEL.lower()),None)
        except OSError as e:
            raise RuntimeError('Please open Ollama at 127.0.0.1:11434 and retry') from e
    entry=lookup()
    if not entry and pull:
        app=shutil.which('ollama')
        if not app and not WIN:app='/Applications/Ollama.app/Contents/Resources/ollama'
        ensure(app and Path(app).is_file(),'Install Ollama and reopen the terminal')
        subprocess.run([app,'pull',MODEL],env=dict(os.environ,OLLAMA_HOST='127.0.0.1:11434'),check=True,stdout=subprocess.DEVNULL)
        entry=lookup()
    ensure(entry,'Missing Ollama model: '+MODEL)
    return compare_translation(entry,not pull)

def environment():
    ensure(not (ROOT/'.venv').is_symlink(),'Check private environment directory')
    ready=False
    if PYTHON.is_file():
        try:ready=subprocess.run([str(PYTHON),'-IB','-c','import pip,sys; assert sys.version_info[:2]==(3,11)'],capture_output=True,timeout=15).returncode==0
        except (OSError,subprocess.TimeoutExpired):pass
    if not ready:
        subprocess.run([sys.executable,'-I','-m','venv',str(ROOT/'.venv')],check=True,stdout=subprocess.DEVNULL)
    else:
        verify='''import sys,importlib.metadata as md
try:
    for line in open(sys.argv[1],encoding="utf8"):
        k,v=line.strip().split("==")
        if md.version(k)!=v:sys.exit(1)
    import numpy,kaldi_native_fbank,onnxruntime
except md.PackageNotFoundError:sys.exit(1)'''
        if subprocess.run([str(PYTHON),'-IB','-c',verify,str(ROOT/'requirements.txt')],capture_output=True).returncode==0:
            return
    subprocess.run([str(PYTHON),'-I','-m','pip','--isolated','install','--quiet','--force-reinstall','--only-binary=:all:',
                   '--no-cache-dir','--disable-pip-version-check','-r',str(ROOT/'requirements.txt')],check=True,stdout=subprocess.DEVNULL)

def launcher(rebuild=True):
    if WIN and (rebuild or not EXE.is_file()):
        csc=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
        ensure(csc.exists(),'Missing Windows .NET Framework 4 compiler')
        subprocess.run([str(csc),'/nologo','/target:exe','/platform:x64','/out:'+str(EXE),str(ROOT/'Bridge.cs')],check=True,capture_output=True)
    elif not WIN:
        EXE.write_text('#!/bin/sh\nexec '+shlex.quote(str(PYTHON))+' -I -B -u -X utf8 '+
                       shlex.quote(str(HOST/'service.py'))+' "$@"\n',encoding='utf-8')
        EXE.chmod(0o700)
    data={'name':NAME,'description':'Live Subtitle Translator','path':str(EXE),
          'type':'stdio','allowed_origins':[ORIGIN]}
    CFG.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')

def registration(browser,action):
    # Never replace an unrelated host or register a wildcard extension ID.
    if WIN:
        import winreg
        path='\\'.join(('Software',WINDOWS[browser],'NativeMessagingHosts',NAME))
        flags=winreg.KEY_WOW64_64KEY
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,path,0,winreg.KEY_READ|flags) as key:
                orig=winreg.QueryValueEx(key,'')[0]
                ensure(Path(orig).resolve()==CFG.resolve(),'Another caption host is registered. Remove it from its original directory first.')
                if action=='remove':
                    n,v,_=winreg.QueryInfoKey(key)
                    ensure((n,v)==(0,1),'Registry key is shared')
        except FileNotFoundError:
            ensure(action not in ('check','locate'),'Host not registered')
            if action=='install':
                with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,path,0,winreg.KEY_WRITE|flags) as key:
                    winreg.SetValueEx(key,'',0,winreg.REG_SZ,str(CFG))
            return
        if action=='remove':winreg.DeleteKeyEx(winreg.HKEY_CURRENT_USER,path,flags)
    else:
        reg=Path.home()/'Library/Application Support'/MAC[browser]/'NativeMessagingHosts'/CFG.name
        ensure(not reg.is_symlink(),'Refusing a symlink registration')
        if reg.exists():
            ensure(read(reg).get('path')==str(EXE),'Another installation is already registered: '+str(reg))
            if action=='remove':reg.unlink()
            elif action=='check':ensure(read(reg)==read(CFG),'Registration differs')
        elif action in ('check','locate'):raise RuntimeError('Host not registered')
        if action=='install':
            reg.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=reg.parent,delete=False) as f:
                f.write(CFG.read_bytes())
            os.replace(f.name,reg)

def probe(browser=True):
    if browser:ensure(read(CFG)['allowed_origins']==[ORIGIN] and read(CFG)['path']==str(EXE),'Host settings mismatch')
    # Check the actual model constructor and VAD. Never silently pass on a fallback.
    src="""import sys;sys.path.insert(0,sys.argv[1])
import importlib.metadata as md
from pathlib import Path
for line in Path(sys.argv[2]).read_text(encoding='utf-8').splitlines():
    name,expected=line.split('==')
    if md.version(name)!=expected:raise RuntimeError('Dependency mismatch: '+name+' requires '+expected)
from engine import Engine
from translator import simplified
from jp_asr import model
e=Engine(lambda m:None)
e.load()
if not e.seg.japanese or not e.counters.get('sound_ready') or simplified('簡體')!='简体':raise RuntimeError('K2 or simplified Chinese failed')
model('gtcrn_simple.onnx')
e.model.close()"""
    subprocess.run([str(PYTHON),'-I','-B','-X','utf8','-c',src,str(HOST),str(ROOT/'requirements.txt')],check=True,timeout=120,stdout=subprocess.DEVNULL)
    if not browser:return
    def message(m):
        b=json.dumps(m).encode()
        return struct.pack('=I',len(b))+b
    for check in [True,False]:
        data=message(dict(type='init',test=True,check=check,audio=True))+message(dict(type='stop'))
        p=subprocess.run([str(EXE),ORIGIN],input=data,capture_output=True,timeout=155,check=True)
        ensure(len(p.stdout)>4,'Empty host reply')
        n,=struct.unpack('=I',p.stdout[:4])
        result=json.loads(p.stdout[4:4+n])
        ensure(result.get('version')==manifest() and result.get('type')==('connected' if check else 'ready'),str(result))
    print('K2 / VAD / GTCRN / Ollama / native messaging OK',manifest())

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['install','check','remove','prepare','profile'])
    parser.add_argument('browser',choices=list(WINDOWS if WIN else MAC),nargs='?')
    args=parser.parse_args()
    ensure(sys.platform in ('win32','darwin') and sys.version_info[:2]==(3,11),'Use 64-bit Python 3.11 on macOS or Windows')
    ensure(platform.machine().lower()==('amd64' if WIN else 'arm64') and struct.calcsize('P')==8,'Requires Apple Silicon or Windows x64')
    if not WIN:ensure(int(platform.mac_ver()[0].split('.')[0])>=14,'Requires macOS 14+')
    if args.command=='profile':
        hardware();return
    ensure(args.command=='prepare' or args.browser,'Choose a browser')
    if args.command=='remove':
        registration(args.browser,'remove')
        print('Registration removed. Models and files left untouched.');return
    verify_files()
    print('Live Subtitle Translator',manifest(),flush=True)
    if args.command!='prepare':registration(args.browser,'preflight')
    if args.command in ('install','prepare'):
        hardware();environment();assets(True);model(True);launcher()
    else:
        assets();verified=model()
    probe()
    if args.command=='install':registration(args.browser,'install')
    if args.command!='prepare':registration(args.browser,'check')
    if args.command=='check':
        if verified:print('REFERENCE WEIGHTS OK. Browser playback and speed still require a separate test.')
        else:print('CONNECTION OK / WEIGHTS UNVERIFIED. Do not claim identical weights.')
    print('OK. Load this extension directory:',ROOT/'extension')

if __name__=='__main__':
    try:main()
    except Exception as e:
        print('STOP:',e,file=sys.stderr)
        sys.exit(1)
