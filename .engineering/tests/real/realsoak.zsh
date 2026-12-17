#!/bin/zsh
# REAL MODEL soak. Many turns in one real window with the owner's local model: short questions, a small attachment on
# some, and Stop in the middle of a long answer on every fifth. Memory is read only for the app process this script
# starts and the processes descended from it (checked by parent chain). WebKit's page helpers are not descendants and
# are not measured. The owner's chats and settings are never opened; the app process is refused any network connection.
# Usage: realsoak.zsh [rounds]   (default 30)
set -eu
umask 077
ROUNDS=${1:-30}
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
"$PY" -IB - "$ROUNDS" <<'PY'
import subprocess,sys,pathlib,json,time,os,sqlite3,threading
rounds=sys.argv[1]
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
    """The app process started here and every process descended from it: (pid, resident MB, command)."""
    rows=[l.split(None,3) for l in subprocess.run(['/bin/ps','-axo','pid=,ppid=,rss=,command='],capture_output=True,text=True).stdout.splitlines()]
    rows=[(int(a),int(b),int(c),d) for a,b,c,d in (r for r in rows if len(r)==4)]
    keep={root};grew=True
    while grew:
        grew=False
        for pid,ppid,_,_ in rows:
            if ppid in keep and pid not in keep:keep.add(pid);grew=True
    return [(pid,rss/1024,cmd) for pid,_,rss,cmd in rows if pid in keep]
t0=time.time()
app=subprocess.Popen([sys.executable,'-IB','stageapp.py','realsoak.html',rounds],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
err=[];threading.Thread(target=lambda:err.append(app.stderr.read()),daemon=True).start()
killer=threading.Timer(3600,app.kill);killer.daemon=True;killer.start()
samples=[];result=None;peak=0
peaks=[]   # highest memory of the processes descended from the app (the engine), read once a second
def watch():
    while app.poll() is None:
        try:peaks.append(sum(m for pid,m,_ in family(app.pid) if pid!=app.pid))
        except Exception:pass
        time.sleep(1)
threading.Thread(target=watch,daemon=True).start()
for line in app.stdout:
    line=line.rstrip('\n')
    if line.startswith('ROUND '):
        time.sleep(1.5)   # the engine of a finished turn has had time to end
        f=family(app.pid);own=next((m for pid,m,_ in f if pid==app.pid),0);others=[(pid,round(m),c[:70]) for pid,m,c in f if pid!=app.pid]
        samples.append((line,own,others));print('%s | app process %.0f MB | other processes left from it: %d%s'%(line,own,len(others),' '+repr(others) if others else ''),flush=True)
    elif line.startswith('INFO '):print(line[:600])
    elif line.startswith('[['):result=line
app.wait();killer.cancel()
print('INFO whole run %.0f s'%(time.time()-t0))
bad=0
def check(name,ok,detail=''):
    global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:900]));bad+=not ok
if not result:print('FAIL no result',''.join(err)[-2500:]);sys.exit(1)
for name,ok,detail in json.loads(result):check(name,ok,detail)
done=[s for s in samples if ' done' in s[0]]
check('a reading after every round',len(done)==int(rounds),len(done))
if len(done)>=10:
    first=sum(m for _,m,_ in done[2:7])/5;last=sum(m for _,m,_ in done[-5:])/5
    print('INFO app process memory: start %.0f MB, rounds 3 to 7 average %.0f MB, last five average %.0f MB, highest %.0f MB'%(samples[0][1],first,last,max(m for _,m,_ in done)))
    check('the app process did not keep growing (last five rounds under 1.3 times rounds 3 to 7)',last<1.3*first,'%.0f then %.0f MB'%(first,last))
if peaks:
    half=len(peaks)//2
    print('INFO engine processes (descended from the app, resident memory as ps reports it): highest %.1f GB in the first half of the run, %.1f GB in the second half; %d readings'%(max(peaks[:half] or [0])/1024,max(peaks[half:])/1024,len(peaks)))
    check('engine memory at its highest did not grow between the halves of the run (under 1.15 times)',max(peaks[half:])<1.15*max(peaks[:half] or [1]),(max(peaks[:half] or [0]),max(peaks[half:])))
check('no engine process was left running after any round',all(not o for _,_,o in done),[(l,o) for l,_,o in done if o][:3])
time.sleep(2)
check('nothing descended from the app is left after it closed',family(app.pid)==[] ,family(app.pid))
d=sqlite3.connect('file:history.db?mode=ro',uri=True)
n,stopped=d.execute("select count(*),sum(response like '%Stopped before this answer was finished%') from turns").fetchone();d.close()
check('every turn is stored (%s turns, %s stopped)'%(n,stopped),n==int(rounds) and stopped==int(rounds)//5,(n,stopped))
check('the app process made no network attempt',not pathlib.Path('network-attempt').exists())
print(('PASS' if not bad else 'FAIL')+' REAL MODEL soak: %s rounds'%rounds)
sys.exit(1 if bad else 0)
PY
