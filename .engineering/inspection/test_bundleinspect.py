"""Synthetic tests for the UPD-03 bundle inspection adapter prototype.

Run:  python3 -I -B test_bundleinspect.py

No process is started and no bundle is opened. The "tool output" below is invented text,
written from memory of the general shape of codesign, spctl and plutil output; it has not
been compared with what those tools print on this Mac. The path, Team ID and cdhash are
invented. A passing test shows how the adapter interprets the text it is given. It shows
nothing about any real app.
"""
import ast, importlib.util, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


IMPL = HERE / (sys.argv[1] if len(sys.argv) > 1 else 'bundleinspect.py')
adapter = load(IMPL, 'upd03_impl')
preflight = load(HERE.parent / 'preflight' / 'updatepreflight.py', 'upd02_preflight').preflight   # read only
inspect_bundle = adapter.inspect_bundle

APP = '/Volumes/Synthetic/DENBOX AI.app'
TEAM = 'SYNTH3T1C0'
LEAF = 'Developer ID Application: Synthetic Fixture Co (%s)' % TEAM
CDHASH = '0123456789abcdef0123456789abcdef01234567'
DMG_SHA = 'd' * 64                                              # digest of an imaginary disk image

DISPLAY = '''Executable=%s/Contents/MacOS/DENBOX AI
Identifier=local.denbox.ai
Format=app bundle with Mach-O thin (arm64)
CodeDirectory v=20500 size=1234 flags=0x10000(runtime) hashes=28+7 location=embedded
Hash type=sha256 size=32
CDHash=%s
Signature size=9012
Authority=%s
Authority=Developer ID Certification Authority
Authority=Apple Root CA
Timestamp=14 Dec 2026 at 10:00:00
Info.plist entries=24
TeamIdentifier=%s
Runtime Version=15.0.0
Sealed Resources version=2 rules=13 files=412
Internal requirements count=1 size=212
''' % (APP, CDHASH, LEAF, TEAM)

ADHOC_DISPLAY = '''Executable=%s/Contents/MacOS/DENBOX AI
Identifier=local.denbox.ai
Format=app bundle with Mach-O thin (arm64)
CodeDirectory v=20400 size=1234 flags=0x2(adhoc) hashes=28+7 location=embedded
Hash type=sha256 size=32
CDHash=%s
Signature=adhoc
Info.plist entries=24
TeamIdentifier=not set
Sealed Resources version=2 rules=13 files=412
Internal requirements count=0 size=12
''' % (APP, CDHASH)

ACCEPTED = (0, '', '%s: accepted\nsource=Notarized Developer ID\norigin=%s\n' % (APP, LEAF))
REJECTED_ADHOC = (3, '', '%s: rejected\n' % APP)
PROBE = {'realpath': APP, 'is_dir': True, 'is_symlink': False, 'fingerprint': 'inode 42 mtime 1 size 9'}


class Fake:
    """Stands in for both injected powers. Answers come from a table; nothing is executed."""

    def __init__(self, **answers):
        self.answers = {'display': (0, '', DISPLAY), 'verify': (0, '', APP + ': valid on disk\n'),
                        'version': (0, '0.10.0\n', ''), 'identifier': (0, 'local.denbox.ai\n', ''),
                        'assess': ACCEPTED, 'probe': dict(PROBE)}
        self.answers.update(answers)
        self.calls, self.timeouts, self.probed = [], [], []

    def take(self, name):
        answer = self.answers[name]
        if type(answer) is list:                                 # successive answers, last one repeats
            answer = answer.pop(0) if len(answer) > 1 else answer[0]
        if isinstance(answer, BaseException):
            raise answer
        return answer

    def runner(self, argv, timeout):
        self.calls.append(argv)
        self.timeouts.append(timeout)
        for name, template in adapter.COMMANDS.items():
            if argv[:-1] == template[:-1]:
                return self.take(name)
        raise AssertionError('unexpected command %r' % (argv,))

    def probe(self, path):
        self.probed.append(path)
        return self.take('probe')

    def run(self, path=APP):
        return inspect_bundle(path, self.runner, self.probe)


def adhoc(**more):
    answers = dict(display=(0, '', ADHOC_DISPLAY), assess=REJECTED_ADHOC)
    answers.update(more)
    return Fake(**answers)


def shown(old, new, base=DISPLAY):
    assert old in base, old
    return (0, '', base.replace(old, new))


results = []


