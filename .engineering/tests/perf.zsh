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
# Measurement tool, not a pass/fail suite. Staged development copy, empty synthetic profile, no model, window not on screen.
import subprocess,sys,pathlib,json,time,runpy,statistics
fixture=runpy.run_path('store.py')['Store'](); fixture.setting('setup.done','1')
# a made-up history to search and scroll: 200 chats of 6 turns
db=fixture.db
for room in range(2,202):
 db.execute("insert into rooms(id,title) values(?,?)",(room,'Synthetic chat %03d about tides and harbours'%room))
 for t in range(6):
  db.execute("insert into turns(room,question,response,files) values(?,?,?,'[]')",(room,'Question %d about tide tables in room %d'%(t,room),('Answer paragraph with **bold**, `code` and a list.\n\n- one\n- two\n\n'*6)))
db.commit(); db.close()
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1
s=s.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle)
needle="   elif op=='recommend':"
s=s.replace(needle,"   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op=='search':reply(dict(rows=[]))\n   elif False:")
p.write_text(s)
# SCOPE SAFEGUARD (WEEK-005): only the app process started here (the Popen pid) is measured. WebKit helper processes
# are started by the system and cannot be told apart from another app's, so they are not read at all.
page=pathlib.Path('perf.html').read_text()
def seed(first,last,turns):
 db=runpy.run_path('store.py')['Store']().db
 for room in range(first,last):
  db.execute("insert into rooms(id,title) values(?,?)",(room,'Synthetic chat %05d about tides and harbours'%room))
  for t in range(turns):
   db.execute("insert into turns(room,question,response,files) values(?,?,?,'[]')",(room,'Question %d about tide tables in room %d'%(t,room),'Answer paragraph with **bold**, `code` and a list.\n\n- one\n- two\n\n'*3))
 db.commit();db.close()
def one(run,idle=0):
 pathlib.Path('perf.html').write_text(page.replace('/*HOLD*/15500',str(idle*1000+20000 if idle else 150)))
 t0=time.monotonic()
 proc=subprocess.Popen([sys.executable,'-IB','stageapp.py','perf.html',''],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
 res=dict(run=run);samples=[]
 for line in proc.stdout:
  line=line.strip()
  if line.startswith('PERF-UP'):res['launch_to_usable_s']=round(time.monotonic()-t0,3)   # chat list loaded, before any timing work
  if line.startswith('PERF-READY'):
   res['page']=json.loads(line[11:])
   if idle:
    time.sleep(3)                                    # let start-up work settle
    for i in range(idle):
     o=subprocess.run(['ps','-o','rss=,%cpu=','-p',str(proc.pid)],capture_output=True,text=True).stdout.split()
     samples.append((int(o[0])/1024,float(o[1]),0,0));time.sleep(1)
  if line.startswith('PASS perf'):res['done']=True
 proc.wait(timeout=60)
 if samples:
  res['idle_seconds']=idle
  res['idle_app_rss_mb']=round(statistics.median(x[0] for x in samples),1)
  res['idle_app_cpu_percent_mean']=round(statistics.mean(x[1] for x in samples),2)
  res['idle_rss_first_last_mb']=[round(samples[0][0],1),round(samples[-1][0],1)]
 return res
def pct(v,q):v=sorted(v);return v[min(len(v)-1,int(round(q*(len(v)-1))))]
launches=[one(i) for i in range(21)]
first,warm=launches[0],launches[1:]
times=[r['launch_to_usable_s'] for r in warm]
idle=one('idle',60)
seed(202,10001,2)
big=[one('10k-%d'%i) for i in range(2)]
# the store on its own, 10,000 chats: 20 searches
st=runpy.run_path('store.py')['Store']();lat=[]
for q in ['harbours','tide tables','room 150','zzzz nothing','bold','Question 1','Synthetic chat 09','list','qqqq','tides']*2:
 t=time.perf_counter();st.find(q);lat.append((time.perf_counter()-t)*1000)
st.db.close()
runs=launches+[idle]+big
summary=dict(launches_after_first=len(times),first_launch_s=first['launch_to_usable_s'],launch_p50_s=pct(times,.5),launch_p95_s=pct(times,.95),launch_max_s=max(times),
 ui_ms=dict((k,[pct([r['page'][k] for r in warm],.5),pct([r['page'][k] for r in warm],.95)]) for k in ('open_preferences_ms','switch_preferences_page_ms','open_commands_ms','type_100_chars_ms','search_hit_ms_median','search_miss_ms_median')),
 idle={k:v for k,v in idle.items() if k.startswith(('idle','webkit'))},
 with_10000_chats=dict(launch_s=[r['launch_to_usable_s'] for r in big],page=[r['page'] for r in big],store_find_ms_p50=round(pct(lat,.5),1),store_find_ms_p95=round(pct(lat,.95),1),store_find_ms_max=round(max(lat),1)))
assert not pathlib.Path('network-attempt').exists() and all(r.get('done') for r in runs)
host=dict(chip=subprocess.run(['sysctl','-n','machdep.cpu.brand_string'],capture_output=True,text=True).stdout.strip(),
 memory_gb=round(int(subprocess.run(['sysctl','-n','hw.memsize'],capture_output=True,text=True).stdout)/2**30),
 macos=subprocess.run(['sw_vers','-productVersion'],capture_output=True,text=True).stdout.strip())
pathlib.Path(sys.argv[1]).write_text(json.dumps(dict(host=host,profile='200 chats and 1,200 turns for launches and idle; 10,000 chats and 20,800 turns for the last two runs; no model; window off screen; all launches follow one another, so none is a cold start after a reboot',summary=summary,runs=runs),indent=1)+'\n')
print(json.dumps(summary,indent=1))
PY
