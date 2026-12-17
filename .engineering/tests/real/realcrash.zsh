#!/bin/zsh
# REAL MODEL recovery. In the real window with the owner's local model, the test kills the engine in the middle of an
# answer, twice: first the model worker, then the coordinator above it. Only processes descended from the app this
# script starts are touched (checked by parent chain). The owner's chats and settings are never opened; the app
# process is refused any network connection.
# Usage: realcrash.zsh
set -eu
umask 077
cd "${0:A:h:h:h:h}"
HOME_STORE="$HOME/Library/Application Support/HarborLocal"
MODEL=$(/usr/bin/plutil -extract id raw -o - q4.json | sed 's|.*/||')
[[ -f "$HOME_STORE/$MODEL/config.json" && -x "$HOME_STORE/oMLX.app/Contents/MacOS/omlx-cluster-python" ]] || { echo "SKIPPED: the owner's model or oMLX runtime is not on this Mac"; exit 3 }
pgrep -f "HarborLocal/.*(release|coordinator|worker4)\.py" >/dev/null && { echo "SKIPPED: the installed app is using the model"; exit 3 }
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReal.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local}
cp -R donate microphone browser control "$D/"
cp *.py q4run q4.json built.html Harbor.icns tests/* .engineering/tests/real/*.html "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
ln -s "$HOME_STORE/$MODEL" "$D/$MODEL"
ln -s "$HOME_STORE/oMLX.app" "$D/oMLX.app"
PY="$PWD/build/runtime/bin/python3"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
"$PY" -IB - <<'PY'
import subprocess,sys,pathlib,json,time,os,sqlite3,threading,signal
fixture=__import__('runpy').run_path('store.py')['Store'](); fixture.setting('setup.done','1'); fixture.db.close()
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1
p.write_text(s.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  open('network-attempt','a').write(repr(args)[:200]+'\\n')
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle))
def family(root):
    """Processes descended from the app started here: (pid, parent pid, resident MB, command)."""
    rows=[l.split(None,3) for l in subprocess.run(['/bin/ps','-axo','pid=,ppid=,rss=,command='],capture_output=True,text=True).stdout.splitlines()]
    rows=[(int(a),int(b),int(c),d) for a,b,c,d in (r for r in rows if len(r)==4)]
    keep={root};grew=True
    while grew:
        grew=False
        for pid,ppid,_,_ in rows:
            if ppid in keep and pid not in keep:keep.add(pid);grew=True
    return [(pid,ppid,rss/1024,cmd) for pid,ppid,rss,cmd in rows if pid in keep and pid!=root]
alive=lambda pid:not subprocess.run(['/bin/ps','-p',str(pid)],capture_output=True).returncode
t0=time.time()
app=subprocess.Popen([sys.executable,'-IB','stageapp.py','realcrash.html','crash'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
err=[];threading.Thread(target=lambda:err.append(app.stderr.read()),daemon=True).start()
killer=threading.Timer(900,app.kill);killer.daemon=True;killer.start()
result=None;bad=0;engines={}
def check(name,ok,detail=''):
    global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:900]),flush=True);bad+=not ok
for line in app.stdout:
    line=line.rstrip('\n')
    if line.startswith('KILL '):
        who=line.split()[1];f=family(app.pid)
        for pid,ppid,m,c in f:print('INFO engine process while answering: pid %d, parent %d, %.0f MB, %s'%(pid,ppid,m,' '.join(x.split('/')[-1] for x in c.split()[:4])[:110]),flush=True)
        if who=='worker':target=max(f,key=lambda r:r[2],default=None)                       # the process holding the model
        else:target=next((r for r in f if 'coordinator.py' in r[3]),None)
        engines[who]=[r[0] for r in f]
        check('%s: found among the processes descended from the app'%who,bool(target),f)
        if target:os.kill(target[0],signal.SIGKILL);print('INFO killed the %s (pid %d, %.0f MB)'%(who,target[0],target[2]),flush=True)
    elif line.startswith('ROUND '):
        who=line.split()[1];time.sleep(1.5);left=[pid for pid in engines.get(who,[]) if alive(pid)]
        check('%s killed: none of the engine processes of that answer is still running (none orphaned holding the model)'%who,not left,[(pid,subprocess.run(['/bin/ps','-p',str(pid),'-o','rss=,command='],capture_output=True,text=True).stdout[:150]) for pid in left])
    elif line.startswith('INFO '):print(line[:700],flush=True)
    elif line.startswith('[['):result=line
app.wait();killer.cancel()
print('INFO whole run %.0f s'%(time.time()-t0))
if not result:print('FAIL no result',''.join(err)[-2500:]);sys.exit(1)
for name,ok,detail in json.loads(result):check(name,ok,detail)
time.sleep(2)
check('nothing descended from the app is left after it closed',family(app.pid)==[] and not [p for v in engines.values() for p in v if alive(p)],family(app.pid))
d=sqlite3.connect('file:history.db?mode=ro',uri=True)
n=d.execute("select count(*) from turns where response is not null").fetchone()[0];d.close()
check('all five turns are stored with an answer',n==5,n)
check('the app process made no network attempt',not pathlib.Path('network-attempt').exists())
print(('PASS' if not bad else 'FAIL')+' REAL MODEL recovery after the engine is killed')
sys.exit(1 if bad else 0)
PY
