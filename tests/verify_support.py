"""The Buy me a beer page in the real window. Start it with ./stage.command support."""
import json, subprocess, sys
out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'support.html', 'run'], stdout=-1, text=True, timeout=300).stdout
result = next((l for l in out.splitlines() if l.startswith('[[')), '[["no result",false,""]]'); bad = 0
for name, ok, detail in json.loads(result):
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + detail); bad += not ok
print('PASS support' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
