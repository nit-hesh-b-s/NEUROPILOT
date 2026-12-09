"""Generate both academic editions from one evidence-backed prose source."""
from pathlib import Path
import sys,json,hashlib,shutil,re,subprocess
from docx import Document
from docx.shared import Mm,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from manual_academic_content import TITLES,TEXT
from manual_academic_exposition import EXTRA
from build_interactive_manual import REFERENCES
ROOT=Path(__file__).resolve().parents[1];O=ROOT/'reports/ANNDL_Manual_Final';S=O/'Standard_Academic';L=O/'IEEE_LaTeX';Q=O/'_qa'
for p in [S,L,Q,L/'figures',L/'sections',O/'evidence']:p.mkdir(parents=True,exist_ok=True)
refs=REFERENCES+[
('D. Hakkani-Tur et al., "Multi-Domain Joint Semantic Frame Parsing Using Bi-Directional RNN-LSTM," Proc. Interspeech, pp. 715-719, 2016. DOI: 10.21437/Interspeech.2016-402.','https://doi.org/10.21437/Interspeech.2016-402'),
('S. Zhou et al., "WebArena: A Realistic Web Environment for Building Autonomous Agents," ICLR, 2024.','https://arxiv.org/abs/2307.13854')]
refs[13]=('NeuroPilot project, "Retained model evaluations and December 8 functional-test records," local repository evidence, verified Dec. 8, 2026.','../evidence/')
figures={1:[('overview','System architecture: separate language representations, restricted browser execution and file authorization.')],4:[('workflow','Validated collection workflow with explicit refusal and download-authorization branches.')],5:[('project_verified_source_exports','Authentic project export view separating approved source PDFs from generated reports.')],6:[('models','Shared BiLSTM encoder with intent/BIO heads and the separate YOLO control detector.')],7:[('language_results','Matched 116-command silver diagnostic and separate 168-command legacy validation.'),('visual_results','Retained detector cohorts; mixed validation contains the fixture and external subsets.')]}
# Verify retained measurements against their current files, not only an earlier manual.
rows=json.loads((ROOT/'reports/IEEE_LaTeX_Final/evidence/artifact_hashes.json').read_text());verified=[]
for r in rows:
 p=ROOT/r['path']
 if p.exists():
  h=hashlib.sha256(p.read_bytes()).hexdigest();verified.append({'path':r['path'],'sha256':h,'matches_retained_record':h==r['sha256']})
assert all(r['matches_retained_record'] for r in verified),'A retained metric changed; inspect before publication'
(O/'evidence/current_artifact_verification.json').write_text(json.dumps(verified,indent=2))
for name in ['verified_facts.json','latest_app_results.json','test_summary.csv','test_results.md','current_interface.json','project_image_provenance.json','dataset_quality.json','final_regression.xml']:
 shutil.copyfile(ROOT/'reports/IEEE_LaTeX_Final/evidence'/name,O/'evidence'/name)
# Reference comparison retained as internal editorial evidence.
from pypdf import PdfReader
comparison={}
for label,p in [('new',ROOT/'reports/ANNDL_Interactive_Manual/NeuroPilot_ANNDL_Full_Page_Interactive.pdf'),('old',Path(r'C:\Users\nithe\Downloads\NeuroPilot_ANNDL_Manual_Enhanced.pdf'))]:
 r=PdfReader(p);comparison[label]={'path':str(p),'pages':len(r.pages),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()};(Q/(label+'_source.txt')).write_text('\n'.join(x.extract_text() for x in r.pages),encoding='utf-8')
comparison['editorial_decisions']=['Retain older connected academic prose; rewrite with deeper implementation explanations.','Retain newer cohort distinctions and authentic evidence; remove all navigation, forms, callouts and study exercises.','Replace older 27-test statement with verified retained 93-test report; no new tests or model metrics claimed.']
(Q/'reference_comparison.json').write_text(json.dumps(comparison,indent=2))
for idx,items in figures.items():
 for name,_ in items:
  source=ROOT/'reports/ANNDL_Interactive_Manual/assets'
  for ext in ['pdf','svg','png']:
   if (source/(name+'.'+ext)).exists():shutil.copyfile(source/(name+'.'+ext),L/'figures'/(name+'.'+ext))
  if not (L/'figures'/(name+'.png')).exists():subprocess.run(['pdftoppm','-singlefile','-r','240','-png',str(L/'figures'/(name+'.pdf')),str(L/'figures'/name)],check=True,stdout=subprocess.DEVNULL)
subprocess.run([str(ROOT/'.venv-gemini/Scripts/python.exe'),str(ROOT/'scripts/academic_manual_plots.py')],check=True)

