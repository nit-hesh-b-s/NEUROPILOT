from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
S=Path('reports/ANNDL_Manual_Final/Standard_Academic');L=S.parent/'IEEE_LaTeX/figures'
for name in ['07_Section.docx','08_Section.docx','NeuroPilot_ANNDL_Standard_Academic.docx']:
 p=S/name
 if name!='08_Section.docx':
  d=Document(p)
  for para in d.paragraphs:
   if para.text.startswith('For token t,'):
    tail=para.text[para.text.index('AdamW optimizes'):];para.clear();para.add_run('Forward and backward token states are concatenated into a contextual representation. Separate linear softmax heads predict the utterance intent and token BIO labels. The joint loss is ')
    math=OxmlElement('m:oMath')
    for text in ['L = ', 'CE(intent) + CE(BIO)']:
     r=OxmlElement('m:r');t=OxmlElement('m:t');t.text=text;r.append(t);math.append(r)
    para._p.append(math);para.add_run('. Slot weight is one and padded token targets are ignored. '+tail)
  d.save(p)
 with ZipFile(p) as z:entries={n:z.read(n) for n in z.namelist()}
 for n in entries:
  for fig in ['language_results','visual_results']:
   if entries[n]==(L/(fig+'_previous.png')).read_bytes():entries[n]=(L/(fig+'.png')).read_bytes()
 with ZipFile(p,'w',ZIP_DEFLATED) as z:
  for n,data in entries.items():z.writestr(n,data)
