"""Knowledge in the real window with real Qwen4: adding, refusing, searching, stopping, removing, cited answers,
an instruction planted in a document, a question the documents do not cover, and reopening. Made-up files only; no network.
Start it with ./stage.command knowledge."""
import json, os, pathlib, runpy, sqlite3, subprocess, sys
own = pathlib.Path('own'); own.mkdir()
runpy.run_path('make_library_fixtures.py')['make'](own)
(own / 'long.txt').write_text('\n\n'.join('Paragraph %d. The archive room on floor %d keeps folder %d about the harbour crane.' % (i, i % 9, i) for i in range(6000)))
pathlib.Path('pick.json').write_text(json.dumps([
    [str(own / n) for n in ('handbook.pdf', 'house-manual.docx', 'bakery-notes.md', 'shed.txt', 'prices.xlsx', 'car-note.png', 'broken.pdf')],
    [str(own / 'long.txt')]]))
before = {p.name: p.read_bytes() for p in own.iterdir()}
bad = 0
def report(name, ok, detail=''):
    global bad
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)[:600]); bad += not ok
for part in ('first', 'second'):
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'knowledge.html', part], stdout=-1, text=True, timeout=3600).stdout
    lines = [l for l in out.splitlines() if not l.startswith('snapshot')]
    result = next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')
    for extra in lines:
        if extra != result: print('PAGE', extra[:300])
    for name, ok, detail in json.loads(result):
        report(name, ok, detail)
    if part == 'first':
        report('Open asked macOS to open the handbook copy', any(l.startswith('OPENED ') and l.endswith('.pdf') for l in lines), lines[-5:])
report('the owner’s original files were not changed', {p.name: p.read_bytes() for p in own.iterdir()} == before)
trashed = os.listdir('trashed') if os.path.isdir('trashed') else []
report('the removed document’s copy went to the Trash, nothing else', len(trashed) == 1 and trashed[0].endswith('.md'), trashed)
db = sqlite3.connect('knowledge/knowledge.db')
report('the knowledge database is sound', db.execute('pragma integrity_check').fetchone()[0] == 'ok')
copies = sorted(os.listdir('knowledge/originals')); stored = sorted(r[0] for r in db.execute('select stored from docs'))
report('exactly one copy per document is kept', copies == stored and len(stored) == 5, (copies, stored))
print('PASS knowledge' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
