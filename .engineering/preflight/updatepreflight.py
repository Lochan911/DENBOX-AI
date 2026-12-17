"""Stable-update preflight for DENBOX AI (UPD-01, revised in UPD-02; Phase 16).

    decision = preflight(request)

A pure decision function. It reads nothing, writes nothing, runs nothing and fetches
nothing; it only looks at the dictionary it is given and returns a Decision. It never
installs. An installer may run only when `decision.may_install is True`, and must install
exactly the artifact named in `decision.approved`.

A matching checksum is one condition among many and never sufficient. The default answer
is reject: every check must be positively satisfied, anything missing, unknown, of the
wrong type or unexpected counts against the update, and any internal error is a rejection.

Trust boundary. This module verifies no signature, hash or notarization itself. It is
handed the results of those checks:

  policy     trusted   compiled into the running app: channel, bundle id, pinned Team ID, host arch
  installed  trusted   version read from the running bundle's Info.plist
  metadata   UNTRUSTED claims about the update, plus a statement from a trusted verifier that
                       the claims were authenticated (and by what)
  download   observed  what the downloader measured about the bytes on disk
  signature  observed  what macOS said about those same bytes (codesign / Gatekeeper / notarization),
                       including the signed app's own CFBundleShortVersionString as `bundle_version`
  cancelled  trusted   whether the person cancelled

Each observed section carries `origin`: 'trusted-adapter' when produced by the app's own
adapter from real OS answers, 'synthetic' for fixtures and simulations. If any section is
synthetic the best possible verdict is 'pass-synthetic' with may_install False, so a
simulated signature can never be reported as validating a real package.

The origin label is an assertion by whoever built the request. It is never proof that
macOS was asked, and this module cannot tell an honest label from a false one. A 'pass'
therefore means "the asserted evidence is consistent and complete", nothing more; the
guarantee that 'trusted-adapter' evidence really came from the OS has to be provided and
reviewed in the adapter. No check is relaxed for either label.

The version an update claims is not taken on trust from the metadata alone: the signed
app inside the package must itself report exactly that version (`signature.bundle_version`),
so an authentic description cannot be paired with a different, older or newer signed app.
"""
import collections, hmac, re

SCHEMA = 2
SUPPORTED_ARCH = ('arm64',)
MAX_SIZE = 64 * 1024 ** 3
TRUSTED, SYNTHETIC = 'trusted-adapter', 'synthetic'

REASONS = {
    'request-malformed': 'The update request was not in the expected form.',
    'policy-invalid': 'This app has no valid update policy (channel, app identity, publisher or Mac type).',
    'installed-version-invalid': 'The installed version could not be read.',
    'cancelled': 'The update was cancelled.',
    'metadata-missing': 'There is no update description.',
    'metadata-unauthenticated': 'The update description was not confirmed as coming from the publisher.',
    'metadata-malformed': 'The update description is incomplete or malformed.',
    'channel-not-stable': 'The update is not a stable release.',
    'version-invalid': 'The update has no valid stable version number.',
    'version-not-newer': 'The update is the same version as the installed one.',
    'version-rollback': 'The update is older than the installed version.',
    'bundle-mismatch': 'The update description is for a different app.',
    'publisher-mismatch': 'The update names or is signed by a different publisher.',
    'publisher-missing': 'The update carries no publisher identity.',
    'architecture-mismatch': 'The update is described as built for a different kind of Mac.',
    'download-missing': 'There is no record of the download.',
    'download-cancelled': 'The download was cancelled.',
    'download-incomplete': 'The download is incomplete.',
    'size-mismatch': 'The download is larger than the publisher announced.',
    'digest-invalid': 'A checksum is missing or malformed.',
    'digest-mismatch': 'The download does not match the checksum the publisher announced.',
    'verification-unavailable': 'macOS signature verification was not available, so nothing was verified.',
    'signature-invalid': 'macOS reports that the signature is not valid.',
    'signature-adhoc': 'The update is ad hoc signed, which identifies no publisher.',
    'signature-not-developer-id': 'The update is not signed with a Developer ID.',
    'signature-bundle-mismatch': 'The signature is for a different app.',
    'signature-version-missing': 'The version of the signed app inside the update was not reported.',
    'signature-version-invalid': 'The signed app inside the update has no valid stable version number.',
    'signature-version-mismatch': 'The signed app inside the update is not the version the publisher announced.',
    'signature-subject-mismatch': 'The signature check was not made on the downloaded file.',
    'signature-architecture-mismatch': 'The program inside the update is not built for this kind of Mac.',
    'notarization-not-accepted': 'Apple notarization was not confirmed.',
    'gatekeeper-rejected': 'Gatekeeper did not accept the update.',
    'evidence-origin-unknown': 'Part of the evidence does not say where it came from.',
    'internal-error': 'The check itself failed, so the update was not allowed.',
}

