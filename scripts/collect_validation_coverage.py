"""Acquire 12 original validation-only fixture views; keep every existing record unchanged."""
import functools
import http.server
import os
import threading
from common import ROOT,read_jsonl,write_jsonl,write_json,sha256
from collect_screenshots import QuietHandler,save_capture

def main():
    fixture=ROOT/'fixtures/validation_portal/index.html'
    destination=ROOT/'data/raw/custom_screenshots/phase1_validation_metadata.jsonl'
    rows=read_jsonl(destination);seen={r['id'] for r in rows}
    if any(r.get('fixture_sha256')!=sha256(fixture) for r in rows):raise ValueError('Frozen validation fixture changed; create a separately versioned family instead of overwriting its source')
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(QuietHandler,directory=str(fixture.parent)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            for width,height in [(1280,900),(1600,1000)]:
                for theme in ['light','dark']:
                    context=browser.new_context(viewport={'width':width,'height':height},device_scale_factor=1,color_scheme=theme);page=context.new_page()
                    for state in [0,1,2]:
                        image_id=f'p1val_orchid_{width}_{theme}_{state}'
                        if image_id in seen:continue
                        page.goto(f'http://127.0.0.1:{server.server_port}/index.html?theme={theme}&state={state}',wait_until='networkidle')
                        row=save_capture(page,image_id,'phase1_validation_orchid','val',f'fixture://phase1-validation-orchid?theme={theme}&state={state}',
                            'local_fixture',{'fixture_sha256':sha256(fixture),'browser_version':browser.version,'theme':theme,'state':state,
                                'group_id':'phase1_validation_orchid_v1','purpose':'Separate original validation-only template; never used in train/test'})
                        rows.append(row);seen.add(image_id);write_jsonl(destination,rows)
                    context.close()
            browser.close()
    finally:server.shutdown();server.server_close()
    write_json(ROOT/'reports/validation/phase1_extensions.json',{'reason':'Original Python validation proposals lacked TAB, MENU, DOWNLOAD_CONTROL. Added independent validation-only synthetic template; no real-site classes fabricated.',
        'source':'fixtures/validation_portal/index.html','source_sha256':sha256(fixture),'metadata_sha256':sha256(destination),'records':len(rows),
        'record_assignments':{r['id']:{'split':r['split'],'group_id':r['group_id']} for r in rows},'human_approved':0})
    print(f'Captured {len(rows)} validation-only candidates. Original 414 records were not rewritten.')

if __name__=='__main__':main()
