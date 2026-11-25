"""Read-only installed-Chrome verification of a completed saved collection."""
import argparse,csv,json,os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--id',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    state_path=ROOT/'artifacts/research_collections'/a.id/'state.json'
    s=json.loads(state_path.read_text(encoding='utf-8'))
    assert s['status']=='SUCCESS' and s['summary']['downloaded_verified']==3
    requests=set((ROOT/'artifacts/agent_requests').glob('*.result.json'))
    files=set(Path(s['papers'][0]['file_path']).parent.glob('*.pdf'))
    errors=[];os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    url='http://127.0.0.1:8502/?collection='+a.id
    with sync_playwright() as p:
        b=p.chromium.launch(channel='chrome');page=b.new_page(viewport={'width':1500,'height':1100},accept_downloads=True)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url)
        page.get_by_text('Final collection table',exact=True).wait_for(timeout=30000)
        page.wait_for_function("document.querySelector('[data-testid=stApp]')?.getAttribute('data-test-script-state')==='notRunning'",timeout=30000)
        assert not page.locator('[data-testid=stException]').count()
        body=page.locator('body').inner_text()
        assert all(p['title'] in body and p['file_path'] in body for p in s['papers'])
        assert 'Collection status: SUCCESS' in body
        assert not page.get_by_role('button',name='Confirm PDF 1',exact=True).count()
        page.get_by_text('Parsed research goal',exact=True).scroll_into_view_if_needed()
        page.screenshot(path=str(a.output/'completed_live_goal.png'))
        page.get_by_text('Final collection table',exact=True).scroll_into_view_if_needed()
        page.screenshot(path=str(a.output/'completed_live_table.png'))
        with page.expect_download() as dl:page.get_by_role('button',name='Download collection CSV',exact=True).click()
        path=a.output/'live_collection.csv';dl.value.save_as(path)
        with path.open(encoding='utf-8-sig',newline='') as stream:rows=list(csv.DictReader(stream))
        assert len(rows)==3 and all(r['download_status']=='verified' and r['valid_pdf']=='True' for r in rows)
        assert [r['file_path'] for r in rows]==[p['file_path'] for p in s['papers']]
        page.get_by_label('Recent window (months)',exact=True).fill('6')
        page.get_by_label('Recent window (months)',exact=True).press('Enter')
        page.wait_for_timeout(300)
        page.get_by_text('Final collection table',exact=True).wait_for()
        assert 'SUCCESS' in page.locator('body').inner_text()
        assert set((ROOT/'artifacts/agent_requests').glob('*.result.json'))==requests
        assert set(Path(s['papers'][0]['file_path']).parent.glob('*.pdf'))==files
        assert not errors
        result={'status':'PASS','url':url,'browser':{'channel':'chrome','version':b.version,'isolated':True},
            'actual_source':'arxiv','verified_files':len(files),'csv_rows':len(rows),'no_worker_or_pdf_on_rerender':True,
            'page_errors':errors,'approval_source':'explicit user confirmation in chat; not claimed as live UI approvals',
            'screenshots':['completed_live_goal.png','completed_live_table.png']}
        (a.output/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result),flush=True);b.close()


if __name__=='__main__':main()
