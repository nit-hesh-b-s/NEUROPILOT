"""Read-only browser smoke check of the generated local annotation-review package."""
import functools
import http.server
import os
import threading
from common import ROOT,write_json

def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--url');args=parser.parse_args()
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    from playwright.sync_api import sync_playwright
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
    server=None
    if not args.url:
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT)))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    url=args.url or f'http://127.0.0.1:{server.server_port}/data/interim/annotation_review/index.html'
    errors=[];failed=[]
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True);page=browser.new_page()
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('requestfailed',lambda r:failed.append(r.url))
            response=page.goto(url)
            if response.status!=200 or 'text/html' not in response.headers.get('content-type',''):raise ValueError('Review URL did not return HTML')
            page.get_by_role('button',name='Screenshots',exact=True).click()
            page.wait_for_function('document.querySelector("canvas").width>300')
            first=page.locator('#status').inner_text()
            page.get_by_role('button',name='Next',exact=True).click()
            page.wait_for_function('document.querySelector("#status").textContent.startsWith("2 / ")')
            boxes=page.locator('#boxes').input_value()
            import json
            parsed=json.loads(boxes)
            result={'javascript_errors':errors,'failed_requests':failed,'first_status':first,
                'second_status':page.locator('#status').inner_text(),'editable_annotation_count':len(parsed),
                'canvas_dimensions':page.locator('canvas').evaluate('(c)=>[c.width,c.height]'),
                'review_decisions_applied':0,'tested_url':url,'http_status':response.status,
                'class_legend_count':page.locator('#legend span').count()}
            page.screenshot(path=str(ROOT/'reports/figures/review_interface.png'),full_page=True)
            page.get_by_role('button',name='Commands',exact=True).click()
            page.locator('#split').select_option('test')
            result['nlp_test_queue_status']=page.locator('#status').inner_text()
            page.get_by_role('button',name='WebUI',exact=True).click()
            page.wait_for_function('document.querySelector("canvas").width>=1000')
            result['webui_queue_status']=page.locator('#status').inner_text()
            browser.close()
    finally:
        if server:server.shutdown();server.server_close()
    write_json(ROOT/'reports/validation/review_tool.json',result)
    if errors or failed or not parsed:raise SystemExit('Review package smoke check failed')
    print('Review package loads screenshots and editable boxes; no decisions were applied.')

if __name__=='__main__':main()
