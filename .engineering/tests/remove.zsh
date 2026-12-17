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
import subprocess,sys,pathlib,json,shutil
K,K2,K3='fixture__Installed@aaaaaaaaaaaa','fixture__NoSpace@bbbbbbbbbbbb','fixture__Paused@cccccccccccc'
root=pathlib.Path('models');(root/K).mkdir(parents=True);(root/K/'model.safetensors').write_bytes(b'x'*64);(root/K/'config.json').write_text('{}')
(root/'.partial'/K3).mkdir(parents=True);(root/'.partial'/K3/'model.safetensors').write_bytes(b'x'*32)
row=dict(repo='fixture/Installed',commit='a'*40,path=str((root/K).resolve()),runtime='bundled',kind='text',state='READY',size=64)
(root/'registry.json').write_text(json.dumps({K:row,K2:dict(state='FAILED',error='Not enough free disk space: 5.1 GB needed, 1.0 GB free.'),
 K3:dict(repo='fixture/Paused',commit='c'*40,path=str((root/K3).resolve()),runtime='bundled',kind='text',state='PAUSED',size=2**30)}))
pathlib.Path('active-model.json').write_text(json.dumps(dict(key=K,runtime='bundled',path=row['path'],kind='text',repo=row['repo'],commit=row['commit'])))
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1
s=s.replace(needle,"""store.setting('setup.done','1')
def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle)
needle="   elif op=='recommend':"
assert s.count(needle)==1
s=s.replace(needle,"   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op=='search':reply(dict(rows=[]))\n   elif False:")
p.write_text(s)
r=subprocess.run([sys.executable,'-IB','stageapp.py','remove.html',''],timeout=30,capture_output=True,text=True)
print(r.stdout,r.stderr[-600:])
assert not pathlib.Path('network-attempt').exists()
assert r.returncode==0 and 'PASS model removal in the window' in r.stdout.splitlines()
reg=json.loads((root/'registry.json').read_text())
assert sorted(reg)==[K3] and not (root/K).exists() and (root/'.partial'/K3/'model.safetensors').exists(),sorted(reg)
assert json.loads(pathlib.Path('active-model.json').read_text()).get('key') is None
if sys.argv[1]:
 for f in pathlib.Path('.').glob('shot-*.png'):shutil.copy(f,sys.argv[1])
print('PASS files on disk match the window')
PY
