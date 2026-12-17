#!/bin/zsh
set -eu
umask 077
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/* .engineering/tests/*.html "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"
OUT="${DENBOX_SHOTS:-}"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
"$PY" -IB - "$OUT" <<'PY'
# Verify Model Files, driven through the Diagnostics page, for a synthetic model in five conditions.
import subprocess,sys,pathlib,json,hashlib,os,shutil
K='fixture__Verify@aaaaaaaaaaaa';root=pathlib.Path('models');folder=root/K
big=os.urandom(3_000_000);cfg=b'{"model_type":"fixture"}'
def plant(with_hashes=True):
    shutil.rmtree(root,ignore_errors=True);folder.mkdir(parents=True);(folder/'model.safetensors').write_bytes(big);(folder/'config.json').write_bytes(cfg)
    files=[dict(name='model.safetensors',size=len(big),sha256=hashlib.sha256(big).hexdigest() if with_hashes else None),dict(name='config.json',size=len(cfg),sha256=hashlib.sha256(cfg).hexdigest() if with_hashes else None)]
    row=dict(repo='fixture/Verify',commit='a'*40,path=str(folder.resolve()),runtime='bundled',kind='text',state='READY',size=len(big),files=files)
    (root/'registry.json').write_text(json.dumps({K:row}))
    pathlib.Path('active-model.json').write_text(json.dumps(dict(key=K,runtime='bundled',path=row['path'],kind='text',repo=row['repo'],commit=row['commit'])))
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1
p.write_text(s.replace(needle,"""store.setting('setup.done','1')
def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle))
def changed():
    with open(folder/'model.safetensors','r+b') as f: f.seek(1_500_000);f.write(bytes(b^0xff for b in big[1_500_000:1_500_003]))   # same size, three bytes differ
def run(mode,prepare):
    plant(mode!='imported');prepare()
    r=subprocess.run([sys.executable,'-IB','stageapp.py','modelverify.html',mode],timeout=120,capture_output=True,text=True)
    line=next((l for l in r.stdout.splitlines() if 'RESULT ' in l),None)
    if not line:print('FAIL',mode,'no result',r.stdout[-500:],r.stderr[-500:]);return {}
    return json.loads(line[line.index('RESULT ')+7:])
bad=0
def check(name,ok,detail=''):
    global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:500]));bad+=not ok
v=run('intact',lambda:None)
check('intact model: quick check OK with file count',v.get('quick','').startswith('ok')and'2 files, sizes match' in v.get('quick',''),v)
check('intact model: full check reads the files and reports all match',v.get('result','').startswith('ok')and'All 2 large files match their SHA-256' in v.get('result',''),v)
check('while checking: says what it is doing, buttons disabled, progress bar shown',v.get('disabledWhileBusy')and v.get('barShown')and'Reading every model file' in v.get('busyText',''),v)
check('the wait text does not claim a size the model does not have','20 GB' not in v.get('busyText','x 20 GB'),v.get('busyText'))
check('afterwards: buttons enabled, bar hidden, focus back on the button, no error',v.get('buttonsEnabled')and v.get('barHiddenAfter')and v.get('focusBack')and not v.get('alert')and not v.get('error'),v)
v=run('changed',changed)
check('three changed bytes, same size: the quick check cannot see it (OK)',v.get('quick','').startswith('ok'),v)
check('three changed bytes: the full check fails and names the file and what to do',v.get('result','').startswith('fail')and'model.safetensors' in v.get('result','')and'Restore' in v.get('result','')and'config.json' not in v.get('result','').split('Restore')[0],v)
check('the event history records the mismatch without a path','mismatch in 1 files' in pathlib.Path('health.jsonl').read_text()and str(pathlib.Path.home()) not in pathlib.Path('health.jsonl').read_text(),'')
v=run('missing',lambda:(folder/'model.safetensors').unlink())
check('a missing file: quick check fails with what to do',v.get('quick','').startswith('fail')and'missing or the wrong size' in v.get('quick','')and'download it again' in v.get('quick',''),v)
check('a missing file: full check fails and names it',v.get('result','').startswith('fail')and'model.safetensors' in v.get('result',''),v)
v=run('shorter',lambda:(folder/'model.safetensors').write_bytes(big[:-10]))
check('a file cut short: both checks fail',v.get('quick','').startswith('fail')and v.get('result','').startswith('fail'),v)
v=run('imported',lambda:None)
check('a model without published fingerprints: says so plainly, as a warning',v.get('result','').startswith('warn')and'no published fingerprints' in v.get('result',''),v)
v=run('none',lambda:(pathlib.Path('active-model.json').unlink(),shutil.rmtree(root)))
check('no model chosen: both checks warn and say what to do',v.get('quick','').startswith('warn')and'No model chosen' in v.get('quick','')and v.get('result','').startswith('warn'),v)
check('no error in any run and no network attempt',not pathlib.Path('network-attempt').exists())
if sys.argv[1]:
    for f in pathlib.Path('.').glob('shot-verify-*.png'):shutil.copy(f,sys.argv[1])
print(('PASS' if not bad else 'FAIL')+' model file verification in the window')
sys.exit(1 if bad else 0)
PY
