"""Removing data from this Mac in the real window. Start it with ./stage.command erase.
Phase 1 checks the dialog, cancels, then chooses chats and logs. Phase 2 reopens the app."""
import json, os, pathlib, sqlite3, subprocess, sys
rows = []
def phase(page):
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', page, 'run'], stdout=-1, text=True, timeout=300).stdout
    rows.extend(json.loads(next((l for l in out.splitlines() if l.startswith('[[')), '[["%s: no result",false,""]]' % page)))
def check(name, ok, detail=''): rows.append([name, bool(ok), str(detail)])
links = sorted(n for n in os.listdir('.') if os.path.islink(n) and not n.endswith('.py'))
pathlib.Path('health.jsonl').touch()
phase('erase.html')
asked = json.loads(pathlib.Path('remove-pending.json').read_text()) if pathlib.Path('remove-pending.json').exists() else {}
check('the choice waits for the next start: chats and logs only', asked.get('groups') == ['chats', 'logs'], asked)
check('nothing removed before reopening', pathlib.Path('artifacts/made-before-removal.md').exists() and pathlib.Path('history.db').exists())
phase('erase2.html')
moved = sorted(p.name.split('-', 1)[1] for p in pathlib.Path('trashed').iterdir()) if pathlib.Path('trashed').exists() else []
check('chats, files and logs went to the Trash', {'history.db', 'artifacts', 'health.jsonl'} <= set(moved), moved)
check('the file made in a chat can be put back', any((p / 'made-before-removal.md').exists() for p in pathlib.Path('trashed').glob('*-artifacts')))
check('models, the model cache and backups were left', pathlib.Path('hf-local').is_dir() and not any(m in ('hf-local', 'models', 'Backups') for m in moved), moved)
check('every linked engine and model is still linked and reachable', all(os.path.islink(n) and os.path.exists(n) for n in links), [n for n in links if not (os.path.islink(n) and os.path.exists(n))])
check('nothing left waiting', not pathlib.Path('remove-pending.json').exists())
bad = 0
for name, ok, detail in rows:
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + detail); bad += not ok
print('PASS remove data' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
