"""Verify independent Gradio state by observed follow-up execution, not hidden state."""
import json,time,hashlib,csv,io
from pathlib import Path
from playwright.sync_api import sync_playwright
from final_gradio_verification import execute,OUT
started=time.perf_counter();runs=[]
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True);contexts=[b.new_context(),b.new_context()];pages=[c.new_page() for c in contexts]
    for page,topic in zip(pages,['solar papers','neural networks']):
        setup=execute(page,'T28_'+topic.split()[0]+'_setup','Open http://127.0.0.1:8766/','isolation_final',7862)
        search=execute(page,'T28_'+topic.split()[0]+'_search','Search for '+topic+'.','isolation_final',7862,navigate=False)
        runs.append({'topic':topic,'setup':setup,'search':search})
    for page,row in zip(pages,runs):
        row['open']=execute(page,'T28_'+row['topic'].split()[0]+'_open','Open the first result.','isolation_final',7862,navigate=False)
        row['followup']=execute(page,'T28_'+row['topic'].split()[0]+'_followup','Go back to the previous page and continue searching for related results.','isolation_final',7862,navigate=False)
        row['approval_disabled']=page.get_by_role('button',name='Approve selected batch',exact=True).is_disabled()
        row['executed_query']=next((s.get('query') for s in (row['followup'].get('result') or {}).get('plan',{}).get('steps',[]) if s.get('action')=='search'),None)
    ok=all(r['executed_query']==r['topic'] and r['followup']['status']=='PASS' and r['approval_disabled'] for r in runs)
    report={'test_id':'T28','status':'PASS' if ok else 'FAIL','execution_mode':'Actual Chrome with two independent Gradio sessions, deterministic/trained fallback; no live LLM',
            'elapsed_seconds':time.perf_counter()-started,'runs':runs,'scope':'Observed separate search topics survive both sessions and contextual follow-ups; jobs are serialized by app queue'}
    (OUT/'acceptance_isolation_final.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('T28',report['status'])
    for c in contexts:c.close()
    # Saved approval restore and real report downloads, no new transfer approval.
    page=b.new_page();page.goto('http://127.0.0.1:7862/');ident='60af8380b96b457da5693fdd1ad987dc'
    state=json.loads(Path('artifacts/collections',ident,'state.json').read_text())
    original=[(f['file_path'],hashlib.sha256(Path(f['file_path']).read_bytes()).hexdigest(),Path(f['file_path']).stat().st_mtime_ns) for f in state['files']]
    page.get_by_text('Resume a saved collection',exact=True).click();page.get_by_role('textbox',name='Collection ID',exact=True).fill(ident);page.get_by_role('button',name='Load saved collection',exact=True).click()
    deadline=time.monotonic()+20
    while page.get_by_role('textbox',name='Status',exact=True).input_value()!='SUCCESS' and time.monotonic()<deadline:page.wait_for_timeout(200)
    checks={'ui_status':page.get_by_role('textbox',name='Status',exact=True).input_value(),
            'approve_disabled':page.get_by_role('button',name='Approve selected batch',exact=True).is_disabled(),'exports':[]}
    for url in page.locator('a[href]').evaluate_all('es=>es.map(a=>a.href)'):
        if '/file=' not in url:continue
        if not any(url.split('?',1)[0].endswith(x) for x in ['results.csv','files.csv','state.json']):continue
        response=page.request.get(url);body=response.body();item={'url':url,'status':response.status,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
        if 'state.json' in url:item['selected']=json.loads(body)['summary']['selected']
        else:item['rows']=len(list(csv.DictReader(io.StringIO(body.decode('utf-8-sig')))))
        checks['exports'].append(item)
    checks['source_hashes_and_mtimes_unchanged']=original==[(f['file_path'],hashlib.sha256(Path(f['file_path']).read_bytes()).hexdigest(),Path(f['file_path']).stat().st_mtime_ns) for f in state['files']]
    checks['pass']=checks['approve_disabled'] and checks['ui_status']=='SUCCESS' and len(checks['exports'])==3 and checks['source_hashes_and_mtimes_unchanged']
    page.screenshot(path=str(OUT/'evidence/saved_collection_exports.png'),full_page=True)
    (OUT/'saved_collection_exports.json').write_text(json.dumps(checks,indent=2),encoding='utf-8');print('Restore/exports',checks['pass']);b.close()
