"""Replay read-only macOS checks on this branch's ad hoc development bundle only."""
from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'.engineering/inspection'))
from bundleinspect import inspect_bundle
app=root/'dist/DENBOX AI.app'
assert app.is_dir() and app.resolve()==app
def probe(path):
    assert path==str(app)
    return dict(realpath=str(app.resolve()),is_dir=app.is_dir(),is_symlink=app.is_symlink(),
                fingerprint=repr([(p.stat().st_ino,p.stat().st_mtime_ns) for p in
                [app, app/'Contents/Info.plist',app/'Contents/MacOS/DENBOX AI',app/'Contents/Resources/launcher.zsh']]))
def runner(argv,timeout):
    assert argv[0] in ('/usr/bin/codesign','/usr/bin/plutil','/usr/sbin/spctl')
    assert argv[-1] in (str(app),str(app/'Contents/Info.plist'))
    result=subprocess.run(argv,timeout=timeout,capture_output=True,text=True)
    print(argv[0],argv[1],result.returncode)
    return result.returncode,result.stdout,result.stderr
r=inspect_bundle(str(app),runner,probe)
print(r.status,r.reasons)
assert r.status=='inspected'
e=r.evidence
print({k:e[k] for k in ('bundle_version','bundle_id','architectures','kind','gatekeeper','notarization')})
assert e['bundle_id']=='local.denbox.ai' and e['architectures']==['arm64']
assert e['kind']=='adhoc' and e['gatekeeper']=='rejected'
assert e['bundle_version']==sys.argv[1]
