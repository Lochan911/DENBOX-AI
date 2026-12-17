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
OUT="${DENBOX_PERF:?set DENBOX_PERF to an output file}"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
"$PY" -IB - "$OUT" <<'PY'
# PERF-3: where does the idle app process spend processor time? Variants of the staged copy, measured one after another.
# SCOPE SAFEGUARD (WEEK-005): only the process this script starts (the Popen pid, checked to be this profile's
# stageapp.py) is measured or sampled. No other process, and no WebKit helper process, is read.
import subprocess,sys,pathlib,json,time,runpy,os
st=runpy.run_path('store.py')['Store']();st.setting('setup.done','1');st.db.close()
base=pathlib.Path('stageapp.py').read_text()
needle="downloads={};download_gate="
base=base.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle)
HB=" beat[0]=time.monotonic();AppHelper.callLater(1,heartbeat)"
assert base.count(HB)==1 and base.count('  time.sleep(2);gap=time.monotonic()-beat[0]')==1
variants={
 'as built':base,
 'heartbeat every 3 s instead of 1 s':base.replace(HB,HB.replace('callLater(1,','callLater(3,')),
 'no heartbeat and no watchdog (floor, not shippable)':base.replace(HB," beat[0]=time.monotonic()").replace('  time.sleep(2);gap=time.monotonic()-beat[0]','  time.sleep(3600);gap=0'),
}
def secs(t):
 parts=t.split(':');return sum(float(x)*60**i for i,x in enumerate(reversed(parts)))
def cpu(pid):
 o=subprocess.run(['ps','-o','time=,comm=,args=','-p',str(pid)],capture_output=True,text=True).stdout.strip()
 assert 'stageapp.py' in o,'not the process started here: '+o[:80]
 return secs(o.split()[0])
res={}
only=os.environ.get('PERF3_MODES')
for name,src in (list(variants.items())[:1] if only else variants.items()):
 for mode in (only.split(',') if only else ('focus','blur')):
  pathlib.Path('stageapp.py').write_text(src)
  proc=subprocess.Popen([sys.executable,'-IB','stageapp.py','idle.html',mode],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
  info=''
  for line in proc.stdout:
   if 'IDLE-START' in line:info=line.strip();break
  time.sleep(6);a=cpu(proc.pid);t=time.monotonic();time.sleep(36);b=cpu(proc.pid);span=time.monotonic()-t
  top=''
  if name=='as built' and mode=='focus':
   s=subprocess.run(['/usr/bin/sample',str(proc.pid),'4','-mayDie'],capture_output=True,text=True).stdout
   i=s.find('Sort by top of stack');top=[l.strip()[:90] for l in s[i:].splitlines()[1:9]] if i>=0 else []
  proc.terminate();proc.wait(timeout=20)
  res[name+' / '+mode]=dict(app_cpu_percent_of_one_core=round(100*(b-a)/span,2),seconds=round(span),page=info,top_of_stack=top)
  print(name,mode,res[name+' / '+mode]['app_cpu_percent_of_one_core'],info,flush=True)
pathlib.Path(sys.argv[1]).write_text(json.dumps(dict(scope='app process started by this script only; window off screen (staged test window)',results=res),indent=1)+'\n')
PY
