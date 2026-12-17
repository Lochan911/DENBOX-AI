import subprocess,sys,json,os,time,sqlite3,hashlib,pathlib
def run(q):
 before={p:hashlib.sha256(p.read_bytes()).digest() for p in pathlib.Path('artifacts').glob('Harbor-*')}
 start=time.time()
 p=subprocess.Popen([sys.executable,'-I','stageapp.py','studio-test.html',q],stdout=-1,text=True,start_new_session=True)
 result=p.communicate(timeout=250)[0].strip()
 print(p.returncode,result[-400:],flush=True)
 assert p.returncode==0 and all(hashlib.sha256(k.read_bytes()).digest()==v for k,v in before.items())
 response=json.loads(result.splitlines()[-1])
 expected={'docx'} if q.startswith('Revise') else {'png','mp4','wav','pdf','docx'}
 if not response.get('ok') or {row[0].rsplit('.',1)[-1] for row in response['done']}!=expected:raise RuntimeError(result)
 print(subprocess.getoutput('memory_pressure -Q|tail -1'),flush=True)
for thing in ['blue sailboat in a misty bay','red camper at a desert campsite','green tram under cherry blossoms']:
 run('Create a PNG illustration of a '+thing+', MP4 video, WAV narration, PDF and DOCX. Two brief sentences.')
 run('Revise the previous DOCX to use the title Evening Postcard. Keep the same subject.')