def case(name, fn):
    try:
        fn()
        results.append((True, name, ''))
    except AssertionError as e:
        results.append((False, name, str(e) or 'assertion failed'))
    except Exception as e:
        results.append((False, name, '%s: %s' % (type(e).__name__, e)))


def refuses(fake, code, path=APP):
    def run():
        r = fake.run(path)
        assert r.status == 'rejected' and r.evidence is None, 'not refused: %r %r' % (r.status, r.evidence)
        assert r.reasons == (code,), 'expected %r, got %r' % (code, r.reasons)
        assert code in adapter.REASONS
    return run


# ---- complete inspections -------------------------------------------------------------------------------------

def t_developer_id():
    f = Fake()
    r = f.run()
    assert r.status == 'inspected' and r.reasons == (), (r.status, r.reasons)
    assert r.evidence == {
        'origin': 'synthetic', 'subject': {'kind': 'app-bundle', 'path': APP, 'cdhash': CDHASH},
        'available': True, 'valid': True, 'kind': 'developer-id', 'team_id': TEAM, 'bundle_id': 'local.denbox.ai',
        'bundle_version': '0.10.0', 'architectures': ['arm64'], 'notarization': 'accepted', 'gatekeeper': 'accepted'}, r.evidence


def t_adhoc_010():
    r = adhoc().run()
    assert r.status == 'inspected', (r.status, r.reasons)
    e = r.evidence
    assert (e['kind'], e['team_id'], e['gatekeeper'], e['notarization'], e['valid'], e['bundle_version']) == \
        ('adhoc', None, 'rejected', 'unknown', True, '0.10.0'), e


def t_notarization_states():
    table = (
        (ACCEPTED, 'accepted', 'accepted'),
        ((0, '', '%s: accepted\nsource=Developer ID\norigin=%s\n' % (APP, LEAF)), 'accepted', 'unknown'),
        ((0, '', '%s: accepted\n' % APP), 'accepted', 'unknown'),
        ((0, '', '%s: accepted\nsource=Some Future Wording\n' % APP), 'accepted', 'unknown'),
        ((3, '', '%s: rejected\nsource=Unnotarized Developer ID\norigin=%s\n' % (APP, LEAF)), 'rejected', 'absent'),
        ((3, '', '%s: rejected\n' % APP), 'rejected', 'unknown'),
    )
    for answer, gatekeeper, notarization in table:
        r = Fake(assess=answer).run()
        assert r.status == 'inspected' and (r.evidence['gatekeeper'], r.evidence['notarization']) == (gatekeeper, notarization), \
            (answer[2], r.status, r.reasons, r.evidence and (r.evidence['gatekeeper'], r.evidence['notarization']))


def t_universal():
    r = Fake(display=shown('thin (arm64)', 'universal (x86_64 arm64)')).run()
    assert r.status == 'inspected' and r.evidence['architectures'] == ['x86_64', 'arm64'], (r.status, r.reasons)
    r = Fake(display=shown('thin (arm64)', 'thin (x86_64)')).run()
    assert r.status == 'inspected' and r.evidence['architectures'] == ['x86_64'], 'the adapter reports architecture, it does not judge it'


def t_other_identity():
    text = DISPLAY.replace('Authority=%s\nAuthority=Developer ID Certification Authority\n' % LEAF,
                           'Authority=Apple Development: Someone (ABCDE12345)\nAuthority=Apple Worldwide Developer Relations Certification Authority\n')
    r = Fake(display=(0, '', text), assess=(3, '', '%s: rejected\n' % APP)).run()
    assert r.status == 'inspected' and r.evidence['kind'] == 'other', (r.status, r.reasons)


def t_fixed_argv():
    f = Fake()
    f.run()
    plist = APP + '/Contents/Info.plist'
    assert f.calls == [
        ('/usr/bin/codesign', '--display', '--verbose=4', APP),
        ('/usr/bin/codesign', '--verify', '--deep', '--strict', '--verbose=2', APP),
        ('/usr/bin/plutil', '-extract', 'CFBundleShortVersionString', 'raw', '-o', '-', plist),
        ('/usr/bin/plutil', '-extract', 'CFBundleIdentifier', 'raw', '-o', '-', plist),
        ('/usr/sbin/spctl', '--assess', '--type', 'execute', '--verbose=4', APP),
        ('/usr/bin/codesign', '--display', '--verbose=4', APP),
    ], f.calls
    assert f.run().commands == tuple(f.calls[:6])
    assert f.timeouts == [adapter.TIMEOUT_SECONDS] * 12 and f.probed == [APP] * 4
    changing = {'--sign', '-s', '-f', '--force', '--remove-signature', '--add', '--remove', '--enable', '--disable',
                '--master-disable', '--global-disable', '-replace', '-insert', '-remove', '-convert', '-create', '-w'}
    for argv in adapter.COMMANDS.values():
        assert argv[0] in ('/usr/bin/codesign', '/usr/bin/plutil', '/usr/sbin/spctl'), argv
        assert not changing & set(argv), 'a command can change something: %r' % (argv,)
        assert sum(a in ('{bundle}', '{plist}') for a in argv) == 1 and argv[-1] in ('{bundle}', '{plist}'), argv
        if 'plutil' in argv[0]:
            assert argv[argv.index('-o') + 1] == '-', 'plutil must write to standard output only'


