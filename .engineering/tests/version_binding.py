"""Regression: authenticated release and observed signed bundle must agree."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from updatepreflight import preflight
team, app, digest = 'TESTTEAM01', 'local.denbox.ai', 'a'*64
identity=dict(bundle_id=app,team_id=team)
r=dict(policy=dict(**identity,channel='stable',host_arch='arm64'),installed=dict(version='0.9.9'),
       cancelled=False,
       metadata=dict(origin='synthetic',authenticated=True,verifier='fixture',
                     claims=dict(**identity,channel='stable',version='0.10.0',arch='arm64',size=42,sha256=digest)),
       download=dict(origin='synthetic', state='complete', bytes_received=42, sha256=digest),
       signature=dict(**identity,origin='synthetic',available=True,valid=True,subject_sha256=digest,
                      kind='developer-id',architectures=['arm64'],notarization='accepted',gatekeeper='accepted'))
failed=[]
for version,expected in [(None,'reject'),('0.9.8','reject'),('0.9.9','reject'),('0.11.0','reject'),('0.10.0','pass-synthetic')]:
    if version is not None: r['signature']['bundle_version']=version
    decision=preflight(r)
    print(version,decision.verdict,decision.may_install)
    if decision.verdict!=expected or decision.may_install: failed.append(version)
if failed:sys.exit(f'Observed bundle versions with incorrect verdicts: {failed}')
