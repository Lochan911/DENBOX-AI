"""A made-up PDF with one line of text on each page, for tests of long documents."""
def pdf(lines):
    n = len(lines); objs = [b'<< /Type /Catalog /Pages 2 0 R >>', None, b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    kids = []
    for text in lines:
        s = b'BT /F1 11 Tf 30 150 Td 13 TL ' + b''.join(b'(%s) Tj T* ' % text[k:k + 90].encode() for k in range(0, len(text), 90)) + b'ET'
        page = len(objs) + 1; kids.append(page)
        objs.append(b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 200] /Contents %d 0 R /Resources << /Font << /F1 3 0 R >> >> >>' % (page + 1))
        objs.append(b'<< /Length %d >>\nstream\n%s\nendstream' % (len(s), s))
    objs[1] = b'<< /Type /Pages /Kids [%s] /Count %d >>' % (b' '.join(b'%d 0 R' % k for k in kids), n)
    out = b'%PDF-1.4\n'; offs = []
    for k, o in enumerate(objs, 1): offs.append(len(out)); out += b'%d 0 obj\n%s\nendobj\n' % (k, o)
    x = len(out)
    out += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1) + b''.join(b'%010d 00000 n \n' % o for o in offs)
    return out + b'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, x)
