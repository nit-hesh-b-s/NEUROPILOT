"""Add 24 original held-out challenge captures without rewriting original dataset files."""
import functools
import http.server
import os
import threading
from common import ROOT,read_jsonl,write_jsonl,sha256
from collect_screenshots import QuietHandler,save_capture

STYLE='''*{box-sizing:border-box}body{margin:0;font:16px system-ui;background:#e9eee9;color:#17392c}body.dark{background:#172924;color:#e8f3eb}header{background:#244c3d;color:white;padding:22px 30px;display:flex;justify-content:space-between;align-items:center}h1{font-size:23px;margin:0}h2{font-size:27px}button,input,a.file{font:inherit;border:1px solid #71917e;border-radius:3px;padding:10px 15px}button{background:#d8ebdc;color:#163c2c;cursor:pointer}input{background:white;color:#172a24;width:70%}a{color:#177458}.dark a{color:#88ddbb}nav{display:flex;gap:4px;margin:22px 0}nav button[aria-selected=true]{background:#336f55;color:white}.search{display:flex;gap:8px;margin:20px 0}.panel{background:#fff;padding:25px;border:1px solid #b1c9b7}.dark .panel{background:#254336;color:white}.file{display:inline-block;background:#bde6c8;color:#153b26!important;text-decoration:none}.popup{position:fixed;right:28px;top:74px;z-index:10;width:210px;padding:15px;background:#effaf0;border:2px solid #346e50;box-shadow:0 10px 35px #001c1477}.popup a{display:block;color:#174c33;padding:9px}.popup button{margin-top:8px}.workspace{display:grid;grid-template-columns:270px 1fr;gap:24px;margin:30px}.workspace aside{border-right:3px solid #7a9e82;padding:24px}.workspace aside a{display:block;padding:16px 8px}table{border-collapse:collapse;width:100%;margin-top:22px}td,th{text-align:left;padding:14px;border-bottom:1px solid #a3c7b3}.event{margin:28px auto;max-width:1420px;display:grid;grid-template-columns:1.4fr 1fr;gap:28px}.banner{padding:35px;background:#bce6bc;color:#17392c}.agenda{display:flex;gap:20px;margin:22px 0}.agenda article{flex:1;border-top:7px solid #618e72;padding:18px;background:#fff;color:#17392c}.tag{font-size:12px;letter-spacing:2px}footer{padding:24px;background:#d0e3d6;color:#17392c;margin:20px 0}.dark footer{background:#284536;color:white}'''

