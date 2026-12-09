from pathlib import Path
import ast,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import manual_visual_assets as m
m.A=ROOT/'reports/ANNDL_Manual_Final/IEEE_LaTeX/figures'
tree=ast.parse((ROOT/'scripts/manual_visual_assets.py').read_text())
for node in ast.walk(tree):
 if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='flow' and isinstance(node.args[0],ast.Constant) and node.args[0].value in ['overview','workflow','models']:
  name=node.args[0].value;vals=[ast.literal_eval(x) for x in node.args]
  labels={'overview':{'i':'Typed / voice\ninstruction','n':'CPU BiLSTM\nIntent / BIO','l':'External LLM\nGoal proposal','p':'Validated goal\nand sources','b':'Chrome\nDOM / YOLO','d':'File approval\nVerify bytes','r':'Reports /\ntrace'},'workflow':{'i':'Instruction\n+ context','s':'Adapters\n+ ranked\npool','p':'Verify\npages','x':'Clarify /\nrefuse','d':'Save +\nparse + hash','a':'Exact user\napproval?','f':'Request\nfiles?','wait':'Wait for\nuser','report':'Export\n+ trace'},'models':{'t':'Token IDs\n128-D vectors','i':'Intent head\n7 classes','s':'BIO head\n17 tags','v':'Viewport\nscreenshot','o':'Six classes\nBoxes / scores'}}[name]
  for k,label in labels.items():
   old=vals[1][k];vals[1][k]=old[:4]+(label,)+old[5:]
  vals[3]={'overview':(3.8,2.7),'workflow':(3.8,3.8),'models':(3.8,2.5)}[name];m.flow(*vals)
s=(ROOT/'scripts/academic_manual_plots.py').read_text(encoding='utf-8')
s=s.replace('ax.set_ylim(0,1.18)','ax.set_ylim(0,1.35)')
s=s.replace('plt.subplots(1,2','plt.subplots(2,1').replace('figsize=(7.15,1.45)','figsize=(3.8,3.1)').replace('figsize=(7.15,1.4)','figsize=(3.8,3.0)').replace("['pdf','svg','png']","['pdf','svg']")
exec(compile(s,str(ROOT/'scripts/academic_manual_plots.py'),'exec'),{'__file__':str(ROOT/'scripts/academic_manual_plots.py')})

# A column-native collection diagram with clear decision branches.
m.flow('workflow',{'i':(5,85,60,12,'Instruction + preprocessing','neutral'),'v':(5,68,60,12,'Validate structured plan','decision'),'p':(5,51,60,12,'Discover + verify pages','action'),'a':(5,31,60,15,'Exact file approval?','decision'),'s':(5,15,60,11,'Save / parse / hash','action'),'r':(5,0,60,11,'Report results + trace','result'),'x':(77,68,21,12,'Clarify /\nrefuse','stop'),'w':(77,32,21,13,'Wait for\nuser','stop')},[('i','v',''),('v','p','Yes'),('v','x','No'),('p','a',''),('a','s','Yes'),('a','w','No'),('s','r','')],(3.8,4.0))
