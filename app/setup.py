"""Prepare local captioning for the browser chosen by the viewer."""
import argparse,contextlib,io,json,os,platform,re,shutil,struct,subprocess,sys,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import install as kit
WIN=kit.WIN
os.umask(0o077)
HTTP=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get_version():
    try:
        with HTTP.open('http://127.0.0.1:11434/api/version',timeout=2) as f:
            v=json.loads(f.read(1024))['version']
        return v if re.fullmatch(r'[0-9]+(?:[.][0-9]+){1,3}',v) else 'unknown'
    except (ValueError,KeyError,TypeError,OSError):return ''

def find_ollama():
    candidates=[shutil.which('ollama')]
    if WIN:
        candidates.append(Path(os.environ.get('LOCALAPPDATA',''))/'Programs/Ollama/ollama.exe')
    else:
        candidates+=['/Applications/Ollama.app/Contents/Resources/ollama','/opt/homebrew/bin/ollama','/usr/local/bin/ollama']
    for exe in candidates:
        if exe and Path(exe).is_absolute() and Path(exe).is_file():return str(Path(exe))
    return None

@contextlib.contextmanager
def local_server():
    app=find_ollama()
    if app:os.environ['PATH']=str(Path(app).parent)+os.pathsep+os.environ.get('PATH','')
    if get_version():
        yield
        return
    kit.ensure(app,'Install Ollama first. No remote translation service will be used.')
    proc=subprocess.Popen([app,'serve'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
        env=dict(os.environ,OLLAMA_HOST='127.0.0.1:11434',OLLAMA_NO_CLOUD='1'),creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)
    try:
        for i in range(60):
            if get_version():break
            if proc.poll() is not None:raise RuntimeError('Ollama stopped during startup')
            time.sleep(.35)
        else:raise RuntimeError('Local Ollama did not respond')
        yield
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=8)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()

def quiet(fn,*args):
    # Never retain a log. For troubleshooting install.py also exposes direct commands.
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args)

def prepare_audio():
    """An optional wheel in the application environment. Never required for live captions."""
    if WIN:return
    probe=[str(kit.PYTHON),'-IB','-c','import av']
    if subprocess.run(probe,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:return
    print('Optional local audio decoder / 正在准备本机视频预读组件 PyAV 18.1.0…',flush=True)
    try:
        subprocess.run([str(kit.PYTHON),'-I','-m','pip','--isolated','install','--quiet',
            '--only-binary=:all:','--no-deps','--no-cache-dir','--disable-pip-version-check',
            '--retries','1','--timeout','15','av==18.1.0'],check=True,timeout=100)
        subprocess.run(probe,check=True,timeout=15)
    except (OSError,subprocess.SubprocessError):
        print('Real-time audio available / 预读组件暂未装好，仍可实时听译。',flush=True)

def main():
    browsers=kit.WINDOWS if WIN else kit.MAC
    names={'115':'115 浏览器','chrome':'Chrome','edge':'Edge','chromium':'Chromium','edge-dev':'Edge Dev'}
    parser=argparse.ArgumentParser(description='随声字幕 · 在这台电脑上开启日语听译')
    parser.add_argument('browser',nargs='?',choices=list(browsers))
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    print('随声字幕  ·  日语 → 简体中文',flush=True)
    kit.ensure(sys.version_info[:2]==(3,11) and struct.calcsize('P')==8,'请使用 64 位 Python 3.11')
    kit.ensure(sys.platform in ('darwin','win32') and platform.machine().lower()==('amd64' if WIN else 'arm64'),'当前支持 Apple 芯片的 Mac 和 Windows x64。')
    if WIN:kit.ensure(sys.getwindowsversion().build>=19045,'请使用 Windows 10 22H2 或更高版本。')
    else:kit.ensure(int(platform.mac_ver()[0].split('.')[0])>=14,'请使用 macOS 14 或更高版本。')
    kit.verify_files()
    version=kit.manifest()
    if not args.browser:
        kit.ensure(sys.stdin.isatty(),'请指定常用浏览器。')
        print('Choose your browser / 你平时用哪个浏览器看视频？')
        for n,key in enumerate(browsers,1):print('  ',n,names[key])
        choice=input('Enter a number, or press Return to quit / 输入序号并回车，直接回车退出  ').strip()
        if not choice:return
        kit.ensure(choice in map(str,range(1,len(browsers)+1)),'这个序号不在列表里。')
        args.browser=list(browsers)[int(choice)-1]
    b=args.browser
    try:kit.registration(b,'preflight')
    except (RuntimeError,ValueError):
        raise RuntimeError('这个浏览器已连接另一份随声字幕。请保留原目录，从那里更新或先卸载原登记。')
    if not (get_version() or find_ollama()):
        raise RuntimeError('Install Ollama first / 还缺少 Ollama。请从 ollama.com/download 安装后再打开这里。')
    memory=quiet(kit.hardware)
    print('选择了 '+names[b]+'。'+('建议一次只放一个视频，有字幕时可直接载入。' if not memory or memory<12 else '默认使用低耗模式。'),flush=True)
    if not args.check:
        print('Preparing / 正在准备本机播放器和日语听译…',flush=True)
        kit.environment()
        prepare_audio()
    quiet(kit.assets,not args.check)
    with local_server():
        print('Downloading translation model / 正在准备中文翻译，首次下载需要一点时间…',flush=True)
        if not args.check:quiet(kit.model,True)
        verified=quiet(kit.model,False)
        if not verified:print('本机翻译文件暂时无法核验，请检查 Ollama 模型目录。')
        if not args.check:kit.launcher()
        print('Checking connection / 正在连接播放器…',flush=True)
        quiet(kit.probe)
        if not args.check:kit.registration(b,'install')
        kit.registration(b,'check')
    print('本机听译 '+version+' ready / 已就绪。')
    if not args.check:
        print('接下来，在 '+names[b]+' 的扩展管理页，选择「加载已解压的扩展程序」。')
        print('Load unpacked / 请选择这个文件夹',ROOT/'extension')
    print('网页按 '+('Alt' if WIN else 'Option')+' + Shift + J，也可以点随声字幕图标。')

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('已取消。');sys.exit(130)
    except subprocess.CalledProcessError:
        print('准备过程未完成。请检查网络、磁盘空间和上面的提示，修好后可重新运行。');sys.exit(1)
    except Exception as exc:print('未完成 ·',exc);sys.exit(1)
