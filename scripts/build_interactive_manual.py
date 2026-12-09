"""Full-page LaTeX manual plus offline interactive reading companion.

Uses retained evidence only. Study fields never approve project annotations/downloads.
"""
from pathlib import Path
import json,csv,html,base64,re,hashlib
ROOT=Path(__file__).resolve().parents[1];P=ROOT/'reports/ANNDL_Interactive_Manual';A=P/'assets'
E=ROOT/'reports/IEEE_LaTeX_Final/evidence'
facts=json.loads((E/'verified_facts.json').read_text());runs=json.loads((E/'latest_app_results.json').read_text())
TITLE=['Abstract','Introduction','Problem Definition','Literature Review','Design Methodology','Innovativeness and Depth','Model Implementation','Results and Evaluation','Conclusion and Future Scope','References and Evidence']
SUB=['The complete system, at a glance','From an information need to a verifiable collection','What must be preserved before a task can execute?','Foundations, applications and limits','Validated goals, checked actions and explicit decisions','Engineering contribution with disclosed boundaries','Separate trained models, one restricted executor','Read the cohorts before comparing the numbers','Verified achievements and the work still required','Follow the sources and inspect the original records']
def esc(s):
    return str(s).replace('\\',r'\textbackslash{}').replace('&',r'\&').replace('%',r'\%').replace('_',r'\_').replace('#',r'\#')
def table(headers,rows,widths=None):
    spec=widths or ('X'*len(headers));s='\\begin{tabularx}{\\linewidth}{'+spec+'}\\toprule\n'
    s+=' & '.join('\\textbf{'+esc(h)+'}' for h in headers)+r' \\ \midrule'+'\n'
    for row in rows:s+=' & '.join(esc(x) for x in row)+r' \\'+'\n'
    return '{\\fontsize{9.4}{11.3}\\selectfont\n'+s+'\\bottomrule\\end{tabularx}}\n'
def pic(name,caption,maxheight=None):
    if maxheight:return r'\par\smallskip\makebox[\linewidth][c]{\includegraphics[width=\linewidth,height='+str(maxheight)+r'mm,keepaspectratio]{assets/'+name+'}}'+r'\par{\fontsize{8.5}{10}\selectfont\textcolor{navy}{'+caption+r'}}\par\smallskip'+'\n'
    return '\\par\\smallskip\\img{'+name+'}{'+caption+'}\n'
def card(title,text):return '\\card{'+title+'}{'+text+'}\n'
def pair(a,b):return '\\par\\smallskip\\pair{'+a+'}{'+b+'}\n'

