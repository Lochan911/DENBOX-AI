from pathlib import Path
import subprocess,sys,base64
def run(q):
 h=Path('tasks.html').read_text()
 if q.startswith('upload:'):
  name=q[7:]
  if Path(name).name!=name:raise ValueError('Use a fixture basename')
  fixture=Path('fixtures')/name
  if fixture.is_symlink() or not fixture.is_file():raise ValueError('Missing test fixture')
  h=h.replace('B64_TEST',base64.b64encode(fixture.read_bytes()).decode())
 Path('task.html').write_text(h)
 r=subprocess.run([sys.executable,'-I','stageapp.py','task.html',q],timeout=205,stdout=-1,text=True);print(q[:30],r.stdout[-450:],flush=True)
for q in sys.argv[1:]:run(q)
