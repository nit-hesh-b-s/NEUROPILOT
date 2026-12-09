"""Build vector research figures and tables exclusively from retained/current evidence."""
from pathlib import Path
import json,collections,csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch,Rectangle
ROOT=Path(__file__).resolve().parents[1];P=ROOT/'reports/IEEE_LaTeX_Final';E=P/'evidence';F=P/'figures';F.mkdir(exist_ok=True)
read=lambda p:json.loads(p.read_text(encoding='utf-8'))
facts=read(E/'verified_facts.json');initial=read(E/'current_app.json');retests=read(E/'current_app_retest.json')
final={r['test']:r for r in initial};final.update({r['test']:r for r in retests})
names={'research':'Research','dataset':'Dataset','repository':'Repositories','combined':'Multi-source','documentation':'Python docs','conversational':'Conversational',
 **{'phrasing'+str(i):'Phrasing '+str(i) for i in range(1,6)},'auto_research':'Auto paper','auto_dataset':'Auto dataset','auto_documentation':'Auto docs'}
colors=['#792d48','#348c94','#b68744','#6375ac'];plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'axes.titleweight':'bold'})
def export(fig,name):fig.savefig(F/(name+'.pdf'),bbox_inches='tight');plt.close(fig)
# Print-readable overlay excerpt, using actual recorded coordinates/classes/scores.
from PIL import Image
visual=E/'visual_grounding/overview';pred=read(visual/'yolo_detections.json')
x0,y0,x1,y1=80,300,760,435;crop=Image.open(visual/'yolo_input.png').crop((x0,y0,x1,y1))
fig,ax=plt.subplots(figsize=(3.4,1.1));ax.imshow(crop);ax.axis('off');ax.set_position([0,0,1,1])
for d in pred['detections']:
 a,b,c,e=d['bbox']
 if b>=y0 and c<=x1:
  ax.add_patch(Rectangle((a-x0,b-y0),c-a,e-b,fill=False,ec='#b82256',lw=1.3))
  ax.text(a-x0,max(3,b-y0-10),d['class']+' '+f"{d['confidence']:.3f}",fontsize=7.5,color='#792d48',bbox={'facecolor':'white','edgecolor':'none','alpha':.92,'pad':1})
export(fig,'actual_yolo_excerpt')
def diagram(name,nodes,edges,size=(7.05,2.5)):
 fig,ax=plt.subplots(figsize=size);ax.set_position([0,0,1,1]);ax.set_xlim(-.025,1.025);ax.set_ylim(0,1);ax.axis('off')
 for i,(text,x,y,w,h) in enumerate(nodes):
  ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.012,rounding_size=0.02',fc=['#f4e7ed','#e6f1f2','#f8f0df'][i%3],ec=colors[i%3],lw=.9))
  ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=8)
 for a,b in edges:
  A=nodes[a];B=nodes[b];x=A[1]+A[3]/2;y=A[2]+A[4]/2;xx=B[1]+B[3]/2;yy=B[2]+B[4]/2
  if abs(x-xx)>abs(y-yy):x+=A[3]/2*(1 if xx>x else -1);xx-=B[3]/2*(1 if xx>x else -1)
  else:y+=A[4]/2*(1 if yy>y else -1);yy-=B[4]/2*(1 if yy>y else -1)
  ax.add_patch(FancyArrowPatch((x,y),(xx,yy),arrowstyle='-|>',mutation_scale=9,color='#56616d',lw=.9))
 export(fig,name)
diagram('architecture',[
 ('Instruction\ntyped or editable voice',.37,.80,.26,.16),('CPU BiLSTM\nAtomic intent + BIO',.02,.56,.26,.16),('External LLM\nGoal proposal',.72,.56,.26,.16),
 ('Schema, action and\nsource validation',.37,.32,.26,.16),('Adapters + search\nRank candidate pool',.72,.06,.26,.16),
 ('Chrome executor\nDOM / YOLO grounding',.37,.06,.26,.16),('Exact approval\nSave, verify, report',.02,.06,.26,.16)],[(0,1),(0,2),(1,3),(2,3),(3,4),(4,5),(5,6)],(7.05,2.6))
diagram('bilstm_architecture',[
 ('Tokens + character offsets',.08,.82,.84,.13),('Embedding 128 + dropout',.08,.60,.84,.13),('Bidirectional LSTM: 128 per direction',.08,.38,.84,.13),
 ('Final hidden states\n7-way intent head',.01,.04,.45,.22),('All token states\n17-way BIO head',.54,.04,.45,.22)],[(0,1),(1,2),(2,3),(2,4)],(3.4,2.1))
