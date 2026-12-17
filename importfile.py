from pathlib import Path
import subprocess,sys,os,json,zipfile,fcntl,signal
signal.alarm(420)
gate=open('gpu.lock','w');fcntl.flock(gate,fcntl.LOCK_EX)
def extract(p):
 if not p.is_file() or p.is_symlink() or p.stat().st_size>50000000:raise ValueError()
 ext=p.suffix.lower()
 if ext in ['.txt','.md','.csv']:return p.read_text()[:18000]
 if ext=='.pdf':
  from pypdf import PdfReader
  texts=[];doc=None
  for j,page in enumerate(PdfReader(p).pages[:20]):
   text=page.extract_text()
   if not text.strip() and j<6:
    import Quartz as Q, AppKit as A,tempfile,runpy
    if doc is None:doc=Q.PDFDocument.alloc().initWithURL_(A.NSURL.fileURLWithPath_(str(p.absolute())))
    image=doc.pageAtIndex_(j).thumbnailOfSize_forBox_((1400,1900),0)
    rep=A.NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
    with tempfile.NamedTemporaryFile(suffix='.png') as tmp:
     tmp.write(bytes(rep.representationUsingType_properties_(A.NSBitmapImageFileTypePNG,{})));tmp.flush()
     text=runpy.run_path('ocr.py')['read'](Path(tmp.name))
   if text.strip():texts.append(f'Page {j+1}: '+text)
  return '\n'.join(texts)[:18000]
 if ext in ['.docx','.pptx','.xlsx']:
  from defusedxml.ElementTree import fromstring
  with zipfile.ZipFile(p) as z:
   if sum(i.file_size for i in z.infolist())>60000000:raise ValueError()
   return ' '.join(t.text for n in z.namelist() if n.endswith('.xml') and n.startswith(('word/document','ppt/slides/slide','xl/sharedStrings','xl/worksheets/')) for t in fromstring(z.read(n)).iter() if t.text)[:18000]
 if ext in ['.wav','.m4a','.mp3','.aiff','.mp4','.mov']:
  import imageio_ffmpeg
  audio=subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-protocol_whitelist','file','-i',str(p.absolute()),'-t','600','-ar','16000','-ac','1','-f','f32le','-'],timeout=60)
  cmd='import mlx_whisper,sys,numpy as np;print(mlx_whisper.transcribe(np.frombuffer(sys.stdin.buffer.read(),dtype=np.float32).copy(),path_or_hf_repo="./whisper")["text"])'
  return subprocess.check_output(['speech/bin/python','-I','-c',cmd],input=audio,env={**os.environ,'HF_HUB_OFFLINE':'1'},timeout=300).decode().strip()
 raise ValueError()
if __name__=='__main__':
 try:
  i,path,display=json.loads(input());p=Path(path);display=display if isinstance(display,str) and display else p.name;print(json.dumps(dict(status='Reading locally')),flush=True)
  if not p.is_file() or p.is_symlink() or p.stat().st_size>50000000:raise ValueError()
  files=[]
  if p.suffix.lower() in ['.png','.jpg','.jpeg','.webp']:
   from PIL import Image,ImageOps
   import runpy
   im=Image.open(p)
   if im.width*im.height>26000000:raise ValueError()
   im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((2500,2500))
   target=Path('artifacts')/f'Harbor-{i}.png';im.save(target);files.append(target.name)
   try:written=runpy.run_path('ocr.py')['read'](target)
   except Exception:written=''
   fcntl.flock(gate,fcntl.LOCK_UN)
   print(json.dumps(dict(status='Reading image')),flush=True)
   s=subprocess.check_output(['./q4run','visual.py',str(target)],timeout=180,text=True).strip()
   if written:s+='\n\nRecognized text\n'+written
  else:
   try:s=extract(p)
   except Exception:
    if not os.environ.get('HARBOR_CASE'):raise
    s=''
  case=os.environ.get('HARBOR_CASE')
  if case:
   import runpy
   try:added=runpy.run_path('caseingest.py')['ingest'](case,p,display)
   except Exception as e:added='Could not add this file to the case: '+type(e).__name__
   print(json.dumps(dict(answer=added+'\n\nLocal extract · '+display+'\n'+(s.strip() or '(no readable text)'),files=files)))
  else:
   assert s.strip()
   print(json.dumps(dict(answer='Local extract · '+display+'\n'+s,files=files)))
 except Exception:print(json.dumps(dict(answer='Could not read this file. Choose a supported file under 50 MB.')))
