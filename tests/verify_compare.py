"""Comparing models in the real window with real Qwen4 and Gemma 3: answering again with another model, the pager and
side by side, choosing a version, a model that is gone, a playable page, and reopening. Gemma is the owner's own folder,
linked read-only into this disposable profile. Start it with ./stage.command compare."""
import json, pathlib, re, sqlite3, subprocess, sys
models = pathlib.Path('models'); models.mkdir(exist_ok=True)
(models / 'registry.json').write_text(json.dumps({'import:gemma': dict(repo='local/gemma', commit=None, path=str(pathlib.Path('gemma').resolve()),
                                                                     runtime='bundled', kind='vision', size=0, state='READY', imported=True)}))
bad = 0
def report(name, ok, detail=''):
    global bad
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)[:600]); bad += not ok
for part in ('first', 'second'):
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'compare.html', part], stdout=-1, text=True, timeout=3600).stdout
    lines = [l for l in out.splitlines() if not l.startswith('snapshot')]
    result = next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')
    for extra in lines:
        if extra != result: print('PAGE', extra[:300])
    for name, ok, detail in json.loads(result):
        report(name, ok, detail)
report('the app-wide model choice was never written', not pathlib.Path('active-model.json').exists())
db = sqlite3.connect('history.db')
pages = [json.loads(f) for (f,) in db.execute("select files from turns where files like '%.html%'")]
page = pathlib.Path('artifacts', pages[-1][0]).read_text() if pages else ''
report('the game page has a canvas and a script, and nothing after the page', '<canvas' in page and '<script' in page and page.rstrip().lower().endswith('</html>'), page[-200:])
report('the history database is sound', db.execute('pragma integrity_check').fetchone()[0] == 'ok')
print('PASS compare' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
