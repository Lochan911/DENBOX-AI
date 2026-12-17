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
OUT="${DENBOX_SHOTS:?set DENBOX_SHOTS to an output folder}"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
"$PY" -IB - "$OUT" <<'PY'
import subprocess,sys,pathlib,json,shutil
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
r=subprocess.run([sys.executable,'-IB','stageapp.py','screens.html',''],timeout=170,capture_output=True,text=True)
print(r.stdout,r.stderr[-600:])
assert not pathlib.Path('network-attempt').exists()
assert r.returncode==0 and any(l.startswith('PASS screens') for l in r.stdout.splitlines())
out=pathlib.Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
n=0
for f in sorted(pathlib.Path('.').glob('shot-*.png')):shutil.copy(f,out/f.name[5:]);n+=1
print('copied',n,'captures to',out)
PY
