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
"$PY" -I - <<'PY'
import subprocess,sys,pathlib
p=pathlib.Path('stageapp.py')
s=p.read_text().replace("if x.get('type'):", """if x.get('nav') in ('tab','back','escape'):
    window.makeFirstResponder_(view)
    window.sendEvent_(key(chr(27),53) if x['nav']=='escape' else key(chr(9),48,A.NSEventModifierFlagShift if x['nav']=='back' else 0))
   if x.get('type'):""")
needle="   elif op=='recommend':"
assert s.count(needle)==1
p.write_text(s.replace(needle,needle+"""
    import time as _time
    file=pathlib.Path('attempt')
    n=int(file.read_text())+1 if file.exists() else 1
    file.write_text(str(n))
    if n==1:
     _time.sleep(1.8)
     return fail(Exception('Offline'))
    if n>=4:
     free=8*2**30
     rows=[dict(repo='fixture/'+tier,tier=tier,kind=kind,status='supported',size=size*2**30,need=size+2,commit='a'*40,storage=hub.download_space(size*2**30,free)) for tier,kind,size in [('compact','vision',3),('balanced','text',7),('small','text',1)]]
     rows.append(dict(repo='fixture/incompatible',tier='advanced',status='incompatible',reasons=['Test unsupported architecture']))
     return reply(dict(listing(),available=free,recommended=rows,preferred=hub.recommended_repo(rows,hub.memory_gb())))
    size=3*2**30
    return reply(dict(listing(),available=(4 if n==2 else 8)*2**30,recommended=[dict(repo='fixture/example',tier='compact',status='supported',size=size,need=6,storage=hub.download_space(size,(4 if n==2 else 8)*2**30))]))
"""))
r=subprocess.run([sys.executable,'-IB','stageapp.py','offline.html',''],timeout=30,stdout=subprocess.PIPE,text=True,check=True)
print(r.stdout)
assert 'PASS offline recovery' in r.stdout.splitlines()
PY
"$PY" -IB - <<'PY'
import subprocess,sys
for mode,expected in [('write','requested close'),('check','restored and cleared'),('again','clear survived close')]:
    result=subprocess.run([sys.executable,'-IB','stageapp.py','quit-draft.html',mode],timeout=25,stdout=subprocess.PIPE,text=True,check=True)
    print(result.stdout)
    assert 'PASS '+expected in result.stdout.splitlines()
PY