diagram('grounding_flow',[
 ('DOM / accessibility candidates',.02,.80,.96,.15),('Unique relevant match?',.02,.56,.60,.15),('Execute',.74,.56,.24,.15),
 ('Otherwise: YOLO + browser hit-test',.02,.32,.96,.15),('Check label / ambiguity; click or clarify',.02,.08,.96,.15)],[(0,1),(1,2),(1,3),(3,4)],(3.4,1.8))
diagram('execution_workflow',[
 ('Interpret + validate',.02,.79,.96,.16),('Discover, rank and verify pages',.02,.55,.96,.16),('Await exact URL / path / size approval',.02,.31,.96,.16),('Download, validate and export trace',.02,.07,.96,.16)],[(0,1),(1,2),(2,3)],(3.4,1.8))

diag=facts['nlp_same_diagnostic'];svm=facts['svm_same_diagnostic']['metrics'];legacy=facts['nlp_validation_cohorts']['template_generated']
fig,axs=plt.subplots(1,2,figsize=(7.05,2.35),layout='constrained')
ax=axs[0];x=np.arange(3);values=[diag['old']['metrics']['intent_macro_f1'],diag['new']['metrics']['intent_macro_f1'],svm['intent_macro_f1']]
bars=ax.bar(x,values,color=colors[:3],width=.6);ax.bar_label(bars,fmt='%.3f',fontsize=8,padding=3);ax.set_xticks(x,['Active BiLSTM','Candidate BiLSTM','TF-IDF SVM']);ax.set_ylim(0,1.12);ax.set_ylabel('Macro-F1');ax.set_title('(a) Same 116 silver diagnostic inputs',fontsize=9)
ax=axs[1];x=np.arange(2);w=.32
for i,(name,data) in enumerate([('116 silver diagnostic',diag),('168 legacy validation',legacy)]):
 values=[data['old']['metrics']['slot_entity_f1'],data['new']['metrics']['slot_entity_f1']]
 bars=ax.bar(x+(i-.5)*w,values,w,label=name,color=colors[i]);ax.bar_label(bars,fmt='%.3f',fontsize=7,padding=3)
ax.set_xticks(x,['Active BiLSTM','Candidate BiLSTM']);ax.set_ylim(0,1.15);ax.set_ylabel('Exact slot-span F1');ax.legend(fontsize=7,loc='upper left');ax.set_title('(b) Improvements and legacy regression',fontsize=9);export(fig,'nlp_performance')

y=facts['yolo_validation']['cohorts'];fig,axs=plt.subplots(1,2,figsize=(7.05,2.6),layout='constrained');ax=axs[0]
cohorts=['source_local_fixture','all','source_external_website'];x=np.arange(3)
for i,(metric,label) in enumerate([('metrics/mAP50(B)','AP50'),('metrics/mAP50-95(B)','AP50–95')]):
 vals=[y[k]['metrics'][metric] for k in cohorts];bars=ax.bar(x+(i-.5)*.34,vals,.34,label=label,color=colors[i]);ax.bar_label(bars,fmt='%.3f',fontsize=7,padding=2)
ax.set_xticks(x,['Fixture (12)','Mixed (24)','External (12)']);ax.set_ylim(0,.9);ax.legend(fontsize=7);ax.set_title('(a) Separate validation cohorts',fontsize=9);ax.set_ylabel('Average precision')
ax=axs[1];classes=list(y['all']['per_class']);x=np.arange(len(classes));v=[y['all']['per_class'][c]['map50'] for c in classes];bars=ax.bar(x,v,color=colors[0]);ax.bar_label(bars,fmt='%.3f',fontsize=7,padding=2)
ax.set_xticks(x,['Search','Button','Link','Tab','Menu','Download'],rotation=25,ha='right');ax.set_ylim(0,1.18);ax.set_ylabel('AP50');ax.set_title('(b) Six-class mixed validation',fontsize=9);export(fig,'detector_performance')

def outcome(row):
 if row.get('classification')=='BLOCKED':return 'BLOCKED'
 r=row.get('result',{});error=r.get('error','')
 if 'LLM API HTTP' in error:return 'BLOCKED'
 s=r.get('status','').upper()
 return 'PASS' if s=='SUCCESS' else 'PARTIAL' if s in ['PARTIAL_SUCCESS','AWAITING_APPROVAL'] else 'FAIL'
