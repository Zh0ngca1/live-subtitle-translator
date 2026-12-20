"""On-demand updater. No install hooks, log upload, background check, or
automatic restart. Treat the selected GitHub publisher as a code publisher."""
import argparse,ast,contextlib,hashlib,io,json,os,re,sys,tempfile,urllib.request,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
LIMIT=12*1024*1024
NAME='LiveSubtitleTranslator.zip'
PREFIX='LiveSubtitleTranslator/app/'
CHECK='SHA256SUMS'
M='extension/manifest.json'
V='host/service.py'
CHANNEL='channel.json'
SAVED='.suisheng-previous.zip'
NEW={'Update.command','Update.cmd','update.py',CHANNEL}
ADDED=('host/acoustic_head.py', 'host/bound_predicate.py', 'host/compact_ja.py', 'host/detector.npz', 'host/inside.py', 'host/recover.py', 'host/spoken_clause.py', 'host/spoken_slots.py', 'host/turn_repair.py')
ADDED=set(ADDED)
FIXED={'requirements.txt','assets.json','Bridge.cs'}
REPO=r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}'
def require(ok,reason):
    if not ok:raise ValueError(reason)
def sha(blob):return hashlib.sha256(blob).hexdigest()
def version(s):
    require(re.fullmatch(r'(?:0|[1-9]\d{0,4})(?:\.(?:0|[1-9]\d{0,4})){2}',s),'版本号无效')
    return tuple(map(int,s.split('.')))
def checked(name):
    require(name in ADDED|NEW|FIXED|{'install.py','setup.py','Mac.command','Windows.cmd','Install.md',CHECK}
            or re.fullmatch(r'(?:host/[a-z][a-z_0-9]*\.py|extension/[a-z][a-z_0-9-]*\.(?:css|html|js|png|mp4|json))',name),'文件清单包含未支持的项目')
    return name
def unpack(raw):
    require(len(raw)<=LIMIT,'文件过大')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files=z.infolist()
        require(len(files)<=120 and sum(x.file_size for x in files)<=LIMIT,'文件数量或大小异常')
        out={}
        for f in files:
            if f.filename in ('LiveSubtitleTranslator/AGENTS.md','LiveSubtitleTranslator/Start.html',PREFIX+'Install.md'):continue
            require(f.filename.startswith(PREFIX) and not f.is_dir(),'压缩包结构异常')
            name=checked(f.filename[len(PREFIX):])
            require(name not in out and f.file_size<=LIMIT,'重复文件或过大的文件')
            out[name]=z.read(f)
    validate(out)
    return out

def parse(blob):
    rows={}
    for line in blob.decode('utf-8').splitlines():
        digest,name=line.split('  ',1)
        require(name!=CHECK and name not in rows and re.fullmatch('[0-9a-f]{64}',digest),'校验清单无效')
        rows[checked(name)]=digest
    require({M,V,'install.py','setup.py'}|FIXED<=rows.keys(),'安装文件不完整')
    return rows
def validate(blobs):
    rows=parse(blobs[CHECK])
    require(rows=={n:sha(b) for n,b in blobs.items() if n!=CHECK},'安装文件校验失败')
    v=json.loads(blobs[M])['version']
    version(v)
    if version(v)>=(1,18,0):require(ADDED<=blobs.keys(),'Missing recognition modules')
    st=ast.parse(blobs[V])
    vals=[ast.literal_eval(n.value) for n in st.body if isinstance(n,ast.Assign) and any(getattr(t,'id','')=='VERSION' for t in n.targets)]
    require(vals==[v],'扩展和服务版本不一致')
    return v

def path(root,n):
    p=root/checked(n)
    require(not p.is_symlink() and not p.parent.is_symlink() and p.resolve()==p and p.parent.is_dir(),'请勿通过链接更新')
    return p
def installed(root):
    assert root.is_absolute()
    sums=path(root,CHECK).read_bytes()
    blobs={CHECK:sums}
    for name,d in parse(sums).items():
        p=path(root,name)
        require(p.is_file() and p.stat().st_size<=LIMIT,'原安装不完整')
        blobs[name]=p.read_bytes()
    validate(blobs)
    return blobs
def repo(blobs):
    r=json.loads(blobs.get(CHANNEL,b'{"repository":""}'))['repository']
    require(not r or re.fullmatch(REPO,r),'发布地址无效')
    return r
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        require(newurl.startswith(('https://release-assets.githubusercontent.com/','https://objects.githubusercontent.com/')),'下载地址有变化，请在发行页手动下载')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def fetch(url,limit):
    req=urllib.request.Request(url,headers={'User-Agent':'LiveSubtitleTranslator-Update'})
    import ssl
    ctx=ssl.create_default_context()
    if sys.platform=='darwin' and Path('/etc/ssl/cert.pem').is_file():
        ctx.load_verify_locations('/etc/ssl/cert.pem')
    opener=urllib.request.build_opener(Redirect(),urllib.request.HTTPSHandler(context=ctx))
    with opener.open(req,timeout=25) as r:data=r.read(limit+1)
    require(len(data)<=limit,'下载内容超出预期')
    return data
def online(old):
    channel=repo(old)
    require(channel,'Offline copy. Get a new zip from the publisher. / 离线包请向分享者获取新版。')
    print('正在向 GitHub 查询版本，来源为 '+channel,flush=True)
    r=json.loads(fetch('https://api.github.com/repos/'+channel+'/releases/latest',512*1024))
    tag=r['tag_name']
    require(tag.startswith('v') and not r['draft'] and not r['prerelease'],'暂时没有可用的正式版')
    if version(tag[1:])<=version(validate(old)):return
    asset,=[z for z in r['assets'] if z['name']==NAME]
    url='https://github.com/'+channel+'/releases/download/'+tag+'/'+NAME
    require(asset['browser_download_url']==url and 0<asset['size']<=LIMIT,'请核对发布页来源')
    raw=fetch(url,LIMIT)
    require(asset.get('digest')=='sha256:'+sha(raw) and len(raw)==asset['size'],'发布校验失败，请重新下载')
    blobs=unpack(raw)
    require(validate(blobs)==tag[1:] and repo(blobs)==channel,'不匹配的版本或来源')
    return blobs
