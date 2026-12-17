"""Text of a generated file for editing or comparing. Comparing looks at wording, not layout."""
import difflib, html, re, runpy

EDITABLE = ('.txt', '.md', '.csv', '.json', '.tex', '.html')
OFFICE = ('.docx', '.xlsx', '.pptx')


def text(path):
    if path.stat().st_size > 20000000 or path.suffix not in EDITABLE + OFFICE:
        raise ValueError('This kind of file cannot be compared.')
    if path.suffix in EDITABLE:
        return path.read_text('utf-8', 'replace')
    page = runpy.run_path('preview.py')['preview'](path).decode().split('</style>', 1)[1]
    page = re.sub(r'</(p|h2|li|tr|section)>|<br>', '\n', re.sub(r'</td>', '\t', page))
    return re.sub(r'\n{2,}', '\n', html.unescape(re.sub(r'<[^>]+>', '', page))).strip() + '\n'


def compare(a, b):
    lines = list(difflib.unified_diff(text(a).splitlines(), text(b).splitlines(), n=2, lineterm=''))[2:]
    return '\n'.join(lines[:3000]) + ('\nMore differences are not shown.' if len(lines) > 3000 else '')
