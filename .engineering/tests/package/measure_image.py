"""PERF-2: measures the packaged app from a temporary copy with its own data folder and the network denied.
Usage: measure_image.py <image.dmg> <out.json>. A measurement tool, not a pass/fail test. Nothing is installed."""
import json, os, pathlib, shutil, signal, sqlite3, statistics, subprocess, sys, tempfile, time
import Quartz
dmg, out = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2])
T = pathlib.Path(tempfile.mkdtemp(prefix='DENBOXMeasure.')); mnt = T / 'mnt'; mnt.mkdir()
def sh(*a): return subprocess.run(a, capture_output=True, text=True)
def pct(v, q): v = sorted(v); return v[min(len(v) - 1, int(round(q * (len(v) - 1))))]
try:
    assert sh('hdiutil', 'attach', '-quiet', '-nobrowse', '-readonly', '-mountpoint', str(mnt), str(dmg)).returncode == 0
    app = T / 'DENBOX AI.app'; sh('ditto', str(mnt / 'DENBOX AI.app'), str(app)); sh('hdiutil', 'detach', '-quiet', str(mnt))
    exe = app / 'Contents/MacOS/DENBOX AI'; data = T / 'data'
    env = dict(os.environ, DENBOX_HOME=str(data), DENBOX_RUNTIME=str(T / 'none'), DENBOX_HEADLESS='1')
    profile = '(version 1)(allow default)(deny network*)(allow network* (local unix))'
    def window(pid):
        for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, Quartz.kCGNullWindowID) or []:
            # only the window of the process started here
            if w.get('kCGWindowOwnerPID') == pid and w.get('kCGWindowLayer') == 0 and w['kCGWindowBounds']['Width'] > 400: return True
        return False
    # SCOPE SAFEGUARD (WEEK-005): only processes this tool started are measured. A process counts when it is the
    # one returned by Popen here, or a descendant of it by parent id, AND its program path lies inside the temporary
    # copy made above. WebKit helper processes are started by the system (parent id 1) and cannot be told apart from
    # another app's by parentage, so they are not measured, sampled or listed at all.
    def program(q):
        # ps gives the path the program was started with, which can be relative; macOS knows the real one
        import ctypes; b = ctypes.create_string_buffer(4096); n = ctypes.CDLL('/usr/lib/libproc.dylib').proc_pidpath(q, b, 4096); return os.path.realpath(b.value.decode()) if n > 0 else ''
    def own(pid):
        ps = sh('ps', '-axo', 'pid=,ppid=,rss=,time=,comm=').stdout.splitlines()
        def secs(t):
            parts = t.split(':'); return sum(float(x) * 60 ** i for i, x in enumerate(reversed(parts)))
        rows = {}
        for l in ps:
            a, b, c, d, e = l.split(None, 4); rows[int(a)] = (int(b), int(c), secs(d), e)
        keep, grew = {pid}, True
        while grew:
            grew = False
            for q, r in rows.items():
                if r[0] in keep and q not in keep: keep.add(q); grew = True
        inside = os.path.realpath(T)
        return {q: rows[q] for q in keep if q in rows and program(q).startswith(inside)}
    def launch(hold=0):
        t0 = time.monotonic()
        p = subprocess.Popen(['/usr/bin/sandbox-exec', '-p', profile, str(exe)], env=env, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t_win = None
        while time.monotonic() - t0 < 30 and p.poll() is None:
            if window(p.pid): t_win = time.monotonic() - t0; break
            time.sleep(0.01)
        res = dict(window_s=round(t_win, 3) if t_win else None)
        if hold:
            time.sleep(15); t_s = time.monotonic(); a = own(p.pid); rss = []
            for i in range(hold):
                rss.append(sum(r[1] for r in own(p.pid).values()) / 1024); time.sleep(1)
            b = own(p.pid)
            if not a or not b: raise SystemExit('NOT MEASURED: the app process was not found')
            span = time.monotonic() - t_s
            res.update(seconds=round(span), scope='the app process started by this tool and its descendants inside the temporary copy; WebKit helper processes are not measured',
                       processes={pathlib.Path(r[3]).name: round(100 * (r[2] - a[q][2]) / span, 2) for q, r in b.items() if q in a},
                       app_rss_mb=round(statistics.median(rss), 1), app_cpu_percent_of_one_core=round(100 * sum(r[2] - a[q][2] for q, r in b.items() if q in a) / span, 2),
                       cpu_method='processor time used between first and last reading, divided by elapsed time')
        os.killpg(p.pid, signal.SIGTERM)
        t1 = time.monotonic()
        try: p.wait(timeout=10); res['quit_s'] = round(time.monotonic() - t1, 3)
        except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait(); res['quit_s'] = None
        return res
    first = launch()                                   # first start of this copy: creates the data folder
    db = sqlite3.connect(next(data.glob('*.db')))
    db.execute("insert or replace into settings values('setup.done','1')")
    for room in range(100, 300):
        db.execute("insert into rooms(id,title) values(?,?)", (room, 'Synthetic chat %03d' % room))
        for t in range(6): db.execute("insert into turns(room,question,response,files) values(?,?,?,'[]')", (room, 'Question %d' % t, 'Answer paragraph. ' * 30))
    db.commit(); db.close()
    runs = [launch() for i in range(0 if '--idle-only' in sys.argv else 20)]
    idle = launch(hold=int(os.environ.get('HOLD', '60')))
    w = [r['window_s'] for r in runs if r['window_s']] or [0]; qs = [r['quit_s'] for r in runs if r['quit_s'] is not None] or [0]
    host = dict(chip=sh('sysctl', '-n', 'machdep.cpu.brand_string').stdout.strip(), memory_gb=round(int(sh('sysctl', '-n', 'hw.memsize').stdout) / 2**30), macos=sh('sw_vers', '-productVersion').stdout.strip(), power=sh('pmset', '-g', 'batt').stdout.splitlines()[0])
    summary = dict(image=dmg.name, what='process start to the main window on screen; packaged app copied out of the image; 200 synthetic chats; no model; network denied; launches follow one another (not cold after a restart)',
                   first_start_s=first['window_s'], launches=len(w), window_p50_s=pct(w, .5), window_p95_s=pct(w, .95), window_max_s=max(w),
                   quit_after_signal_p50_s=pct(qs, .5), quit_after_signal_max_s=max(qs), clean_quits=len(qs), idle=idle)
    out.write_text(json.dumps(dict(host=host, summary=summary, runs=runs), indent=1) + '\n')
    print(json.dumps(summary, indent=1))
finally:
    sh('hdiutil', 'detach', '-quiet', str(mnt)); shutil.rmtree(T, ignore_errors=True)
