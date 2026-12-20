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
    candidates.append(OLLAMA)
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
    probe=[str(kit.PYTHON),'-IB','-c','import av; assert av.__version__ != "18.1.0"']
    try:
        if subprocess.run(probe,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=90).returncode==0:return
    except subprocess.TimeoutExpired:
        print('Real-time audio available / 预读组件启动较慢，仍可实时听译。',flush=True)
        return
    print('Optional local audio decoder / 正在准备本机视频预读组件 PyAV 18.1.1…',flush=True)
    try:
        subprocess.run([str(kit.PYTHON),'-I','-m','pip','--isolated','install','--quiet',
            '--only-binary=:all:','--no-deps','--no-cache-dir','--disable-pip-version-check',
            '--retries','1','--timeout','15','av==18.1.1'],check=True,timeout=240,stdout=subprocess.DEVNULL)
        subprocess.run(probe,check=True,timeout=90,stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        print('Real-time audio available / 预读组件准备超时，仍可实时听译。',flush=True)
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
        tools=subprocess.run(['/usr/bin/xcode-select','-p'],capture_output=True).returncode==0
        if not tools:subprocess.run(['/usr/bin/xcode-select','--install'],capture_output=True)
        kit.ensure(tools,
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

# Release manager. The 1.24 updater accepts these entry points in place.
PRIVATE=ROOT/'.tools'
OLLAMA=PRIVATE/'ollama'/('ollama.exe' if WIN else 'ollama')
STATE=ROOT/'.caption-install.json'
def ensure_ollama():
    if get_version() or find_ollama():return
    import tempfile
    name,digest,limit=(
        ('ollama-windows-amd64.zip','200af8fb0c11526e1f35fff6302edd18908e571da77d30a228eeed49a73b0ec1',1808745969)
        if WIN else ('ollama-darwin.tgz','156f23311c9c6fe4c103f9f8dcbb9333856993d670991ab77205cfe23eadd988',195338844))
    kit.ensure(not PRIVATE.is_symlink() and not OLLAMA.parent.exists(),'请检查 .tools/ollama 目录')
    kit.ensure(shutil.disk_usage(ROOT).free>(8 if WIN else 4)*1024**3,'请先释放磁盘空间 / Free space required')
    PRIVATE.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PRIVATE) as tmp:
        base=Path(tmp)
        blob=base/name
        kit.fetch('https://github.com/ollama/ollama/releases/download/v0.40.25/'+name,blob,limit)
        kit.ensure(kit.sha(blob)==digest,'下载校验失败，请重试 / Download check failed')
        files=base/'runtime'
        files.mkdir()
        tar=Path(os.environ['SystemRoot'])/'System32/tar.exe' if WIN else Path('/usr/bin/tar')
        subprocess.run([str(tar),'-xf',str(blob),'-C',str(files)],check=True,timeout=360)
        kit.ensure((files/OLLAMA.name).is_file(),'请使用 Ollama 官方安装程序 / Install Ollama')
        files.replace(OLLAMA.parent)

def is_registered(browser):
    try:kit.registration(browser,'locate');return True
    except (OSError,ValueError,RuntimeError):return False

def previous():
    keys=kit.WINDOWS if WIN else kit.MAC
    try:
        state=kit.read(STATE)
        if not isinstance(state,dict):state={}
    except (OSError,ValueError):state={}
    names=[b for b in keys if b in (state.get('web') or []) or is_registered(b)]
    return names, APP.exists() or (DESKTOP/'version.txt').is_file() or state.get('desktop') is True

def remember(names,desktop):
    import update
    update.put(STATE,json.dumps({'web':names,'desktop':desktop}).encode())

def validate_environment():
    kit.ensure(sys.version_info[:2]==(3,11) and struct.calcsize('P')==8,'请从安装入口重新打开 / Open the installer')
    kit.ensure((WIN and platform.machine().lower()=='amd64' and sys.getwindowsversion().build>=19045) or
               (sys.platform=='darwin' and platform.machine()=='arm64' and int(platform.mac_ver()[0].split('.')[0])>=14),
               '需要 Apple 芯片 macOS 14+ 或 Windows x64 10 22H2+')

def guard():
    import runpy
    return runpy.run_path(str(kit.HOST/'service.py'),run_name='caption_guard')['SessionLease']()

def idle_desktop():
    # An idle tray app acknowledges the request itself. A busy app never broadens capture.
    if not APP.exists():return False
    old=(DESKTOP/'version.txt')
    if not old.exists() or tuple(map(int,old.read_text(encoding='ascii').strip().split('.'))) < (1,25,0):
        return False
    import update
    flag=DESKTOP/'.maintenance'
    ack=DESKTOP/'.ack'
    token=os.urandom(10).hex()
    if flag.is_symlink() or ack.is_symlink():raise RuntimeError('Invalid client state')
    update.put(flag,token.encode())
    try:
        for i in range(24):
            time.sleep(.065)
            if not ack.is_file():continue
            msg=ack.read_text(encoding='ascii')
            if msg==token+' busy':raise RuntimeError('请先停止桌面听译')
            if msg==token:
                time.sleep(.45)
                return True
    finally:
        flag.unlink(missing_ok=True)
        ack.unlink(missing_ok=True)
    return False

def install_clients(names,desktop,login,repair,report,native=False):
    version=kit.manifest()
    prior,had=previous()
    for b in names:kit.registration(b,'preflight')
    if desktop:desktop_platform()
    report('准备本机运行环境 / Preparing runtime')
    if not get_version() and not find_ollama():
        report('正在准备 Ollama，首次需要下载 / Downloading Ollama')
        ensure_ollama()
    kit.environment()
    if names:prepare_audio()
    report('检查语音模型，只补缺失或损坏的文件 / Checking speech models')
    kit.assets(True,repair=True)
    report('检查翻译模型，首次下载可能需要几分钟 / Checking translation model')
    with local_server():
        quiet(kit.model,True)
        if not quiet(kit.model,False):raise RuntimeError('请检查 Ollama 模型目录 / Check model storage')
        report('检查模型和应用连接 / Checking local engine')
        if names:kit.launcher(rebuild=not native)
        quiet(kit.probe,bool(names))
    for b in names:
        kit.registration(b,'install')
        kit.registration(b,'check')
    remember(list(dict.fromkeys(prior+names)),had)
    if desktop:
        report('准备桌面悬浮字幕 / Setting up desktop captions')
        was_running=idle_desktop()
        try:
            if not APP.exists() or not desktop_ok(version):
                desktop_build(version)
        finally:
            if was_running and APP.exists():desktop_start()
        if not was_running and (not repair or not had or not native):desktop_start(login)
        remember(list(dict.fromkeys(prior+names)),True)
    return '修复完成 / Repaired' if repair else '安装完成 / Installed'

def desktop_ok(version):
    try:
        if (DESKTOP/'version.txt').read_text(encoding='ascii').strip()!=version:return False
        if WIN:
            return subprocess.run([str(APP),'--check'],capture_output=True,timeout=20).returncode==0
        return (APP/'Contents/Resources/bridge.py').is_file() and subprocess.run(
            ['/usr/bin/codesign','--verify','--strict',str(APP)],capture_output=True,timeout=15).returncode==0
    except (OSError,subprocess.SubprocessError):return False

def update_clients(report):
    import update,runpy
    old=update.installed(ROOT)
    kit.ensure(update.repo(old),'离线包请使用新版压缩包升级 / Use a new release zip')
    report('检查正式版并验证下载 / Checking release')
    new=update.online(old)
    web,desktop=previous()
    target=update.validate(new) if new else update.validate(old)
    rebuild=desktop and not desktop_ok(target)
    if not new and not rebuild:return '已是最新版 / Up to date'
    if new:update.compatible(old,new)
    if rebuild:desktop_platform()
    report('保留本机模型和偏好，正在更新 / Keeping models and settings')
    reopen=idle_desktop() if rebuild else False
    changed=False
    try:
        if new:
            update.apply(ROOT,old,new)
            changed=True
        if rebuild:
            setup=runpy.run_path(str(ROOT/'setup.py'),run_name='caption_upgrade')
            setup['desktop_build'](target)
    except BaseException:
        if changed:update.apply(ROOT,new,old,rollback=True)
        raise
    finally:
        if reopen and APP.exists():desktop_start()
    return '更新完成 / Updated · '+target

def manage(action,report=lambda s:None,web=None,desktop=False,login=False,native=False):
    validate_environment()
    kit.verify_files()
    with guard():
        if action=='update':return update_clients(report)
        if action=='finish':
            version=kit.manifest()
            report('正在同步桌面字幕，沿用已有模型 / Updating desktop captions')
            if not desktop_ok(version):
                reopen=idle_desktop()
                try:desktop_build(version)
                finally:
                    if reopen and APP.exists():desktop_start()
                if not reopen:desktop_start()
            return '桌面版已同步 / Desktop updated · '+version
        if action=='repair':
            web,desktop=previous()
            kit.ensure(web or desktop,'未找到安装，请先选择安装方式 / Choose a client to install')
        if action not in ('install','repair'):raise ValueError('Invalid selection')
        return install_clients(web or [],desktop,login,action=='repair',report,native)

def pick_browser():
    saved,_=previous()
    if saved:return saved[0]
    if WIN:
        for key,suffix in [('chrome','Google/Chrome/Application/chrome.exe'),('edge','Microsoft/Edge/Application/msedge.exe')]:
            if any((Path(os.environ[d])/suffix).is_file() for d in ('PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA') if d in os.environ):return key
        return 'edge'
    for key,app in [('115','115Browser'),('chrome','Google Chrome'),('edge','Microsoft Edge'),('chromium','Chromium')]:
        if (Path('/Applications')/(app+'.app')).is_dir():return key
    return 'chrome'

def wizard(initial):
    import tkinter as tk
    from tkinter import ttk
    import threading, queue
    window=tk.Tk()
    window.title('随声字幕    ·    '+kit.manifest())
    window.resizable(False,False)
    window.configure(bg='#f5f8f6')
    box=tk.Frame(window,padx=28,pady=24,bg='#f5f8f6')
    box.pack(fill='both',expand=True)
    font='Microsoft YaHei UI' if WIN else 'PingFang SC'
    def label(t,size=12,color='#254540',bold=False):
        x=tk.Label(box,text=t,anchor='w',justify='left',bg='#f5f8f6',fg=color,wraplength=480,
                   font=(font,size,'bold' if bold else 'normal'))
        x.pack(fill='x',pady=4)
        return x
    existing,installed=previous()
    if installed and (DESKTOP/'version.txt').is_file() and (DESKTOP/'version.txt').read_text(encoding='ascii').strip()!=kit.manifest() and initial=='install':
        initial='finish'
    title=label('随声字幕',24,'#11483d',True)
    label('日语实时听译    /    Japanese audio → Chinese subtitles',12,'#467267')
    tabs=tk.Frame(box,bg='#f5f8f6')
    tabs.pack(fill='x',pady=(18,6))
    option=tk.StringVar(value='both' if installed and existing else 'desktop' if installed else 'web')
    keys=kit.WINDOWS if WIN else kit.MAC
    names={'115':'115 浏览器','edge':'Microsoft Edge','chrome':'Google Chrome','chromium':'Chromium','edge-dev':'Edge Dev'}
    login=tk.BooleanVar(value=False)
    browser=ttk.Combobox(box,state='readonly',values=[names[b] for b in keys],width=42)
    browser.current(list(keys).index(pick_browser()))
    desc=label('',13,'#143f36',True)
    browser.pack(fill='x',pady=6)
    enable=ttk.Checkbutton(box,text='登录时启动，只显示图标   /   Start idle at login',variable=login)
    hint=label('',11,'#47645c')
    def choose():
        m=option.get()
        install.configure(text='安装  Install',command=lambda:begin('install'))
        desc.configure(text={'web':'网页插件 · 适合视频回看、预读和保存字幕','desktop':'桌面字幕 · 听音声、看直播，点「译」启停','both':'两种都装 · 共用同一套本机模型'}[m])
        browser.configure(state='disabled' if m=='desktop' else 'readonly')
        if m!='web' and not installed:enable.pack(anchor='w',before=hint,pady=3)
        else:enable.pack_forget()
        extra='桌面默认听全部系统播放声音，右键「译」可只听一个应用。' if m!='web' else '浏览器会要求你亲自确认加载插件。'
        if m!='web' and not WIN:extra+=' Mac 若提示安装 Apple 命令行工具，请允许后重试。'
        hint.configure(text=extra+'\n只补齐所需组件和模型，首次需联网，建议预留 '+('8' if WIN else '4')+' GB。')
    radios=[]
    for m,t in [('web','网页 Web'),('desktop','桌面 Desktop'),('both','都装 Both')]:
        b=ttk.Radiobutton(tabs,text=t,value=m,variable=option,command=choose)
        b.pack(side='left',padx=(0,18));radios.append(b)
    status=label('准备就绪   /   Ready',12,'#00765b')
    bar=ttk.Progressbar(box,mode='indeterminate',length=466)
    bar.pack(fill='x',pady=(4,15))
    buttons=tk.Frame(box,bg='#f5f8f6');buttons.pack(fill='x')
    inbox=queue.Queue()
    busy=False
    def reveal():
        folder=ROOT/'extension'
        if WIN:os.startfile(str(folder))
        else:subprocess.Popen(['/usr/bin/open',str(folder)])
    def begin(action):
        nonlocal busy
        if busy:return
        busy=True
        m=option.get()
        selected=list(keys)[browser.current()]
        data=dict(web=[] if m=='desktop' else [selected],desktop=m!='web',login=m!='web' and not installed and login.get())
        status.configure(text='请保留此窗口 / Keep this window open',fg='#00765b')
        title.configure(text={'finish':'同步桌面版 · Update','install':'正在安装 · Setup','repair':'正在检查 · Repair','update':'检查更新 · Update'}[action])
        for b in controls+[browser]:b.configure(state='disabled')
        bar.start(14)
        def run():
            try:
                result=manage(action,lambda s:inbox.put(('step',s)),**data)
                inbox.put(('ok',result))
            except Exception as e:inbox.put(('fail',friendly(e)))
        def poll():
            nonlocal busy
            while not inbox.empty():
                what,t=inbox.get_nowait()
                status.configure(text=t,fg='#8b351f' if what=='fail' else '#00765b')
                if what=='step':continue
                busy=False;bar.stop()
                for b in controls:b.configure(state='normal')
                choose()
                if what=='fail':
                    title.configure(text='可重试 · Try again')
                    return
                title.configure(text='随声字幕 · Ready')
                if action=='install' and data['web']:
                    hint.configure(text='在 '+names[selected]+' 的扩展管理页开启开发者模式，选「加载已解压的扩展程序」。选择已打开的 extension 文件夹。\nChoose Load unpacked → extension.')
                    try:reveal()
                    except OSError:pass
                    install.configure(text='打开扩展文件夹',command=reveal)
                elif action=='install':hint.configure(text='播放日语声音后，点屏幕右侧的「译」开始，再点停止。右键可设置音源。\nClick 译 to start or stop.')
                else:hint.configure(text='如果使用网页插件，请在浏览器扩展管理页重新加载。\nReload the extension if installed.')
                return
            window.after(120,poll)
        threading.Thread(target=run,daemon=False).start()
        window.after(120,poll)
    install=ttk.Button(buttons,text='安装  Install',command=lambda:begin('install'))
    update=ttk.Button(buttons,text='一键更新  Update',command=lambda:begin('update'))
    repair=ttk.Button(buttons,text='检查并修复  Repair',command=lambda:begin('repair'))
    for b in (install,update,repair):b.pack(side='left',padx=(0,7),ipady=4)
    controls=radios+[install,update,repair,enable]
    choose()
    def close():
        if not busy:window.destroy()
        else:status.configure(text='请等当前操作完成 / Please wait…')
    window.protocol('WM_DELETE_WINDOW',close)
    window.bind('<Return>',lambda _:begin('install') if initial=='install' and install.cget('text')=='安装  Install' else close())
    if not (existing or installed):
        repair.configure(state='disabled')
        update.configure(state='disabled')
    if initial!='install':window.after(100,lambda:begin(initial))
    window.mainloop()

def friendly(e):
    text=str(e)
    if 'xcode-select' in text:return '需要 Apple 命令行工具，安装完成后请重试 / Install Command Line Tools, then retry.'
    if 'Package changed' in text or 'Missing release' in text:return '安装文件已改变，请重新解压官方包。保留原有模型目录。'
    if isinstance(e,RuntimeError) and len(text)<160:return text
    if isinstance(e,PermissionError):return '文件被占用或无写入权限。退出桌面字幕，确认已解压后重试。'
    if isinstance(e,subprocess.CalledProcessError):return '组件未能准备好。检查网络、磁盘空间，点「检查并修复」重试。'
    if isinstance(e,ValueError) and len(text)<140:return text
    return '未完成。请检查网络、安装目录或系统权限后重试。 / Check connection and folder access.'

def main():
    browsers=kit.WINDOWS if WIN else kit.MAC
    names={'115':'115 浏览器','chrome':'Chrome','edge':'Edge','chromium':'Chromium','edge-dev':'Edge Dev'}
    parser=argparse.ArgumentParser(description='随声字幕 · 在这台电脑上开启日语听译')
    parser.add_argument('browser',nargs='?',choices=list(browsers))
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--mode',choices=['web','desktop','both'])
    parser.add_argument('--login',action='store_true',help='Start desktop icon at login, without audio')
    parser.add_argument('--wizard',choices=['install','repair','update'])
    args=parser.parse_args()
    if args.wizard:return wizard(args.wizard)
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
    if not args.check:ensure_ollama()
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
    if not args.check:
        names,has=previous()
        remember(list(dict.fromkeys(names+([b] if b else []))),desktop or has)

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('已取消。');sys.exit(130)
    except subprocess.CalledProcessError:
        print('准备过程未完成。请检查网络、磁盘空间和上面的提示，修好后可重新运行。');sys.exit(1)
    except Exception as exc:print('未完成 ·',exc);sys.exit(1)
