"""Read-only macOS app bundle inspection adapter, PROTOTYPE (UPD-03, Phase 16).

    inspection = inspect_bundle(path, runner, probe)

Collects, for one .app bundle that is already on disk, what macOS says about it: strict
code signature validity, signing identity, architecture, the Gatekeeper policy assessment,
notarization as far as that assessment reveals it, and the bundle version from the sealed
Info.plist. It builds a fixed list of read-only commands and interprets their answers.

This module cannot start a process or open a file. Both powers are injected:

  runner(argv, timeout) -> (returncode, stdout, stderr)   run exactly this argv, no shell;
                                                           raise TimeoutError on timeout
  probe(path) -> {'realpath', 'is_dir', 'is_symlink', 'fingerprint'}
                                                           describe the path without changing it

In this prototype the only runner and probe that exist are fakes in the tests, fed
invented tool output. For that reason every result is labelled origin 'synthetic', a
constant: the module has no way to tell a real macOS answer from a mock, so it never
claims one. It makes no install decision at all; it only reports findings or refuses.

What is inspected is the app bundle, identified by its path and code directory hash
(cdhash). That is not the disk image. The result deliberately has no `subject_sha256`,
so it cannot stand in for a check of the downloaded file: tying this app to the DMG
whose digest was verified is a separate, unbuilt step.

Two outcomes:
  status 'inspected'  every command answered, the answers agree, nothing changed meanwhile.
                      The findings may still be bad news (ad hoc, Gatekeeper rejected).
  status 'rejected'   something was missing, unreadable, conflicting, unsafe, timed out or
                      changed. No findings are returned.
"""
import collections, re

SCHEMA = 1
ORIGIN = 'synthetic'
TIMEOUT_SECONDS = 30
MAX_OUTPUT = 65536
MAX_PATH = 1024

# The complete set of commands this adapter may ask for. {bundle} and {plist} are replaced as
# whole argv elements; nothing is ever joined into a command line or passed through a shell.
COMMANDS = {
    'display': ('/usr/bin/codesign', '--display', '--verbose=4', '{bundle}'),
    'verify': ('/usr/bin/codesign', '--verify', '--deep', '--strict', '--verbose=2', '{bundle}'),
    'version': ('/usr/bin/plutil', '-extract', 'CFBundleShortVersionString', 'raw', '-o', '-', '{plist}'),
    'identifier': ('/usr/bin/plutil', '-extract', 'CFBundleIdentifier', 'raw', '-o', '-', '{plist}'),
    'assess': ('/usr/sbin/spctl', '--assess', '--type', 'execute', '--verbose=4', '{bundle}'),
}
ORDER = ('display', 'verify', 'version', 'identifier', 'assess', 'display')

REASONS = {
    'path-unsafe': 'The app location is not a plain, absolute path to an .app bundle.',
    'path-unreadable': 'The app location could not be examined.',
    'path-not-plain-bundle': 'The app location is a link, is reached through a link, or is not a folder.',
    'tool-unavailable': 'A macOS verification tool could not be run.',
    'tool-timeout': 'A macOS verification tool did not answer in time.',
    'tool-output-unreadable': 'A macOS verification tool gave an answer that could not be read.',
    'signature-info-missing': 'The signature description lacks a required field.',
    'signature-info-conflict': 'The signature description contradicts itself or describes another app.',
    'not-an-app-bundle': 'macOS does not describe this as an app bundle with a recognizable program.',
    'signature-invalid': 'Strict signature validation failed.',
    'bundle-version-unsealed': 'The Info.plist is not covered by the signature, so its version proves nothing.',
    'bundle-version-missing': 'The app version could not be read from its Info.plist.',
    'bundle-version-invalid': 'The app has no valid stable version number.',
    'identity-conflict': 'The app identifier in the signature and in the Info.plist differ.',
    'assessment-unreadable': 'The Gatekeeper assessment gave no recognizable verdict.',
    'assessment-conflict': 'The Gatekeeper assessment contradicts itself or the signature.',
    'changed-during-inspection': 'The app changed while it was being inspected.',
    'internal-error': 'The inspection itself failed.',
}

Inspection = collections.namedtuple('Inspection', 'status reasons evidence commands schema')
# status    'inspected' | 'rejected'
# reasons   tuple of codes from REASONS; empty when inspected
# evidence  findings dict when inspected, else None
# commands  the argv tuples handed to the runner, in order

