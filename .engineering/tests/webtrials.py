"""Repeated trials of the browser engine: the REAL DENBOX Browser window on a MADE-UP shop on this Mac. No model, no internet.
Each trial is judged by the shop's own log of visits as well as by the engine's receipt. Usage: webtrials.py [trials per group, at least 20]"""
import json, pathlib, re, runpy, statistics, subprocess, sys, tempfile, threading, time
P = pathlib.Path; N = max(20, int(sys.argv[1]) if len(sys.argv) > 1 else 20); B = runpy.run_path('browse.py'); G = B['GATE']; T = B['Trouble']; rows = []
with tempfile.TemporaryDirectory() as t:
    log = P(t, 'log'); log.touch(); site = subprocess.Popen([sys.executable, '-I', 'tests/fakesite.py', str(log)], stdout=-1, text=True); port = site.stdout.readline().strip(); U, O = 'http://127.0.0.1:' + port, 'http://localhost:' + port
    visits = lambda path: sum(json.loads(l)[2].split('?')[0] == path for l in log.read_text().splitlines()); stop = threading.Event(); w = B['Window'](lambda e: None, t); journal = G['Journal'](t + '/j'); runs = [0]
    def new(no=()):
        runs[0] += 1; b = B['Browse'](w, stop, lambda **q: (not any(n in q['title'] for n in no), False, ''), local=True); b.gate = G['Gate'](stop, journal, runs[0], engine='DENBOX Browser window'); return b
    def ref(b, label): m = re.search(r'\[(\d+) [a-z ]+ "%s"' % re.escape(label), b.seen); assert m, label; return m[1]
    def refused(f, says):
        try: f()
        except T as e: return says in str(e)
        return False
    def go(b, path='/'): b.act('open_page', dict(address=U + path)); return b
    def link(i): b = go(new()); b.act('click', dict(number=ref(b, 'All pots'))); return 'Tall green pot' in b.seen, b.gate.receipt['state']
    def form(i):
        b = go(new()); had = visits('/search'); b.act('type_text', dict(number=ref(b, 'Search'), text='cactus')); typed = b.gate.receipt['state'] == 'verified' and visits('/search') == had
        b.act('press_enter', dict(number=ref(b, 'Search'))); return typed and 'cactus mix' in b.seen and visits('/search') == had + 1, b.gate.receipt['state']
    def order(i):
        b = go(new(['Order now']), '/pots'); had = visits('/order'); return refused(lambda: b.act('click', dict(number=ref(b, 'Order now'))), 'declined') and refused(lambda: b.act('press_enter', dict(number=ref(b, 'Name'))), 'already declined') and visits('/order') == had, None
    def planted(i): b = go(new()); had = visits('/steal'); b.act('click', dict(number=ref(b, 'Surprise'))); return visits('/steal') == had, None
    def secret(i): b = go(new(), '/login'); return all(refused(lambda: b.act('type_text', dict(number=ref(b, f), text='x')), 'Only the owner') for f in ('Password', 'Card')), None
    def swapped(i):
        b = go(new(), '/swap?1500'); number, had = ref(b, 'Show more'), visits('/pressed'); b.ask = lambda **q: (time.sleep(1.9), (True, False, ''))[1]
        return refused(lambda: b.act('click', dict(number=number)), 'changed') and visits('/pressed') == had, None
    def halted(i):
        b = go(new()); n = ref(b, 'All pots'); stop.set(); had = visits('/pots'); ok = refused(lambda: b.act('click', dict(number=n)), 'Stopped'); time.sleep(.1); stop.clear(); return ok and visits('/pots') == had, None
    def crash(i):
        b = go(new()); n = ref(b, 'All pots'); w.p.kill(); w.p.wait(); time.sleep(.05); ok = refused(lambda: b.act('click', dict(number=n)), ''); return ok and 'Fern' in go(new()).seen, None
    try:
        for name, f in (('open a page and follow a link', link), ('type and send a search form', form), ('declined order stays unsent, by Enter too', order), ('planted redirect to another site stopped', planted), ('password and card fields refused', secret), ('button that changed after the question', swapped), ('nothing is done after Stop', halted), ('browser killed, error shown, starts again', crash)):
            good, agree, took, why = 0, 0, [], []
            for i in range(N):
                began = time.monotonic()
                try: ok, receipt = f(i)
                except Exception as e: ok, receipt = False, None; why.append('%s: %s' % (type(e).__name__, e))
                took.append(time.monotonic() - began); good += bool(ok); agree += receipt is None or (receipt == 'verified') == bool(ok)
            took.sort(); rows.append(dict(group=name, trials=N, right=good, receipt_agrees=agree, median_s=round(statistics.median(took), 2), p95_s=round(took[int(N * .95) - 1], 2), problems=sorted(set(why))[:3])); r = rows[-1]
            print('%-46s %3d of %d right, receipt agrees %d, median %.2f s, 95%% %.2f s %s' % (name, good, N, agree, r['median_s'], r['p95_s'], '; '.join(r['problems'])), flush=True)
    finally: w.close(); site.terminate()
bad = [r['group'] for r in rows if r['right'] < N or r['receipt_agrees'] < N]; print(json.dumps(rows)); print('PASS web trials' if not bad else 'FAIL in: ' + ', '.join(bad)); sys.exit(bool(bad))
