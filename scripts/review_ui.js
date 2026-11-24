'use strict';
const $=id=>document.getElementById(id), clone=x=>JSON.parse(JSON.stringify(x));
const colors=['#d13232','#137ac4','#b66f00','#9a3ac0','#168b57','#d83286'];
let payload,mode='nlp',filtered=[],index=0,current=null,image=null,annotations=[],selected=-1,drawing=false,drag=null,loadVersion=0;
let decisions={vision:{},nlp:{},webui:{}},editingDrafts={vision:{},nlp:{},webui:{}},unsaved=false,storageKey;
function notice(text=''){ $('notice').textContent=text; }
function persist(){try{localStorage.setItem(storageKey,JSON.stringify({decisions,editingDrafts,reviewer:$('reviewer').value}));}catch(e){notice('Browser draft storage failed. Download your decisions now: '+e.message);}}
function rows(){return payload[mode]||[];}
function draft(r){return decisions[mode][r.id];}
function status(r){return draft(r)?.decision||(r.recorded_decision_valid?r.review_status:'pending_review');}
function flagCode(f){return (typeof f==='string'?f:JSON.stringify(f)).replace(/^BOX_\d+:\s*/,'').split(':')[0];}
function updateDashboard(){
 const out=$('dashboard');out.replaceChildren();
 for(const [kind,title] of [['nlp','Commands'],['vision','Custom images'],['webui','WebUI supplementary']]){
  const items=payload[kind],approved=items.filter(r=>r.recorded_approval_valid),rejected=items.filter(r=>r.recorded_decision_valid&&r.review_status==='rejected');
  const reviewed=approved.length+rejected.length,card=document.createElement('article'),h=document.createElement('h2');h.textContent=title;card.append(h);
  const text=[`Imported: ${reviewed}/${items.length} reviewed (${items.length?Math.round(reviewed/items.length*100):0}%). Approved ${approved.length}; rejected ${rejected.length}; pending ${items.length-reviewed}.`,
   `Approved train / validation / test: ${['train','val','test'].map(s=>approved.filter(r=>r.split===s).length).join(' / ')}.`,
   `Browser-only decisions: ${Object.keys(decisions[kind]).length}; unaccepted editing drafts: ${Object.keys(editingDrafts[kind]).length}.`];
  if(kind!=='nlp')text.push(`Imported approved boxes: ${approved.reduce((n,r)=>n+r.annotations.filter(a=>a.review_status!=='rejected').length,0)}.`);
  for(const value of text){const p=document.createElement('p');p.textContent=value;card.append(p);}
  if(kind==='vision')for(const split of ['train','val','test']){const present=new Set(approved.filter(r=>r.split===split).flatMap(r=>r.annotations.filter(a=>a.review_status!=='rejected').map(a=>a.class_id)));const missing=payload.classes.map((_,i)=>i).filter(i=>!present.has(i));const p=document.createElement('p');p.className='coverage';p.textContent=`Approved ${split} class gaps: ${missing.length?missing.join(', '):'none'}`;p.title=missing.map(i=>payload.classes[i]).join(', ');card.append(p);}
  out.append(card);
 }
}
function isPending(r){return !['reviewed','rejected'].includes(status(r));}
function options(element,values,empty){element.replaceChildren();if(empty!==undefined){const o=new Option(empty,'');element.add(o);}for(const value of values)element.add(new Option(value,value));}
function canonicalJSON(value){if(Array.isArray(value))return value.map(canonicalJSON);if(value&&typeof value==='object')return Object.fromEntries(Object.keys(value).sort().map(key=>[key,canonicalJSON(value[key])]));return value;}
function reconcileImportedDecisions(){for(const kind of ['nlp','vision','webui'])for(const [id,d] of Object.entries(decisions[kind])){
 const row=payload[kind].find(r=>r.id===id);if(row?.recorded_decision_valid&&(row.review_history||[]).some(h=>h.decision_record&&JSON.stringify(canonicalJSON(h.decision_record))===JSON.stringify(canonicalJSON(d))))delete decisions[kind][id];
}}
function changed(){unsaved=true;$('draft-status').textContent='Unsaved edits: accept/save this record to keep them.';}
function leave(){return !unsaved||confirm('Leave unsaved edits? Accept/save this record first if you want to keep them.');}
function configure(){
 document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('active',b.dataset.mode===mode));
 const categories=[...new Set(rows().map(r=>mode==='nlp'?r.intent:r.page_family))].sort();options($('category'),categories,'All');
 options($('flag'),[...new Set(rows().flatMap(r=>(r.automated_findings||[]).map(flagCode)))].sort(),'All flags / unflagged');
 $('image-panel').hidden=mode==='nlp';$('nlp-panel').hidden=mode!=='nlp';$('legend').hidden=mode==='nlp';
 $('state').value='';$('search').value='';$('split').value=mode==='nlp'?'test':'';filter();
}
function filter(){
 const split=$('split').value,state=$('state').value,category=$('category').value,query=$('search').value.toLowerCase(),flag=$('flag').value;
 filtered=rows().filter(r=>(!split||r.split===split)&&(!category||(mode==='nlp'?r.intent:r.page_family)===category)&&
  (!query||JSON.stringify([r.id,r.text,r.group_id,r.template_id,r.source_url,r.page_family]).toLowerCase().includes(query))&&
  (!flag||(r.automated_findings||[]).some(f=>flagCode(f)===flag))&&
  (!state||(state==='pending'?isPending(r):state==='flagged'?(r.automated_findings||[]).length>0:status(r)===state)));
 const rank={test:0,val:1,train:2};filtered.sort((a,b)=>(rank[a.split]??3)-(rank[b.split]??3)||a.id.localeCompare(b.id));
 index=0;show();
}
function show(){
 updateDashboard();
 unsaved=false;notice();selected=-1;drawing=false;drag=null;$('draw').classList.remove('active');
 current=filtered[index];$('jump').value=index+1;
 const accepted=rows().filter(r=>status(r)==='reviewed').length,rejected=rows().filter(r=>status(r)==='rejected').length;
 $('progress').textContent=`${rows().length} records · ${accepted} accepted/recorded · ${rejected} rejected · ${Object.keys(decisions[mode]).length} local decisions`;
 if(!current){$('status').textContent='No records match these filters.';$('accept').disabled=$('reject').disabled=true;return;}
 $('accept').disabled=$('reject').disabled=false;
 const edit=editingDrafts[mode][current.id],d=edit||draft(current);$('note').value=d?.note||'';
 if(d?.record_sha256&&d.record_sha256!==current.record_sha256)notice('This restored draft refers to an older source record. Inspect it and accept again before applying.');
 $('status').textContent=`${index+1} / ${filtered.length} — ${current.id} — ${current.split} — ${status(current)}${d?' (local draft)':''}`;
 $('details').textContent=JSON.stringify({dataset:mode,id:current.id,split:current.split,group:current.group_id,
  family:current.page_family,source:current.source_url,recorded_review_status:current.review_status,
  dimensions:current.width?`${current.width} × ${current.height}`:undefined,source_revision:current.source_revision},null,2);
 $('findings').replaceChildren();for(const finding of current.automated_findings||[]){const li=document.createElement('li');li.textContent=typeof finding==='string'?finding:JSON.stringify(finding);$('findings').append(li);}
 if(!$('findings').children.length){const li=document.createElement('li');li.textContent='No heuristic issue flagged. This does not approve semantic labels or annotation completeness.';$('findings').append(li);}
 $('quarantine').textContent=JSON.stringify(current.quarantine_summary||[],null,2);
 $('draft-status').textContent=edit?'Unaccepted editing draft restored. This does not approve the record.':d?'Saved in this browser. Download decisions, then apply them using Python.':'No human decision saved for this record.';
 if(mode==='nlp'){
  $('command-text').value=d?.text??current.text;$('intent').value=d?.intent??current.intent;
  $('slots').value=JSON.stringify(d?.slots??current.slots,null,2);try{previewCommand();}catch(e){notice(e.message);}
 }else{
  annotations=clone(d?.annotations??current.annotations);$('boxes').value=JSON.stringify(annotations,null,2);
  const version=++loadVersion;image=null;const next=new Image();next.onload=()=>{if(version!==loadVersion)return;image=next;$('canvas').width=next.naturalWidth;$('canvas').height=next.naturalHeight;applyZoom();redraw();};
  next.onerror=()=>notice('Screenshot failed to load: '+current.image_path+'. Start scripts/serve_review.py from the project environment.');
  next.src='/'+current.image_path.replaceAll('\\','/');
 }
}
function validateBoxes(value){
 if(!Array.isArray(value))throw Error('Annotations must be a JSON array.');
 const ids=new Set();for(const [i,a] of value.entries()){
  if(!Number.isInteger(a.class_id)||a.class_id<0||a.class_id>5)throw Error(`Box ${i}: class_id must be 0–5.`);
  const b=a.bbox_xyxy;if(!Array.isArray(b)||b.length!==4||!b.every(Number.isFinite))throw Error(`Box ${i}: four finite coordinates are required.`);
  if(!(0<=b[0]&&b[0]<b[2]&&b[2]<=current.width&&0<=b[1]&&b[1]<b[3]&&b[3]<=current.height))throw Error(`Box ${i}: invalid area or outside image boundaries.`);
  if(a.annotation_id){if(ids.has(a.annotation_id))throw Error('Duplicate annotation_id: '+a.annotation_id);ids.add(a.annotation_id);}
 }return value;
}
function readBoxes(){annotations=validateBoxes(JSON.parse($('boxes').value));return annotations;}
function syncBoxes(){ $('boxes').value=JSON.stringify(annotations,null,2);changed();redraw();selectBox(selected); }
function redraw(){
 const c=$('canvas'),x=c.getContext('2d');x.clearRect(0,0,c.width,c.height);if(!image)return;x.drawImage(image,0,0);
 if($('overlays').checked)annotations.forEach((a,i)=>{const b=a.bbox_xyxy;x.strokeStyle=colors[a.class_id];x.lineWidth=i===selected?4:2;x.strokeRect(b[0],b[1],b[2]-b[0],b[3]-b[1]);
  x.font='14px system-ui';const label=`${i}: ${payload.classes[a.class_id]}`;const y=Math.max(16,b[1]);x.fillStyle='rgba(255,255,255,.94)';x.fillRect(b[0],y-16,x.measureText(label).width+6,18);x.fillStyle=colors[a.class_id];x.fillText(label,b[0]+2,y-2);});
 if(drag){x.setLineDash([6,4]);x.strokeStyle=colors[+$('class').value];x.strokeRect(drag[0],drag[1],drag[2]-drag[0],drag[3]-drag[1]);x.setLineDash([]);}
}
function applyZoom(){const c=$('canvas'),value=$('zoom').value;c.style.maxWidth=value==='fit'?'100%':'none';c.style.width=value==='fit'?'':(c.width*Number(value))+'px';}
function selectBox(i){selected=i;const a=annotations[i];if(a){$('class').value=String(a.class_id);['x1','y1','x2','y2'].forEach((id,k)=>$(id).value=a.bbox_xyxy[k]);}redraw();}
function point(e){const r=$('canvas').getBoundingClientRect();return [Math.max(0,Math.min(current.width,(e.clientX-r.left)*current.width/r.width)),Math.max(0,Math.min(current.height,(e.clientY-r.top)*current.height/r.height))];}
function commandValue(){
 const text=$('command-text').value,intent=$('intent').value,slots=JSON.parse($('slots').value),chars=Array.from(text);
 if(!text.trim())throw Error('Command cannot be empty.');if(!payload.intents.includes(intent)||!Array.isArray(slots))throw Error('Invalid intent or slot array.');
 let previous=0;for(const s of [...slots].sort((a,b)=>a.start-b.start)){
  if(!payload.slots.includes(s.type)||!Number.isInteger(s.start)||!Number.isInteger(s.end)||s.start<previous||s.start<0||s.end<=s.start||s.end>chars.length)throw Error('Invalid or overlapping slot boundaries.');
  if(chars.slice(s.start,s.end).join('')!==s.text)throw Error('Slot text does not match its character offsets: '+s.type);previous=s.end;
  const word=c=>c!==undefined&&/[\p{L}\p{N}_]/u.test(c);
  if((s.start>0&&word(chars[s.start-1])&&word(chars[s.start]))||(s.end<chars.length&&word(chars[s.end-1])&&word(chars[s.end])))throw Error('Slot boundary splits a token: '+s.type);
  if(/\s/u.test(chars[s.start])||/\s/u.test(chars[s.end-1]))throw Error('Slot includes surrounding whitespace: '+s.type);
 }if(intent==='OUT_OF_SCOPE'&&slots.length)throw Error('OUT_OF_SCOPE must have no slots.');return {text,intent,slots};
}
function previewCommand(){const value=commandValue(),chars=Array.from(value.text),out=$('slot-highlight');out.replaceChildren();let offset=0;
 for(const s of [...value.slots].sort((a,b)=>a.start-b.start)){out.append(document.createTextNode(chars.slice(offset,s.start).join('')));const mark=document.createElement('mark');mark.textContent=`${s.text} [${s.type}]`;out.append(mark);offset=s.end;}out.append(document.createTextNode(chars.slice(offset).join('')));return value;}