_VERSION = re.compile(r'(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})', re.ASCII)
_TEAM = re.compile(r'[A-Z0-9]{10}', re.ASCII)
_BUNDLE = re.compile(r'[A-Za-z0-9][A-Za-z0-9.-]{0,154}', re.ASCII)
_CDHASH = re.compile(r'[0-9a-f]{40}', re.ASCII)
_FORMAT = re.compile(r'app bundle with Mach-O (thin|universal) \(([a-z0-9_]+(?: [a-z0-9_]+)*)\)', re.ASCII)
_DEVELOPER_ID = re.compile(r'Developer ID Application: .{1,200} \(([A-Z0-9]{10})\)', re.ASCII)
_DEVELOPER_ID_CHAIN = ('Developer ID Certification Authority', 'Apple Root CA')


class _Refuse(Exception):
    pass


def safe_bundle_path(path):
    """True for a normalized absolute path to something named *.app, with nothing a tool could misread."""
    if type(path) is not str or not 0 < len(path) <= MAX_PATH or not path.startswith('/') or not path.endswith('.app'):
        return False
    if any(ord(c) < 32 or ord(c) == 127 for c in path):
        return False
    parts = path.split('/')[1:]
    return all(p not in ('', '.', '..') and not p.startswith('-') for p in parts)


def _probe(probe, path):
    try:
        seen = probe(path)
    except Exception:
        raise _Refuse('path-unreadable')
    if type(seen) is not dict or type(seen.get('fingerprint')) is not str or not seen['fingerprint']:
        raise _Refuse('path-unreadable')
    if seen.get('realpath') != path or seen.get('is_dir') is not True or seen.get('is_symlink') is not False:
        raise _Refuse('path-not-plain-bundle')
    return seen['fingerprint']


def _run(runner, name, path, log):
    argv = tuple(path if a == '{bundle}' else path + '/Contents/Info.plist' if a == '{plist}' else a for a in COMMANDS[name])
    log.append(argv)
    try:
        answer = runner(argv, TIMEOUT_SECONDS)
    except TimeoutError:
        raise _Refuse('tool-timeout')
    except Exception:
        raise _Refuse('tool-unavailable')
    if type(answer) is not tuple or len(answer) != 3:
        raise _Refuse('tool-output-unreadable')
    code, out, err = answer
    if type(code) is not int or type(out) is not str or type(err) is not str or len(out) > MAX_OUTPUT or len(err) > MAX_OUTPUT:
        raise _Refuse('tool-output-unreadable')
    return code, out, err


def _display(runner, path, log):
    """Parse `codesign --display`. Every field must be present once; Authority may repeat (the chain)."""
    code, out, err = _run(runner, 'display', path, log)
    if code != 0:
        raise _Refuse('signature-info-missing')
    fields, chain = {}, []
    for line in err.split('\n'):
        key, eq, value = line.partition('=')
        if not eq:
            continue
        if key == 'Authority':
            chain.append(value)
        elif key in fields:
            raise _Refuse('signature-info-conflict')
        else:
            fields[key] = value
    for key in ('Executable', 'Identifier', 'Format', 'CDHash', 'TeamIdentifier'):
        if not fields.get(key):
            raise _Refuse('signature-info-missing')
    executable = fields['Executable']
    prefix = path + '/Contents/MacOS/'
    if not executable.startswith(prefix) or '/' in executable[len(prefix):] or len(executable) == len(prefix):
        raise _Refuse('signature-info-conflict')
    if not _CDHASH.fullmatch(fields['CDHash']) or not _BUNDLE.fullmatch(fields['Identifier']):
        raise _Refuse('signature-info-missing')
    shape = _FORMAT.fullmatch(fields['Format'])
    if not shape:
        raise _Refuse('not-an-app-bundle')
    archs = tuple(shape.group(2).split(' '))
    if len(set(archs)) != len(archs) or (shape.group(1) == 'thin') != (len(archs) == 1):
        raise _Refuse('signature-info-conflict')

    team = fields['TeamIdentifier']
    if fields.get('Signature') == 'adhoc':
        if chain or team != 'not set':
            raise _Refuse('signature-info-conflict')
        kind, team = 'adhoc', None
    else:
        if 'Signature' in fields or 'Signature size' not in fields or not chain:
            raise _Refuse('signature-info-missing')
        leaf = _DEVELOPER_ID.fullmatch(chain[0])
        if leaf and tuple(chain[1:]) == _DEVELOPER_ID_CHAIN:
            if team != leaf.group(1):
                raise _Refuse('signature-info-conflict')
            kind = 'developer-id'
        elif chain[0].startswith('Developer ID Application') or team == 'not set':
            raise _Refuse('signature-info-conflict')
        elif _TEAM.fullmatch(team):
            kind = 'other'
        else:
            raise _Refuse('signature-info-missing')

    # The version is only worth reporting if the signature covers Info.plist and the resources.
    sealed = fields.get('Info.plist entries', '').isdigit() and 'Info.plist' not in fields \
        and fields.get('Sealed Resources version', '').startswith('2 ') and 'Sealed Resources' not in fields
    return {'identifier': fields['Identifier'], 'cdhash': fields['CDHash'], 'architectures': archs, 'kind': kind,
            'team': team, 'leaf': chain[0] if chain else None, 'sealed': sealed}


