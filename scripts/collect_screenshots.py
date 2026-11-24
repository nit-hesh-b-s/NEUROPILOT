"""Capture dataset fixtures; optional external pages require configured verified sources."""
import argparse
import functools
import http.server
import os
import threading
from collections import Counter
from pathlib import Path
from PIL import Image, ImageDraw
from common import ROOT, CLASSES, utcnow, sha256, read_jsonl, write_jsonl, write_json
from propose_visual_labels import propose

FAMILY_NAMES=['research_library','documentation_portal','course_catalog','science_journal','public_archive',
              'software_directory','conference_program','knowledge_base','book_collection','technical_reports']

def make_overlay(image_path, annotations, destination):
    image=Image.open(image_path).convert('RGB'); draw=ImageDraw.Draw(image)
    colors=['#ff453a','#00b7ff','#ffbf00','#c95aff','#2acb6b','#ff55bb']
    for a in annotations:
        box=a['bbox_xyxy']; color=colors[a['class_id']]
        draw.rectangle(box,outline=color,width=2)
        draw.text((box[0]+2,box[1]+2),f"{a.get('annotation_id','')} {CLASSES[a['class_id']]}",fill=color,stroke_width=1,stroke_fill='black')
    image.thumbnail((1280,900)); destination.parent.mkdir(parents=True,exist_ok=True); image.save(destination)

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

def save_capture(page, image_id, family, split, source_url, source_type, extra=None):
    raw=ROOT/'data/raw/custom_screenshots'; image_path=raw/f'{image_id}.png'
    if image_path.exists(): raise FileExistsError(f'Existing image preserved: {image_path}')
    page.evaluate('document.fonts.ready'); page.wait_for_timeout(120)
    annotations=propose(page)
    for index,a in enumerate(annotations):
        a['annotation_id']=f'{image_id}_box{index:03d}'
        # This independent fixture assertion checks semantic class against authored markup.
        # It verifies geometry/visibility at capture, but is NOT a human review.
        if source_type=='local_fixture' and a['expected_class']==CLASSES[a['class_id']]:
            a['reliability_status']='fixture_verified'
    page.screenshot(path=str(image_path),animations='disabled')
    width,height=Image.open(image_path).size
    dimensions=page.evaluate('({dpr:devicePixelRatio,x:scrollX,y:scrollY,w:innerWidth,h:innerHeight})')
    row={'id':image_id,'source_url':source_url,'page_family':family,'source_type':source_type,
         'image_path':str(image_path.relative_to(ROOT)),'image_sha256':sha256(image_path),
         'viewport':{'width':dimensions['w'],'height':dimensions['h']},'width':width,'height':height,
         'device_pixel_ratio':dimensions['dpr'],'scroll_position':{'x':dimensions['x'],'y':dimensions['y']},
         'capture_timestamp':utcnow(),'review_status':'needs_review','split':split,'annotations':annotations,
         **(extra or {})}
    make_overlay(image_path,annotations,ROOT/f'data/interim/annotation_review/overlays/{image_id}.jpg')
    return row

def main():
    p=argparse.ArgumentParser();p.add_argument('--external',action='store_true');p.add_argument('--limit',type=int)
    args=p.parse_args(); os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    (ROOT/'data/raw/custom_screenshots').mkdir(parents=True,exist_ok=True)
    from playwright.sync_api import sync_playwright
    source=ROOT/'data/raw/custom_screenshots/metadata.jsonl'; rows=read_jsonl(source);seen={r['id'] for r in rows}
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(QuietHandler,directory=str(ROOT/'fixtures')))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base=f'http://127.0.0.1:{server.server_port}/browser_fixture.html'
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            count=0
            for family,name in enumerate(FAMILY_NAMES):
                # All local families derive from the same fixture source and therefore
                # belong to ONE split; CSS variants are not independent test websites.
                split='train'
                for viewport in [(1280,720),(1440,900),(1920,1080)]:
                    for theme in ['light','dark']:
                        context=browser.new_context(viewport={'width':viewport[0],'height':viewport[1]},device_scale_factor=1,color_scheme=theme)
                        page=context.new_page()
                        for state in range(3):
                            for scroll in [0,560]:
                                image_id=f'npv_{family:02d}_{viewport[0]}_{theme}_{state}_{scroll}'
                                if image_id in seen: continue
                                url=f'{base}?family={family}&theme={theme}&state={state}'
                                page.goto(url,wait_until='networkidle');page.evaluate('(y)=>scrollTo(0,y)',scroll)
                                row=save_capture(page,image_id,name,split,f'fixture://{name}?theme={theme}&state={state}',
                                                 'local_fixture',{'fixture_sha256':sha256(ROOT/'fixtures/browser_fixture.html'),
                                                                  'browser_version':browser.version,'state':state,'theme':theme,
                                                                  'group_id':'controlled_fixture_v1'})
                                rows.append(row);seen.add(image_id);count+=1
                                write_jsonl(source,rows)
                                if args.limit and count>=args.limit: break
                            if args.limit and count>=args.limit: break
                        context.close()
                        if args.limit and count>=args.limit: break
                    if args.limit and count>=args.limit: break
                print(f'{name}: {sum(r["page_family"]==name for r in rows)} images',flush=True)
                if args.limit and count>=args.limit: break
            if args.external:
                config=ROOT/'configs/external_sources.json'
                if not config.exists(): raise ValueError('No source-policy allowlist configured')
                from common import read_json
                failures=[]
                for item in read_json(config):
                    if not item.get('collection_permitted'): continue
                    for vi,viewport in enumerate([(1280,720),(1440,900)]):
                        image_id=f'ext_{item["id"]}_{vi}'
                        if image_id in seen: continue
                        context=browser.new_context(viewport={'width':viewport[0],'height':viewport[1]},device_scale_factor=1)
                        page=context.new_page()
                        try:
                            response=page.goto(item['url'],wait_until='domcontentloaded',timeout=45000)
                            if not response or response.status!=200: raise ValueError('Non-200 external response')
                            page.wait_for_timeout(1000)
                            text=page.locator('body').inner_text()[:3000].lower()
                            if 'captcha' in text or 'access denied' in text: raise ValueError('Access restriction: capture skipped')
                            row=save_capture(page,image_id,item['family'],item.get('split','val'),item['url'],'external_website',
                                             {'terms_url':item['terms_url'],'browser_version':browser.version,
                                              'group_id':item['family']})
                            rows.append(row);seen.add(image_id);write_jsonl(source,rows)
                        except Exception as exc: failures.append({'url':item['url'],'error':str(exc)})
                        finally: context.close()
                write_json(ROOT/'reports/validation/external_capture.json',failures)
            browser.close()
    finally: server.shutdown();server.server_close()
    write_jsonl(ROOT/'data/interim/annotation_review/proposals.jsonl',rows)
    write_json(ROOT/'reports/statistics/capture.json',{'images':len(rows),'families':dict(Counter(r['page_family'] for r in rows))})

if __name__=='__main__': main()