def pdf_body():
    old=facts['nlp_same_diagnostic']['old']['metrics'];new=facts['nlp_same_diagnostic']['new']['metrics'];svm=facts['svm_same_diagnostic']['metrics']
    bodies=[]
    bodies.append(card('Project abstract',r'NeuroPilot connects trained BiLSTM intent/BIO inference, external LLM-assisted goal interpretation, source adapters and a restricted Playwright executor. DOM/accessibility grounding is primary; CNN-based YOLO11n is a checked fallback. The purpose is traceable research and dataset collection, with explicit control over every file decision.')+
      pic('overview.pdf','Separate language representations converge on validation. Model output cannot confer download approval.')+r'\vfill'+
      table(['Retained evidence','Count / status'],[['Original language corpus','1,120 generated commands'],['Expanded corpus','7,329 silver instructions; zero human approvals'],['Visual inventory','426 screenshots; 8,434 provisional boxes'],['Latest typed-instruction cases','9 PASS, 4 PARTIAL, 1 FAIL; not a pooled benchmark']])+r'\vfill'+
      pic('project_verified_source_exports.png','Actual project exports: previously authorized source PDFs remain separate from reports.')+
      card('Read the claim precisely',r'The active BiLSTM is preserved. A better silver diagnostic score did not justify candidate promotion because legacy validation regressed. External detector AP50 is 0.0435. These are measured limitations, not claims of universal autonomy.'))
    bodies.append(r'A complex request specifies a topic, candidate pool, final selection, date window, page actions and file constraints. A single predicted intent does not encode the full objective. NeuroPilot retains atomic predictions separately from structured goals.'+
      pic('research_steps.pdf','A task progresses through distinct stages; a selected record is not automatically a verified page or a downloaded file.')+
      pic('research_results_excerpt.png','Actual research-record preview. Source metadata and visited URLs support the displayed result; no new run is implied.')+r'\vfill'+
      table(['Resource','Automatic source','Supported evidence'],[['Research papers','arXiv','Title, abstract, authors, date and PDF URL'],['Public datasets','Dataset adapters','Observed format, reported size, file candidate'],['Repositories','GitHub','Description, recorded stars and README link'],['Documentation','Official / supported sites','Opened reference pages and real file listings']])+r'\vfill'+
      card('Useful instruction structure',r'Find five recent papers about a topic, select three, open their abstracts, and prepare available PDFs for approval. Candidate count and selection count must remain distinct.')+
      card('Learning prompt',r'Before running a command, identify what can be read automatically and what must wait for a separate exact-file decision.'))
    bodies.append(card('Problem statement',r'Execute supported natural-language discovery and collection goals across selected websites while preserving constraints, reporting incomplete work, and preventing unsupported or unintended file operations.')+
      pic('safety_gate.pdf','Validation and permission are independent of a model confidence score.')+
      table(['Requirement','Check in the project','Unsafe shortcut to avoid'],[['Meaning','Separate topic, counts, dates and actions','Reduce everything to DOWNLOAD_FILE'],['Source','Use observed records and URLs','Invent papers or document links'],['Grounding','DOM relevance or checked YOLO target','Click a confident but unrelated box'],['Files','Bind URL, destination and byte limit','Treat a selected checkbox as approval'],['Outcome','Keep partial and blocked states','Assume success after a table appears']])+r'\vfill'+pair(pic('project_pending_approval.png','Recorded selection screen; selection alone is not download approval.'),card('Read a pending target',r'Check the exact source URL, filename, destination and byte limit. A model score or selected checkbox cannot authorize the file. The separate decision is retained in the execution record.'))+r'\vfill'+
      pic('browser_outcomes.pdf','First attempts: seven complete, four partial and three service-blocked cases. Retests are retained separately.')+
      card('Open issue, retained honestly',r'The shorter automatic documentation command still failed. A conversational collection retained ten records but verified only five pages. Neither outcome was converted to a full success.'))
    bodies.append(r'The project integrates established methods. The diagram below is a reading timeline, not a claim that NeuroPilot introduced these architectures.'+
      pic('literature_timeline.pdf','Reference numbers match page 10. The 2026 endpoint denotes local project evaluation, not a publication claim.')+
      table(['Foundation','How it is used','What it does not establish'],[['LSTM / bidirectional context [1,2]','A shared encoder for command tokens','Ordered multi-resource planning'],['CNN / YOLO [3,4,9]','Viewport control proposals','Correct semantic action selection'],['BIO sequence labels [5]','Typed entity spans','Human-gold annotation quality'],['Mind2Web / WebUI [6,7]','Supplementary development resources','Approved six-class detector labels'],['Reasoning + acting [8]','Structured proposals before actions','Permission to run arbitrary operations'],['Schema / locators [11,13]','Restricted plans and target checks','Reliability on every website']])+r'\vfill'+pic('actual_yolo_excerpt.pdf','A retained project detector visualization. Citing the architecture does not establish the accuracy of these outputs.',30)+r'\vfill'+
      pic('models.pdf','The implemented networks remain separate; the LLM is externally pretrained, not trained in this project.')+
      card('Literature takeaway',r'Language representation, visual localization and action authorization solve different problems. Evidence from one layer must not be reported as end-to-end task accuracy.'))
    bodies.append(pic('workflow.pdf','Explicit decision branches: unsupported goals stop; source inspection precedes any file decision. Approval does not come from the LLM.')+
      table(['Stage','Recorded output','Failure behavior'],[['Interpret / validate','Raw prediction plus structured goal','Clarify/refuse unsupported schema'],['Discover / rank','Candidate pool and selected records','Disclose missing candidates'],['Open / ground','Visited URL and action postcondition','Bounded retries or clarification'],['Approve / verify','Exact target, parser result and SHA-256','Do not save malformed or unauthorized files']])+r'\vfill'+
      pic('dataset_composition.pdf','Frozen silver corpus: 6,018 atomic and 1,311 compound records. Atomic validation and diagnostic partitions are distinct.')+
      card('Preprocessing checks',r'The current validator found zero exact duplicates, group overlap, generated-entity overlap, BIO alignment errors or goal-schema errors across 7,329 records. These checks do not substitute for human review.'))
    bodies.append(card('Contribution',r'The contribution is a bounded engineering integration: automatic source selection, separate multi-resource goals, genuine source records, checked grounding, exact-file approval and evidence-preserving reports. It is not a novel foundational network.')+
      table(['Approach','Strength','Material limitation'],[['Manual browsing','Flexible human interpretation','Repeated source and file handling'],['Fixed selectors','Predictable on known pages','Maintenance when structure changes'],['NeuroPilot','Validated goals and recorded decisions','Service dependence and weak visual transfer']])+r'\vfill'+
      pair(pic('project_dataset_metadata_excerpt.png','Actual selected dataset and CSV format.'),pic('project_repository_metadata_excerpt.png','Actual repository metadata and README.'))+
      pic('grounding.pdf','A missing DOM target can lead to checked visual grounding. Ambiguous visual matches remain refused.')+r'\vfill'+
      table(['Observed combined workflow','Result'],[['Latest image-classification collection','3 papers + 2 datasets; 5 verified pages'],['Coordinator status','PARTIAL: dataset pool shortfall retained'],['Human intervention','Read-only stages automatic; file decisions explicit']])+
      card('Why the distinction matters',r'Correctly retaining partial work and preventing an unrelated click are useful behaviors. They are not equivalent to improving neural AP, removing every user intervention or proving a causal speed gain.'))
    bodies.append(pic('models.pdf','Active BiLSTM: 318,872 parameters. Separate candidate: 249,432 parameters, not promoted.')+
      table(['Configuration','Active BiLSTM','Candidate'],[['Embedding / hidden per direction','128 / 128','96 / 96'],['Dropout / batch','0.20 / 32','0.15 / 64'],['Learning rate','0.001','0.0015'],['Role','Current CPU baseline','Retained experimental checkpoint']])+
      r'\[\mathcal L=\mathcal L_{\rm intent}+\mathcal L_{\rm BIO},\qquad \lambda_{\rm slot}=1.\]'+
      card('Sequence implementation',r'One bidirectional LSTM feeds a seven-way intent head and a 17-way BIO head. Packed sequences handle length; padded slot targets are ignored. The calibrated threshold is based on silver validation, not compound-plan confidence.')+r'\vfill'+
      pic('actual_yolo_excerpt.pdf','Actual recorded detector boxes/confidences. A visual click used the LINK target plus a browser hit-test.',32)+
      pic('class_results.pdf','Mixed validation AP50 only. External support is missing for three classes; the model remains provisional.',28)+
      card('Six preserved classes',r'SEARCH\_INPUT, BUTTON, LINK, TAB, MENU and DOWNLOAD\_CONTROL. YOLO11n runs at 416-pixel CPU input. Missing classes in later provisional proposals still block clean retraining.'))
    case_rows=[]
    labels={'research':'Research','dataset':'Dataset','repository':'Repositories','combined':'Multi-source','documentation':'Python docs','conversational':'Conversational'}
    for r in runs:
        if r['test'] not in labels:continue
        v=r['result'];s=v.get('summary',{});status='PASS' if v['status']=='SUCCESS' else 'PARTIAL'
        case_rows.append([labels[r['test']],str(s.get('selected',0)),str(s.get('verified_results',0)),status])
    bodies.append(pic('language_results.pdf','Same 116 silver diagnostic inputs; SVM has no slot head. Legacy validation is a separate cohort.')+
      pic('visual_results.pdf','Historical detector validation cohorts are reported separately; external performance cannot be inferred from fixtures.')+
      table(['Latest real Chrome case','Retained','Verified','Status'],case_rows,'Xrrl')+
      table(['Recorded check','Actual result'],[['Final focused regression','93 passed; one dependency warning'],['First typed-instruction cohort','14 cases: 7 PASS / 4 PARTIAL / 3 BLOCKED'],['Latest per-case states after targeted retests','9 PASS / 4 PARTIAL / 1 FAIL'],['Five research paraphrases','5/5 checked explicit constraints in latest attempts']])+r'\vfill'+
      card('Interpretation',r'Tests overlap and are not added. No percentage pools unlike workloads. Diagnostic labels remain silver. The original stays active because legacy intent F1 falls from 0.9457 to 0.8832 for the candidate.'))
    bodies.append(card('Measured conclusion',r'NeuroPilot demonstrates bounded discovery, source-backed pages, exact-file decisions and verified exports. Partial page verification, one unresolved documentation command, provider outages and weak external visual transfer remain material limitations.')+
      pic('project_verified_source_exports.png','Real file links from the retained authorized batch. Three Chrome-exported PDFs matched their original bytes; this is not a new external download.')+
      table(['Completed evidence','Remaining work'],[['93 focused tests plus genuine browser traces','Independent human-authored acceptance tasks'],['Frozen language corpora and matched comparisons','Review silver labels and investigate legacy/OOS regression'],['Actual YOLO hit-test and guarded refusal','Complete missing classes and external layouts'],['Synthetic voice transcript/edit/execute path','Physical microphone execution remains unverified']])+r'\vfill'+table(['Next experiment','Acceptance evidence to record'],[['Instruction understanding','Independent human-written commands and exact constraints'],['Visual transfer','Complete six-class labels on unseen page families'],['Voice path','Physical microphone transcript, edited input and final status']])+r'\vfill'+
      pic('roadmap.pdf','Future acceptance sequence. No new model training or automatic promotion is implied.')+
      card('Dataset readiness is not model readiness',r'The later visual collection has 47 unique screenshots, 1,238 provisional boxes, three classes without proposals and zero human approvals. Improve completeness and review duplicates before any detector retraining.')+
      card('Study exercise',r'Select one limitation and write a measurable acceptance condition in the note field. Personal study checkboxes below never change training labels, recorded approvals or application state.'))
    return bodies

