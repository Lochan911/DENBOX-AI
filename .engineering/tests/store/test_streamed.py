"""The answer shown while it is being written never ends in a copied 'Files: [...]' line, whole or part."""
import pathlib, runpy, sys
root = pathlib.Path(__file__).resolve().parents[3]
f = runpy.run_path(str(root / 'store.py'))['streamed']
cases = {
    'Total is 318.\nFiles: ["a.pdf"': 'Total is 318.',
    'Total is 318.\n\nFi': 'Total is 318.',
    'Total is 318.\nFiles: ["a.pdf"]\n': 'Total is 318.',
    'Total is 318.\nFiles: ["a"]\nFiles: [': 'Total is 318.',
    'The Files: [x] are here': 'The Files: [x] are here',
    'List:\nFirst item': 'List:\nFirst item',
    'A\nF': 'A',
    'A\nFor': 'A\nFor',
    'Files: ["a"]': 'Files: ["a"]',
    'A\nFiles: three of them': 'A\nFiles: three of them',
    'A\nFiles: ': 'A',
    'A\nFiles: ["a"]\nMore text': 'A\nFiles: ["a"]\nMore text',
    '': '',
}
bad = [(k, f(k), v) for k, v in cases.items() if f(k) != v]
for k, got, want in bad: print('FAIL', repr(k), repr(got), repr(want))
print('%d cases, %d failed' % (len(cases), len(bad)))
sys.exit(1 if bad else 0)
