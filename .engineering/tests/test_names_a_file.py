"""resolve.names_a_file: which requests point at a file, for checking the model's guess that a text file was asked for."""
import pathlib, runpy, sys
f = runpy.run_path(str(pathlib.Path(__file__).resolve().parents[2] / 'resolve.py'))['names_a_file']
yes = ['Write a short note about tides and save it as a text file.', 'Export my summary.', 'Make a markdown document of this.',
       'Write the list to notes.txt', 'Create a README for the project', 'Give me a .md of that', 'Write this up as a file']
no = ['Write about 500 words on how lighthouses work.', 'Write a short poem about the sea.', 'Write a haiku about rope.',
      'Make it longer.', 'Compose a limerick about a crane.', 'Write an email to my landlord about the heating.']
bad = [q for q in yes if not f(q)] + [q for q in no if f(q)]
for q in bad: print('FAIL', q)
print('%d cases, %d failed' % (len(yes) + len(no), len(bad)))
sys.exit(1 if bad else 0)
