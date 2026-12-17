"""Long documents: the model is told when it was given only the first part, and is told nothing of the kind otherwise."""
import io, os, pathlib, runpy, sys, tempfile
root = pathlib.Path(__file__).resolve().parents[3]
os.chdir(root)
A = runpy.run_path('attachments.py')
pdf = runpy.run_path(str(pathlib.Path(__file__).with_name('longpdf.py')))['pdf']
import docx
bad = 0
def check(name, ok, detail=''):
    global bad; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(detail)[:400])); bad += not ok
filler = 'The quarterly ledger lists ordinary deliveries of timber and rope to the yard with nothing unusual to report. '
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    def put(name, data): (d / name).write_bytes(data); return d / name
    def word(paragraphs):
        w = docx.Document(); [w.add_paragraph(p) for p in paragraphs]; b = io.BytesIO(); w.save(b); return b.getvalue()
    short = put('short.txt', b'The key is under the blue pot.')
    long = put('long.txt', ('START-FACT-11. ' + filler * 300 + ' END-FACT-99.').encode())
    spdf = put('short.pdf', pdf(['Page %d has the code C%d.' % (n, n) for n in range(1, 6)]))
    lpdf = put('long.pdf', pdf(['Page %d of the made-up report. %s' % (n, filler * 6) for n in range(1, 121)]))
    many = put('many.pdf', pdf(['Page %d says little.' % n for n in range(1, 61)]))
    sdoc = put('short.docx', word(['Juniper seats 14.']))
    ldoc = put('long.docx', word(['START-FACT-11.'] + [filler * 3] * 120 + ['END-FACT-99.']))
    t, cut = A['extracted'](short); check('short text: all read, no note', t.endswith('blue pot.') and cut == '', cut)
    t, cut = A['extracted'](long); check('long text: cut at 18,000 characters with a note', len(t) == 18000 and 'START-FACT-11' in t and 'END-FACT-99' not in t and cut == 'Only the first 18,000 characters of this document were read.', cut)
    t, cut = A['extracted'](spdf); check('short PDF: all five pages, no note', 'C5' in t and cut == '', cut)
    t, cut = A['extracted'](lpdf); check('long PDF: cut, and the note names the pages and the total', len(t) == 18000 and 'Page 1 of' in t and 'Page 120 of' not in t and 'about page 1 to page' in cut and cut.endswith('of 120.'), cut)
    reached = int(cut.split('to page ')[1].split(' ')[0]); check('long PDF: the page named is the last one in the text given', 'Page %d: ' % reached in t and 'Page %d: ' % (reached + 1) not in t, reached)
    t, cut = A['extracted'](many); check('PDF over 40 pages of little text: note says pages 1 to 40 of 60', 'Page 40:' in t and 'Page 41:' not in t and cut == 'Only pages 1 to 40 of 60 were read.', cut)
    t, cut = A['extracted'](sdoc); check('short Word: all read, no note', 'Juniper' in t and cut == '', cut)
    t, cut = A['extracted'](ldoc); check('long Word: cut with a note', len(t) == 18000 and 'END-FACT-99' not in t and cut.startswith('Only the first 18,000'), cut)
    check('extract() still returns the text alone', A['extract'](short) == 'The key is under the blue pot.')
    item = lambda p: dict(name=p.name, path=str(p), kind='document')
    block, images, notes = A['read_all']([item(short), item(lpdf)], lambda s: None, False)
    one, two = block.split('[Attachment 2: long.pdf]')
    check('model text: the short file carries no limit sentence', 'Only the first' not in one and 'have not read the rest' not in one, one[:300])
    check('model text: the long file says what was read and that the rest was not', 'Only the first 18,000 characters of this document were read, which is about page 1 to page' in two and 'You have not read the rest' in two, two[:400])
    check('notes: the long file is marked first part only', notes == ['short.txt: text read', 'long.pdf: first part read only'], notes)
    block, images, notes = A['read_all']([item(long), item(lpdf), item(ldoc)], lambda s: None, False)
    check('three long files together: text ends with a plain statement that it stops', len(block) <= 40000 and block.endswith('Say so when it matters.]') and 'too long' in notes[-1], (len(block), notes))
print('%s long documents' % ('PASS' if not bad else 'FAIL'))
sys.exit(1 if bad else 0)
