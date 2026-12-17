"""Performance modes: what applies when, what each changes, and readings that are never made up."""
import json, os, pathlib, re, runpy, subprocess, sys, tempfile, time
here = pathlib.Path.cwd(); F = runpy.run_path(str(here / 'perf.py')); eff, use = F['effective'], F['settings']; B, M, S = F['MODES']
assert eff(None) == (B, '') and eff('nonsense') == (B, '') and eff(M, 3, 5, False) == (M, '') and eff(S, 0, 90, True) == (S, '')   # an explicit choice stays
assert eff(B, 1, 80, True) == (B, '') and eff(B, None, None, True) == (B, '') and eff(B, 2)[0] == S and 'hot' in eff(B, 2)[1]
assert eff(B, 0, 20, False)[0] == S and '20%' in eff(B, 0, 20, False)[1] and eff(B, 0, 20, True)[0] == B and eff(B, 0, 21, False)[0] == B
assert use(S)['HARBOR_DEPTH'] == 'Quick' and use(S, 'Deep')['HARBOR_DEPTH'] == 'Deep' and use(B)['HARBOR_DEPTH'] == 'Auto'   # what the owner asks for outright is kept
assert [use(m, video='Balanced')['HARBOR_VIDEO'] for m in (S, B, M)] == ['Quick', 'Balanced', 'Thorough'] and use(S, video='Quick')['HARBOR_VIDEO'] == 'Quick' and use(M, video='Thorough')['HARBOR_VIDEO'] == 'Thorough' and use(B, video='x')['HARBOR_VIDEO'] == 'Balanced'
assert [use(m)['HARBOR_THINK'] for m in (S, B, M)] == ['8192', '8192', '16384']
v = F['measure'](); assert v['total'] == int(subprocess.check_output(['/usr/sbin/sysctl', '-n', 'hw.memsize'])) and 0 < v['memory'] < v['total'] and v['pressure'] in ('normal', 'raised', 'critical', None) and (v['cpu'] is None or 0 <= v['cpu'] <= 100) and v['free'] > 0, v
g = F['measure'].__globals__; real = g['out']; g['out'] = lambda *a: ''; v = F['measure'](); assert v['cpu'] is v['gpu'] is v['memory'] is v['pressure'] is v['battery'] is None and v['plugged'], v; g['out'] = real
g['out'] = lambda *a: "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t17%; discharging"; assert F['power']() == dict(battery=17, plugged=False); g['out'] = real
with tempfile.TemporaryDirectory() as t:
    os.chdir(t)
    for bad in (None, {}, dict(speed=3), dict(tokens=5), 'x'): F['remember'](bad, B)
    assert F['speeds']() == []
    for n in range(60): F['remember'](dict(speed=n + 1.5, tokens=n + 1, load=2.0), B)
    assert len(F['speeds']()) == 50 and F['speeds']()[-1]['speed'] == 60.5 and set(F['speeds']()[0]) == {'at', 'mode', 'speed', 'tokens', 'load'}   # no text of any answer
    pathlib.Path('speed.json').write_text('{broken'); assert F['speeds']() == []; os.chdir(here)
p = subprocess.Popen(['/bin/sleep', '1']); c = F['awake'](p.pid); time.sleep(.3); assert c.poll() is None and 'PreventUserIdleSystemSleep' in subprocess.check_output(['/usr/bin/pmset', '-g', 'assertions'], text=True); p.wait(); c.wait(timeout=5)   # ends with the answer
print('PASS performance modes, readings, speeds and staying awake')
