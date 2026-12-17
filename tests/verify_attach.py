"""Attachments and the message box with real Qwen4 in the real window. No network.
Start it with ./stage.command attach."""
import json, subprocess, sys
bad = 0
for part in ('first', 'second'):
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'attach.html', part], stdout=-1, text=True, timeout=1500).stdout
    lines = [l for l in out.splitlines() if not l.startswith('snapshot')]
    result = next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')
    for extra in lines:
        if extra != result: print('PAGE', extra)
    for name, ok, detail in json.loads(result):
        print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + detail); bad += not ok
print('PASS attach' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
