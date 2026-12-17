"""Integration test for the disposable app. Uses the installed local Qwen4."""
from pathlib import Path
import json,sqlite3,subprocess,sys
if Path('history.db').exists() or not Path('fixtures/Harbor-31.pdf').is_file():
    raise SystemExit('Use ./stage.command verify to create a fresh test folder')
def run(*args):
    return subprocess.run([sys.executable,'-I',*args],capture_output=True,text=True,timeout=240,check=True).stdout
for i,prompt in enumerate(('upload:Harbor-31.pdf','What color is the tram in the uploaded PDF? Reply with the color only.','Create a DOCX with the title Lighthouse and one sentence about a green tram.'),1):
    print(run('tasks.py',prompt),flush=True)
    with sqlite3.connect('file:history.db?mode=ro',uri=True) as db:
        response,files=db.execute('select response,files from turns where id=?',(i,)).fetchone()
    if i<3 and 'green' not in response.lower():raise RuntimeError('Expected the color green')
    if i==3:
        from docx import Document
        doc,=json.loads(files)
        if Path(doc).name!=doc or not doc.endswith('.docx'):raise RuntimeError('Missing document')
        body=' '.join(x.text for x in Document(Path('artifacts')/doc).paragraphs).lower()
        if not all(x in body for x in ('lighthouse','green','tram')):raise RuntimeError('Unexpected document content')
report=json.loads(run('stageapp.py','restore.html','1').strip().splitlines()[-1])
if not report['ok'] or not any(row[:2]==[doc,'IFRAME'] for row in report['done']):raise RuntimeError(report)
print('PASS PDF import, Qwen4 follow-up, DOCX contents and preview after reopening')
