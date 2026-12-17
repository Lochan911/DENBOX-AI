"""Diagnostics, recovery and safe mode in the real window with injected faults. Start it with ./stage.command health."""
import json, pathlib, subprocess, sys, time
bad = 0
# Made-up secrets and personal details in the event log, as an older version could have written them (FLEX-15-R01)
FAKE = ['hf_' + 'V' * 30, 'sk-proj-' + 'W' * 24, 'owner.test@example.invalid', '/Users/someoneelse/Private']
with open('health.jsonl', 'a') as f:
    f.write(json.dumps(dict(t=time.time() - 3600, kind='planted', detail='token %s key %s mail %s path %s' % tuple(FAKE))) + '\n')
for part in ('first', 'second', 'third'):
    if part == 'second':
        # Make the last three sessions look like crashes: no clean end, recorded within the last minutes.
        s = json.loads(pathlib.Path('session.json').read_text()); s['clean'] = False; pathlib.Path('session.json').write_text(json.dumps(s))
        with open('health.jsonl', 'a') as f:
            for k in range(2): f.write(json.dumps(dict(t=time.time() - 60 * (k + 1), kind='abnormal_end', detail='injected by the test')) + '\n')
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'health.html', part], stdout=-1, text=True, timeout=1500).stdout
    lines = [l for l in out.splitlines() if not l.startswith('snapshot')]
    result = next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')
    for extra in lines:
        if extra != result: print('PAGE', extra)
    for name, ok, detail in json.loads(result):
        print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + detail); bad += not ok
report = pathlib.Path('report.txt')
ok = report.exists() and 'DENBOX AI diagnostic report' in report.read_text() and str(pathlib.Path.home()) not in report.read_text()
print(('ok   ' if ok else 'FAIL ') + 'the saved report has the checks and no home folder'); bad += not ok
text = report.read_text() if report.exists() else ''
ok = 'planted' in text and not any(f in text for f in FAKE)
print(('ok   ' if ok else 'FAIL ') + 'planted tokens, e-mail and another user\'s path are removed from the saved report'); bad += not ok
print('PASS health' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
