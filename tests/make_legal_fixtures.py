"""Create the fictional legal test documents in fixtures/legal. Everything here is invented:
the country, the people, the parties and the events. Run from the project folder."""
from pathlib import Path
out = Path('fixtures/legal'); out.mkdir(parents=True, exist_ok=True)
NOTE = 'FICTIONAL TEST DOCUMENT. Valdoria, its people and its parties do not exist.'
(out / 'Declaration-Mira-Kestrel.txt').write_text(f"""{NOTE}

PERSONAL DECLARATION OF THE APPLICANT

1. My name is Mira Kestrel. I was born in Port Aveline, Valdoria.

2. In January 2022 I joined the Green Reform Party and worked as a volunteer organiser in its Harrow district office.

3. On 14 March 2023, at about 8 p.m., three men stopped me outside the Harrow district office as I was locking the door. One of them wore the armband of the National Unity Front youth wing.

4. One of the men said, "Stop working for the Green Reform Party or next time you will not walk home." They pushed me to the ground and kicked me. My left arm was broken.

5. My neighbour Tomas Reller saw the attack from across the street and took me to Saint Orla Clinic the same night.

6. On 16 March 2023 I went to the Harrow police station to report the attack. The duty officer refused to write a report and told me to stay out of politics.

7. On 2 May 2023 a stone was thrown through my window with a note that said "Last warning." I do not know who threw it.

8. I left Valdoria on 19 June 2023.
""")
from docx import Document
d = Document()
d.add_paragraph(NOTE)
d.add_heading('WITNESS STATEMENT OF TOMAS RELLER', 1)
for text in ['I, Tomas Reller, live across the street from the Harrow district office of the Green Reform Party.',
             'On the evening of 21 March 2023 I saw two men attack Mira Kestrel outside the office. I was too far away to hear what they said.',
             'I did not see any armband or uniform on the men.',
             'I drove her to Saint Orla Clinic that night. Her arm was injured and she was in pain.']:
    d.add_paragraph(text)
d.save(out / 'Witness-Tomas-Reller.docx')
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
s = getSampleStyleSheet()
SimpleDocTemplate(str(out / 'Medical-Saint-Orla-Clinic.pdf'), title='Clinic note (fictional)').build(
    [Paragraph(NOTE, s['Italic']), Spacer(1, 12), Paragraph('SAINT ORLA CLINIC · MEDICAL RECORD', s['Heading2'])] +
    [Paragraph(t, s['BodyText']) for t in [
        'Patient: Mira Kestrel. Date of visit: 14 March 2023.',
        'Presenting complaint: the patient states that she was assaulted earlier this evening.',
        'Findings: fracture of the right forearm (distal radius). Bruising to the ribs on the left side.',
        'Treatment: cast applied to the right forearm. Pain relief prescribed. Review in two weeks.',
        'Signed: Dr. L. Venn, attending physician.']])
print('fixtures written')
