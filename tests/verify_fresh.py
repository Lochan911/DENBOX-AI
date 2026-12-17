"""A new customer in the real window: no runtime, model or engines besides the app's own. Start with ./stage.command fresh.
Downloads a real model from Hugging Face; the second part runs with HTTPS blocked by an unreachable proxy."""
import json, os, pathlib, subprocess, sys
bad = 0
for part in ('first', 'second'):
    env = dict(os.environ, **({'https_proxy': 'http://127.0.0.1:9', 'HTTPS_PROXY': 'http://127.0.0.1:9'} if part == 'second' else {}))
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'fresh.html', part], stdout=-1, text=True, timeout=5400, env=env).stdout
    lines = [l for l in out.splitlines() if not l.startswith('snapshot')]
    result = next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')
    for extra in lines:
        if extra != result: print('PAGE', extra[:300])
    for name, ok, detail in json.loads(result):
        print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + detail); bad += not ok
reg = json.loads(pathlib.Path('models/registry.json').read_text())
print('registry', {k: (v['state'], v.get('check')) for k, v in reg.items()})
print('PASS fresh' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