function decide(decision){
 if(!current)return;try{const reviewer=$('reviewer').value.trim();if(!reviewer)throw Error('Enter the actual reviewer name before accepting or rejecting.');
  const d={dataset:mode,id:current.id,reviewer,decision,note:$('note').value,record_sha256:current.record_sha256,reviewed_at:new Date().toISOString()};
  if(mode==='nlp')Object.assign(d,decision==='reviewed'?commandValue():{text:$('command-text').value,intent:$('intent').value,slots:JSON.parse($('slots').value)});
  else d.annotations=clone(decision==='reviewed'?readBoxes():JSON.parse($('boxes').value));
  decisions[mode][current.id]=d;delete editingDrafts[mode][current.id];persist();unsaved=false;if(index<filtered.length-1)index++;show();
 }catch(e){notice(e.message);}
}
function exportDecisions(editing=false){const value=Object.values(editing?editingDrafts[mode]:decisions[mode]);if(!value.length){notice('Nothing to export for this dataset.');return;}
 const filenames={vision:'visual-review-decisions.json',nlp:'command-review-decisions.json',webui:'webui-review-decisions.json'};
 const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=editing?mode+'-unaccepted-editing-drafts.json':filenames[mode];a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
async function start(){
 try{const response=await fetch('review_data.json',{cache:'no-store'});if(!response.ok)throw Error('Review data HTTP '+response.status);payload=await response.json();
  storageKey='neuropilot-review-v2:'+payload.workspace_key;try{const stored=JSON.parse(localStorage.getItem(storageKey)||'null');if(stored){decisions={...decisions,...stored.decisions};editingDrafts={...editingDrafts,...stored.editingDrafts};$('reviewer').value=stored.reviewer||'';}}catch(e){notice('Could not restore browser drafts. Import an exported decisions file.');}
  reconcileImportedDecisions();persist();
  payload.classes.forEach((name,i)=>{const span=document.createElement('span');span.style.borderColor=colors[i];span.textContent=`${i} ${name}`;$('legend').append(span);$('class').add(new Option(`${i} ${name}`,i));});options($('intent'),payload.intents);options($('slot-type'),payload.slots);
  document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{if(!leave())return;mode=b.dataset.mode;configure();});
  ['split','state','category','flag'].forEach(id=>$(id).onchange=()=>{if(leave())filter();});$('search').onchange=()=>{if(leave())filter();};
  document.querySelectorAll('[data-priority]').forEach(b=>b.onclick=()=>{if(!leave())return;const value=b.dataset.priority.split(':');mode=value[0];configure();$('split').value=value[1];$('state').value='pending';filter();});
  $('zoom').onchange=applyZoom;$('overlays').onchange=redraw;
  $('previous').onclick=()=>{if(leave()){index=Math.max(0,index-1);show();}};$('next').onclick=()=>{if(leave()){index=Math.min(filtered.length-1,index+1);show();}};
  $('go').onclick=()=>{if(leave()){index=Math.max(0,Math.min(filtered.length-1,Number($('jump').value)-1));show();}};
  $('redraw').onclick=()=>{try{readBoxes();changed();redraw();notice();}catch(e){notice(e.message);}};
  $('draw').onclick=()=>{drawing=!drawing;$('draw').classList.toggle('active',drawing);};
  $('canvas').onpointerdown=e=>{if(!current||!image)return;const p=point(e);if(drawing){drag=[...p,...p];$('canvas').setPointerCapture(e.pointerId);}else{const matches=annotations.map((a,i)=>({a,i})).filter(({a})=>{const b=a.bbox_xyxy;return b[0]<=p[0]&&p[0]<=b[2]&&b[1]<=p[1]&&p[1]<=b[3];});matches.sort((a,b)=>(a.a.bbox_xyxy[2]-a.a.bbox_xyxy[0])*(a.a.bbox_xyxy[3]-a.a.bbox_xyxy[1])-(b.a.bbox_xyxy[2]-b.a.bbox_xyxy[0])*(b.a.bbox_xyxy[3]-b.a.bbox_xyxy[1]));selectBox(matches[0]?.i??-1);}};
  $('canvas').onpointermove=e=>{if(drag){const p=point(e);drag[2]=p[0];drag[3]=p[1];redraw();}};
  $('canvas').onpointerup=e=>{if(!drag)return;const b=[Math.min(drag[0],drag[2]),Math.min(drag[1],drag[3]),Math.max(drag[0],drag[2]),Math.max(drag[1],drag[3])];drag=null;
   if(b[2]-b[0]>=2&&b[3]-b[1]>=2){annotations.push({annotation_id:current.id+'_human_'+Date.now(),class_id:+$('class').value,bbox_xyxy:b,annotation_source:'user_drawn_draft'});selected=annotations.length-1;syncBoxes();}redraw();};
  $('update-box').onclick=()=>{try{if(selected<0)throw Error('Select a box first.');const updated=clone(annotations);updated[selected].class_id=+$('class').value;updated[selected].bbox_xyxy=['x1','y1','x2','y2'].map(id=>Number($(id).value));annotations=validateBoxes(updated);syncBoxes();notice();}catch(e){notice(e.message);}};
  $('delete-box').onclick=()=>{if(selected>=0){annotations.splice(selected,1);selected=-1;syncBoxes();}};
  ['boxes','slots','command-text','note'].forEach(id=>$(id).oninput=changed);$('intent').onchange=changed;$('reviewer').onchange=persist;
  $('validate-command').onclick=()=>{try{previewCommand();notice('Character spans align. BIO token boundaries are checked again by Python on import.');}catch(e){notice(e.message);}};
  $('add-slot').onclick=()=>{try{const input=$('command-text'),start=Array.from(input.value.slice(0,input.selectionStart)).length,end=Array.from(input.value.slice(0,input.selectionEnd)).length;if(start===end)throw Error('Select text inside the command first.');const slots=JSON.parse($('slots').value);slots.push({type:$('slot-type').value,start,end,text:Array.from(input.value).slice(start,end).join('')});$('slots').value=JSON.stringify(slots,null,2);changed();previewCommand();}catch(e){notice(e.message);}};
  $('accept').onclick=()=>decide('reviewed');$('reject').onclick=()=>decide('rejected');$('export').onclick=()=>exportDecisions(false);$('export-drafts').onclick=()=>exportDecisions(true);
  $('save-draft').onclick=()=>{if(!current)return;try{const d={dataset:mode,id:current.id,decision:'draft',record_sha256:current.record_sha256,note:$('note').value};if(mode==='nlp')Object.assign(d,{text:$('command-text').value,intent:$('intent').value,slots:JSON.parse($('slots').value)});else d.annotations=JSON.parse($('boxes').value);editingDrafts[mode][current.id]=d;persist();unsaved=false;show();notice('Unaccepted editing draft saved. No approval recorded.');}catch(e){notice(e.message);}};
  document.addEventListener('keydown',e=>{if(e.altKey&&['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();$(e.key==='ArrowLeft'?'previous':'next').click();}});
  $('import').onchange=async()=>{try{
   const items=JSON.parse(await $('import').files[0].text());if(!Array.isArray(items))throw Error('Expected a JSON array.');
   let conflicts=0;
   for(const d of items){const kind=d.dataset||'vision';if(!decisions[kind]||!payload[kind].some(r=>r.id===d.id)||!['reviewed','rejected','draft'].includes(d.decision)||
    (d.decision!=='draft'&&!d.reviewer?.trim()))throw Error('Invalid or unknown review/draft record.');
    const existing=(d.decision==='draft'?editingDrafts:decisions)[kind][d.id];if(existing&&JSON.stringify(existing)!==JSON.stringify(d))conflicts++;
   }
   if(conflicts&&!confirm(`${conflicts} restored records differ from browser drafts. Replace those local copies? Export your current drafts first if needed.`))return;
   for(const d of items)(d.decision==='draft'?editingDrafts:decisions)[d.dataset||'vision'][d.id]=d;
   persist();show();notice(`Restored ${items.length} records into browser storage. This does not apply dataset approvals. Python verifies decision fingerprints on import.`);
  }catch(e){notice('Import failed: '+e.message);}};
  window.addEventListener('beforeunload',e=>{if(unsaved){e.preventDefault();e.returnValue='';}});configure();
 }catch(e){notice('Cannot load the review interface. Run scripts/serve_review.py --port 8765 and open its HTTP URL. '+e.message);}
}
start();
