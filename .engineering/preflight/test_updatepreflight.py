"""Focused synthetic tests for the UPD-01 stable-update preflight.

Run:  python3 -I test_updatepreflight.py                 (tests updatepreflight.py)
      python3 -I test_updatepreflight.py baseline_checksum_only.py   (RED run)

Everything here is synthetic: invented bytes, an invented Team ID, an invented install
folder inside a temporary directory. Nothing is downloaded, installed, launched or signed.
A passing test says the decision logic is right for the evidence it was handed. It says
nothing about any real package.
"""
import ast, copy, hashlib, importlib.util, pathlib, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
IMPL = HERE / (sys.argv[1] if len(sys.argv) > 1 else 'updatepreflight.py')
spec = importlib.util.spec_from_file_location('upd01_impl', IMPL)
impl = importlib.util.module_from_spec(spec)
sys.modules['upd01_impl'] = impl
spec.loader.exec_module(impl)
preflight = impl.preflight

PAYLOAD = b'synthetic DENBOX update payload 0.10.0 ' * 64      # stands in for a DMG; never executed
ALTERED = PAYLOAD[:-1] + b'!'                                  # same length, one byte changed
SHA = hashlib.sha256(PAYLOAD).hexdigest()
TEAM = 'SYNTH3T1C0'                                            # invented; not a real Apple Team ID
BUNDLE = 'local.denbox.ai'


def good(origin='synthetic', installed='0.9.9', version='0.10.0'):
    """A request in which every check is satisfied."""
    return {
        'policy': {'channel': 'stable', 'bundle_id': BUNDLE, 'team_id': TEAM, 'host_arch': 'arm64'},
        'installed': {'version': installed},
        'cancelled': False,
        'metadata': {'origin': origin, 'authenticated': True, 'verifier': 'synthetic-fixture',
                     'claims': {'channel': 'stable', 'version': version, 'bundle_id': BUNDLE, 'team_id': TEAM,
                                'arch': 'arm64', 'size': len(PAYLOAD), 'sha256': SHA}},
        'download': {'origin': origin, 'state': 'complete', 'bytes_received': len(PAYLOAD), 'sha256': SHA},
        'signature': {'origin': origin, 'available': True, 'subject_sha256': SHA, 'valid': True,
                      'kind': 'developer-id', 'team_id': TEAM, 'bundle_id': BUNDLE, 'bundle_version': version,
                      'architectures': ['arm64'],
                      'notarization': 'accepted', 'gatekeeper': 'accepted'},
    }


def change(path, value, **kw):
    r = good(**kw)
    node = r
    for key in path[:-1]:
        node = node[key]
    if value is DROP:
        del node[path[-1]]
    else:
        node[path[-1]] = value
    return r


DROP = object()


def adhoc_010():
    """The observed 0.10.0 situation: checksum validates, app is ad hoc signed, Gatekeeper rejects."""
    r = good()
    r['signature'].update(kind='adhoc', team_id=None, notarization='absent', gatekeeper='rejected')
    return r


def altered_bytes():
    r = good()
    r['download']['sha256'] = hashlib.sha256(ALTERED).hexdigest()
    r['signature']['subject_sha256'] = r['download']['sha256']
    return r