# ---- trust and separation -------------------------------------------------------------------------------------

def request_with(signature):
    return {'policy': {'channel': 'stable', 'bundle_id': 'local.denbox.ai', 'team_id': TEAM, 'host_arch': 'arm64'},
            'installed': {'version': '0.9.9'}, 'cancelled': False,
            'metadata': {'origin': 'synthetic', 'authenticated': True, 'verifier': 'synthetic-fixture',
                         'claims': {'channel': 'stable', 'version': '0.10.0', 'bundle_id': 'local.denbox.ai', 'team_id': TEAM,
                                    'arch': 'arm64', 'size': 9, 'sha256': DMG_SHA}},
            'download': {'origin': 'synthetic', 'state': 'complete', 'bytes_received': 9, 'sha256': DMG_SHA},
            'signature': signature}


def t_never_trusted():
    for fake in (Fake(), adhoc(), Fake(assess=(3, '', '%s: rejected\n' % APP))):
        r = fake.run()
        assert r.evidence['origin'] == 'synthetic'
    source = IMPL.read_text()
    assert 'trusted-adapter' not in source and 'trusted' not in source.replace('untrusted', ''), 'the module mentions a trusted label'
    assert adapter.ORIGIN == 'synthetic' and not hasattr(adapter.Inspection('x', (), None, (), 1), 'may_install')


def t_not_the_dmg():
    """The app's signature evidence is not evidence about the disk image, and cannot pass as it."""
    e = Fake().run().evidence
    assert 'subject_sha256' not in e and 'sha256' not in e and e['subject']['kind'] == 'app-bundle'
    assert DMG_SHA not in repr(e) and e['subject']['cdhash'] != DMG_SHA
    d = preflight(request_with(e))
    assert d.verdict == 'reject' and d.may_install is False and 'signature-subject-mismatch' in d.reasons, (d.verdict, d.reasons)
    for name, _ in results_dmg_paths:
        f = Fake(probe=dict(PROBE, realpath=name))
        r = f.run(name)
        assert r.status == 'rejected' and r.reasons == ('path-unsafe',) and f.calls == [], name


results_dmg_paths = (('/Volumes/Synthetic/DENBOX-AI-0.10.0-macOS-arm64.dmg', None), ('/Volumes/Synthetic/DENBOX AI.app/Contents/MacOS/DENBOX AI', None))


def t_mock_cannot_authorize():
    """Even if a later, separate step vouched for the disk image, mock inspection output tops out at a simulated pass."""
    e = dict(Fake().run().evidence, subject_sha256=DMG_SHA)      # the binding is asserted here by the test, not by the adapter
    d = preflight(request_with(e))
    assert d.verdict == 'pass-synthetic' and d.may_install is False and d.simulated is True, (d.verdict, d.reasons)
    request = request_with(e)
    request['metadata']['origin'] = request['download']['origin'] = 'trusted-adapter'
    d = preflight(request)
    assert d.verdict == 'pass-synthetic' and d.may_install is False, 'mock inspection output led to an installable verdict'
    d = preflight(request_with(dict(adhoc().run().evidence, subject_sha256=DMG_SHA)))
    assert d.verdict == 'reject' and {'signature-adhoc', 'gatekeeper-rejected', 'publisher-missing', 'notarization-not-accepted'} <= set(d.reasons), d.reasons
    unknown = Fake(assess=(0, '', '%s: accepted\nsource=Developer ID\n' % APP)).run().evidence
    d = preflight(request_with(dict(unknown, subject_sha256=DMG_SHA)))
    assert d.verdict == 'reject' and d.reasons == ('notarization-not-accepted',), 'unknown notarization was treated as acceptance: %r' % (d.reasons,)


