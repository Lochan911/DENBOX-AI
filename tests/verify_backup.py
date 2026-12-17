"""Backup and restore in the real window. Start it with ./stage.command backup.
Phase 1 backs up, changes data, refuses a bad file, cancels, then confirms a restore. Phase 2 reopens the app."""
import json, pathlib, sqlite3, subprocess, sys, zipfile
pathlib.Path('not-a-backup.zip').write_bytes(b'this is not a zip file')
rows = []
def phase(page):
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', page, 'run'], stdout=-1, text=True, timeout=300).stdout
    rows.extend(json.loads(next((l for l in out.splitlines() if l.startswith('[[')), '[["%s: no result",false,""]]' % page)))
def check(name, ok, detail=''): rows.append([name, bool(ok), str(detail)])
turns = lambda: sqlite3.connect('history.db').execute('select count(*) from turns where id=900').fetchone()[0]
phase('backup.html')
z = pathlib.Path('DENBOX backup.zip')
check('backup file written and lists its files', z.exists() and 'history.db' in zipfile.ZipFile(z).namelist() and 'manifest.json' in zipfile.ZipFile(z).namelist())
check('backup holds no models or links', z.exists() and not any(n.startswith(('Qwen4', 'oMLX', 'image/', 'hf-local')) for n in zipfile.ZipFile(z).namelist()))
check('restore waits for the next start, confirmed', pathlib.Path('restore-pending/ready.json').exists())
check('changed data still in place before reopening', pathlib.Path('artifacts/after-backup.md').exists() and turns() == 1)
phase('backup2.html')
kept = sorted(pathlib.Path('Backups').glob('before-restore-*'))
check('after reopening, data is the backup again', not pathlib.Path('artifacts/after-backup.md').exists() and turns() == 0)
check('data from before the restore is kept, not deleted', kept and (kept[-1] / 'artifacts/after-backup.md').read_text() == 'made after the backup' and (kept[-1] / 'history.db').exists())
check('nothing left waiting', not pathlib.Path('restore-pending').exists())
bad = 0
for name, ok, detail in rows:
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + detail); bad += not ok
print('PASS backup' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