def compatible(old,new,rollback=False):
    a,b=validate(old),validate(new)
    first=not (old.keys()&NEW)
    bind=not repo(old) and bool(repo(new))
    if not rollback:
        require(version(b)>version(a) or ((first or bind) and a==b),'已有此版本或更新版本')
        require(NEW<=new.keys(),'请下载含更新器的正式发行包')
        require(not repo(old) or repo(old)==repo(new),'发布者已变更，请手动核验')
    if version(a)<(1,18,0)<=version(b) and not rollback:
        require(new.keys()-NEW==(old.keys()-NEW)|ADDED,'Unexpected files in upgrade')
    elif version(b)<(1,18,0)<=version(a) and rollback:
        require(old.keys()-NEW==(new.keys()-NEW)|ADDED,'Unexpected files in rollback')
    else:require((old.keys()-NEW)==(new.keys()-NEW),'文件结构有变化，请按发布说明升级')
    require(all(old[k]==new[k] for k in FIXED),'运行环境有变化，请按发布说明升级')
    manifests=[json.loads(x[M]) for x in (old,new)]
    for m in manifests:
        m.pop('version')
        m.pop('description',None)
    require(manifests[0]==manifests[1],'扩展配置已变更，请先核对权限')
    if (first or bind) and a==b:require(all(new[k]==old[k] for k in old.keys()-{CHECK,CHANNEL,'Install.md'}),'同版本核心文件不一致')

def put(p,data,mode=0o644):
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(data);f.flush();os.fsync(f.fileno())
            f.close()
            tmp.chmod(mode)
            os.replace(tmp,p)
        finally:
            with contextlib.suppress(FileNotFoundError):tmp.unlink()
def save(root,old):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in old.items():z.writestr(PREFIX+k,v)
    raw=buf.getvalue()
    require(unpack(raw)==old,'未能保存上一版')
    put(root/SAVED,raw,0o600)
def apply(root,old,new,rollback=False):
    compatible(old,new,rollback)
    lock=root/'.suisheng-update-lock'
    lock.mkdir()
    try:
        require(installed(root)==old,'安装目录已发生变化')
        for k in new.keys()-old.keys():require(not path(root,k).exists(),'更新入口有同名文件')
        require(not (root/SAVED).is_symlink(),'备份路径异常')
        if not rollback:save(root,old)
        changed=[]
        try:
            for k in sorted(old.keys()|new.keys(),key=lambda k:(k==CHECK,k)):
                if old.get(k)==new.get(k):continue
                f=path(root,k)
                if k in new:put(f,new[k],0o755 if k.endswith('.command') else 0o644)
                else:f.unlink()
                changed.append(k)
            require(installed(root)==new,'写入后校验失败')
        except BaseException:
            for k in reversed(changed):
                f=path(root,k)
                if k in old:put(f,old[k],0o755 if k.endswith('.command') else 0o644)
                else:f.unlink()
            raise
    finally:lock.rmdir()

def main():
    ap=argparse.ArgumentParser()
    g=ap.add_mutually_exclusive_group()
    g.add_argument('--archive',type=Path)
    g.add_argument('--rollback',action='store_true')
    ap.add_argument('--target',type=Path,default=ROOT)
    args=ap.parse_args()
    root=args.target.resolve()
    old=installed(root)
    if args.archive or args.rollback:
        src=args.archive or root/SAVED
        require(src.is_file() and src.stat().st_size<=LIMIT,'未找到有效的发行包或旧版备份')
        raw=src.read_bytes()
        print('所选文件 SHA-256  '+sha(raw))
        new=unpack(raw)
    else:new=online(old)
    if not new:
        print('Up to date / 当前已是最新版。')
        return
    compatible(old,new,args.rollback)
    print('随声字幕 · Live Subtitle Translator  '+validate(old)+' → '+validate(new)+'    '+(repo(new) or '离线文件'))
    print('安装目录  '+str(root))
    print('请先关闭听译和本机播放器。仅在信任来源时继续。')
    if input('Close playback first. Type Y to update, Enter to cancel / 输入 Y 确认更新，直接回车取消  ').strip().lower()!='y':return
    apply(root,old,new,args.rollback)
    print('Done. If you use the browser extension, reload it. / 已完成。如使用网页插件，请在扩展管理页重新加载并确认已连接。')
    if (root/'Desktop/version.txt').is_file() and (root/'Desktop/version.txt').read_text(encoding='ascii').strip()!=validate(new):
        if args.rollback:
            print('Desktop build unchanged. / 回退只还原主程序文件，桌面版未更改。')
        else:
            entry='Windows.cmd' if sys.platform=='win32' else 'Mac.command'
            print('Quit 译, then run '+entry+' and choose 2 to update desktop captions. / 右键「译」退出，再打开 '+entry+' 选 2 更新桌面版，保留现有设置。')
if __name__=='__main__':
    try:main()
    except (EOFError,KeyboardInterrupt):print('已取消。')
    except Exception as exc:
        print('未完成。'+(str(exc) if type(exc) is ValueError else '请检查网络、发行包和原安装目录，或请助手查看 AGENTS.md。'))
        sys.exit(1)