def partial():
    r = good()
    half = PAYLOAD[:len(PAYLOAD) // 2]
    r['download'].update(state='partial', bytes_received=len(half), sha256=hashlib.sha256(half).hexdigest())
    return r


# name, request, reason code that must be present
REJECTS = [
    ('0.10.0 as built: valid checksum, ad hoc signature, Gatekeeper rejection', adhoc_010(), 'signature-adhoc'),
    ('0.10.0 as built also reports the Gatekeeper rejection', adhoc_010(), 'gatekeeper-rejected'),
    ('0.10.0 as built also reports the missing publisher', adhoc_010(), 'publisher-missing'),
    ('rollback 0.10.0 -> 0.9.9', good(installed='0.10.0', version='0.9.9'), 'version-rollback'),
    ('same version 0.10.0 -> 0.10.0', good(installed='0.10.0', version='0.10.0'), 'version-not-newer'),
    ('rollback that a text comparison would allow, 0.10.0 -> 0.9.0', good(installed='0.10.0', version='0.9.0'), 'version-rollback'),
    ('version with two parts', change(['metadata', 'claims', 'version'], '0.10'), 'version-invalid'),
    ('pre-release version on the stable channel', change(['metadata', 'claims', 'version'], '1.0.0-beta.1'), 'version-invalid'),
    ('version with a leading zero', change(['metadata', 'claims', 'version'], '0.010.0'), 'version-invalid'),
    ('version with a trailing newline', change(['metadata', 'claims', 'version'], '0.10.0\n'), 'version-invalid'),
    ('version with non-ASCII digits', change(['metadata', 'claims', 'version'], '0.１０.0'), 'version-invalid'),
    ('version given as a number', change(['metadata', 'claims', 'version'], 0.10), 'version-invalid'),
    ('version missing', change(['metadata', 'claims', 'version'], DROP), 'version-invalid'),
    ('installed version unreadable ("0.9 development")', good(installed='0.9 development'), 'installed-version-invalid'),
    ('beta channel', change(['metadata', 'claims', 'channel'], 'beta'), 'channel-not-stable'),
    ('metadata says x86_64', change(['metadata', 'claims', 'arch'], 'x86_64'), 'architecture-mismatch'),
    ('binary is x86_64 only', change(['signature', 'architectures'], ['x86_64']), 'signature-architecture-mismatch'),
    ('altered bytes', altered_bytes(), 'digest-mismatch'),
    ('digest in upper case', change(['download', 'sha256'], SHA.upper()), 'digest-invalid'),
    ('digest truncated', change(['metadata', 'claims', 'sha256'], SHA[:40]), 'digest-invalid'),
    ('incomplete download', partial(), 'download-incomplete'),
    ('download marked complete but short', change(['download', 'bytes_received'], len(PAYLOAD) - 1), 'download-incomplete'),
    ('download longer than announced', change(['download', 'bytes_received'], len(PAYLOAD) + 1), 'size-mismatch'),
    ('size given as true', change(['metadata', 'claims', 'size'], True), 'metadata-malformed'),
    ('download evidence missing', change(['download'], DROP), 'download-missing'),
    ('download cancelled', change(['download', 'state'], 'cancelled'), 'download-cancelled'),
    ('cancelled by the person after a complete download', change(['cancelled'], True), 'cancelled'),
    ('cancel flag missing', change(['cancelled'], DROP), 'request-malformed'),
    ('metadata missing', change(['metadata'], DROP), 'metadata-missing'),
    ('metadata not authenticated', change(['metadata', 'authenticated'], False), 'metadata-unauthenticated'),
    ('metadata authentication unknown', change(['metadata', 'authenticated'], None), 'metadata-unauthenticated'),
    ('metadata authenticated given as text "true"', change(['metadata', 'authenticated'], 'true'), 'metadata-unauthenticated'),
    ('metadata names no verifier', change(['metadata', 'verifier'], ''), 'metadata-unauthenticated'),
    ('metadata names another publisher', change(['metadata', 'claims', 'team_id'], 'OTHERTEAM1'), 'publisher-mismatch'),
    ('metadata names another app', change(['metadata', 'claims', 'bundle_id'], 'com.example.other'), 'bundle-mismatch'),
    ('signature check missing', change(['signature'], DROP), 'verification-unavailable'),
    ('signature check unavailable', change(['signature', 'available'], False), 'verification-unavailable'),
    ('signature check availability unknown', change(['signature', 'available'], None), 'verification-unavailable'),
    ('signature invalid', change(['signature', 'valid'], False), 'signature-invalid'),
    ('signed, but not with a Developer ID', change(['signature', 'kind'], 'apple-development'), 'signature-not-developer-id'),
    ('signed by another publisher', change(['signature', 'team_id'], 'OTHERTEAM1'), 'publisher-mismatch'),
    ('publisher identity missing', change(['signature', 'team_id'], DROP), 'publisher-missing'),
    ('signature is for another app', change(['signature', 'bundle_id'], 'com.example.other'), 'signature-bundle-mismatch'),
    ('signature check was run on a different file', change(['signature', 'subject_sha256'], hashlib.sha256(ALTERED).hexdigest()), 'signature-subject-mismatch'),
    # UPD-02 regression: the signed app's own version must be observed and equal the authenticated claim.
    ('signed app version missing', change(['signature', 'bundle_version'], DROP), 'signature-version-missing'),
    ('signed app version is null', change(['signature', 'bundle_version'], None), 'signature-version-missing'),
    ('signed app is 0.9.8, older than installed, behind a 0.10.0 claim', change(['signature', 'bundle_version'], '0.9.8'), 'signature-version-mismatch'),
    ('signed app is 0.9.9, the installed version, behind a 0.10.0 claim', change(['signature', 'bundle_version'], '0.9.9'), 'signature-version-mismatch'),
    ('signed app is 0.11.0, newer than the 0.10.0 claim', change(['signature', 'bundle_version'], '0.11.0'), 'signature-version-mismatch'),
    ('signed app version has two parts', change(['signature', 'bundle_version'], '0.10'), 'signature-version-invalid'),
    ('signed app version has a leading zero', change(['signature', 'bundle_version'], '0.10.00'), 'signature-version-invalid'),
    ('signed app version has a trailing space', change(['signature', 'bundle_version'], '0.10.0 '), 'signature-version-invalid'),
    ('signed app version is a pre-release', change(['signature', 'bundle_version'], '0.10.0-rc1'), 'signature-version-invalid'),
    ('signed app version is empty', change(['signature', 'bundle_version'], ''), 'signature-version-invalid'),
    ('signed app version given as a number', change(['signature', 'bundle_version'], 0.10), 'signature-version-invalid'),
    ('signed app version given as a list', change(['signature', 'bundle_version'], [0, 10, 0]), 'signature-version-invalid'),
    ('claim is invalid while the signed app says 0.10.0', change(['metadata', 'claims', 'version'], 'latest'), 'version-invalid'),
    ('not notarized', change(['signature', 'notarization'], 'absent'), 'notarization-not-accepted'),
    ('Gatekeeper result unknown', change(['signature', 'gatekeeper'], None), 'gatekeeper-rejected'),
    ('pinned publisher missing from policy', change(['policy', 'team_id'], DROP), 'policy-invalid'),
    ('policy and package both lack a publisher', (lambda r: (r['policy'].pop('team_id'), r['signature'].pop('team_id'), r['metadata']['claims'].pop('team_id'), r)[-1])(good()), 'policy-invalid'),
    ('evidence of unknown origin', change(['signature', 'origin'], 'trust-me'), 'evidence-origin-unknown'),
    ('evidence origin missing', change(['download', 'origin'], DROP), 'evidence-origin-unknown'),
    ('request is not a dictionary', None, 'request-malformed'),
    ('request is a list', [good()], 'request-malformed'),
    ('section is a string', change(['signature'], 'valid'), 'verification-unavailable'),
]

results = []


def case(name, fn):
    try:
        fn()
        results.append((True, name, ''))
    except AssertionError as e:
        results.append((False, name, str(e) or 'assertion failed'))
    except Exception as e:                                      # a crash is a failure, never a skip
        results.append((False, name, '%s: %s' % (type(e).__name__, e)))


def expect_reject(request, code):
    def run():
        before = copy.deepcopy(request)
        d = preflight(request)
        assert request == before, 'the preflight changed its input'
        assert d.verdict == 'reject' and d.may_install is False, 'not rejected: verdict=%r may_install=%r' % (d.verdict, d.may_install)
        assert code in d.reasons, 'expected %r in %r' % (code, d.reasons)
        assert d.approved is None, 'a rejection names an approved artifact'
    return run


def t_upgrade_synthetic():
    d = preflight(good())
    assert d.reasons == (), d.reasons
    assert d.verdict == 'pass-synthetic', d.verdict
    assert d.may_install is False and d.simulated is True, 'synthetic evidence was allowed to authorize an install'
    assert d.approved == {'version': '0.10.0', 'sha256': SHA, 'size': len(PAYLOAD)}, d.approved


def t_version_everywhere():
    # UPD-02: the claim and the signed app must agree in every direction; only agreement passes, and only as simulated.
    for claim, signed, ok in (('0.10.0', '0.10.0', True), ('0.10.0', '0.10.1', False), ('0.10.1', '0.10.0', False),
                              ('1.0.0', '0.10.0', False), ('0.10.0', '1.0.0', False), ('0.11.0', '0.11.0', True)):
        r = good(version=claim)
        r['signature']['bundle_version'] = signed
        d = preflight(r)
        if ok:
            assert d.verdict == 'pass-synthetic' and d.may_install is False and d.approved['version'] == claim, (claim, signed, d.verdict, d.reasons)
        else:
            assert d.verdict == 'reject' and 'signature-version-mismatch' in d.reasons and d.approved is None, (claim, signed, d.verdict, d.reasons)
    r = good(origin='trusted-adapter')                           # the trusted label does not excuse the check
    del r['signature']['bundle_version']
    d = preflight(r)
    assert d.verdict == 'reject' and d.may_install is False and 'signature-version-missing' in d.reasons, (d.verdict, d.reasons)


def t_mixed_origin():
    for section in ('metadata', 'download', 'signature'):
        r = good(origin='trusted-adapter')
        r[section]['origin'] = 'synthetic'
        d = preflight(r)
        assert d.verdict == 'pass-synthetic' and d.may_install is False and d.simulated is True, (section, d.verdict, d.may_install)


def t_trusted_label():
    # Covers the one code path that can return may_install=True. The label 'trusted-adapter'
    # is asserted by this fixture, not earned: no OS check ran. See HANDOFF.md, trust boundary.
    d = preflight(good(origin='trusted-adapter'))
    assert d.verdict == 'pass' and d.may_install is True and d.simulated is False and d.reasons == (), (d.verdict, d.reasons)


def t_more_upgrades():
    for a, b in (('0.9.9', '0.10.0'), ('0.10.0', '0.10.1'), ('0.10.9', '0.11.0'), ('0.99.99', '1.0.0'), ('9.0.0', '10.0.0')):
        d = preflight(good(installed=a, version=b))
        assert d.verdict == 'pass-synthetic' and d.reasons == (), (a, b, d.verdict, d.reasons)


def t_universal_binary():
    d = preflight(change(['signature', 'architectures'], ['x86_64', 'arm64']))
    assert d.verdict == 'pass-synthetic', (d.verdict, d.reasons)


def t_all_reasons_reported():
    r = adhoc_010()
    r['metadata']['claims']['version'] = '0.9.0'
    r['cancelled'] = True
    d = preflight(r)
    for code in ('signature-adhoc', 'gatekeeper-rejected', 'publisher-missing', 'notarization-not-accepted', 'version-rollback', 'cancelled'):
        assert code in d.reasons, 'missing %r in %r' % (code, d.reasons)
    assert len(set(d.reasons)) == len(d.reasons), 'duplicate reasons'
    assert all(code in impl.REASONS for code in d.reasons), 'a reason has no plain-language text'


def t_hostile_values():
    class Bomb(dict):
        def get(self, *a):
            raise RuntimeError('boom')
    for bad in (Bomb(good()), {'policy': Bomb()}, {1: 2}, 'x', 0, object()):
        d = preflight(bad)
        assert d.verdict == 'reject' and d.may_install is False, repr(bad)[:40]
    r = good()
    r['metadata']['claims']['size'] = 10 ** 30
    assert preflight(r).verdict == 'reject'


def t_install_untouched():
    """No rejected input reaches the installer, and the install folder is byte-identical afterwards."""
    with tempfile.TemporaryDirectory() as d:
        app = pathlib.Path(d) / 'DENBOX AI.app' / 'Contents'
        (app / 'Resources').mkdir(parents=True)
        (app / 'Info.plist').write_text('synthetic 0.9.9')
        (app / 'Resources' / 'release.py').write_text('synthetic program')
        snapshot = lambda: sorted((str(p.relative_to(d)), hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns) for p in pathlib.Path(d).rglob('*') if p.is_file())
        before, calls = snapshot(), []

        def installer(approved):                                 # stands in for Codex's installer
            calls.append(approved)
            (app / 'Info.plist').write_text('REPLACED')

        def gate(decision):                                      # the only way an installer may be reached
            if decision.may_install is True:
                installer(decision.approved)

        for name, request, code in REJECTS:
            gate(preflight(request))
        gate(preflight(good()))                                  # a synthetic pass must not install either
        assert calls == [], 'installer reached %d time(s)' % len(calls)
        assert snapshot() == before, 'the install folder changed'
        gate(preflight(good(origin='trusted-adapter')))          # proves the spy would have caught a call
        assert len(calls) == 1 and snapshot() != before, 'the spy installer is not wired up'


def t_pure():
    """The module cannot read, write, run or fetch anything: checked from its syntax tree."""
    tree = ast.parse(IMPL.read_text())
    allowed = {'collections', 'hmac', 're'}
    banned = {'open', 'exec', 'eval', 'compile', '__import__', 'input', 'print', 'breakpoint', 'getattr', 'setattr', 'globals', 'locals', 'vars'}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                assert a.name in allowed, 'imports ' + a.name
        elif isinstance(node, ast.ImportFrom):
            assert node.module in allowed, 'imports from %s' % node.module
        elif isinstance(node, ast.Name):
            assert node.id not in banned, 'uses ' + node.id
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            raise AssertionError('uses global state')


def t_deterministic():
    r = adhoc_010()
    a, b = preflight(r), preflight(copy.deepcopy(r))
    assert a == b and a.reasons == b.reasons


case('upgrade 0.9.9 -> 0.10.0 with synthetic evidence passes as simulated only, never installable', t_upgrade_synthetic)
case('signed app version must equal the authenticated version, in both directions and under either origin label', t_version_everywhere)
case('any synthetic section keeps the result simulated', t_mixed_origin)
case('all-trusted evidence is the only path to may_install (label asserted by fixture)', t_trusted_label)
case('numeric version ordering across 9 -> 10 boundaries', t_more_upgrades)
case('universal binary containing arm64 is accepted', t_universal_binary)
for name, request, code in REJECTS:
    case('reject: %s [%s]' % (name, code), expect_reject(request, code))
case('every failed check is reported, once, with plain-language text', t_all_reasons_reported)
case('hostile or oversized values are rejected, not raised', t_hostile_values)
case('rejected inputs never reach an installer; install folder byte-identical', t_install_untouched)
case('module is pure: allowed imports only, no I/O or dynamic code', t_pure)
case('same input, same decision', t_deterministic)

failed = [r for r in results if not r[0]]
for ok, name, why in results:
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '\n       ' + why))
print('\n%s: %d passed, %d failed, %d total' % (IMPL.name, len(results) - len(failed), len(failed), len(results)))
sys.exit(1 if failed else 0)