def table_rows(i):
 if i==6:return ['Parameter','Active','Candidate'],[['Embedding / hidden','128 / 128','96 / 96'],['Dropout / batch','0.20 / 32','0.15 / 64'],['Learning rate','0.001','0.0015'],['Parameters','318,872','249,432']]
 if i==7:return ['Recorded evaluation','Actual result'],[['First browser attempts','7 PASS; 4 PARTIAL; 3 BLOCKED'],['Latest case states','9 PASS; 4 PARTIAL; 1 FAIL'],['Focused regression','93 passed; one warning'],['Chrome source-file exports','3 exact hash matches']]
 return None

def setup_doc():
 d=Document();sec=d.sections[0];sec.page_width=Mm(210);sec.page_height=Mm(297);sec.top_margin=Mm(20);sec.bottom_margin=Mm(18);sec.left_margin=sec.right_margin=Mm(21);sec.header_distance=Mm(9);sec.footer_distance=Mm(9)
 for style in d.styles:
  if style.type==1 or style.type==2:
   style.font.name='Times New Roman'
   rf=style.element.find('.//'+qn('w:rFonts'))
   if rf is not None:
    for attr in list(rf.attrib):
     if 'Theme' in attr:del rf.attrib[attr]
 normal=d.styles['Normal'];normal.font.name='Times New Roman';normal.font.size=Pt(11);normal.paragraph_format.line_spacing=1.15;normal.paragraph_format.space_after=Pt(6);normal.paragraph_format.widow_control=True
 for n in ['Heading 1','Caption','Header','Footer']:
  d.styles[n].font.name='Times New Roman';d.styles[n].font.color.rgb=RGBColor(0,0,0)
 d.styles['Heading 1'].font.size=Pt(13);d.styles['Heading 1'].paragraph_format.space_after=Pt(9)
 sec.header.paragraphs[0].text='NeuroPilot — ANN/DL Lab Manual';sec.header.paragraphs[0].runs[0].font.size=Pt(9)
 f=sec.footer.paragraphs[0];f.alignment=WD_ALIGN_PARAGRAPH.CENTER;x=OxmlElement('w:fldSimple');x.set(qn('w:instr'),'PAGE');f._p.append(x)
 return d

def add_standard(d,i):
 d.add_heading(f'{i+1:02d}  {TITLES[i]}',1)
 if i==9:
  for j,(t,u) in enumerate(refs,1):
   p=d.add_paragraph(f'[{j}] {t} '+(u if j!=14 else 'See the accompanying evidence directory.'));p.paragraph_format.space_after=Pt(7);p.paragraph_format.line_spacing=1.05;p.runs[0].font.size=Pt(10)
  return
 # Split text around exhibits so explanation continues naturally.
 for j,text in enumerate(TEXT[i]):
  p=d.add_paragraph(text);p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
  insertion=(i in figures and (j==1 if i!=7 else j==1))
  if insertion:
   for name,cap in figures[i]:
    p=d.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_after=Pt(2)
    # Keep technical figures compact; preserve aspect ratios.
    width=140 if i in [4,6] else 145 if i==7 else 168
    p.add_run().add_picture(str(L/'figures'/(name+'.png')),width=Mm(width))
    p=d.add_paragraph('Figure '+str({'overview':1,'workflow':2,'project_verified_source_exports':3,'models':4,'language_results':5,'visual_results':6}[name])+'. '+cap,style='Caption');p.runs[0].font.size=Pt(9);p.paragraph_format.space_after=Pt(5)
 t=table_rows(i)
 if t:
  tab=d.add_table(rows=1,cols=len(t[0]));tab.style='Table Grid'
  for c,txt in zip(tab.rows[0].cells,t[0]):c.text=txt
  for row in t[1]:
   for c,txt in zip(tab.add_row().cells,row):c.text=txt
  for row in tab.rows:
   for cell in row.cells:
    for p in cell.paragraphs:
     p.paragraph_format.space_after=Pt(1);p.paragraph_format.line_spacing=1.0
     for r in p.runs:r.font.size=Pt(9)
for i in range(10):
 d=setup_doc();add_standard(d,i);d.save(S/f'{i+1:02d}_Section.docx')
d=setup_doc()
for i in range(10):
 if i:d.add_page_break()
 add_standard(d,i)
d.save(S/'NeuroPilot_ANNDL_Standard_Academic.docx')

def tex_escape(s):return s.replace('\\',r'\textbackslash{}').replace('&',r'\&').replace('%',r'\%').replace('_',r'\_').replace('#',r'\#')
def tex_prose(s):
 s=tex_escape(s)
 s=re.sub(r'\[(\d+)\]',lambda m:r'\cite{r'+m[1]+'}',s)
 return s
