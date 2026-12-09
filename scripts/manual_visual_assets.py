"""Vector manual visuals from frozen project evidence; no model or data mutation."""
from pathlib import Path
import json,shutil
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch,Polygon
from matplotlib.path import Path as MplPath
import numpy as np

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'reports/ANNDL_Interactive_Manual';A=OUT/'assets'
A.mkdir(parents=True,exist_ok=True)
FACTS=json.loads((ROOT/'reports/IEEE_LaTeX_Final/evidence/verified_facts.json').read_text())
COLORS=['#792d48','#237c83','#b58132','#586ba5'];INK='#24324a'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':INK,'text.color':INK,'pdf.fonttype':42,'svg.fonttype':'none'})
def save(fig,name):
    for ext in ['pdf','svg']:fig.savefig(A/(name+'.'+ext),bbox_inches='tight',pad_inches=.08)
    plt.close(fig)
def flow(name,nodes,edges,size=(7.15,2.3)):
    fig,ax=plt.subplots(figsize=size);ax.set_position([.02,.02,.96,.96]);ax.set_xlim(0,100);ax.set_ylim(0,100);ax.axis('off')
    for key,(x,y,w,h,label,kind) in nodes.items():
        if kind=='decision':patch=Polygon([(x+w/2,y+h),(x+w,y+h/2),(x+w/2,y),(x,y+h/2)],fc='#fff1d7',ec=COLORS[2],lw=1.1)
        else:patch=FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.25,rounding_size=2',fc={'action':'#e7f2f3','result':'#eee8f1','stop':'#f7e3e9'}.get(kind,'#f0f3f7'),ec={'action':COLORS[1],'result':COLORS[3],'stop':COLORS[0]}.get(kind,INK),lw=1.05)
        patch.set_gid('node-'+key);ax.add_patch(patch);txt=ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=9);txt.set_gid('label-'+key)
    for edge in edges:
        a,b,label,*extra=edge;na=nodes[a];nb=nodes[b];ca=np.array([na[0]+na[2]/2,na[1]+na[3]/2]);cb=np.array([nb[0]+nb[2]/2,nb[1]+nb[3]/2]);delta=cb-ca
        if abs(delta[0])>abs(delta[1]):ca[0]+=np.sign(delta[0])*na[2]/2;cb[0]-=np.sign(delta[0])*nb[2]/2
        else:ca[1]+=np.sign(delta[1])*na[3]/2;cb[1]-=np.sign(delta[1])*nb[3]/2
        rad=extra[0] if extra else 0
        if isinstance(rad,dict):
            points=rad['points'];path=MplPath(points,[MplPath.MOVETO]+[MplPath.LINETO]*(len(points)-1))
            arrow=FancyArrowPatch(path=path,arrowstyle='-|>',mutation_scale=11,color=INK,lw=1.05)
        else:arrow=FancyArrowPatch(ca,cb,arrowstyle='-|>',mutation_scale=11,color=INK,lw=1.05,connectionstyle=f'arc3,rad={rad}',shrinkA=3,shrinkB=3)
        ax.add_patch(arrow)
        if label:
            pos=(ca+cb)/2;ax.text(pos[0]+1.5,pos[1]+2,label,fontsize=8,color=INK,bbox={'facecolor':'white','edgecolor':'none','pad':.3})
    save(fig,name)