fig,axs=plt.subplots(1,2,figsize=(7.05,3.0),layout='constrained')
count=collections.Counter(outcome(r) for r in initial);labels=['PASS','PARTIAL','FAIL','BLOCKED'];ax=axs[0];bars=ax.bar(labels,[count[k] for k in labels],color=['#348c94','#b68744','#9c4d53','#6375ac']);ax.bar_label(bars);ax.set_ylim(0,max(count.values())+2);ax.set_ylabel('First-attempt cases');ax.set_title('(a) Initial typed-instruction cohort, n=14',fontsize=9)
ax=axs[1];rows=list(final.values());ax.barh([names[r['test']] for r in rows],[r['elapsed_seconds'] for r in rows],color=[colors[0] if outcome(r)=='PASS' else colors[2] for r in rows]);ax.invert_yaxis();ax.set_xlabel('Observed wall time (s)');ax.set_title('(b) Latest recorded attempt per case',fontsize=9);ax.tick_params(axis='y',labelsize=7);export(fig,'browser_outcomes')
fig,ax=plt.subplots(figsize=(3.4,1.85),layout='constrained');bars=ax.bar(labels,[count[k] for k in labels],color=['#348c94','#b68744','#9c4d53','#6375ac']);ax.bar_label(bars);ax.set_ylim(0,max(count.values())+2);ax.set_ylabel('First-attempt cases');export(fig,'browser_status')
fig,ax=plt.subplots(figsize=(3.4,2.8),layout='constrained');ax.barh([names[r['test']] for r in rows],[r['elapsed_seconds'] for r in rows],color=colors[0]);ax.invert_yaxis();ax.set_xlabel('Observed wall time (s)');ax.tick_params(axis='y',labelsize=7);export(fig,'browser_latency')

def esc(x):
 return str(x).replace('&',r'\&').replace('%',r'\%').replace('_',r'\_').replace('#',r'\#')
lines=[]
for key,model in [('Active',diag['old']['metrics']),('Candidate',diag['new']['metrics']),('SVM',svm)]:
 lines.append(f"{key} & {model['intent_macro_f1']:.4f} & "+(f"{model['slot_entity_f1']:.4f}" if 'slot_entity_f1' in model else '--')+r' \\')
(P/'nlp_rows.tex').write_text('\n'.join(lines)+'\n')
requested={'research':'5 to 3','dataset':'3 to 1','repository':'5 to 3','combined':'3 + 2','documentation':'unspecified','conversational':'unspecified',**{'phrasing'+str(i):'2' for i in range(1,6)},'auto_research':'1','auto_dataset':'1','auto_documentation':'1'}
lines=[];csvrows=[]
for name,r in final.items():
 s=r.get('result',{});summary=s.get('summary',{});n=summary.get('selected',0);v=summary.get('verified_results',0);d=summary.get('downloaded_verified',0)
 lines.append(f"{esc(names[name])} & {requested[name]} & {n} & {v} & {d} & {r['elapsed_seconds']:.1f} & {outcome(r)}"+r' \\')
 csvrows.append({'test':name,'source':', '.join(str(x) for x in r.get('selected_sources',[]) if x),'requested':requested[name],'retrieved_retained':n,'verified':v,'downloads':d,'time_seconds':r['elapsed_seconds'],'status':outcome(r),'backend_status':s.get('status'),'trace_path':s.get('trace_path'),'screenshot':r.get('screenshot')})
(P/'browser_rows.tex').write_text('\n'.join(lines)+'\n')
(P/'nlp_table.tex').write_text('\\begin{tabular}{lrr}\\toprule\nModel & Intent macro-F1 & Exact span F1\\\\\\midrule\n'+(P/'nlp_rows.tex').read_text()+'\\bottomrule\\end{tabular}\n')
(P/'browser_table.tex').write_text('\\begin{tabular}{llrrrrl}\\toprule\nTest & Requested pool/selection & Retained & Verified & Downloads & Time (s) & Outcome\\\\\\midrule\n'+(P/'browser_rows.tex').read_text()+'\\bottomrule\\end{tabular}\n')
with (E/'test_summary.csv').open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=list(csvrows[0]));w.writeheader();w.writerows(csvrows)
checks=[]
for i in range(1,6):
 r=final['phrasing'+str(i)];p=r.get('parsed_plan') or {};goal=p.get('plan',{}).get('goal',{})
 checks.append({'test':r['test'],'count':goal.get('requested_count'),'source':goal.get('source'),'topic':goal.get('topic'),
  'open_abstracts':goal.get('open_abstracts'),'download_pdfs':goal.get('download_pdfs'),'generate_report':goal.get('generate_report'),
  'matches_explicit_constraints':goal.get('requested_count')==2 and goal.get('source')=='arxiv' and 'transformer' in goal.get('topic','').lower() and goal.get('open_abstracts') is True and goal.get('download_pdfs') is False and goal.get('generate_report') is True})
(E/'paraphrase_consistency.json').write_text(json.dumps({'checks':checks,'matching':sum(x['matches_explicit_constraints'] for x in checks),'total':len(checks),'scope':'automated explicit-constraint comparison; not human semantic relevance'},indent=2))
(E/'latest_app_results.json').write_text(json.dumps(list(final.values()),indent=2))
print('Vector figures',len(list(F.glob('*.pdf'))),'first-attempt outcomes',dict(count),'constraint checks',sum(x['matches_explicit_constraints'] for x in checks),'/',len(checks))