preamble=r'''\usepackage[T1]{fontenc}
\usepackage{newtxtext,newtxmath,cite,amsmath,graphicx,booktabs,url}
\usepackage[hidelinks]{hyperref}\usepackage{balance}
\graphicspath{{figures/}}
\pagestyle{plain}
\newcommand{\manualfigure}[2]{\begin{center}\includegraphics[width=\columnwidth]{#1}\par\smallskip{\footnotesize #2}\end{center}}
'''
(L/'preamble.tex').write_text(preamble)
bib=''
for j,(txt,url) in enumerate(refs,1):bib+=f'@misc{{r{j}, title={{{tex_escape(txt)}}}, howpublished={{\\url{{{url}}}}}}}\n'
(L/'references.bib').write_text(bib)
# Shared reference entries preserve fixed numbered citations in combined and standalone editions.
refbody=r'\begin{thebibliography}{99}'+'\n'+''.join(f'\\bibitem{{r{j}}} {tex_escape(t)} '+(r'\url{'+u+'}' if j!=14 else 'Accompanying repository evidence snapshot.')+'\n' for j,(t,u) in enumerate(refs,1))+r'\end{thebibliography}'
(L/'reference_entries.tex').write_text(refbody)
for i in range(10):
 head=r'\ifdefined\ManualCombined\else'+'\n'+r'\documentclass[conference,a4paper]{IEEEtran}'+'\n'+r'\input{preamble.tex}\begin{document}'+'\n'+r'\fi'+'\n'
 if i==9:body=r'\balance\renewcommand{\refname}{X. References}\input{reference_entries.tex}'
 else:
  body=f'\\setcounter{{section}}{{{i}}}\\section{{{TITLES[i]}}}\n'+r'\balance'+'\n'
  for j,txt in enumerate(TEXT[i]):
   if i==0 and j==2:txt=txt.replace('These findings support',EXTRA[0]+' These findings support')
   if i==6 and j==1:
    txt=txt[txt.index('AdamW optimizes'):]
    body+=r'Here $\lambda_S=1$ and padded slot targets are ignored. '
    body+=r'\begin{align}h_t&=[\overrightarrow h_t;\overleftarrow h_t],\\p_I&=\mathrm{softmax}(W_I[\overrightarrow h_n;\overleftarrow h_1]+b_I),\\p_{S,t}&=\mathrm{softmax}(W_Sh_t+b_S),\\\mathcal L&=\mathrm{CE}_{I}+\lambda_{S}\mathrm{CE}_{BIO}.\end{align}'+'\n'
   body+=tex_prose(txt)+'\par\medskip\n'
   if i in figures and j==1:
    for name,cap in figures[i]:
     ext='pdf' if (L/'figures'/(name+'.pdf')).exists() else 'png'
     body+=r'\manualfigure{'+name+'.'+ext+'}{Fig. '+str({'overview':1,'workflow':2,'project_verified_source_exports':3,'models':4,'language_results':5,'visual_results':6}[name])+'. '+tex_escape(cap)+'}\n'
  if i not in [0,9]:body+=tex_prose(EXTRA[i]).replace('\n\n',r'\par\medskip ')+'\n'
  t=table_rows(i)
  if t:
   body+=r'\begin{center}{\footnotesize\begin{tabular}{'+'l'*len(t[0])+r'}\toprule '+' & '.join(t[0])+r'\\\midrule'+'\n'
   for row in t[1]:body+=' & '.join(map(tex_escape,row))+r'\\'+'\n'
   body+=r'\bottomrule\end{tabular}}\par\smallskip{\footnotesize TABLE '+str(i+1)+(': Retained configurations.' if i==6 else ': Recorded browser and verification outcomes.')+r'}\end{center}'
 tail='\n'+r'\ifdefined\ManualCombined\else'+'\n'+r'\input{standalone_citations.tex}\end{document}\fi'
 (L/f'{i+1:02d}_Section.tex').write_text(head+body+tail,encoding='utf-8')
# Standalone sections use aux bibliography labels without adding an unwanted references page.
(L/'standalone_citations.tex').write_text('\n'.join(r'\makeatletter\immediate\write\@auxout{\string\bibcite{r'+str(i)+'}{'+str(i)+r'}}\makeatother' for i in range(1,17)))
main=r'\documentclass[conference,a4paper]{IEEEtran}'+'\n'+r'\input{preamble.tex}\def\ManualCombined{1}\begin{document}'+'\n'+'\n'.join((r'\clearpage'+'\n' if i>1 else '')+r'\input{'+f'{i:02d}_Section.tex'+'}' for i in range(1,11))+'\n'+r'\end{document}'
(L/'main.tex').write_text(main)
(O/'academic_content.json').write_text(json.dumps({'titles':TITLES,'paragraphs':TEXT,'references':refs},indent=2),encoding='utf-8')
print('Generated Word and IEEE sources. Words:',[sum(len(t.split()) for t in p) for p in TEXT]);print('Current artifact hashes matched:',len(verified))
