"""Semantic DOM candidate extraction; no generic textbox->search shortcut."""
DOM_EXTRACT = r"""() => {
 const out=[]; const selector='a[href],button,input,[role="button"],[role="link"],[role="tab"],[role="searchbox"]';
 for (const el of document.querySelectorAll(selector)) {
  const style=getComputedStyle(el),r=el.getBoundingClientRect(),role=el.getAttribute('role');
  if(style.display==='none'||style.visibility!=='visible'||Number(style.opacity)<0.1||el.disabled||r.width<4||r.height<4)continue;
  let cls=null;
  if(el.hasAttribute('download'))cls=5;
  else if(role==='tab')cls=3;
  else if(el.getAttribute('aria-haspopup')==='menu')cls=4;
  else if(role==='searchbox'||(el.tagName==='INPUT'&&el.type==='search'))cls=0;
  else if(el.tagName==='BUTTON'||role==='button'||(el.tagName==='INPUT'&&['button','submit'].includes(el.type)))cls=1;
  else if((el.tagName==='A'&&el.hasAttribute('href'))||role==='link')cls=2;
  if(cls===null)continue;
  const x1=Math.max(0,r.left),y1=Math.max(0,r.top),x2=Math.min(innerWidth,r.right),y2=Math.min(innerHeight,r.bottom);
  if(x2-x1<4||y2-y1<4||(x2-x1)*(y2-y1)/(r.width*r.height)<.75)continue;
  let visible=0;
  for (const dx of [.2,.5,.8])for (const dy of [.2,.5,.8]){
   const hit=document.elementFromPoint(x1+(x2-x1)*dx,y1+(y2-y1)*dy);
   if(hit&&(hit===el||el.contains(hit)))visible++;
  }
  if(visible<7)continue;
  const accessible=el.getAttribute('aria-label')||el.getAttribute('title')||el.innerText||el.getAttribute('placeholder')||'';
  out.push({class_id:cls,bbox_xyxy:[x1,y1,x2,y2],tag:el.tagName.toLowerCase(),role:role,
   accessible_name:accessible.trim().slice(0,250),href:el.getAttribute('href'),
   expected_class:el.getAttribute('data-expected-class'),visibility_samples:visible,
   annotation_source:'auto_generated',review_status:'needs_review',reliability_status:'provisional'});
 }
 return out.filter((a,i)=>out.findIndex(b=>b.class_id===a.class_id&&b.bbox_xyxy.every((v,k)=>Math.abs(v-a.bbox_xyxy[k])<1))===i);
}"""

def propose(page): return page.evaluate(DOM_EXTRACT)

if __name__=='__main__':
    print('DOM proposals are captured together with screenshots by collect_screenshots.py.')