def t_pure():
    tree = ast.parse(IMPL.read_text())
    banned = {'open', 'exec', 'eval', 'compile', '__import__', 'input', 'print', 'breakpoint', 'getattr', 'setattr', 'globals', 'locals', 'vars'}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(a.name in ('collections', 're') for a in node.names), 'imports %s' % [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            raise AssertionError('imports from %s' % node.module)
        elif isinstance(node, ast.Name):
            assert node.id not in banned, 'uses ' + node.id
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            raise AssertionError('uses global state')


def t_unsafe_paths():
    bad = ['DENBOX AI.app', './DENBOX AI.app', '/Volumes/Synthetic/../DENBOX AI.app', '/Volumes//DENBOX AI.app',
           '/Volumes/Synthetic/DENBOX AI.app/', '/Volumes/./DENBOX AI.app', '/Volumes/Synthetic/DENBOX AI.app\n',
           '/Volumes/Syn\nthetic/DENBOX AI.app', '/Volumes/Syn\x00thetic/DENBOX AI.app', '/Volumes/Syn\x7fthetic/X.app',
           '/Volumes/-rf/DENBOX AI.app', '/Volumes/Synthetic/--deep.app', '/Volumes/Synthetic/DENBOX AI.dmg',
           '/Volumes/Synthetic/DENBOX AI', '/.app/x', '', '/', '.app', '~/DENBOX AI.app', '/' + 'a' * 1100 + '.app',
           None, 7, b'/Volumes/Synthetic/DENBOX AI.app', ['/Volumes/Synthetic/DENBOX AI.app'], pathlib.PurePosixPath(APP)]
    for path in bad:
        f = Fake()
        r = f.run(path)
        assert r.status == 'rejected' and r.reasons == ('path-unsafe',), repr(path)[:50]
        assert f.calls == [] and f.probed == [] and r.commands == (), 'something ran for %r' % (path,)
    for path in (APP, '/Applications/DENBOX AI.app', '/private/tmp/staging 1/DENBOX AI.app'):
        assert adapter.safe_bundle_path(path), path


def t_no_commands_before_probe():
    for probe in (dict(PROBE, is_symlink=True), dict(PROBE, realpath='/private/elsewhere/DENBOX AI.app'), OSError('gone')):
        f = Fake(probe=probe)
        r = f.run()
        assert r.status == 'rejected' and f.calls == [], 'a tool ran on a path that failed the probe'


def t_every_timeout():
    for name in ('display', 'verify', 'version', 'identifier', 'assess'):
        r = Fake(**{name: TimeoutError()}).run()
        assert r.status == 'rejected' and r.reasons == ('tool-timeout',) and r.evidence is None, (name, r.reasons)
        r = Fake(**{name: FileNotFoundError(2, 'No such file')}).run()
        assert r.status == 'rejected' and r.reasons == ('tool-unavailable',), (name, r.reasons)
    r = Fake(display=[(0, '', DISPLAY), TimeoutError()]).run()
    assert r.reasons == ('tool-timeout',), 'timeout on the closing check'


def t_never_raises():
    class Weird:
        def __eq__(self, other):
            raise RuntimeError('boom')
    for runner in (None, 'codesign', lambda *a: Weird(), lambda *a: (Weird(), '', ''), lambda *a: (0, '', '') + ()):
        r = inspect_bundle(APP, runner, lambda p: dict(PROBE))
        assert r.status == 'rejected' and r.evidence is None
    for probe in (None, lambda p: None, lambda p: dict(PROBE, realpath=Weird()), lambda p: dict(PROBE, fingerprint=None)):
        r = inspect_bundle(APP, Fake().runner, probe)
        assert r.status == 'rejected' and r.evidence is None


case('Developer ID, notarized, accepted: complete findings, labelled synthetic', t_developer_id)
case('0.10.0 as built: ad hoc, no publisher, Gatekeeper rejected, notarization unknown', t_adhoc_010)
case('notarization is accepted only when the assessment says so; otherwise unknown or absent', t_notarization_states)
case('architecture is reported for thin and universal programs', t_universal)
case('a valid signature that is not Developer ID is reported as "other"', t_other_identity)
case('exactly six fixed read-only commands, same timeout, no shell, nothing that can modify', t_fixed_argv)
case('results never carry a trusted label and the module never names one', t_never_trusted)
case('app signature evidence is separate from the disk image digest', t_not_the_dmg)
case('mock inspection output can never lead to an installable verdict', t_mock_cannot_authorize)
case('module is pure: no process, file or dynamic-code capability', t_pure)
case('unsafe paths are refused before anything is probed or run', t_unsafe_paths)
case('nothing runs when the probe finds a link, another location or an error', t_no_commands_before_probe)
case('a timeout or missing tool at any step refuses the inspection', t_every_timeout)
case('hostile runner or probe values are refused, not raised', t_never_raises)

ADHOC_AUTH = ADHOC_DISPLAY.replace('Signature=adhoc\n', 'Signature=adhoc\nAuthority=%s\n' % LEAF)
REFUSALS = [
    ('strict validation fails', Fake(verify=(1, '', APP + ': a sealed resource is missing or invalid\n')), 'signature-invalid'),
    ('strict validation fails on an ad hoc app', adhoc(verify=(1, '', 'invalid signature')), 'signature-invalid'),
    ('not signed at all', Fake(display=(1, '', APP + ': code object is not signed at all\n')), 'signature-info-missing'),
    ('signature description empty', Fake(display=(0, '', '')), 'signature-info-missing'),
    ('no Identifier', Fake(display=shown('Identifier=local.denbox.ai\n', '')), 'signature-info-missing'),
    ('no CDHash', Fake(display=shown('CDHash=%s\n' % CDHASH, '')), 'signature-info-missing'),
    ('CDHash malformed', Fake(display=shown(CDHASH, 'xyz')), 'signature-info-missing'),
    ('no TeamIdentifier line', Fake(display=shown('TeamIdentifier=%s\n' % TEAM, '')), 'signature-info-missing'),
    ('no Authority and not ad hoc', Fake(display=shown('Authority=%s\nAuthority=Developer ID Certification Authority\nAuthority=Apple Root CA\n' % LEAF, '')), 'signature-info-missing'),
    ('neither ad hoc nor a signature size', Fake(display=shown('Signature size=9012\n', '')), 'signature-info-missing'),
    ('Format is a disk image', Fake(display=shown('app bundle with Mach-O thin (arm64)', 'disk image')), 'not-an-app-bundle'),
    ('Format is a bare program', Fake(display=shown('app bundle with Mach-O thin (arm64)', 'Mach-O thin (arm64)')), 'not-an-app-bundle'),
    ('thin program listing two architectures', Fake(display=shown('thin (arm64)', 'thin (x86_64 arm64)')), 'signature-info-conflict'),
    ('two TeamIdentifier lines', Fake(display=shown('Runtime Version=15.0.0\n', 'TeamIdentifier=OTHERTEAM1\n')), 'signature-info-conflict'),
    ('two Identifier lines', Fake(display=shown('Format=', 'Identifier=com.example.other\nFormat=')), 'signature-info-conflict'),
    ('description is of another bundle', Fake(display=shown(APP + '/Contents', '/Applications/Other.app/Contents')), 'signature-info-conflict'),
    ('ad hoc yet with a certificate chain', adhoc(display=(0, '', ADHOC_AUTH)), 'signature-info-conflict'),
    ('ad hoc yet with a Team ID', adhoc(display=shown('TeamIdentifier=not set', 'TeamIdentifier=' + TEAM, ADHOC_DISPLAY)), 'signature-info-conflict'),
    ('Developer ID certificate and a different Team ID', Fake(display=shown('TeamIdentifier=' + TEAM, 'TeamIdentifier=OTHERTEAM1')), 'signature-info-conflict'),
    ('Developer ID certificate and no Team ID', Fake(display=shown('TeamIdentifier=' + TEAM, 'TeamIdentifier=not set')), 'signature-info-conflict'),
    ('Developer ID leaf under an unexpected chain', Fake(display=shown('Authority=Apple Root CA\n', 'Authority=Homemade Root\n')), 'signature-info-conflict'),
    ('Info.plist not bound', Fake(display=shown('Info.plist entries=24', 'Info.plist=not bound')), 'bundle-version-unsealed'),
    ('no sealed resources', Fake(display=shown('Sealed Resources version=2 rules=13 files=412', 'Sealed Resources=none')), 'bundle-version-unsealed'),
    ('old resource seal (version 1)', Fake(display=shown('Sealed Resources version=2 ', 'Sealed Resources version=1 ')), 'bundle-version-unsealed'),
    ('version key absent', Fake(version=(1, '', 'Could not extract value')), 'bundle-version-missing'),
    ('version empty', Fake(version=(0, '\n', '')), 'bundle-version-missing'),
    ('version is the build template text', Fake(version=(0, 'VERSION\n', '')), 'bundle-version-invalid'),
    ('version has two parts', Fake(version=(0, '0.10\n', '')), 'bundle-version-invalid'),
    ('version has two lines', Fake(version=(0, '0.10.0\n0.9.9\n', '')), 'bundle-version-invalid'),
    ('identifier differs between signature and Info.plist', Fake(identifier=(0, 'com.example.other\n', '')), 'identity-conflict'),
    ('identifier unreadable', Fake(identifier=(1, '', 'error')), 'bundle-version-missing'),
    ('assessment says nothing recognizable', Fake(assess=(0, '', 'assessments disabled\n')), 'assessment-unreadable'),
    ('assessment empty', Fake(assess=(0, '', '')), 'assessment-unreadable'),
    ('assessment is about another path', Fake(assess=(0, '', '/Applications/Other.app: accepted\nsource=Notarized Developer ID\n')), 'assessment-unreadable'),
    ('accepted with a failing exit code', Fake(assess=(3, '', ACCEPTED[2])), 'assessment-conflict'),
    ('rejected with a zero exit code', Fake(assess=(0, '', '%s: rejected\n' % APP)), 'assessment-conflict'),
    ('ad hoc app reported as accepted', adhoc(assess=(0, '', '%s: accepted\n' % APP)), 'assessment-conflict'),
    ('ad hoc app reported as notarized', adhoc(assess=(3, '', '%s: rejected\nsource=Notarized Developer ID\n' % APP)), 'assessment-conflict'),
    ('notarized verdict while rejected', Fake(assess=(3, '', '%s: rejected\nsource=Notarized Developer ID\n' % APP)), 'assessment-conflict'),
    ('assessment names another signer', Fake(assess=(0, '', '%s: accepted\nsource=Notarized Developer ID\norigin=Developer ID Application: Other (OTHERTEAM1)\n' % APP)), 'assessment-conflict'),
    ('two source lines', Fake(assess=(0, '', '%s: accepted\nsource=Notarized Developer ID\nsource=Developer ID\n' % APP)), 'assessment-conflict'),
    ('cdhash differs at the closing check', Fake(display=[(0, '', DISPLAY), shown(CDHASH, 'f' * 40)]), 'changed-during-inspection'),
    ('signer differs at the closing check', Fake(display=[(0, '', DISPLAY), (0, '', ADHOC_DISPLAY)]), 'changed-during-inspection'),
    ('files changed during inspection', Fake(probe=[dict(PROBE), dict(PROBE, fingerprint='inode 42 mtime 2 size 9')]), 'changed-during-inspection'),
    ('replaced by a link during inspection', Fake(probe=[dict(PROBE), dict(PROBE, is_symlink=True)]), 'path-not-plain-bundle'),
    ('path is a link', Fake(probe=dict(PROBE, is_symlink=True)), 'path-not-plain-bundle'),
    ('path is reached through a link', Fake(probe=dict(PROBE, realpath='/private/elsewhere/DENBOX AI.app')), 'path-not-plain-bundle'),
    ('path is a file', Fake(probe=dict(PROBE, is_dir=False)), 'path-not-plain-bundle'),
    ('path cannot be examined', Fake(probe=PermissionError(13, 'denied')), 'path-unreadable'),
    ('probe gives no fingerprint', Fake(probe=dict(PROBE, fingerprint='')), 'path-unreadable'),
    ('tool answers with bytes', Fake(verify=(0, b'', b'')), 'tool-output-unreadable'),
    ('tool answers with a non-integer exit code', Fake(verify=('0', '', '')), 'tool-output-unreadable'),
    ('tool answers with true as exit code', Fake(assess=(True, '', ACCEPTED[2])), 'tool-output-unreadable'),
    ('tool answer is oversized', Fake(display=(0, '', DISPLAY + 'x' * 70000)), 'tool-output-unreadable'),
    ('tool answer has the wrong shape', Fake(version='0.10.0'), 'tool-output-unreadable'),
]
for name, fake, code in REFUSALS:
    case('refuse: %s [%s]' % (name, code), refuses(fake, code))

failed = [r for r in results if not r[0]]
for ok, name, why in results:
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '\n       ' + why))
print('\n%s: %d passed, %d failed, %d total' % (IMPL.name, len(results) - len(failed), len(failed), len(results)))
sys.exit(1 if failed else 0)
