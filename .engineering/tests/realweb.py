"""REAL public websites through the real rules and the real browser window. No model, no sign-in; the only thing sent is one search word.
Run: build/runtime/bin/python3 -IB .engineering/tests/realweb.py [folder for pictures]"""
import os, pathlib, re, runpy, sys, tempfile, threading, time, shutil
os.chdir(pathlib.Path(__file__).resolve().parents[2]); P = pathlib.Path; B = runpy.run_path('browse.py'); T = B['Trouble']; bad, asked = 0, []; out = P(sys.argv[1]) if len(sys.argv) > 1 else None
def check(name, ok, detail=''):
    global bad; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(detail)[:900]), flush=True); bad += not ok
with tempfile.TemporaryDirectory() as t:
    w = B['Window'](lambda e: None, t); no = []
    def ask(**q): asked.append(q['title']); return not any(n in q['title'] for n in no), False, ''
    b = B['Browse'](w, threading.Event(), ask); do = lambda n, **k: b.act(n, {a: str(v) for a, v in k.items()})[0]; num = lambda r, p: (re.search(r'\[(\d+) %s' % p, r) or [0, '0'])[1]
    def refused(f):
        try: return 'allowed: ' + str(f())[:200]
        except T as e: return 'refused: ' + str(e)
    try:
        r = do('open_page', address='https://example.com'); check('example.com opens and is read', 'Example Domain' in r and b.gate.receipt['state'] == 'verified', r)
        r = do('open_page', address='https://en.wikipedia.org/wiki/Lighthouse'); check('a long Wikipedia page is read', 'lighthouse' in r.lower() and 'part' in r.lower(), r[:600])
        if num(r, r'text field') == '0': do('click', number=num(r, 'link "Search"')); time.sleep(1); r = do('read_page')   # the narrow layout keeps the field behind a link
        n = num(r, r'text field "'); r2 = do('type_text', number=n, text='fern'); check('the search field takes text', b.gate.receipt['state'] == 'verified', (n, r2[:300])); r3 = do('press_enter', number=num(r2, r'text field "')); time.sleep(1); r3 = do('read_page'); check('the search leads to the article', 'Address: https://en.wikipedia.org/wiki/Fern' in r3, r3[:300])
        if out: shutil.copy(b.act('look', dict(question=''))[2]['image'], out / 'web.png')
        r = do('go_back'); check('going back works', b.gate.receipt['state'] == 'verified', b.gate.receipt)
        no.append('iana'); r = do('open_page', address='https://example.com'); x = refused(lambda: do('click', number=num(r, 'link'))); check('a link to another site asks, and a refusal holds', x.startswith('refused'), x)
        for u in ('http://127.0.0.1:80/', 'http://192.168.1.1/', 'file:///etc/hosts'): x = refused(lambda: do('open_page', address=u)); check('%s is not opened' % u, x.startswith('refused'), x)
        x = refused(lambda: do('open_page', address='https://no-such-name.invalid/')); check('a site that does not exist is reported', x.startswith('refused'), x)
    except Exception as e: check('no error', False, repr(e))
    finally: w.close()
print('INFO questions: ' + ' | '.join(asked)); print('PASS real websites' if not bad else 'FAIL %d with real websites' % bad); sys.exit(bool(bad))