def _plist_value(runner, name, path, log):
    code, out, err = _run(runner, name, path, log)
    value = out[:-1] if out.endswith('\n') else out
    if code != 0 or not value:
        raise _Refuse('bundle-version-missing')
    return value


def _assess(runner, path, log, sig):
    """Gatekeeper verdict, and notarization only as far as that verdict states it."""
    code, out, err = _run(runner, 'assess', path, log)
    lines = err.split('\n')
    verdict = {path + ': accepted': 'accepted', path + ': rejected': 'rejected'}.get(lines[0])
    if verdict is None:
        raise _Refuse('assessment-unreadable')
    extra = {}
    for line in lines[1:]:
        if not line:
            continue
        if line.rstrip().endswith((': accepted', ': rejected')):
            raise _Refuse('assessment-conflict')
        key, eq, value = line.partition('=')
        if not eq or not key:
            raise _Refuse('assessment-unreadable')
        if key in extra:
            raise _Refuse('assessment-conflict')
        extra[key] = value
    if (verdict == 'accepted') != (code == 0):
        raise _Refuse('assessment-conflict')
    if verdict == 'accepted' and sig['kind'] == 'adhoc':
        raise _Refuse('assessment-conflict')
    if 'origin' in extra and extra['origin'] != sig['leaf']:
        raise _Refuse('assessment-conflict')
    source = extra.get('source')
    if source == 'Notarized Developer ID':
        if verdict != 'accepted' or sig['kind'] != 'developer-id':
            raise _Refuse('assessment-conflict')
        notarization = 'accepted'
    elif source == 'Unnotarized Developer ID':
        if verdict != 'rejected' or sig['kind'] != 'developer-id':
            raise _Refuse('assessment-conflict')
        notarization = 'absent'
    else:
        notarization = 'unknown'          # accepted for another reason, or rejected without saying why
    return verdict, notarization


def _refused(code, log):
    return Inspection('rejected', (code if code in REASONS else 'internal-error',), None, tuple(log), SCHEMA)


def inspect_bundle(path, runner, probe):
    """Inspect one app bundle through the injected runner and probe. Never raises, never decides to install."""
    log = []
    try:
        if not safe_bundle_path(path):
            return _refused('path-unsafe', log)
        before = _probe(probe, path)
        sig = _display(runner, path, log)
        code, out, err = _run(runner, 'verify', path, log)
        if code != 0:
            raise _Refuse('signature-invalid')
        if not sig['sealed']:
            raise _Refuse('bundle-version-unsealed')
        version = _plist_value(runner, 'version', path, log)
        if not _VERSION.fullmatch(version):
            raise _Refuse('bundle-version-invalid')
        if _plist_value(runner, 'identifier', path, log) != sig['identifier']:
            raise _Refuse('identity-conflict')
        gatekeeper, notarization = _assess(runner, path, log, sig)
        if _display(runner, path, log) != sig or _probe(probe, path) != before:
            raise _Refuse('changed-during-inspection')
        evidence = {
            'origin': ORIGIN,
            'subject': {'kind': 'app-bundle', 'path': path, 'cdhash': sig['cdhash']},
            'available': True, 'valid': True, 'kind': sig['kind'], 'team_id': sig['team'],
            'bundle_id': sig['identifier'], 'bundle_version': version, 'architectures': list(sig['architectures']),
            'notarization': notarization, 'gatekeeper': gatekeeper,
        }
        return Inspection('inspected', (), evidence, tuple(log), SCHEMA)
    except _Refuse as refusal:
        return _refused(str(refusal), log)
    except Exception:
        return _refused('internal-error', log)
