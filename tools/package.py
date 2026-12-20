"""Build one deterministic GitHub release asset from an explicit source list."""
from pathlib import Path
import os,json,re,sys,zipfile,io
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
import update as u
EXAMPLE='2939178c756a7b1fc57389ad27e46224437032abf2b6a30d01adb529adc6ac63'

DESKTOP = ['Guide.txt', 'Source/App.swift', 'Source/Audio.cs', 'Source/Capture.swift', 'Source/Overlay.swift', 'Source/Session.swift', 'Source/Windows.cs', 'Source/bridge.py', 'Source/main.swift']
def include_desktop(setup):
    # Keep the 1.23 updater's file list intact. The sources ship as plain text.
    lines=['DESKTOP_FILES = {']
    for name in DESKTOP:
        file=ROOT/'desktop'/name
        u.require(file.resolve()==file and file.is_file(),'Invalid desktop source')
        content=file.read_text(encoding='utf-8')
        if name.endswith('.py'):compile(content,name,'exec')
        delimiter=chr(39)*3
        u.require(delimiter not in content and content.endswith(chr(10)),'Unexpected source delimiter')
        lines.append(repr(name)+': r'+delimiter+content+delimiter+',')
    lines.append('}')
    u.require(setup.count(b'DESKTOP_FILES = {}')==1,'Desktop source marker missing')
    return setup.replace(b'DESKTOP_FILES = {}',chr(10).join(lines).encode())

def collect(repo=''):
    u.require(not repo or re.fullmatch(u.REPO,repo),'无效发布地址')
    names=json.loads((ROOT/'tools/list.json').read_text(encoding='utf-8'))
    u.require(names==sorted(set(names)),'清单重复')
    data={}
    for name in names:
        f=u.path(ROOT/'app',name)
        b=f.read_bytes()
        if name=="setup.py":b=include_desktop(b)
        if name.endswith('.py'):compile(b,name,'exec')
        if name.endswith('.cmd'):b=b.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        if name.endswith('.mp4'):u.require(name=='extension/example.mp4' and u.sha(b)==EXAMPLE,'示例发生变化')
        if name.endswith('.npz'):u.require(name=='host/detector.npz' and u.sha(b)=='77aa73592b340277bdbb9d65967a6a81a7a29025582d44c70869bd487915d70b','Detector verification failed')
        data[name]=b
    data[u.CHANNEL]=json.dumps(dict(repository=repo),sort_keys=True).encode()
    guide=data.pop('Install.md')+b'\n\n'+(ROOT/'CHANGELOG.md').read_bytes()
    data[u.CHECK]=''.join(u.sha(b)+'  '+n+'\n' for n,b in sorted(data.items())).encode()
    ver=u.validate(data)
    page=(ROOT/'Start.html').read_text(encoding='utf-8')
    page=re.sub(r'随声字幕　/　\d+(?:\.\d+)+','随声字幕　/　'+ver,page)
    files={'Start.html':page.encode(),'AGENTS.md':(ROOT/'AGENTS.md').read_bytes(),'app/Install.md':guide}
    files.update({'app/'+n:b for n,b in data.items()})
    for n,b in files.items():
        if n.endswith(('.png','.mp4','.npz')):continue
        s=b.decode('utf-8-sig')
        if re.search(r'(?i)/[U]sers/|/[p]rivate/var/|/[h]ome/|[a-z]:\\[U]sers\\|BEGIN (?:[A-Z]+ )?PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20}|[a-z]+_pat_[A-Za-z0-9_]{30}|/[b]enchmark/|/[t]ests/|\.(?:wav|srt|vtt)\.bak|[\w.+-]+@[\w.-]+\.[a-z]{2,}',s):
            raise ValueError('意外的本地或私密内容，已停止打包 '+n)
    return ver,files
def make(files):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for name,b in files.items():
            info=zipfile.ZipInfo('LiveSubtitleTranslator/'+name,(2026,1,1,0,0,0))
            info.create_system=3
            info.external_attr=(0o100755 if name.endswith('.command') else 0o100644)<<16
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,b)
    return buf.getvalue()
def build():
    ver,files=collect(os.environ.get('GITHUB_REPOSITORY',''))
    tag=os.environ.get('GITHUB_REF_NAME','') if os.environ.get('GITHUB_REF_TYPE')=='tag' else ''
    if tag:u.require(tag=='v'+ver,'标签和应用版本不一致')
    buf=make(files)
    u.require(u.validate(u.unpack(buf))==ver,'校验失败')
    p=ROOT/'dist'/u.NAME
    p.parent.mkdir(exist_ok=True)
    p.write_bytes(buf)
    p.with_suffix('.zip.sha256').write_text(u.sha(buf)+'  '+u.NAME+'\n',encoding='utf-8')
    print(ver,u.NAME,len(buf),u.sha(buf))
if __name__=='__main__':build()
