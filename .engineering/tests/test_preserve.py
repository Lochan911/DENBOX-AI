"""Run python3 -IB .engineering/tests/test_preserve.py against package/launcher.zsh.
The pinned historical fixture is used for parity checks on normal launches.

Everything is disposable: a synthetic app bundle, a synthetic profile (home, data folder, extras
folder, a "personal" folder standing for the person's unrelated data) in a fresh temporary
directory, and a /bin/sh stub in place of the bundled Python. zsh is started with -f so no
startup file is read. Every launch gets an explicit environment that points HOME, DENBOX_HOME
and DENBOX_RUNTIME into the fixture with DENBOX_HEADLESS set; the harness refuses to launch
otherwise. DENBOX, its runtime and release.py are never started.
"""
import hashlib, os, pathlib, shutil, stat, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE.parents[1] / 'package' / 'launcher.zsh'
BEFORE = HERE / 'fixtures' / 'launcher-0.10.0.zsh'
TRACKED = BEFORE          # read only
NAME = 'DENBOX AI'
CODE_FILES = ('built.html', 'release.py', 'store.py')           # plus the folder 'tests'
STUB = '#!/bin/sh\n# Harmless stand-in for the bundled Python.\necho "stub-runtime args=[$*] cwd=$(pwd)"\nexit %d\n'
results = []


def case(name, fn):
    try:
        fn()
        results.append((True, name, ''))
    except AssertionError as e:
        results.append((False, name, str(e) or 'assertion failed'))
    except Exception as e:
        results.append((False, name, '%s: %s' % (type(e).__name__, e)))


def make_bundle(app, stub_exit=0, extra_code=()):
    contents = app / 'Contents'
    (contents / 'MacOS').mkdir(parents=True)
    (contents / 'Resources' / 'denbox' / 'tests').mkdir(parents=True)
    (contents / 'Resources' / 'runtime' / 'bin').mkdir(parents=True)
    for name in CODE_FILES + tuple(extra_code):
        (contents / 'Resources' / 'denbox' / name).write_text('# synthetic %s, never executed\n' % name)
    python = contents / 'Resources' / 'runtime' / 'bin' / 'python3'
    python.write_text(STUB % stub_exit)
    python.chmod(0o755)


