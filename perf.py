"""How hard this Mac is working, and how hard DENBOX may work. Measures only; changes no system setting and needs no special rights.

Modes the owner chooses in Preferences, Performance:
- Balanced: the normal settings. If the Mac runs hot or the battery is nearly empty, DENBOX saves power until that has passed, and says so.
- Maximum performance: more room for deep thinking, more pictures of a video, and the Mac is kept awake while an answer is written.
- Battery saver: no automatic deep thinking, fewer pictures of a video, and the model for live voice is not kept loaded between turns.
The model and the quality of its weights are the same in every mode.
"""
import json, os, pathlib, re, shutil, subprocess, time

MODES = ('Balanced', 'Maximum performance', 'Battery saver')
HEAT = ('normal', 'warm', 'hot', 'too hot')
VIDEO = ('Quick', 'Balanced', 'Thorough')
SPEED = pathlib.Path('speed.json')   # times and token counts of the last answers, no text


def out(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return ''


def number(pattern, text, kind=float):
    m = re.search(pattern, text)
    return kind(m[1]) if m else None


def power():
    text = out('/usr/bin/pmset', '-g', 'batt')
    return dict(battery=number(r'(\d+)%', text, int), plugged='AC Power' in text or '%' not in text)


def heat():
    """What macOS says about the temperature: 0 normal to 3 too hot. None if it does not say."""
    try:
        import Foundation
        return int(Foundation.NSProcessInfo.processInfo().thermalState())
    except Exception:
        return None


def measure():
    """One reading. A value that could not be measured is None, never a guess."""
    vm = out('/usr/bin/vm_stat')
    page = number(r'page size of (\d+)', vm, int) or 16384
    used = [number(r'Pages %s:\s+(\d+)' % k, vm, int) for k in ('active', 'wired down', 'occupied by compressor')]
    total = number(r'(\d+)', out('/usr/sbin/sysctl', '-n', 'hw.memsize'), int)
    level = number(r'(\d+)', out('/usr/sbin/sysctl', '-n', 'kern.memorystatus_vm_pressure_level'), int)
    idle = re.findall(r'CPU usage:.*?([\d.]+)% idle', out('/usr/bin/top', '-l', '2', '-n', '0', '-s', '1'))
    disk = shutil.disk_usage('.')
    return dict(cpu=round(100 - float(idle[-1])) if len(idle) > 1 else None,
                gpu=number(r'"Device Utilization %"=(\d+)', out('/usr/sbin/ioreg', '-r', '-d', '1', '-c', 'IOAccelerator'), int),
                memory=None if None in used else sum(used) * page, total=total, pressure={1: 'normal', 2: 'raised', 4: 'critical'}.get(level),
                swap=number(r'used = ([\d.]+)M', out('/usr/sbin/sysctl', '-n', 'vm.swapusage')), heat=heat(), free=disk.free, disk=disk.total, **power())


def effective(mode, heat_now=None, battery=None, plugged=True):
    """(the mode that applies now, why it differs from the chosen one or '')."""
    mode = mode if mode in MODES else MODES[0]
    if mode == MODES[0]:
        if heat_now is not None and heat_now >= 2:
            return MODES[2], 'This Mac is hot, so DENBOX saves power until it has cooled down.'
        if not plugged and battery is not None and battery <= 20:
            return MODES[2], 'The battery is at %d%%, so DENBOX saves power until it is charging.' % battery
    return mode, ''


def settings(mode, depth='Auto', video='Balanced'):
    """What a mode changes, as the values the workers read."""
    k = VIDEO.index(video) if video in VIDEO else 1
    if mode == MODES[2]:
        return dict(HARBOR_DEPTH='Quick' if depth == 'Auto' else depth, HARBOR_VIDEO=VIDEO[max(0, k - 1)], HARBOR_THINK='8192')
    if mode == MODES[1]:
        return dict(HARBOR_DEPTH=depth, HARBOR_VIDEO=VIDEO[min(2, k + 1)], HARBOR_THINK='16384')
    return dict(HARBOR_DEPTH=depth, HARBOR_VIDEO=VIDEO[k], HARBOR_THINK='8192')


def remember(stats, mode):
    """Keeps the speed of the last 50 answers."""
    if not isinstance(stats, dict) or not stats.get('speed') or not stats.get('tokens'):
        return
    rows = speeds() + [dict(at=round(time.time()), mode=mode, speed=stats['speed'], tokens=stats['tokens'], load=stats.get('load'))]
    try:
        tmp = SPEED.with_suffix('.tmp')
        tmp.write_text(json.dumps(rows[-50:]))
        tmp.replace(SPEED)
    except OSError:
        pass


def speeds():
    try:
        rows = json.loads(SPEED.read_text())
        return [r for r in rows if isinstance(r, dict) and isinstance(r.get('speed'), (int, float))]
    except (OSError, ValueError, TypeError):
        return []


def awake(pid):
    """Keeps the Mac from falling asleep until this process ends. macOS ends it by itself."""
    try:
        return subprocess.Popen(['/usr/bin/caffeinate', '-i', '-w', str(pid)])
    except OSError:
        return None
