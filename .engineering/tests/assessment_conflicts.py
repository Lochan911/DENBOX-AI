"""Synthetic conflicting Gatekeeper verdicts. Pass a reviewed adapter directory."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from bundleinspect import inspect_bundle, COMMANDS
app='/Volumes/Fixture/A.app'
leaf='Developer ID Application: Sample (TESTTEAM01)'
display=f"""Executable={app}/Contents/MacOS/A
Identifier=local.denbox.ai
Format=app bundle with Mach-O thin (arm64)
CDHash={'a'*40}
Signature size=1234
Authority={leaf}
Authority=Developer ID Certification Authority
Authority=Apple Root CA
Info.plist entries=12
TeamIdentifier=TESTTEAM01
Sealed Resources version=2 rules=13 files=1
"""
def run(report):
    answers={'display':(0,'',display),'verify':(0,'',''),'version':(0,'0.10.0',''),
             'identifier':(0,'local.denbox.ai',''),'assess':(0,'',report)}
    def runner(argv,timeout):
        return next(answers[k] for k,v in COMMANDS.items() if v[:-1]==argv[:-1])
    return inspect_bundle(app,runner,lambda path:dict(realpath=path,is_dir=True,is_symlink=False,fingerprint='stable'))
good=f'{app}: accepted\nsource=Notarized Developer ID\norigin={leaf}\n'
assert run(good).status=='inspected'
failures=[]
for label,subject in [('two verdicts',app),('other subject','/Applications/Other.app')]:
    result=run(good+subject+': rejected\n')
    print(label,result.status,result.reasons)
    if result.status!='rejected' or result.evidence is not None:
        failures.append(label)
if failures: sys.exit('Unexpectedly inspected: '+', '.join(failures))