class World:
    def __init__(self, base, script=None, stub_exit=0):
        self.root = pathlib.Path(tempfile.mkdtemp(prefix='w-', dir=str(base)))
        self.app, self.home, self.extras, self.personal = (self.root / n for n in ('Synthetic Fixture.app', 'home', 'extras', 'personal'))
        self.data = self.home / 'data'
        make_bundle(self.app, stub_exit)
        self.program = self.app / 'Contents' / 'MacOS' / NAME
        shutil.copyfile(script or SCRIPT, self.program)         # script fixture
        self.program.chmod(0o755)
        for folder in (self.home, self.extras, self.personal):
            folder.mkdir()
        (self.personal / 'notes.txt').write_text('personal notes, unrelated to DENBOX\n')
        (self.personal / 'pictures').mkdir()
        (self.personal / 'pictures' / 'one.jpg').write_bytes(b'synthetic picture bytes')
        (self.personal / 'my-store.py').write_text('personal script\n')
        (self.personal / 'old-log.txt').write_text('a personal log\n')
        (self.personal / 'myenv').mkdir()

    def code(self, name, app=None):
        return str((app or self.app) / 'Contents' / 'Resources' / 'denbox' / name)

    def old_bundle(self, name='Old Copy.app', extra_code=(), link=True):
        """A previous copy of the app elsewhere, and the links its launcher would have left in the data folder."""
        old = self.root / 'elsewhere' / name
        make_bundle(old, extra_code=extra_code)
        if link:
            self.data.mkdir(parents=True, exist_ok=True)
            for item in CODE_FILES + ('tests',) + tuple(extra_code):
                (self.data / item).symlink_to(self.code(item, old))
            (self.data / 'denbox-runtime').symlink_to(old / 'Contents' / 'Resources' / 'runtime')
        return old

    def launch(self):
        env = {'HOME': str(self.home), 'ZDOTDIR': str(self.home), 'DENBOX_HOME': str(self.data), 'DENBOX_RUNTIME': str(self.extras),
               'DENBOX_HEADLESS': '1', 'PATH': '/usr/bin:/bin:/usr/sbin:/sbin'}
        for key in ('HOME', 'ZDOTDIR', 'DENBOX_HOME', 'DENBOX_RUNTIME'):
            assert env[key].startswith(str(self.root) + '/'), 'refusing to launch outside the fixture: %s' % key
        done = subprocess.run(['/bin/zsh', '-f', str(self.program)], env=env, cwd=str(self.root), stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=20)
        return done.returncode, self.plain(done.stderr)

    def plain(self, text):
        return text.replace(str(self.app), '<APP>').replace(str(self.root), '<ROOT>')

    def log(self):
        path = self.data / 'app.log'
        if not path.exists() or path.stat().st_size > 5000000:
            return []
        return [line[20:] if ' launcher: ' in line[:32] else line for line in self.plain(path.read_text(errors='replace')).split('\n') if line]

    def tree(self, folder=None, skip=('app.log',)):
        """Every entry under a folder: kind, permissions, link target or content hash. Links are not followed."""
        folder = folder or self.data
        if not folder.exists():
            return None
        seen = {}
        for path in sorted(folder.rglob('*')):
            info, name = path.lstat(), str(path.relative_to(folder))
            if name in skip:
                continue
            if stat.S_ISLNK(info.st_mode):
                seen[name] = 'link -> ' + self.plain(os.readlink(path))
            elif stat.S_ISDIR(info.st_mode):
                seen[name] = 'dir'
            else:
                seen[name] = 'file %d %s' % (info.st_size, hashlib.sha256(path.read_bytes()).hexdigest()[:12])
        return seen

    def started(self):
        return any(line.startswith('stub-runtime') for line in self.log())

    def run(self):
        """Launch once. Returns exit code and stderr; fails if the person's unrelated folder changed at all."""
        personal = self.tree(self.personal, skip=())
        code, err = self.launch()
        assert self.tree(self.personal, skip=()) == personal, 'the unrelated personal folder was changed'
        return code, err


def link_target(path):
    return os.readlink(path) if os.path.islink(path) else None