Decision = collections.namedtuple('Decision', 'verdict may_install simulated reasons approved schema')
# verdict      'reject' | 'pass-synthetic' | 'pass'
# may_install  True only for 'pass'
# simulated    True when any evidence was synthetic
# reasons      tuple of codes from REASONS, in check order, empty unless rejected
# approved     {'version','sha256','size'} for a pass, else None

_VERSION = re.compile(r'(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})', re.ASCII)
_SHA256 = re.compile(r'[0-9a-f]{64}', re.ASCII)
_TEAM = re.compile(r'[A-Z0-9]{10}', re.ASCII)
_BUNDLE = re.compile(r'[A-Za-z0-9][A-Za-z0-9.-]{0,154}', re.ASCII)


def _text(value, pattern):
    """The value if it is a plain str fully matching the pattern, else None."""
    return value if type(value) is str and pattern.fullmatch(value) else None


def _version(value):
    """(major, minor, patch) for a strict stable version such as '0.10.0', else None."""
    m = _VERSION.fullmatch(value) if type(value) is str else None
    return tuple(int(part) for part in m.groups()) if m else None


def _same(a, b):
    """True only when both are non-empty strs and equal. None never equals None here."""
    return type(a) is str and type(b) is str and a != '' and hmac.compare_digest(a.encode('utf-8'), b.encode('utf-8'))


def _section(request, key):
    value = request.get(key)
    return value if type(value) is dict else None


def _reject(reasons):
    seen = []
    for code in reasons:
        if code not in seen:
            seen.append(code if code in REASONS else 'internal-error')
    return Decision('reject', False, False, tuple(seen) or ('internal-error',), None, SCHEMA)


def preflight(request):
    """Decide whether a downloaded stable update may be handed to an installer. Never raises."""
    try:
        return _evaluate(request)
    except Exception:
        return _reject(['internal-error'])


