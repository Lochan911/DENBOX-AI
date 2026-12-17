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
import runpy,subprocess,sys
s=runpy.run_path('store.py')['Store']()
s.setting('setup.done','1')
for name,archive in [('School records',0),('Old school',1)]:
    s.manage(dict(action='new'))
    s.db.execute('update rooms set title=?,archive=? where id=?',(name,archive,s.current))
    for n in range(45):
        i=s.insert('Item '+str(n))
        answer='École Straße '+name if not n else 'other'
        s.db.execute('update turns set response=? where id=?',(answer,i))
s.manage(dict(action='new'))
s.db.commit()
s.db.close()
r=subprocess.run([sys.executable,'-IB','stageapp.py','search.html',''],timeout=24,capture_output=True,text=True)
print(r.stdout,r.stderr[-400:])
assert r.returncode==0 and 'PASS chat search' in r.stdout.splitlines()
PY