REFERENCES=[
 ('S. Hochreiter and J. Schmidhuber. Long Short-Term Memory. Neural Computation 9(8), 1735-1780, 1997.','https://doi.org/10.1162/neco.1997.9.8.1735'),
 ('M. Schuster and K. K. Paliwal. Bidirectional recurrent neural networks. IEEE TSP 45(11), 2673-2681, 1997.','https://doi.org/10.1109/78.650093'),
 ('Y. LeCun et al. Gradient-based learning applied to document recognition. Proceedings of the IEEE 86(11), 2278-2324, 1998.','https://doi.org/10.1109/5.726791'),
 ('J. Redmon et al. You Only Look Once: Unified, Real-Time Object Detection. CVPR, 779-788, 2016.','https://doi.org/10.1109/CVPR.2016.91'),
 ('G. Lample et al. Neural Architectures for Named Entity Recognition. NAACL-HLT, 260-270, 2016.','https://doi.org/10.18653/v1/N16-1030'),
 ('X. Deng et al. Mind2Web: Towards a Generalist Agent for the Web. NeurIPS 36, 2023.','https://arxiv.org/abs/2306.06070'),
 ('J. Wu et al. WebUI: A Dataset for Enhancing Visual UI Understanding with Web Semantics. CHI, Article 286, 2023.','https://doi.org/10.1145/3544548.3581158'),
 ('S. Yao et al. ReAct: Synergizing Reasoning and Acting in Language Models. ICLR, 2023.','https://openreview.net/forum?id=WE_vluYUL-X'),
 ('Ultralytics. YOLO11 model documentation.','https://docs.ultralytics.com/models/yolo11/'),
 ('PyTorch Contributors. torch.nn.LSTM, version 2.7 documentation.','https://docs.pytorch.org/docs/2.7/generated/torch.nn.LSTM.html'),
 ('Microsoft. Locators, Playwright for Python documentation.','https://playwright.dev/python/docs/locators'),
 ('Gradio Team. Blocks, official documentation.','https://www.gradio.app/main/docs/gradio/blocks'),
 ('JSON Schema. Draft 2020-12 specification.','https://json-schema.org/draft/2020-12'),
 ('NeuroPilot project. Retained source, manifests and current evaluation evidence. Local snapshot verified 8 December 2026.','interactive_manual.html#s10')]

