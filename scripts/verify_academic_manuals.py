from pathlib import Path
import json,hashlib,re,zipfile,xml.etree.ElementTree as ET,subprocess
from pypdf import PdfReader
ROOT=Path.cwd();O=ROOT/'reports/ANNDL_Manual_Final';Q=O/'_qa';checks=[]
def ck(n,v):
 checks.append({'name':n,'passed':bool(v)});assert v,n
for folder,combined in [('Standard_Academic','NeuroPilot_ANNDL_Standard_Academic.pdf'),('IEEE_LaTeX','NeuroPilot_ANNDL_IEEE_LaTeX.pdf')]:
 p=O/folder/combined;r=PdfReader(p)
 ck(folder+' combined ten pages',len(r.pages)==10)
 ck(folder+' A4',all(abs(float(x.mediabox.width)-595.28)<1 and abs(float(x.mediabox.height)-841.89)<1 for x in r.pages))
 ck(folder+' searchable',all(len(x.extract_text().split())>150 for x in r.pages))
 ck(folder+' no forms',not r.get_fields())
 text='\n'.join(x.extract_text() for x in r.pages)
 ck(folder+' no study/navigation labels',not any(x in text for x in ['Study only','Revisit','Overview Next','Learning prompt','study exercise','Open source']))
 ck(folder+' vendor neutral','gemini' not in text.lower())
 ck(folder+' numeric results retained',all(x in text for x in ['0.6796','0.9142','0.9473','0.0435','93','7,329']))
 parts=list((O/folder).glob('*_Section.pdf'));ck(folder+' ten single-page sections',len(parts)==10 and all(len(PdfReader(x).pages)==1 for x in parts))
 ck(folder+' single sections A4',all(abs(float(PdfReader(x).pages[0].mediabox.width)-595.28)<1 for x in parts))
 for f in parts:subprocess.run(['pdftoppm','-singlefile','-r','90','-png',str(f),str(Q/(folder+'_'+f.stem))],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
ck('Eleven editable DOCX files',len(list((O/'Standard_Academic').glob('*.docx')))==11)
with zipfile.ZipFile(O/'Standard_Academic/NeuroPilot_ANNDL_Standard_Academic.docx') as z:
 st=ET.fromstring(z.read('word/styles.xml'));n={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
 normal=st.find("w:style[@w:styleId='Normal']",n);ck('11 pt Word body',normal.find('w:rPr/w:sz',n).get('{'+n['w']+'}val')=='22')
 ck('Editable Word equation',b'<m:oMath>' in z.read('word/document.xml'))
 ck('Word simple header',b'Lab Manual' in z.read('word/header1.xml'))
for p in (O/'IEEE_LaTeX').glob('*_Section.tex'):ck('Independent IEEE '+p.name,r'\documentclass[conference,a4paper]{IEEEtran}' in p.read_text())
record=json.loads((O/'evidence/current_artifact_verification.json').read_text());ck('16 current artifact hashes matched',len(record)==16 and all(x['matches_retained_record'] for x in record))
reg=ET.parse(O/'evidence/final_regression.xml').getroot();suites=list(reg.iter('testsuite'));ck('Retained regression 93 passing',sum(int(x.get('tests',0)) for x in suites)==93 and sum(int(x.get('failures',0))+int(x.get('errors',0)) for x in suites)==0)
ck('All ten independent LaTeX builds passed',all(x['exit']==0 for x in json.loads((Q/'standalone_compilation.json').read_text(encoding='utf-8-sig'))))
report={'scope':'Document checks; retained application results are not a new experiment','checks':checks,'passed':sum(c['passed'] for c in checks),'combined_pages':[10,10],'individual_pdf_pages':[1]*20,'visual_review':'Both combined editions inspected page by page; standalone renders retained for comparison','artifact_rechecks':record}
(O/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('Document checks passed:',report['passed'])
