"""Read an imported file into pages and paragraphs and add it to a legal case.

Runs under the app interpreter (pypdf, python-docx, PyObjC available). Unlike the
ordinary chat import, nothing is cut off at 18,000 characters: the whole document is
stored page by page so later analysis can retrieve any part of it.
"""
import re, runpy, types, zipfile
from pathlib import Path

cs = types.SimpleNamespace(**runpy.run_path('casestore.py'))
MAX_PAGES = 600
MAX_OCR_PAGES = 60


def paragraphs(text, limit=1400):
    """Split raw text into paragraphs, breaking very long ones at sentence ends."""
    text = text.replace('\r', '')
    blocks = re.split(r'\n\s*\n', text) if re.search(r'\n\s*\n', text) else [text]
    result = []
    for block in blocks:
        block = ' '.join(line.strip() for line in block.split('\n') if line.strip())
        # Numbered paragraphs ("12. On the morning of ...") start a new passage.
        for piece in re.split(r'(?<=[.!?:;])\s+(?=\d{1,3}\.\s+[A-Z])', block):
            piece = piece.strip()
            while len(piece) > limit:
                cut = max(piece.rfind('. ', 0, limit), piece.rfind('? ', 0, limit), piece.rfind('! ', 0, limit))
                cut = cut + 1 if cut > limit // 3 else limit
                result.append(piece[:cut].strip())
                piece = piece[cut:].strip()
            if piece:
                result.append(piece)
    return result


def _ocr_pdf_page(doc_holder, path, index):
    import AppKit as A, Quartz as Q, tempfile
    if doc_holder[0] is None:
        doc_holder[0] = Q.PDFDocument.alloc().initWithURL_(A.NSURL.fileURLWithPath_(str(path.absolute())))
    image = doc_holder[0].pageAtIndex_(index).thumbnailOfSize_forBox_((1400, 1900), 0)
    rep = A.NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
    with tempfile.NamedTemporaryFile(suffix='.png') as tmp:
        tmp.write(bytes(rep.representationUsingType_properties_(A.NSBitmapImageFileTypePNG, {})))
        tmp.flush()
        return runpy.run_path('ocr.py')['read'](Path(tmp.name))


def read_pages(path):
    """Return (pages, note). pages is a list of pages; each page is a list of paragraphs."""
    path = Path(path)
    ext = path.suffix.lower()
    notes = []
    if ext == '.pdf':
        from pypdf import PdfReader
        reader = PdfReader(path)
        total = len(reader.pages)
        if total > MAX_PAGES:
            notes.append(f'only the first {MAX_PAGES} of {total} pages were indexed')
        pages, holder, ocr_pages, blank = [], [None], 0, 0
        for index, page in enumerate(reader.pages[:MAX_PAGES]):
            text = page.extract_text() or ''
            if not text.strip() and ocr_pages < MAX_OCR_PAGES:
                try:
                    text = _ocr_pdf_page(holder, path, index)
                    ocr_pages += 1
                except Exception:
                    text = ''
            if not text.strip():
                blank += 1
            pages.append(paragraphs(text))
        if ocr_pages:
            notes.append(f'text recognition (OCR) was used on {ocr_pages} page(s); recognised text can contain errors')
        if blank:
            notes.append(f'{blank} page(s) have no readable text')
        return pages, '; '.join(notes)
    if ext == '.docx':
        from docx import Document
        doc = Document(path)
        items = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    items.append(' | '.join(dict.fromkeys(cells)))
        return [[q for item in items for q in paragraphs(item)]], 'Word files have no fixed pages; all text is page 1'
    if ext in ('.txt', '.md', '.csv'):
        raw = path.read_bytes()
        try:
            text = raw.decode('utf-8')
        except UnicodeDecodeError:
            text = raw.decode('latin-1')
            notes.append('file was not UTF-8; read as Latin-1')
        return [paragraphs(text)], '; '.join(notes)
    if ext in ('.png', '.jpg', '.jpeg', '.webp'):
        try:
            text = runpy.run_path('ocr.py')['read'](path)
        except Exception:
            text = ''
        return [paragraphs(text)], 'image; only text recognised by OCR is searchable' if text.strip() else 'image with no recognisable text'
    if ext in ('.pptx', '.xlsx'):
        from defusedxml.ElementTree import fromstring
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist()) > 60000000:
                raise ValueError('archive too large')
            parts = [' '.join(t.text for t in fromstring(z.read(n)).iter() if t.text)
                     for n in sorted(z.namelist())
                     if n.endswith('.xml') and n.startswith(('ppt/slides/slide', 'xl/sharedStrings', 'xl/worksheets/'))]
        return [paragraphs(p) for p in parts if p.strip()], 'structure of slides or sheets is flattened to text'
    return [[]], 'stored as an original only; this file type is not text-indexed yet'


def ingest(case_name, path, display_name):
    """Add one file to the named case. Returns a short line for the conversation."""
    path = Path(path)
    pages, note = read_pages(path)
    db = cs.connect()
    try:
        cid = cs.case_id(db, case_name)
        row, new = cs.add_document(db, cid, path, display_name or path.name, pages, note)
        count = db.execute('select count(*) from passages where doc_id=?', (row['id'],)).fetchone()[0]
    finally:
        db.close()
    if not new:
        return f'Already in case “{case_name}” as {row["label"]} (identical file, SHA-256 {row["sha256"][:16]}…). Nothing was added.'
    line = (f'Added to case “{case_name}” as {row["label"]} · {row["pages"]} page(s), {count} passage(s) · '
            f'suggested category: {row["category"]} · SHA-256 {row["sha256"][:16]}… · original kept read-only.')
    if row['note']:
        line += ' Note: ' + row['note'] + '.'
    return line + ' Importing a document does not authenticate it.'