def latex():
    bodies=pdf_body();refs=''
    for i,(text,url) in enumerate(REFERENCES,1):refs+=f'\\hypertarget{{ref{i}}}{{}}\\noindent\\textbf{{[{i}]}} '+esc(text)+f' \\href{{{url}}}{{\\textcolor{{teal}}{{Open source}}}}\\par\\smallskip\n'
    bodies.append('{\\fontsize{9.2}{11.2}\\selectfont '+refs+'}'+pic('evidence_map.pdf','Reading progression: sources explain methods; retained local records support project-specific claims.')+r'\vfill'+table(['Claim to verify','Record to inspect','Reading question'],[['Language score','Matched cohort and span metrics','Are labels silver or gold?'],['Visual score','Per-class and site-specific validation','Is external support complete?'],['Browser result','Case trace and visited URL','Was the postcondition met?'],['Saved file','Exact receipt, parser result and hash','Are these the approved bytes?']])+card('Evidence-reading exercise',r'Choose one result on page 8. Find its cohort, denominator and outcome definition before comparing it with another result. Use the companion to filter recorded cases and export the visible rows; study responses never change those records.')+r'\vfill'+table(['Reading path','Pages / evidence'],[['Foundations to implementation','4 -> 7 -> 8'],['From goal to safe action','2 -> 3 -> 5 -> 6'],['Evidence to next experiment','8 -> 9 -> 10'],['Raw evaluation and image provenance','IEEE_LaTeX_Final/evidence/; project_image_provenance.json']])+card('Use the evidence bundle',r'Model scores are retained historical results. New browser checks, current image captures and study responses are separate. Open the offline HTML companion for interactive charts, case filters and expandable explanations.'))
    pre=r'''\documentclass[10pt,a4paper]{article}
\usepackage[T1]{fontenc}
\usepackage{newtxtext,newtxmath,amsmath,graphicx,tabularx,array,booktabs,xcolor}
\usepackage[top=15mm,bottom=12mm,left=14mm,right=14mm]{geometry}
\usepackage[hidelinks]{hyperref}
\definecolor{navy}{HTML}{24324A}\definecolor{teal}{HTML}{237C83}\definecolor{berry}{HTML}{792D48}\definecolor{panel}{HTML}{F0F4F7}
\setlength{\parindent}{0pt}\setlength{\parskip}{4pt}
\pagestyle{empty}\hypersetup{pdftitle={NeuroPilot - Full-page Interactive ANN/DL Manual},pdfauthor={Nithesh B S}}
\setlength{\tabcolsep}{5pt}\renewcommand{\arraystretch}{1.13}
\newcommand{\card}[2]{\begingroup\setlength{\fboxsep}{6pt}\colorbox{panel}{\parbox{\dimexpr\linewidth-12pt}{\textcolor{navy}{\textbf{#1}}\par #2}}\endgroup\par\smallskip}
\newcommand{\img}[2]{\includegraphics[width=\linewidth]{assets/#1}\par{\fontsize{8.5}{10}\selectfont\textcolor{navy}{#2}}\par\smallskip}
\newcommand{\pair}[2]{\begin{minipage}[t]{.487\linewidth}\vspace{0pt}#1\end{minipage}\hfill\begin{minipage}[t]{.487\linewidth}\vspace{0pt}#2\end{minipage}\par\smallskip}
\begin{document}\begin{Form}
'''
    pages=[]
    for i,(title,subtitle,body) in enumerate(zip(TITLE,SUB,bodies),1):
        nav=' '.join('\\hyperlink{p'+str(j)+'}{\\fcolorbox{teal}{'+('panel' if j==i else 'white')+'}{\\makebox[8mm]{'+f'{j:02d}'+'}}}' for j in range(1,11))
        header=f'\\hypertarget{{p{i}}}{{}}\\pdfbookmark[0]{{{i:02d} {title}}}{{chapter{i}}}\n'+r'{\small\textcolor{teal}{NEUROPILOT / ANN-DL LAB MANUAL}\hfill Nithesh B S | 1RV24CI080}\par'+f'{{\\fontsize{{21}}{{23}}\\selectfont\\textcolor{{navy}}{{\\textbf{{{i:02d} / {title}}}}}}}\\par\n'+f'{{\\small\\textcolor{{navy}}{{{subtitle}}}}}\\par\smallskip\n'+f'{{\\fontsize{{9}}{{10}}\\selectfont {nav}}}\\par\smallskip\n'
        # A fixed body balances the page vertically; no shrinking or clipping.
        study=f'\\textcolor{{teal}}{{\\rule{{\\linewidth}}{{.5pt}}}}\\par{{\\small Study only: \\CheckBox[name=read{i},width=9pt,height=9pt]{{Read}}\\quad\\CheckBox[name=revisit{i},width=9pt,height=9pt]{{Revisit}}\\hfill No application approval is recorded.}}\\par\n'+f'{{\\small Note: \\TextField[name=note{i},width=164mm,height=14pt,bordercolor={{.60 .67 .72}},backgroundcolor={{.98 .99 1}}]{{}}}}\\par\n'
        footer=f'{{\\small\\hyperlink{{p{max(1,i-1)}}}{{Previous}}\\quad\\hyperlink{{p1}}{{Overview}}\\quad\\hyperlink{{p{min(10,i+1)}}}{{Next}}\\hfill {i:02d} / 10}}'
        pages.append(header+'\\begin{minipage}[t][218mm][t]{\\textwidth}\\fontsize{10.5}{12.8}\\selectfont\n'+body+'\n\\end{minipage}\\par\smallskip\n'+study+footer+('\\newpage\n' if i<10 else '\n'))
    (P/'main.tex').write_text(pre+'\n'.join(pages)+'\\end{Form}\\end{document}\n',encoding='utf-8')
    return bodies

if __name__=='__main__':
    P.mkdir(exist_ok=True);latex();print('LaTeX: ten visual chapters, 30 personal study fields; no project changes.')
