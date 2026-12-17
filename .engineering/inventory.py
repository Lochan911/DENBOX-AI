"""Initialize only. Never overwrite subsequent verdicts."""
from pathlib import Path
import csv, json, re, hashlib, sys
src, dest = map(Path,sys.argv[1:])
lines=src.read_text().splitlines()
rows=[]; screens=[]; gates=[]; section=''
for i,line in enumerate(lines,1):
    s=line.strip()
    if not s: continue
    if s.startswith('#'): section=s.lstrip('# ')
    ui=re.fullmatch(r'### (UI-\d+) — (.*)',s)
    f=re.match(r'^\| ([A-Z0-9]+-\d+) \|',s)
    if 123<=i<=136 and s.startswith('|'):
        name,expected=map(str.strip,s.strip('|').split('|',1))
        gates.append(dict(gate=name,required=expected,verdict='FAILED' if name.startswith('Signing') else 'UNVERIFIED',evidence='package.log' if name.startswith('Signing') else ''))
    priority='untriaged';accept='Needs individual review';desc=s
    if ui:
        key,desc=ui.groups()
        desc+=' '+lines[i+1]
        accept=lines[i+3]
        for theme in ('light','dark'):
            seen=key in ('UI-005','UI-009','UI-010')
            screens.append(dict(id=key,theme=theme,state='initial' if seen else 'pending',component=ui[2],expected=desc,screenshot=theme+'.png' if seen else '',result='Observed in welcome dialog, functional coverage incomplete' if seen else 'UNVERIFIED'))
    elif f:
        key,priority,desc,accept=map(str.strip,s.strip('|').split('|',3))
    elif i>=1702 or s.startswith(('#','![','- [ ] UI-','|---')): continue
    else: key=f'SRC-{i:04d}'
    rows.append(dict(id=key,line=i,section=section,description=desc,priority=priority,dependencies='',owner='unassigned',implementation='',acceptance=accept,tests='',commit='',environment='',evidence='',verdict='UNVERIFIED',blocker='',date='',next_action='Map to behavior and independent test'))
assert len(screens)==306 and len(gates)==14
assert len([r for r in rows if not r['id'].startswith(('UI-','SRC-'))])==96
assert len(set(r['id'] for r in rows))==len(rows)
for name,data in [('REQUIREMENT_MATRIX',rows),('UI_AUDIT',screens)]:
    with (dest/(name+'.csv')).open('x',newline='') as out:
        w=csv.DictWriter(out,data[0]);w.writeheader();w.writerows(data)
for file,data in [('REQUIREMENT_MATRIX.json',rows),('RELEASE_GATES.json',gates)]:
    with (dest/file).open('x') as out: json.dump(data,out,ensure_ascii=False,indent=2)
print(hashlib.sha256(src.read_bytes()).hexdigest(),len(rows),len(screens),len(gates))
