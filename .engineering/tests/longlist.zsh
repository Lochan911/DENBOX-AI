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
cd "$D"
touch gpu.lock
"$PY" -I stage.py
"$PY" -IB - <<'PY'
# A long history: 450 chats. The list draws 200 at a time; search still reaches every chat.
import subprocess,sys,pathlib,runpy
st=runpy.run_path('store.py')['Store']();st.setting('setup.done','1');db=st.db
for room in range(2,451):
 db.execute("insert into rooms(id,title) values(?,?)",(room,'Synthetic chat %03d'%room))
 db.execute("insert into turns(room,question,response,files) values(?,?,?,'[]')",(room,'Question in room %d'%room,'Answer'))
db.commit();db.close()
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1
s=s.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle)
s=s.replace("   elif op=='recommend':","   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op=='search':reply(dict(rows=[]))\n   elif False:")
p.write_text(s)
r=subprocess.run([sys.executable,'-IB','stageapp.py','longlist.html',''],capture_output=True,text=True,timeout=90)
out=r.stdout.strip().splitlines()
print('\n'.join(l for l in out if l.startswith(('PASS','FAIL'))) or 'FAIL no result: '+r.stdout[-400:]+r.stderr[-400:])
ok=any(l.startswith('PASS') for l in out) and not any(l.startswith('FAIL') for l in out) and not pathlib.Path('network-attempt').exists()
sys.exit(0 if ok else 1)
PY
