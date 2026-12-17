"""An update and the way back, with the packaged apps: the older image makes a data folder, the newer one uses it, then the older one again.
Both run from temporary copies with one synthetic data folder and no network. Usage: upgrade_image.py <older.dmg> <newer.dmg>"""
import json, os, pathlib, shutil, signal, sqlite3, subprocess, sys, tempfile, time
P = pathlib.Path; T = P(tempfile.mkdtemp(prefix='DENBOXUpgrade.')); data = T / 'data'; bad = 0; spot = T / 'Applications/DENBOX AI.app'; spot.parent.mkdir()
def check(name, ok, detail=''):
    global bad; print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else ' | ' + str(detail)[:600]), flush=True); bad += not ok
def put(dmg):
    """Replaces the app at the same place, as dragging a new version over the old one does."""
    mnt = T / 'mnt'; mnt.mkdir(exist_ok=True); subprocess.run(['hdiutil', 'attach', '-quiet', '-nobrowse', '-readonly', '-mountpoint', mnt, dmg], check=True)
    try: shutil.rmtree(spot, ignore_errors=True); subprocess.run(['ditto', mnt / 'DENBOX AI.app', spot], check=True)
    finally: subprocess.run(['hdiutil', 'detach', '-quiet', mnt])
def run(name):
    env = dict(os.environ, DENBOX_HOME=str(data), DENBOX_RUNTIME=str(T / 'none'), DENBOX_HEADLESS='1'); size = (data / 'app.log').stat().st_size if (data / 'app.log').exists() else 0
    p = subprocess.Popen(['/usr/bin/sandbox-exec', '-p', '(version 1)(allow default)(deny network*)(allow network* (local unix))', str(spot / 'Contents/MacOS/DENBOX AI')], env=env, start_new_session=True, stdout=-3, stderr=-3); time.sleep(9); up = p.poll() is None
    if up: os.killpg(p.pid, signal.SIGTERM)
    try: p.wait(timeout=10)
    except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait()
    log = (data / 'app.log').read_text()[size:]; check(name + ' runs and ends, without an error in its log', up and 'Traceback' not in log, log[-500:])
def rows():
    db = sqlite3.connect(next(data.glob('*.db'))); db.execute('pragma query_only=1')
    try: return db.execute("select title from rooms where title like 'Synthetic%' order by title").fetchall(), db.execute("select question,response from turns where question like 'Synthetic%' order by question").fetchall(), db.execute('pragma integrity_check').fetchone()[0]
    finally: db.close()
def plant(n):
    db = sqlite3.connect(next(data.glob('*.db'))); room = db.execute('insert into rooms(title) values(?)', ('Synthetic chat %d' % n,)).lastrowid
    db.execute('insert into turns(room,question,response) values(?,?,?)', (room, 'Synthetic question %d' % n, 'Synthetic answer %d' % n)); db.commit(); db.close()
try:
    old, new = sys.argv[1:3]; put(old); run('older version'); plant(1); want = rows(); put(new); run('newer version on the same data'); check('chats are all there after the update', rows() == want, rows()); plant(2); want = rows()
    run('newer version again'); put(old); run('older version on data the newer one used'); check('chats of both are there after going back', rows() == want and want[2] == 'ok' and len(want[1]) == 2, rows()); put(new); run('newer version once more'); check('and after updating again', rows() == want, rows())
finally: shutil.rmtree(T, ignore_errors=True)
print('PASS upgrade and way back' if not bad else 'FAIL %d' % bad); sys.exit(bool(bad))
