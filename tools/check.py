"""Exercise upgrading and failure recovery in isolated temporary folders."""
import json,os,sys,io,zipfile,tempfile,subprocess,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from package import *
def fail(fn,*args):
    try:fn(*args)
    except (ValueError,KeyError,OSError):return
    raise AssertionError('unexpected acceptance')
def rewrite(src,updates):
    copy=src.copy()
    copy.pop(u.CHECK)
    copy.update(updates)
    copy[u.CHECK]=''.join(u.sha(b)+'  '+n+'\n' for n,b in sorted(copy.items())).encode()
    return copy
def materialize(base,d):
    for k,b in d.items():
        p=base/k;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
def verify():
    ch='sample-owner/live-subtitle-translator'
    version,files=collect(ch)
    raw=make(files)
    assert make(collect(ch)[1])==raw
    first=u.unpack(raw)
    assert u.repo(first)==ch
    for k in ['../x','host/../../../secret','host/user.log','host/service.py/xx','host/active-stats.json','Update.command/xx','../','/test.txt','host/con.py:x']:
        fail(u.checked,k)
    for k,b in files.items():
        if k.endswith('.html') and b'<script>' in b:
            for src in re.findall('<script>(.*?)</script>',b.decode(),re.S):
                subprocess.run(['node','--check'],input=src,text=True,check=True)
        if k.endswith('.js'):subprocess.run(['node','--check'],input=b,check=True)
    assert sum(k.endswith('.mp4') for k in files)==1 and not any(k.endswith(('.srt','.wav','.tsv')) for k in files)
    upd='65000.0.0'
    newer=rewrite(first,{p:first[p].replace(version.encode(),upd.encode()) for p in (u.M,u.V)})
    assert u.validate(newer)==upd
    uf=dict(files);uf.update({'app/'+k:v for k,v in newer.items()})
    remote=make(uf)
    info={'tag_name':'v'+upd,'prerelease':False,'draft':False,'assets':[{'name':u.NAME,'browser_download_url':'https://github.com/'+ch+'/releases/download/v'+upd+'/'+u.NAME,'digest':'sha256:'+u.sha(remote),'size':len(remote)}]}
    saved=u.fetch
    try:
        u.fetch=lambda url,n:json.dumps(info).encode() if 'api.github.com/' in url else remote
        assert u.online(first)==newer
        assert u.online(newer)==None
        info['assets'][0]['digest']='sha256:'+'0'*64
        fail(u.online,first)
    finally:u.fetch=saved
    offline=u.unpack(make(collect('')[1]))
    u.compatible(offline,first)
    fail(u.compatible,first,offline)
    fail(u.compatible,offline,rewrite(first,{'install.py':b'changed'}))
    fail(u.compatible,first,first)
    fail(u.compatible,newer,first)
    fail(u.compatible,first,rewrite(newer,{'requirements.txt':b'x'}))
    fail(u.compatible,first,rewrite(newer,{u.CHANNEL:b'{"repository":"someone/other"}'}))
    fail(u.compatible,first,rewrite(newer,{u.M:json.dumps(dict(json.loads(newer[u.M]),permissions=['tabs'])).encode()}))
    fail(u.validate,dict(first,**{u.V:b'x'}))
    with tempfile.TemporaryDirectory(dir=ROOT) as d:
        home=Path(d).resolve()
        sentinels={'host/japanese/weights':b'weights','.venv/fake':b'not changed','host/local.suisheng.captions.json':b'configuration','extension/_metadata/state':b'preserved'}
        legacy=rewrite({k:v for k,v in first.items() if k not in u.NEW},{})
        materialize(home,legacy);materialize(home,sentinels)
        u.apply(home,legacy,first)
        assert u.installed(home)==first
        assert u.unpack((home/u.SAVED).read_bytes())==legacy
        u.apply(home,first,newer)
        assert u.installed(home)==newer
        back=u.unpack((home/u.SAVED).read_bytes())
        u.apply(home,newer,back,True)
        assert u.installed(home)==first
        write=u.put
        def flaky(p,b,*a):
            if p==home/u.V and b==newer[u.V]:raise OSError('simulation')
            return write(p,b,*a)
        u.put=flaky
        try:fail(u.apply,home,first,newer)
        finally:u.put=write
        assert u.installed(home)==first
        assert all((home/n).read_bytes()==v for n,v in sentinels.items())
        target=home/u.V
        target.unlink();target.symlink_to(home/'host/japanese/weights')
        fail(u.installed,home)
    print('OK  archive, JS, publisher, version, configuration, migration, update, rollback, failed write, link rejection')
if __name__=='__main__':verify()
