from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1];O=ROOT/'reports/ANNDL_Manual_Final';L=O/'IEEE_LaTeX'
# Redraw results with compact axes, preserving the recorded values and readable fonts.
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
facts=json.loads((O/'evidence/verified_facts.json').read_text())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
old=facts['nlp_same_diagnostic']['old']['metrics'];new=facts['nlp_same_diagnostic']['new']['metrics'];svm=facts['svm_same_diagnostic']['metrics']
fig,axs=plt.subplots(1,2,figsize=(7.15,1.45),layout='constrained')
for ax,title in zip(axs,['Intent macro-F1 (116 silver)','Exact slot-span F1']):ax.set_title(title,fontsize=9);ax.set_ylim(0,1.35)
bars=axs[0].bar(['Original','Candidate','SVM'],[old['intent_macro_f1'],new['intent_macro_f1'],svm['intent_macro_f1']],color=['#555555','#237c83','#b58132']);axs[0].bar_label(bars,fmt='%.3f',fontsize=8,padding=2)
x=np.arange(2)
for j,(label,d) in enumerate([('116 diagnostic',facts['nlp_same_diagnostic']),('168 legacy',facts['nlp_validation_cohorts']['template_generated'])]):
 bars=axs[1].bar(x+(j-.5)*.32,[d[k]['metrics']['slot_entity_f1'] for k in ['old','new']],.32,label=label,color=['#555555','#237c83'][j]);axs[1].bar_label(bars,fmt='%.3f',fontsize=7,padding=2)
axs[1].set_xticks(x,['Original','Candidate']);axs[1].legend(fontsize=5.5,ncol=2,loc='upper center')
for ext in ['pdf','svg','png']:fig.savefig(L/'figures'/('language_results.'+ext),bbox_inches='tight',dpi=300)
plt.close(fig)
fig,axs=plt.subplots(1,2,figsize=(7.15,1.4),layout='constrained')
for ax,metric,title in zip(axs,['metrics/mAP50(B)','metrics/mAP50-95(B)'],['AP50','AP50-95']):
 vals=[facts['yolo_validation']['cohorts'][k]['metrics'][metric] for k in ['source_local_fixture','all','source_external_website']];bars=ax.bar(['Fixture (12)','Mixed (24)','External (12)'],vals,color=['#555555','#237c83','#b58132']);ax.bar_label(bars,fmt='%.3f',fontsize=8,padding=2);ax.set_ylim(0,.9 if title=='AP50' else .65);ax.set_title(title,fontsize=9)
for ext in ['pdf','svg','png']:fig.savefig(L/'figures'/('visual_results.'+ext),bbox_inches='tight',dpi=300)
plt.close(fig)
