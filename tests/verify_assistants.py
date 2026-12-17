"""Assistants in the real window with real Qwen4: making, refusing, starting chats, following instructions, answering only
from its own documents, a removed document, renaming, deleting and reopening. Made-up files only; no network.
Start it with ./stage.command assistants."""
import json, pathlib, runpy, sqlite3, subprocess, sys
own = pathlib.Path('own'); own.mkdir()
runpy.run_path('make_library_fixtures.py')['make'](own)
pathlib.Path('pick.json').write_text(json.dumps([[str(own / n) for n in ('handbook.pdf', 'telescope.txt', 'shed.txt')]]))
bad = 0
def report(name, ok, detail=''):
    global bad
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)[:600]); bad += not ok
for part in ('first', 'second'):
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'assistants.html', part], stdout=-1, text=True, timeout=3600).stdout
    lines = [l for l in out.splitlines() if not l.startswith('snapshot')]
    result = next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')
    for extra in lines:
        if extra != result: print('PAGE', extra[:300])
    for name, ok, detail in json.loads(result):
        report(name, ok, detail)
db = sqlite3.connect('history.db')
report('the history database is sound', db.execute('pragma integrity_check').fetchone()[0] == 'ok')
report('the stored instructions are the owner’s', db.execute("select instructions from assistants").fetchall() == [('Always answer in the voice of a pirate. Begin every answer with the word "Arr".',)])
print('PASS assistants' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
