"""Checks plain text the model wrote before it is saved as a file."""
import csv, io, json, re


def bare(answer):
    """An earlier answer without the list of file names, and only the content if it was a text file."""
    answer = re.sub(r'\nFiles: \[.*\]$', '', answer)
    made = re.fullmatch(r'(?:TXT|MD|JSON|CSV) file\s+(`{3,})\n(.*?)\n\1\s*', answer, re.S)
    return made.group(2) if made else answer


def clean(raw, ext):
    text = raw.strip('\n')
    fenced = re.fullmatch(r'\s*(`{3,})[^\n`]*\n(.*?)\n?\1\s*', text, re.S)
    if fenced:
        text = fenced.group(2)
    elif ext in ('json', 'csv'):
        blocks = re.findall(r'^(`{3,})[^\n`]*\n(.*?)\n\1\s*$', text, re.S | re.M)
        if len(blocks) == 1:
            text = blocks[0][1]
    if not text.strip():
        raise ValueError('The file would be empty.')
    if ext == 'json':
        try:
            json.loads(text)
        except ValueError as e:
            raise ValueError('The JSON has a mistake: ' + str(e))
    if ext == 'csv':
        rows = [r for r in csv.reader(io.StringIO(text)) if r]
        if len({len(r) for r in rows}) != 1:
            raise ValueError('The CSV rows do not all have the same number of columns.')
        out = io.StringIO()
        # A cell a spreadsheet would run as a formula is stored as text instead.
        csv.writer(out, lineterminator='\n').writerows([["'" + c if re.match(r'\s*[=+@-]', c) and not re.fullmatch(r'\s*[+-]?[\d.,]+(e[+-]?\d+)?%?\s*', c, re.I) else c for c in r] for r in rows])
        text = out.getvalue()
    return text.rstrip('\n') + '\n'


def page_only(text):
    """The HTML document alone: from <!doctype or <html to the last </html>. Text a model writes before or after the page
    (a code fence, "How to play" notes) would otherwise show on the page. Unchanged when there is no complete page."""
    start = re.search(r'<!doctype|<html', text, re.I)
    end = text.lower().rfind('</html>')
    return text[start.start():end + 7] if start and end > start.start() else text.strip()