def _evaluate(request):
    if type(request) is not dict:
        return _reject(['request-malformed'])
    why = []

    # Trusted inputs: the app's own policy and installed version.
    policy = _section(request, 'policy') or {}
    bundle = _text(policy.get('bundle_id'), _BUNDLE)
    team = _text(policy.get('team_id'), _TEAM)
    host = policy.get('host_arch') if policy.get('host_arch') in SUPPORTED_ARCH else None
    if policy.get('channel') != 'stable' or not (bundle and team and host):
        why.append('policy-invalid')
    installed = _version((_section(request, 'installed') or {}).get('version'))
    if installed is None:
        why.append('installed-version-invalid')
    if request.get('cancelled') is True:
        why.append('cancelled')
    elif request.get('cancelled') is not False:
        why.append('request-malformed')
    origins = []

    # Untrusted claims, usable only because a trusted verifier authenticated them.
    metadata = _section(request, 'metadata')
    version = size = digest = None
    if metadata is None:
        why.append('metadata-missing')
    else:
        origins.append(metadata.get('origin'))
        verifier = metadata.get('verifier')
        if metadata.get('authenticated') is not True or type(verifier) is not str or not verifier.strip():
            why.append('metadata-unauthenticated')
        claims = metadata.get('claims')
        if type(claims) is not dict:
            why.append('metadata-malformed')
            claims = {}
        if claims.get('channel') != 'stable':
            why.append('channel-not-stable')
        version = _version(claims.get('version'))
        if version is None:
            why.append('version-invalid')
        elif installed is not None and version == installed:
            why.append('version-not-newer')
        elif installed is not None and version < installed:
            why.append('version-rollback')
        if not _same(claims.get('bundle_id'), bundle):
            why.append('bundle-mismatch')
        if not _same(claims.get('team_id'), team):
            why.append('publisher-mismatch')
        if not _same(claims.get('arch'), host):
            why.append('architecture-mismatch')
        size = claims.get('size')
        if type(size) is not int or not 0 < size <= MAX_SIZE:
            why.append('metadata-malformed')
            size = None
        digest = _text(claims.get('sha256'), _SHA256)
        if digest is None:
            why.append('digest-invalid')

    # What the downloader measured.
    download = _section(request, 'download')
    measured = None
    if download is None:
        why.append('download-missing')
    else:
        origins.append(download.get('origin'))
        state, received = download.get('state'), download.get('bytes_received')
        if state == 'cancelled':
            why.append('download-cancelled')
        elif state != 'complete':
            why.append('download-incomplete')
        if type(received) is not int or size is None or received < size:
            why.append('download-incomplete')
        elif received > size:
            why.append('size-mismatch')
        measured = _text(download.get('sha256'), _SHA256)
        if measured is None:
            why.append('digest-invalid')
        elif digest is not None and not _same(measured, digest):
            why.append('digest-mismatch')

    # What macOS said about those bytes. Absent or unavailable means unverified, which is a rejection.
    signature = _section(request, 'signature')
    if signature is None or signature.get('available') is not True:
        why.append('verification-unavailable')
        if signature is not None:
            origins.append(signature.get('origin'))
    else:
        origins.append(signature.get('origin'))
        if signature.get('valid') is not True:
            why.append('signature-invalid')
        if signature.get('kind') == 'adhoc':
            why.append('signature-adhoc')
        elif signature.get('kind') != 'developer-id':
            why.append('signature-not-developer-id')
        signer = _text(signature.get('team_id'), _TEAM)
        if signer is None:
            why.append('publisher-missing')
        elif not _same(signer, team):
            why.append('publisher-mismatch')
        if not _same(signature.get('bundle_id'), bundle):
            why.append('signature-bundle-mismatch')
        if not _same(signature.get('subject_sha256'), measured):
            why.append('signature-subject-mismatch')
        observed = signature.get('bundle_version')
        if observed is None:
            why.append('signature-version-missing')
        elif _version(observed) is None:
            why.append('signature-version-invalid')
        elif version is not None and _version(observed) != version:
            why.append('signature-version-mismatch')
        archs = signature.get('architectures')
        if type(archs) not in (list, tuple) or not any(_same(a, host) for a in archs):
            why.append('signature-architecture-mismatch')
        if signature.get('notarization') != 'accepted':
            why.append('notarization-not-accepted')
        if signature.get('gatekeeper') != 'accepted':
            why.append('gatekeeper-rejected')

    if any(o not in (TRUSTED, SYNTHETIC) for o in origins):
        why.append('evidence-origin-unknown')
    if why or len(origins) != 3 or version is None or size is None or digest is None:
        return _reject(why)
    approved = {'version': '%d.%d.%d' % version, 'sha256': digest, 'size': size}
    if all(o == TRUSTED for o in origins):
        return Decision('pass', True, False, (), approved, SCHEMA)
    return Decision('pass-synthetic', False, True, (), approved, SCHEMA)