def markup(family):
    head='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Original held-out QA challenge</title><style>STYLE</style><body><header><h1>TITLE</h1><button id="menu-trigger" aria-haspopup="menu" aria-expanded="false" data-expected-class="MENU">Actions ▾</button></header><div id="popup" class="popup" role="menu" hidden><a role="menuitem" href="#settings" data-expected-class="LINK">Display settings</a><a role="menuitem" href="#support" data-expected-class="LINK">Support notes</a><button id="close" data-expected-class="BUTTON">Close actions</button></div>'''.replace('STYLE',STYLE)
    common='''<form class="search" onsubmit="return false"><input type="search" aria-label="Search original collection" placeholder="Search collection" data-expected-class="SEARCH_INPUT"><button type="submit" data-expected-class="BUTTON">Find</button></form><nav role="tablist"><button role="tab" aria-selected="true" data-expected-class="TAB">Overview</button><button role="tab" aria-selected="false" data-expected-class="TAB">Schedule</button><button role="tab" aria-selected="false" data-expected-class="TAB">Files</button></nav>'''
    file='''<a class="file" download="original-qa-notes.csv" href="data:text/csv;charset=utf-8,item%2Ccount%0Afictional%2C3" data-expected-class="DOWNLOAD_CONTROL">Get data file ↓</a>'''
    if family=='archive_workspace':
        body='''<div class="workspace"><aside><span class="tag">COLLECTIONS</span><h2>Workspace index</h2><a href="#work" data-expected-class="LINK">Working files</a><a href="#shared" data-expected-class="LINK">Shared resources</a><a href="#history" data-expected-class="LINK">Activity history</a><button data-expected-class="BUTTON">Create view</button></aside><main class="panel"><span class="tag">ORIGINAL HELD-OUT FIXTURE</span><h2>Files and collections</h2>'''+common+'''<p id="state">A fictional document workspace for detector quality assurance.</p>'''+file+'''<table><tr><th>Name</th><th>Format</th><th>Action</th></tr><tr><td><a href="#planning" data-expected-class="LINK">Planning board</a></td><td>Text</td><td><button data-expected-class="BUTTON">Inspect</button></td></tr><tr><td><a href="#reference" data-expected-class="LINK">Reference index</a></td><td>Table</td><td><button data-expected-class="BUTTON">Inspect</button></td></tr></table></main></div>'''
        title='Cedar Workspace'
    else:
        body='''<div class="event"><main><div class="banner"><span class="tag">ORIGINAL HELD-OUT FIXTURE</span><h2>Workshop planning desk</h2><p>Browse a fictional public workshop schedule and its original sample notes.</p></div>'''+common+'''<p id="state">Choose a session or inspect the schedule.</p><div class="agenda"><article><h3>Morning session</h3><a href="#morning" data-expected-class="LINK">Session details</a><p>Methods and examples</p><button data-expected-class="BUTTON">Preview session</button></article><article><h3>Afternoon session</h3><a href="#afternoon" data-expected-class="LINK">Session details</a><p>Discussion and practice</p><button data-expected-class="BUTTON">Preview session</button></article></div></main><aside class="panel"><span class="tag">REFERENCE MATERIALS</span><h2>Workshop files</h2><p>All text and controls on this page are original fixture content.</p>'''+file+'''<p><a href="#guide" data-expected-class="LINK">Read the visitor guide</a></p><button data-expected-class="BUTTON">Show programme</button></aside></div>'''
        title='Meadow Workshop'
    script='''<footer>Controlled QA challenge · Original synthetic content · No account or personal information</footer><script>const q=new URLSearchParams(location.search),state=Number(q.get('state')||0);if(q.get('theme')==='dark')document.body.classList.add('dark');function menu(open){document.querySelector('#popup').hidden=!open;document.querySelector('#menu-trigger').setAttribute('aria-expanded',String(open));}document.querySelector('#menu-trigger').onclick=()=>menu(document.querySelector('#popup').hidden);document.querySelector('#close').onclick=()=>menu(false);if(state===1)menu(true);if(state===2){document.querySelector('input').value='planning';document.querySelector('#state').textContent='Filtered view: planning resources and selected schedule.';document.querySelectorAll('[role=tab]').forEach((b,i)=>b.setAttribute('aria-selected',String(i===1)));}</script></body></html>'''
    return head.replace('TITLE',title)+body+script

def main():
    folder=ROOT/'fixtures/qa_holdout';folder.mkdir(parents=True,exist_ok=True)
    families=['archive_workspace','workshop_planner']
    for family in families:
        path=folder/f'{family}.html';text=markup(family)
        if path.exists() and path.read_text(encoding='utf-8')!=text:raise FileExistsError('Existing held-out fixture changed; preserve it and create a new version')
        if not path.exists():path.write_text(text,encoding='utf-8')
    metadata=ROOT/'data/raw/custom_screenshots/qa_holdout_metadata.jsonl';rows=read_jsonl(metadata);seen={r['id'] for r in rows}
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(QuietHandler,directory=str(folder)))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            for family in families:
                for width,height in [(1280,800),(1600,1000)]:
                    for theme in ['light','dark']:
                        context=browser.new_context(viewport={'width':width,'height':height},device_scale_factor=1,color_scheme=theme);page=context.new_page()
                        for state in [0,1,2]:
                            image_id=f'qah_{family}_{width}_{theme}_{state}'
                            if image_id in seen:continue
                            page.goto(f'http://127.0.0.1:{server.server_port}/{family}.html?theme={theme}&state={state}',wait_until='networkidle')
                            row=save_capture(page,image_id,'qa_holdout_'+family,'test',f'fixture://qa_holdout/{family}?theme={theme}&state={state}',
                                'local_fixture',{'fixture_sha256':sha256(folder/f'{family}.html'),'browser_version':browser.version,'theme':theme,'state':state,
                                'group_id':'qa_holdout_challenge_v1','purpose':'Independent original template challenge; provisional labels, never used in training'})
                            rows.append(row);seen.add(image_id);write_jsonl(metadata,rows)
                        context.close()
                print(f'{family}: captured held-out challenge views.',flush=True)
            browser.close()
    finally:server.shutdown();server.server_close()
    print(f'{len(rows)} additional test candidates. Original metadata/proposals were not changed.')

if __name__=='__main__':main()
