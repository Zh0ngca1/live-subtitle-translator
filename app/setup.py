"""Optional desktop and browser clients sharing one local engine."""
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

# Release builds place readable desktop source here so 1.23 can validate the
# same installation file list. Selecting Web never builds or runs this code.
DESKTOP_FILES = {}
DESKTOP = ROOT/'Desktop'
APP = DESKTOP/('Captions.exe' if WIN else '随声字幕.app')
CSC = Path(os.environ.get('SystemRoot','C:/Windows'))/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
def desktop_platform():
    if WIN:
        kit.ensure(platform.machine().lower()=='amd64' and sys.getwindowsversion().build>=19045,
                   '需要 Windows 10 22H2 或更新的 x64 系统')
        kit.ensure(CSC.is_file(),'请安装 Windows .NET Framework 4.8 后重试')
    else:
        kit.ensure(sys.platform=='darwin' and platform.machine()=='arm64' and
                   tuple(map(int,platform.mac_ver()[0].split('.')[:2]))>=(14,2),
                   '桌面字幕需要 Apple 芯片及 macOS 14.2 或更新版本')
        kit.ensure(subprocess.run(['/usr/bin/xcode-select','-p'],capture_output=True).returncode==0,
                   '请先安装 Apple 命令行工具。在终端运行 xcode-select --install，完成后重试。')

def desktop_build(version):
    import tempfile,plistlib
    desktop_platform()
    kit.ensure(kit.PYTHON.is_file(),'请先运行安装程序以准备本机听译环境')
    kit.ensure(DESKTOP_FILES,'请使用发行包。源码目录请先运行 tools/package.py。')
    kit.ensure(not DESKTOP.is_symlink() and not APP.is_symlink(),'桌面程序目录不能是链接')
    if APP.exists():
        kit.ensure((DESKTOP/'version.txt').is_file(),'目标已有其他程序，请先检查 Desktop 目录')
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='.desktop-') as work:
        stage=Path(work)
        src=stage/'Source'
        src.mkdir()
        for name,content in DESKTOP_FILES.items():
            if name.endswith('.swift') and WIN or name.endswith('.cs') and not WIN:continue
            file=stage/name
            kit.ensure(file.resolve().is_relative_to(stage),'Invalid desktop source')
            file.write_bytes(content.encode('utf-8-sig' if WIN and name=='Guide.txt' else 'utf-8'))
        out=stage/APP.name
        if WIN:
            subprocess.run([str(CSC),'/nologo','/target:winexe','/platform:x64','/codepage:65001',
                '/r:System.Drawing.dll','/r:System.Windows.Forms.dll','/r:System.Web.Extensions.dll',
                '/out:'+str(out),str(src/'Audio.cs'),str(src/'Windows.cs')],check=True,timeout=90,stdout=subprocess.PIPE)
            subprocess.run([str(out),'--check'],check=True,timeout=20)
        else:
            contents=out/'Contents'
            (contents/'MacOS').mkdir(parents=True)
            (contents/'Resources').mkdir()
            subprocess.run(['/usr/bin/xcrun','swiftc','-swift-version','5','-target','arm64-apple-macos14.2',
                '-module-cache-path',str(stage/'cache'),*map(str,sorted(src.glob('*.swift'))),
                '-o',str(contents/'MacOS/Captions')],check=True,timeout=180,stdout=subprocess.PIPE)
            shutil.copyfile(src/'bridge.py',contents/'Resources/bridge.py')
            info=dict(CFBundleName='随声字幕',CFBundleDisplayName='随声字幕',CFBundleExecutable='Captions',
                CFBundleIdentifier='local.suisheng.desktop',CFBundleVersion=version,CFBundleShortVersionString=version,
                CFBundlePackageType='APPL',LSUIElement=True,NSHighResolutionCapable=True,
                NSAudioCaptureUsageDescription='开启听译时接收所选应用或系统播放的声音，在本机生成中文字幕。不保存音频和字幕。',
                LSMinimumSystemVersion='14.2',CaptionPython=str(kit.PYTHON))
            (contents/'Info.plist').write_bytes(plistlib.dumps(info))
            subprocess.run(['/usr/bin/codesign','--force','--sign','-',str(out)],check=True)
            subprocess.run(['/usr/bin/codesign','--verify','--strict',str(out)],check=True)
        (stage/'version.txt').write_text(version,encoding='ascii')
        # Only our own four outputs move. Keep preferences and the shared environment.
        DESKTOP.mkdir(exist_ok=True)
        names=['Guide.txt','version.txt',out.name]
        if WIN:
            kit.ensure(not (DESKTOP/'Source').is_symlink(),'Unsafe bridge folder')
            (DESKTOP/'Source').mkdir(exist_ok=True)
            names.append('Source/bridge.py')
        committed=[]
        try:
            for i,name in enumerate(names):
                old=stage/('prior-'+str(i))
                path=DESKTOP/name
                kit.ensure(not path.is_symlink(),'请勿覆盖链接')
                if path.exists():path.replace(old)
                committed.append((path,old))
                (stage/name).replace(path)
        except BaseException:
            for path,old in reversed(committed):
                if path.exists():path.replace(stage/('unused-'+path.name))
                if old.exists():old.replace(path)
            raise

def desktop_start(login=False):
    args=['--enable-login'] if login else []
    if WIN:
        subprocess.Popen([str(APP),*args],cwd=DESKTOP,stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)
    else:
        subprocess.run(['/usr/bin/open','-g',str(APP)]+(['--args']+args if args else []),
                       check=True,capture_output=True,timeout=15)