def main(base):
    print('SCRIPT under test: %s  sha256 %s' % (SCRIPT.name, hashlib.sha256(SCRIPT.read_bytes()).hexdigest()))
    print()
    W = lambda **kw: World(base, **kw)
    ONE = 'DENBOX AI found an unexpected file in its data folder: %s. It was left untouched.\n'

    def t_current_log_link():
        w = W()
        w.data.mkdir()
        notes = w.personal / 'notes.txt'
        before = notes.read_bytes()
        (w.data / 'app.log').symlink_to(notes)
        code, _ = w.launch()
        assert code == 3 and notes.read_bytes() == before and not (w.data / 'release.py').exists()

    def t_reference_copy():
        assert hashlib.sha256(TRACKED.read_bytes()).hexdigest() == '5cf488b8b0e01142aaad5b6f3159da3c019988d6cd1e858fb587ff43c48778de'

    # ---- 1. unrelated dangling links ----------------------------------------------------------------------------
    def t_dangling_unrelated():
        w = W()
        w.data.mkdir(parents=True)
        (w.data / 'my-drive').symlink_to('/Volumes/Synthetic Unmounted Drive/photos')
        (w.data / '.hidden-pointer').symlink_to(w.root / 'not-there-yet')
        (w.data / 'projects').mkdir()
        (w.data / 'projects' / 'deep-link').symlink_to(w.root / 'also-missing')
        code, err = w.run()
        assert code == 0 and w.started(), (code, err)
        assert link_target(w.data / 'my-drive') == '/Volumes/Synthetic Unmounted Drive/photos', 'the dangling link my-drive was removed'
        assert link_target(w.data / '.hidden-pointer') == str(w.root / 'not-there-yet'), 'the hidden dangling link was removed'
        assert link_target(w.data / 'projects' / 'deep-link') is not None, 'a link in a subfolder was removed'
        assert link_target(w.data / 'release.py') == w.code('release.py')

    def t_dangling_app_owned():
        w = W()
        old = w.old_bundle(extra_code=('gone.py',))
        shutil.rmtree(old)                                       # the old copy was deleted: every link now dangles
        code, err = w.run()
        assert code == 0 and w.started(), (code, err)
        assert not os.path.lexists(w.data / 'gone.py'), 'a dangling link left by an older copy was kept'
        assert link_target(w.data / 'store.py') == w.code('store.py') and link_target(w.data / 'denbox-runtime') == str(w.app / 'Contents' / 'Resources' / 'runtime')

    def t_stale_app_owned_live():
        w = W()
        w.old_bundle(extra_code=('gone.py',))                    # the old copy still exists; gone.py is not in the new one
        code, err = w.run()
        assert code == 0 and w.started(), (code, err)
        assert not os.path.lexists(w.data / 'gone.py'), 'a link into an older copy of the app was left in place: %r' % link_target(w.data / 'gone.py')
        assert all(link_target(w.data / n) == w.code(n) for n in CODE_FILES + ('tests',)), w.tree()

    # ---- 2. links pointing to unrelated data --------------------------------------------------------------------
    def t_unrelated_link_other_name():
        w = W()
        w.data.mkdir(parents=True)
        (w.data / 'my-notes').symlink_to(w.personal / 'notes.txt')
        (w.data / 'my-pictures').symlink_to(w.personal / 'pictures')
        code, err = w.run()
        assert code == 0 and link_target(w.data / 'my-notes') == str(w.personal / 'notes.txt') and link_target(w.data / 'my-pictures') == str(w.personal / 'pictures')

    def t_unrelated_link_code_name():
        w = W()
        w.data.mkdir(parents=True)
        (w.data / 'store.py').symlink_to(w.personal / 'my-store.py')
        before = w.tree()
        code, err = w.run()
        assert link_target(w.data / 'store.py') == str(w.personal / 'my-store.py'), 'the person\'s link store.py was replaced (now %r)' % link_target(w.data / 'store.py')
        assert code == 3 and err == ONE % 'store.py', (code, err)
        assert w.tree() == before and not w.started(), 'the data folder changed or the runtime started: %r' % w.tree()
        # The same name elsewhere is still the person's: only links into an app's own code folder are the launcher's.
        w = W()
        w.data.mkdir(parents=True)
        (w.personal / 'project').mkdir()
        (w.personal / 'project' / 'store.py').write_text('the person\'s own store.py\n')
        (w.data / 'store.py').symlink_to(w.personal / 'project' / 'store.py')
        before = w.tree()
        code, err = w.run()
        assert link_target(w.data / 'store.py') == str(w.personal / 'project' / 'store.py'), 'a same-named link to the person\'s file was replaced'
        assert code == 3 and err == ONE % 'store.py' and w.tree() == before and not w.started(), (code, err)

    def t_unrelated_link_optional_absent():
        w = W()
        w.data.mkdir(parents=True)
        (w.data / 'image').symlink_to(w.personal / 'pictures')    # 'image' is an optional engine name; no extras exist
        code, err = w.run()
        assert link_target(w.data / 'image') == str(w.personal / 'pictures'), 'the person\'s link image was removed'
        assert code == 0 and w.started(), (code, err)

    def t_unrelated_link_optional_present():
        w = W()
        w.data.mkdir(parents=True)
        (w.extras / 'image').mkdir()
        (w.data / 'image').symlink_to(w.personal / 'pictures')
        before = w.tree()
        code, err = w.run()
        assert link_target(w.data / 'image') == str(w.personal / 'pictures'), 'the person\'s link image was replaced'
        assert code == 3 and err == ONE % 'image' and w.tree() == before and not w.started(), (code, err, w.tree())

    def t_unrelated_venv():
        w = W()
        w.data.mkdir(parents=True)
        (w.data / '.venv').symlink_to(w.personal / 'myenv')
        code, err = w.run()
        assert code == 0 and link_target(w.data / '.venv') == str(w.personal / 'myenv'), 'the person\'s .venv link was removed'

    def t_legacy_links_removed():
        w = W()
        w.data.mkdir(parents=True)
        chosen = w.root / 'chosen-runtime-0.9.0'                 # version 0.9.0 linked from a folder the person chose
        (chosen / '.venv').mkdir(parents=True)
        (chosen / 'oMLX.app').mkdir()
        (w.data / '.venv').symlink_to(chosen / '.venv')
        (w.data / 'oMLX.app').symlink_to(chosen / 'oMLX.app')
        code, err = w.run()
        assert code == 0 and not os.path.lexists(w.data / '.venv') and not os.path.lexists(w.data / 'oMLX.app'), w.tree()
        assert (chosen / '.venv').is_dir() and (chosen / 'oMLX.app').is_dir(), 'the old runtime folder itself was touched'

    def t_gpu_lock():
        w = W()
        w.data.mkdir(parents=True)
        (w.extras / 'gpu.lock').write_text('')
        (w.data / 'gpu.lock').write_text('held by this copy')     # a real lock file is kept, as today
        code, err = w.run()
        assert code == 0 and (w.data / 'gpu.lock').read_text() == 'held by this copy' and not os.path.islink(w.data / 'gpu.lock')
        w = W()
        w.data.mkdir(parents=True)
        (w.extras / 'gpu.lock').write_text('')
        (w.data / 'gpu.lock').symlink_to(w.personal / 'notes.txt')
        before = w.tree()
        code, err = w.run()
        assert link_target(w.data / 'gpu.lock') == str(w.personal / 'notes.txt'), 'the person\'s link gpu.lock was replaced'
        assert code == 3 and err == ONE % 'gpu.lock' and w.tree() == before, (code, err)

    def t_gpu_lock_no_shared():
        # No shared lock exists. The program opens gpu.lock for writing, which would empty whatever a link leads to.
        w = W()
        w.data.mkdir(parents=True)
        (w.data / 'gpu.lock').symlink_to(w.personal / 'notes.txt')
        before = w.tree()
        code, err = w.run()
        assert code == 3 and err == ONE % 'gpu.lock' and w.tree() == before and not w.started(), 'launched with gpu.lock leading to unrelated data: %r' % ((code, err),)
        w = W()
        w.data.mkdir(parents=True)
        other = w.root / 'another-runtime'
        other.mkdir()
        (other / 'gpu.lock').write_text('')
        (w.data / 'gpu.lock').symlink_to(other / 'gpu.lock')      # a working lock link made by an earlier launch is kept
        code, err = w.run()
        assert code == 0 and link_target(w.data / 'gpu.lock') == str(other / 'gpu.lock') and w.started(), (code, err)
        w = W()
        w.data.mkdir(parents=True)
        (w.data / 'gpu.lock').symlink_to(w.root / 'removed-runtime' / 'gpu.lock')   # the runtime it pointed to is gone
        code, err = w.run()
        assert code == 0 and not os.path.islink(w.data / 'gpu.lock') and (w.data / 'gpu.lock').is_file(), w.tree()

    # ---- 3. log rotation ----------------------------------------------------------------------------------------
    def big_log(w):
        w.data.mkdir(parents=True, exist_ok=True)
        with open(w.data / 'app.log', 'wb') as f:
            f.write(b'old log line\n' * 400000)                  # 5.2 MB

    def t_rotation_normal():
        w = W()
        big_log(w)
        (w.data / 'app.log.1').write_text('the previous older copy\n')
        code, err = w.run()
        assert code == 0 and (w.data / 'app.log.1').stat().st_size == 5200000 and (w.data / 'app.log').stat().st_size < 1000, w.tree(skip=())
        assert w.started()

    def t_rotation_small_log():
        w = W()
        w.data.mkdir(parents=True)
        (w.data / 'app.log').write_text('short\n')
        (w.data / 'app.log.1').write_text('the previous older copy\n')
        code, err = w.run()
        assert code == 0 and (w.data / 'app.log.1').read_text() == 'the previous older copy\n' and (w.data / 'app.log').read_text().startswith('short\n')

    def t_rotation_target_is_link():
        w = W()
        big_log(w)
        (w.data / 'app.log.1').symlink_to(w.personal / 'old-log.txt')
        code, err = w.run()
        assert link_target(w.data / 'app.log.1') == str(w.personal / 'old-log.txt'), 'the person\'s link app.log.1 was replaced by the log'
        assert code == 0 and (w.data / 'app.log').stat().st_size >= 5200000, 'the current log was lost'

    def t_rotation_target_is_folder():
        w = W()
        big_log(w)
        (w.data / 'app.log.1').mkdir()
        (w.data / 'app.log.1' / 'kept.txt').write_text('something the person keeps here\n')
        code, err = w.run()
        assert sorted(p.name for p in (w.data / 'app.log.1').iterdir()) == ['kept.txt'], 'the log was moved into the folder app.log.1'
        assert code == 0 and (w.data / 'app.log').stat().st_size >= 5200000

    # ---- 4. an unexpected real file among the managed links -----------------------------------------------------
    def t_real_file_fresh():
        w = W()
        w.data.mkdir(parents=True)
        (w.data / 'store.py').write_text('a real file the person put here\n')
        before = w.tree()
        code, err = w.run()
        assert code == 3 and err == ONE % 'store.py', (code, err)
        assert (w.data / 'store.py').read_text() == 'a real file the person put here\n'
        assert not w.started()
        assert w.tree() == before, 'links were made before the conflict stopped the launch: %r' % sorted(set(w.tree()) - set(before))

    def t_real_file_upgrade():
        w = W()
        old = w.old_bundle()
        (w.data / 'store.py').unlink()
        (w.data / 'store.py').write_text('a real file the person put here\n')
        (w.data / 'my-drive').symlink_to('/Volumes/Synthetic Unmounted Drive/photos')
        before = w.tree()
        code, err = w.run()
        assert code == 3 and err == ONE % 'store.py' and not w.started(), (code, err)
        mixed = sorted(n for n in ('built.html', 'release.py', 'tests', 'denbox-runtime') if str(old) not in (link_target(w.data / n) or ''))
        assert not mixed, 'partial relinking: %s now point to the new copy while the rest still point to the old one' % ', '.join(mixed)
        assert w.tree() == before, 'the data folder changed: %r' % {k: (before.get(k), w.tree().get(k)) for k in set(before) | set(w.tree()) if before.get(k) != w.tree().get(k)}

    def t_real_folder_runtime():
        w = W()
        w.data.mkdir(parents=True)
        (w.data / 'denbox-runtime').mkdir()
        (w.data / 'denbox-runtime' / 'mine.txt').write_text('kept\n')
        before = w.tree()
        code, err = w.run()
        assert code == 3 and err == ONE % 'denbox-runtime' and not w.started(), (code, err)
        assert w.tree() == before, 'links were made before the conflict stopped the launch: %r' % sorted(set(w.tree()) - set(before))

    def t_two_conflicts():
        w = W()
        w.data.mkdir(parents=True)
        (w.extras / 'image').mkdir()
        (w.data / 'image').write_text('a real file\n')
        (w.data / 'store.py').write_text('a real file\n')
        before = w.tree()
        code, err = w.run()
        assert code == 3 and w.tree() == before and not w.started(), (code, err, w.tree())
        assert err == 'DENBOX AI found unexpected items in its data folder: image, store.py. They were left untouched.\n', err
        notes = [l for l in w.log() if 'refusing' in l]
        assert len(notes) == 2 and '<ROOT>/home/data/image' in notes[0] and '<ROOT>/home/data/store.py' in notes[1], notes

    def t_recovers_after_fix():
        w = W()
        w.data.mkdir(parents=True)
        (w.data / 'store.py').write_text('a real file\n')
        code, err = w.run()
        assert code == 3
        (w.data / 'store.py').rename(w.personal / 'moved-out.py')
        code, err = w.launch()
        assert code == 0 and w.started() and all(link_target(w.data / n) == w.code(n) for n in CODE_FILES + ('tests',)), (code, err, w.tree())

    # ---- unrelated entries and ordinary behaviour ---------------------------------------------------------------
    def t_unrelated_entries():
        w = W()
        w.data.mkdir(parents=True)
        (w.data / 'chat.db').write_bytes(b'synthetic chat database' * 100)
        (w.data / '.settings').write_text('hidden settings\n')
        (w.data / 'artifacts').mkdir()
        (w.data / 'artifacts' / 'Harbor-1.txt').write_text('a saved file\n')
        (w.data / 'hf-local' / 'models--x').mkdir(parents=True)
        (w.data / 'hf-local' / 'models--x' / 'weights.bin').write_bytes(b'\x00' * 4096)
        (w.data / 'my folder').mkdir()
        (w.data / 'my folder' / 'a b.txt').write_text('spaces\n')
        keep = {k: v for k, v in w.tree().items()}
        code, err = w.run()
        code2, err2 = w.run()
        assert code == code2 == 0, (code, err, code2, err2)
        after = w.tree()
        assert all(after.get(k) == v for k, v in keep.items()), 'an unrelated entry changed: %r' % [k for k, v in keep.items() if after.get(k) != v]

    def t_moved_bundle():
        w = W()
        old = w.old_bundle()
        shutil.rmtree(old)
        code, err = w.run()
        assert code == 0 and w.started() and all(link_target(w.data / n) == w.code(n) for n in CODE_FILES + ('tests',))

    def t_same_as_today():
        """Ordinary launches give the same exit code, messages, log and data folder as the unchanged script."""
        def first(w):
            return w.run()

        def second(w):
            w.run()
            return w.run()

        def extras(w):
            for name in ('image', 'whisper', 'not-on-the-list'):
                (w.extras / name).mkdir()
            (w.extras / 'gpu.lock').write_text('')
            return w.run()

        def extras_withdrawn(w):
            (w.extras / 'image').mkdir()
            w.run()
            (w.extras / 'image').rmdir()
            return w.run()

        def incomplete(w):
            (w.app / 'Contents' / 'Resources' / 'denbox' / 'release.py').unlink()
            return w.run()

        def one_real_file_last(w):                               # 'tests' is the last managed name, so today nothing is half done either
            w.data.mkdir(parents=True)
            (w.data / 'tests').write_text('a real file\n')
            return w.run()
        for label, steps, kw in (('first run', first, {}), ('second run', second, {}), ('extras', extras, {}), ('extras withdrawn', extras_withdrawn, {}),
                                 ('incomplete copy', incomplete, {}), ('runtime exit code', first, {'stub_exit': 7})):
            seen = []
            for script in (BEFORE, SCRIPT):
                w = World(base, script=script, **kw)
                seen.append((steps(w), w.log(), w.tree(), oct(stat.S_IMODE(w.data.stat().st_mode)) if w.data.exists() else None))
            assert seen[0] == seen[1], '%s differs from today:\n       today %r\n       now   %r' % (label, seen[0], seen[1])
        seen = []
        for script in (BEFORE, SCRIPT):
            w = World(base, script=script)
            seen.append((one_real_file_last(w), w.tree()))
        assert seen[0][0] == seen[1][0] == (3, ONE % 'tests'), seen

    def t_odd_names():
        """Code items with spaces, brackets, quotes, $ and a leading dash are linked exactly as the unchanged script links them."""
        odd = ('a b.py', 'x[1].py', "it's.txt", '$HOME.py', '-n.py', 'star*.py', 'q?.py', 'semi;colon.py', 'ünï.py')
        seen = []
        for script in (BEFORE, SCRIPT):
            w = World(base, script=script)
            for name in odd:
                (w.app / 'Contents' / 'Resources' / 'denbox' / name).write_text('synthetic\n')
            first = w.run()
            (w.app / 'Contents' / 'Resources' / 'denbox' / 'a b.py').unlink()      # dropped in a "new version"
            second = w.run()
            seen.append((first, second, w.tree(), w.log()))
            assert first == (0, '') and second == (0, ''), (script.name, first, second)
            assert all(link_target(w.data / n) == w.code(n) for n in odd[1:]) and not os.path.lexists(w.data / 'a b.py'), w.tree()
        assert seen[0] == seen[1], 'differs from today'

    case('current log pointing to unrelated file stops launch before writing', t_current_log_link)
    case('legacy comparison fixture matches original checksum', t_reference_copy)
    case('1a unrelated dangling links (visible, hidden, in a subfolder) are kept', t_dangling_unrelated)
    case('1b dangling links left by a deleted older copy of the app are removed and replaced', t_dangling_app_owned)
    case('1c links into an older copy that still exists are removed when the new copy has no such file', t_stale_app_owned_live)
    case('2a links to unrelated data under other names are kept', t_unrelated_link_other_name)
    case('2b a link to unrelated data under a managed code name stops the launch; link kept, nothing changed', t_unrelated_link_code_name)
    case('2c a link to unrelated data under an optional engine name is kept when no such engine is installed', t_unrelated_link_optional_absent)
    case('2d the same link stops the launch when that engine is installed; link kept, nothing changed', t_unrelated_link_optional_present)
    case('2e a .venv link to unrelated data is kept', t_unrelated_venv)
    case('2f .venv and engine links left by version 0.9.0 are removed; the old runtime folder is untouched', t_legacy_links_removed)
    case('2g gpu.lock: a real lock file is kept; a link to unrelated data stops the launch', t_gpu_lock)
    case('2h gpu.lock without a shared lock: unrelated link stops the launch; a working lock link is kept; a dead one is replaced by a file', t_gpu_lock_no_shared)
    case('3a log over 5 MB is rotated over the previous older copy', t_rotation_normal)
    case('3b a small log is not rotated and the older copy is kept', t_rotation_small_log)
    case('3c app.log.1 being a link to unrelated data: link kept, current log kept, launch continues', t_rotation_target_is_link)
    case('3d app.log.1 being a folder: folder contents unchanged, current log kept, launch continues', t_rotation_target_is_folder)
    case('4a real file under a managed name, first run: exit 3, no links made at all', t_real_file_fresh)
    case('4b real file under a managed name during an upgrade: exit 3, no partial relinking, nothing changed', t_real_file_upgrade)
    case('4c real folder named denbox-runtime: exit 3, no links made at all', t_real_folder_runtime)
    case('4d two conflicts are reported together and logged; nothing changed', t_two_conflicts)
    case('4e after the person moves the file away the next launch succeeds', t_recovers_after_fix)
    case('5a unrelated files and folders (database, hidden file, saved files, model cache) are unchanged over two launches', t_unrelated_entries)
    case('5b after the app is moved every managed link follows it', t_moved_bundle)
    case('5c ordinary launches behave exactly as with the unchanged script (six scenarios)', t_same_as_today)

    case('5d code items with unusual names are linked and cleaned up exactly as today', t_odd_names)

    failed = [r for r in results if not r[0]]
    for ok, name, why in results:
        print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '\n       ' + why))
    print('\n%s: %d passed, %d failed, %d total' % (SCRIPT.name, len(results) - len(failed), len(failed), len(results)))
    return 1 if failed else 0


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='upd05-') as temp:
        sys.exit(main(pathlib.Path(temp).resolve()))
