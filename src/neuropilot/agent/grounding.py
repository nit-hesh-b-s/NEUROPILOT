"""Accessibility/DOM first; CPU YOLO only when needed or explicitly forced."""
from pathlib import Path
import re
import sys
from urllib.parse import urlparse
from .planner import ClarificationNeeded
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
from common import sha256
CONTROLS='input,textarea,button,a,[role="button"],[role="link"],[role="searchbox"],[role="textbox"]'
LABELS=['SEARCH_INPUT','BUTTON','LINK','TAB','MENU','DOWNLOAD_CONTROL']


class Grounder:
    def __init__(self, mode='hybrid', dom_disabled=False, checkpoint=None):
        self.mode=mode
        self.dom_disabled=dom_disabled
        self.checkpoint=Path(checkpoint or ROOT/'artifacts/phase2/yolo_pre_v1/detector/weights/best.pt')
        self.detector=None

    @staticmethod
    def _search_control(row):
        if row.get('type')=='search' or row.get('role')=='searchbox':
            return True
        if row.get('name','').casefold() in ['q','s','query','search','search_query','searchterm','keywords']:
            return True
        text=' '.join(str(row.get(k,'')) for k in ['text','aria','placeholder','name'])
        text=re.sub(r'([a-z])([A-Z])',r'\1 \2',text)
        return bool(re.search(r'\b(search|query|keywords?)\b',text,re.I))

    def _dom(self,page,action,target,expanded=False):
        rows=page.locator(CONTROLS).evaluate_all("""elements=>elements.map((e,index)=>{
            const r=e.getBoundingClientRect();
            return {index,selector:e.id?'#'+CSS.escape(e.id):null,tag:e.tagName.toLowerCase(),role:e.getAttribute('role')||'',
              type:e.getAttribute('type')||'',name:e.getAttribute('name')||'',
              text:(e.innerText||'').trim().slice(0,250),aria:e.getAttribute('aria-label')||'',
              placeholder:e.getAttribute('placeholder')||'',href:e.href||'',
              download:e.hasAttribute('download'),disabled:!!e.disabled,
              visible:r.width>2&&r.height>2&&getComputedStyle(e).visibility!=='hidden'&&getComputedStyle(e).display!=='none',
              bbox:[r.x,r.y,r.x+r.width,r.y+r.height],
              in_main:!!e.closest('main,#content,#mw-content-text'),result:!!e.closest('[data-result],.arxiv-result .list-title,.mw-search-result-heading,.mw-search-exists')}
        }).filter(e=>e.visible&&!e.disabled)""")
        if action=='search':
            rows=[r for r in rows if r['tag'] in ['input','textarea'] and r['type'] in ['text','search',''] and self._search_control(r)]
        elif action=='download':
            rows=[r for r in rows if r['download'] or re.search(r'(\.pdf(?:[?#]|$)|/pdf/)',r['href'],re.I)
                  or ('pdf' in (r['text']+' '+r['aria']).lower() and r['tag'] in ['a','button'])]
        elif action=='open_result':
            rows=[r for r in rows if r['tag']=='a' and r['href'] and not r['href'].startswith(('javascript:','mailto:')) and not re.search(r'(\.pdf(?:[?#]|$)|/pdf/)',r['href'],re.I)]
            scoped=[r for r in rows if r['result'] or '/abs/' in r['href']]
            if scoped:
                rows=scoped
            else:
                rows=[r for r in rows if r['text'] and '#' not in r['href'] and len(r['text'])>4]
            if target=='top result' and not scoped:
                return None
            if rows and target=='top result':
                r=rows[0]
                return {**r,'method':'dom','selector_query':CONTROLS,'confidence':None,
                        'relevance_score':self._relevance(r,target,action)}
        if action=='search' and not rows and not expanded:
            for selector in ['#ds-search-toggle','button[aria-label="Search"]','button[aria-controls*="search"]']:
                trigger=page.locator(selector)
                if trigger.count()==1 and trigger.is_visible():
                    trigger.click(timeout=10000)
                    page.wait_for_timeout(200)
                    choice=self._dom(page,action,target,expanded=True)
                    if choice:
                        choice['preparation']='Opened the uniquely identified search UI'
                    return choice
        return self._choose([{**r,'method':'dom','selector_query':CONTROLS,'confidence':None,
                               'relevance_score':self._relevance(r,target,action)} for r in rows],action)

    def _relevance(self,row,target,action):
        text=' '.join(str(row.get(k,'')) for k in ['text','aria','placeholder','name','href']).lower()
        words=set(re.findall(r'\w+',target.lower()))-{'the','a','an','file','selected','current','top','result'}
        score=len(words & set(re.findall(r'\w+',text)))/max(1,len(words))
        if action=='search':
            score+=2*bool(re.search(r'search|query',text))
            score+=1*(row.get('type')=='search' or row.get('role')=='searchbox')
            score+=0.75*bool(row.get('in_main'))
        if action=='download':
            score+=2*bool(re.search(r'\.pdf|/pdf/|download|pdf',text))
        score+=0.1*float(row.get('confidence') or 0)
        return score

    def _choose(self,rows,action):
        unique={}
        for row in rows:
            # Duplicate anchors to the same PDF are the same logical download.
            key=row.get('href') if action in ['download','open_result'] and row.get('href') else row.get('index',str(row.get('bbox')))
            if key not in unique or row['relevance_score']>unique[key]['relevance_score']:
                unique[key]=row
        ranked=sorted(unique.values(),key=lambda r:r['relevance_score'],reverse=True)
        if not ranked:
            return None
        if len(ranked)>1 and ranked[0]['relevance_score']-ranked[1]['relevance_score']<0.15:
            raise ClarificationNeeded('Several controls match equally well. Specify the exact label or document.')
        return ranked[0]

    def _vision(self,page,action,target,directory):
        if not self.checkpoint.is_file():
            raise ClarificationNeeded('No completed detector checkpoint is available')
        if self.detector is None:
            before=sha256(self.checkpoint)
            from yolo_training import get_yolo
            self.detector=get_yolo()(str(self.checkpoint),task='detect')
            if sha256(self.checkpoint)!=before:
                self.detector=None
                raise ClarificationNeeded('Detector checkpoint is being updated; try again')
            self.detector_sha256=before
        directory=Path(directory)
        screenshot=directory/'yolo_input.png'
        page.screenshot(path=str(screenshot))
        result=self.detector.predict(source=str(screenshot),device='cpu',imgsz=416,conf=0.25,
                                     verbose=False,save=False)[0]
        wanted={'search':{0},'download':{5,2,1},'open_result':{2,1}}[action]
        from PIL import Image,ImageDraw
        image=Image.open(screenshot).convert('RGB')
        draw=ImageDraw.Draw(image)
        rows=[]
        all_boxes=[]
        for bbox,confidence,cls in zip(result.boxes.xyxy.cpu().tolist(),result.boxes.conf.cpu().tolist(),result.boxes.cls.cpu().tolist()):
            cls=int(cls)
            x1,y1,x2,y2=bbox
            draw.rectangle(bbox,outline='#ed3973',width=3)
            draw.text((x1,max(0,y1-14)),f'{LABELS[cls]} {confidence:.2f}',fill='#ed3973')
            all_boxes.append({'bbox':bbox,'class':LABELS[cls],'confidence':confidence})
            if cls not in wanted:
                continue
            x,y=(x1+x2)/2,(y1+y2)/2
            info=page.evaluate("""p=>{
              const hit=document.elementFromPoint(p.x,p.y);
              const e=hit&&hit.closest('a,button,input,textarea,[role]');
              return e?{tag:e.tagName.toLowerCase(),text:(e.innerText||'').trim().slice(0,250),aria:e.getAttribute('aria-label')||'',
                  placeholder:e.getAttribute('placeholder')||'',name:e.getAttribute('name')||'',
                  type:e.getAttribute('type')||'',role:e.getAttribute('role')||'',href:e.href||''}:{};
            }""",{'x':x,'y':y})
            if action=='search' and not ((info.get('tag') in ['input','textarea'] or info.get('role') in ['textbox','searchbox']) and self._search_control(info)):
                continue
            if action=='open_result' and not (info.get('href') and (info.get('tag')=='a' or info.get('role')=='link')):
                continue
            if action=='download' and not (info.get('tag') in ['a','button'] or info.get('role') in ['link','button']):
                continue
            row={**info,'bbox':bbox,'point':[x,y],'method':'yolo','confidence':confidence,
                 'class':LABELS[cls],'index':len(rows)}
            if action=='download' and not re.search(r'pdf|download',str(info),re.I):
                continue
            row['relevance_score']=self._relevance(row,target,action)
            rows.append(row)
        overlay=directory/'yolo_overlay.png'
        image.save(overlay)
        import json
        (directory/'yolo_detections.json').write_text(json.dumps({'detections':all_boxes,'candidates':rows,
            'checkpoint_sha256':self.detector_sha256},indent=2),encoding='utf-8')
        choice=self._choose(rows,action)
        if choice:
            if action=='open_result':self._validate_visual_label(choice,target)
            choice.update(overlay_path=str(overlay),screenshot_path=str(screenshot),
                          detections=all_boxes,checkpoint_sha256=self.detector_sha256)
        else:
            raise ClarificationNeeded(f'YOLO did not find a confident, relevant {action} control. Overlay: {overlay}')
        return choice

    @staticmethod
    def _validate_visual_label(choice,target):
        """A detected clickable box alone cannot establish a requested named link."""
        if target.casefold().strip() in ['top result','the top result']:
            return
        words=set(re.findall(r'\w+',target.casefold()))-{'the','a','an'}
        label=' '.join(str(choice.get(k,'')) for k in ['text','aria'])
        visible=set(re.findall(r'\w+',label.casefold()))
        if words and not words.issubset(visible):
            raise ClarificationNeeded('Detected link does not fully match the requested label. Specify the exact visible link text.')

    def ground(self,page,action,target,directory):
        if not self.dom_disabled:
            choice=self._dom(page,action,target)
            if choice:
                return choice
            if self.mode=='dom':
                raise ClarificationNeeded('No unambiguous DOM/accessibility control matched')
        return self._vision(page,action,target,directory)