def main():
    flow('overview',{'i':(34,79,32,17,'Instruction\nTyped or edited voice','neutral'),'n':(2,52,29,17,'CPU BiLSTM\nIntent + BIO slots','action'),'l':(69,52,29,17,'External LLM\nStructured goal','action'),'p':(34,27,32,17,'Restricted plan\nSources + constraints','neutral'),'b':(2,2,29,17,'Chrome execution\nDOM / YOLO','action'),'d':(35,2,30,17,'Exact-file approval\nVerify saved bytes','result'),'r':(69,2,29,17,'Results + reports\nTraceable evidence','result')},[('i','n',''),('i','l',''),('n','p',''),('l','p',''),('p','b',''),('b','d',''),('d','r','')],(7.15,2.4))
    flow('research_steps',{'a':(2,30,17,44,'Goal\n+ count','neutral'),'b':(22,30,17,44,'Choose\nsource','action'),'c':(42,30,17,44,'Rank\nrecords','action'),'d':(62,30,17,44,'Verify\npages','action'),'e':(82,30,16,44,'Approve\nfiles','result')},[('a','b',''),('b','c',''),('c','d',''),('d','e','')],(7.15,1.2))
    flow('safety_gate',{'a':(3,37,26,25,'Proposed action','neutral'),'v':(37,30,26,39,'Schema +\npermission valid?','decision'),'yes':(73,64,24,23,'Bounded execution','action'),'no':(73,7,24,23,'Clarify / refuse','stop')},[('a','v',''),('v','yes','Yes'),('v','no','No')],(7.15,1.6))
    flow('workflow',{'i':(2,77,19,16,'Instruction\n+ context','neutral'),'v':(27,72,20,26,'Valid plan?','decision'),'x':(2,45,19,16,'Clarify / refuse','stop'),'s':(55,77,19,16,'Adapters\n+ ranked pool','action'),'p':(80,77,18,16,'Verify\nsource pages','action'),'f':(80,43,18,22,'Files\nrequested?','decision'),'report':(80,4,18,14,'Export\nresults + trace','result'),'a':(53,39,21,28,'Exact user\napproval?','decision'),'wait':(53,8,21,14,'Wait for user','stop'),'d':(27,44,20,16,'Save + parse\n+ hash','action')},[('i','v',''),('v','x','No'),('v','s','Yes'),('s','p',''),('p','f',''),('f','report','No'),('f','a','Yes'),('a','wait','No'),('a','d','Yes'),('d','report','',{'points':[(37,44),(37,1),(89,1),(89,4)]})],(7.15,3.45))
    flow('grounding',{'d':(3,64,29,23,'DOM / accessibility','action'),'q':(38,56,26,36,'Unique relevant\ntarget?','decision'),'run':(73,64,24,23,'Execute + verify','result'),'vision':(38,9,26,23,'YOLO + hit-test\n+ label guard','action'),'stop':(73,9,24,23,'Ambiguous?\nAsk to clarify','stop')},[('d','q',''),('q','run','Yes'),('q','vision','No'),('vision','run','Match'),('vision','stop','No match')],(7.15,2.0))
    flow('models',{'t':(2,70,28,24,'Tokens + offsets\nEmbedding: 128-D','neutral'),'h':(36,70,28,24,'BiLSTM\n128 / direction','action'),'i':(72,75,26,19,'7-way intent head','result'),'s':(72,44,26,19,'17-way BIO head','result'),'v':(2,8,28,25,'Viewport screenshot','neutral'),'y':(36,8,28,25,'YOLO11n\nCPU, 416 px','action'),'o':(72,8,26,25,'Six UI classes\nBoxes + confidence','result')},[('t','h',''),('h','i',''),('h','s',''),('v','y',''),('y','o','')],(7.15,2.0))
    flow('roadmap',{'a':(2,29,22,44,'Human review\n+ complete labels','neutral'),'b':(28,29,22,44,'Site-disjoint\nevaluation','action'),'c':(54,29,22,44,'Regression +\nsafety checks','action'),'d':(80,29,18,44,'Conditional\npromotion','result')},[('a','b',''),('b','c',''),('c','d','')],(7.15,1.35))
    flow('evidence_map',{'a':(2,33,22,36,'Foundations\nReferences 1-5','neutral'),'b':(28,33,22,36,'Web resources\nReferences 6-8','action'),'c':(54,33,22,36,'Implementation\nReferences 9-13','action'),'d':(80,33,18,36,'Local evidence\nReference 14','result')},[('a','b',''),('b','c',''),('c','d','')],(7.15,1.1))
    fig,ax=plt.subplots(figsize=(7.15,1.7));ax.set_xlim(1994,2027);ax.set_ylim(-.1,1.1);ax.axis('off');ax.plot([1997,2026],[.5,.5],color='#becad4',lw=3)
    entries=[(1997,'LSTM / BiRNN\n[1, 2]',.78),(1998,'CNN features\n[3]',.15),(2016,'YOLO / BIO\n[4, 5]',.78),(2023,'Web agents\n[6-8]',.15),(2026,'Local evaluation\n[14]',.78)]
    for yr,label,y in entries:ax.scatter(yr,.5,s=48,c=COLORS[0],zorder=5);ax.plot([yr,yr],[.5,y],c=COLORS[1],lw=1);ax.text(yr,y,str(yr)+'\n'+label,ha='center',va='center',fontsize=9)
    save(fig,'literature_timeline')
    m=FACTS['dataset_manifest'];fig,axs=plt.subplots(1,2,figsize=(7.15,1.75),layout='constrained')
    axs[0].barh(['Atomic','Compound'],[m['compatible_atomic'],m['compound_instructions']],color=COLORS[:2]);axs[0].set_xlim(0,7200);axs[0].set_title('7,329 silver instructions',fontsize=10);axs[0].set_xlabel('Records')
    for bar in axs[0].patches:axs[0].text(bar.get_width()+80,bar.get_y()+bar.get_height()/2,f'{int(bar.get_width()):,}',va='center',fontsize=9)
    counts=[5574,328,116];axs[1].bar(['Train','Val.','Diagnostic'],counts,color=COLORS[:3]);axs[1].set_ylim(0,6800);axs[1].set_title('Atomic partitions',fontsize=10)
    for bar,v in zip(axs[1].patches,counts):axs[1].text(bar.get_x()+bar.get_width()/2,v+110,str(v),ha='center',fontsize=9)
    save(fig,'dataset_composition')
    old=FACTS['nlp_same_diagnostic']['old']['metrics'];new=FACTS['nlp_same_diagnostic']['new']['metrics'];svm=FACTS['svm_same_diagnostic']['metrics']
    fig,axs=plt.subplots(1,2,figsize=(7.15,2.0),layout='constrained')
    vals=[old['intent_macro_f1'],new['intent_macro_f1'],svm['intent_macro_f1']];bars=axs[0].bar(['Active','Candidate','SVM'],vals,color=COLORS[:3]);axs[0].bar_label(bars,fmt='%.3f',padding=3);axs[0].set_ylim(0,1.13);axs[0].set_title('Intent macro-F1: same 116 silver inputs',fontsize=9)
    x=np.arange(2);legacy=FACTS['nlp_validation_cohorts']['template_generated']
    for i,(label,data) in enumerate([('116 diagnostic',FACTS['nlp_same_diagnostic']),('168 legacy val.',legacy)]):
        vals=[data[k]['metrics']['slot_entity_f1'] for k in ['old','new']];bars=axs[1].bar(x+(i-.5)*.32,vals,.32,label=label,color=COLORS[i]);axs[1].bar_label(bars,fmt='%.3f',fontsize=8,padding=3)
    axs[1].set_xticks(x,['Active','Candidate']);axs[1].set_ylim(0,1.2);axs[1].set_title('Exact slot-span F1',fontsize=10);axs[1].legend(fontsize=6,loc='upper center',ncol=2);save(fig,'language_results')
    cohorts=FACTS['yolo_validation']['cohorts'];fig,axs=plt.subplots(1,2,figsize=(7.15,1.85),layout='constrained')
    for ax,metric,title in [(axs[0],'metrics/mAP50(B)','AP50'),(axs[1],'metrics/mAP50-95(B)','AP50-95')]:
        vals=[cohorts[k]['metrics'][metric] for k in ['source_local_fixture','all','source_external_website']];bars=ax.bar(['Fixture (12)','Mixed (24)','External (12)'],vals,color=COLORS[:3]);ax.bar_label(bars,fmt='%.3f',padding=3);ax.set_ylim(0,.9 if title=='AP50' else .65);ax.set_title(title,fontsize=10)
    save(fig,'visual_results')
    fig,ax=plt.subplots(figsize=(7.15,1.5),layout='constrained');labels=['PASS','PARTIAL','FAIL','BLOCKED'];bars=ax.barh(labels,[7,4,0,3],color=[COLORS[1],COLORS[2],COLORS[0],COLORS[3]]);ax.bar_label(bars,padding=3);ax.set_xlim(0,9);ax.invert_yaxis();ax.set_xlabel('First-attempt cases, n=14 (not a pooled success rate)');save(fig,'browser_outcomes')
    fig,ax=plt.subplots(figsize=(7.15,1.4),layout='constrained');classes=cohorts['all']['per_class'];vals=[v['map50'] for v in classes.values()];bars=ax.bar(['Search','Button','Link','Tab','Menu','Download'],vals,color=COLORS[1]);ax.bar_label(bars,fmt='%.3f',padding=2,fontsize=8);ax.set_ylim(0,1.18);ax.set_title('Six-class AP50: mixed 24-image validation only',fontsize=10);save(fig,'class_results')
    for name in ['research_results_excerpt.png','project_dataset_metadata_excerpt.png','project_repository_metadata_excerpt.png','project_pending_approval.png','project_verified_source_exports.png']:
        shutil.copyfile(ROOT/'reports/IEEE_LaTeX_Final/screenshots'/name,A/name)
    shutil.copyfile(ROOT/'reports/IEEE_LaTeX_Final/figures/actual_yolo_excerpt.pdf',A/'actual_yolo_excerpt.pdf')
    # Include the genuine screenshot background for the interactive companion.
    shutil.copyfile(ROOT/'reports/IEEE_LaTeX_Final/evidence/visual_grounding/overview/yolo_overlay.png',A/'yolo_overlay.png')
    print('Vector assets:',len(list(A.glob('*.pdf'))),'project images:',len(list(A.glob('*.png'))))

if __name__=='__main__':main()