def add_desktop(version,login):
    desktop_build(version)
    desktop_start(login)
    print('Ready / 桌面字幕已就绪。'+('任务栏右下角（可能藏在 ∧ 中）' if WIN else '菜单栏右上角')+
          '点「译」开始，再点停止。右键选应用。 / Click 译 to start or stop. Right-click for options.')
    if not WIN:print('First use / 首次开启时，请允许系统音频录制。')

def choose(args,browsers,names):
    mode=args.mode or ('web' if args.browser else None)
    if not mode:
        kit.ensure(sys.stdin.isatty(),'Specify --mode web, desktop or both.')
        print('1  Web / 网页插件     浏览器视频、回看和预读')
        print('2  Desktop / 桌面字幕     给播放器、音声和直播加悬浮字幕，不用浏览器插件')
        print('3  Both / 都装     共用模型，无需重复下载')
        value=input('Choose 1, 2 or 3 / 请选择，直接回车退出  ').strip()
        if not value:return None
        kit.ensure(value in ('1','2','3'),'请选择 1、2 或 3。')
        mode={'1':'web','2':'desktop','3':'both'}[value]
    if mode=='desktop':kit.ensure(not args.browser,'Desktop mode needs no browser.')
    b=args.browser
    if mode!='desktop' and not b:
        kit.ensure(sys.stdin.isatty(),'请指定常用浏览器。')
        print('Choose your browser / 选择浏览器')
        for n,key in enumerate(browsers,1):print('  ',n,names[key])
        value=input('Number / 序号，直接回车退出  ').strip()
        if not value:return None
        kit.ensure(value in map(str,range(1,len(browsers)+1)),'这个序号不在列表里。')
        b=list(browsers)[int(value)-1]
    login=args.login
    if mode!='web' and not args.check:
        print('Desktop / 点「译」才听系统播放的声音，可能包含其他应用和通知。右键可只听一个应用。')
        if not WIN:print('Mac 桌面字幕需 Apple 命令行工具，首次开启需允许系统音频录制。')
        if WIN:print('Windows preview / Windows 10 22H2 支持全部系统声音，单应用建议使用 Windows 11。')
        if APP.exists() and (DESKTOP/'version.txt').is_file() and not login:
            print('Keeping your login preference / 已安装桌面版，保留原来的登录启动设置。右键「译」可以更改。')
        elif sys.stdin.isatty() and not login:
            login=input('Start idle at login? / 登录时启动桌面字幕？只显示图标，不自动收音 [y/N] ').strip().lower() in ('y','yes','是')
    return b,mode!='web',login

def main():
    browsers=kit.WINDOWS if WIN else kit.MAC
    names={'115':'115 浏览器','chrome':'Chrome','edge':'Edge','chromium':'Chromium','edge-dev':'Edge Dev'}
    parser=argparse.ArgumentParser(description='随声字幕 · 在这台电脑上开启日语听译')
    parser.add_argument('browser',nargs='?',choices=list(browsers))
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--mode',choices=['web','desktop','both'])
    parser.add_argument('--login',action='store_true',help='Start desktop icon at login, without audio')
    args=parser.parse_args()
    print('随声字幕  ·  日语 → 简体中文',flush=True)
    kit.ensure(sys.version_info[:2]==(3,11) and struct.calcsize('P')==8,'请使用 64 位 Python 3.11')
    kit.ensure(sys.platform in ('darwin','win32') and platform.machine().lower()==('amd64' if WIN else 'arm64'),'当前支持 Apple 芯片的 Mac 和 Windows x64。')
    if WIN:kit.ensure(sys.getwindowsversion().build>=19045,'请使用 Windows 10 22H2 或更高版本。')
    else:kit.ensure(int(platform.mac_ver()[0].split('.')[0])>=14,'请使用 macOS 14 或更高版本。')
    kit.verify_files()
    version=kit.manifest()
    choice=choose(args,browsers,names)
    if not choice:return
    b,desktop,login=choice
    if b:
        try:kit.registration(b,'preflight')
        except (RuntimeError,ValueError):
            raise RuntimeError('这个浏览器已连接另一份随声字幕。请从原目录更新，或先移除旧登记。')
    if desktop:desktop_platform()
    if not (get_version() or find_ollama()):
        raise RuntimeError('Install Ollama first / 请先安装 Ollama。')
    quiet(kit.hardware)
    if not args.check:
        print('Preparing shared models / 正在准备共用听译环境…',flush=True)
        kit.environment()
        if b:prepare_audio()
    quiet(kit.assets,not args.check)
    with local_server():
        if not args.check:quiet(kit.model,True)
        if not quiet(kit.model,False):print('请检查 Ollama 模型目录。')
        if b and not args.check:kit.launcher()
        quiet(kit.probe,bool(b))
        if b:
            if not args.check:kit.registration(b,'install')
            kit.registration(b,'check')
    print('本机听译 '+version+' ready / 已就绪。')
    if b and not args.check:
        print('在 '+names[b]+' 的扩展管理页选择「加载已解压的扩展程序」。')
        print('Load unpacked / 请选择这个文件夹',ROOT/'extension')
    if desktop:
        if args.check:
            kit.ensure(APP.exists() and (DESKTOP/'version.txt').read_text().strip()==version,'请重新运行桌面安装')
        else:
            print('Building desktop captions / 正在安装桌面字幕…',flush=True)
            add_desktop(version,login)

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('已取消。');sys.exit(130)
    except subprocess.CalledProcessError:
        print('准备过程未完成。请检查网络、磁盘空间和上面的提示，修好后可重新运行。');sys.exit(1)
    except Exception as exc:print('未完成 ·',exc);sys.exit(1)
