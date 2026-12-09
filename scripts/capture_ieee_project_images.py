"""Capture saved project results read-only; never run a task or approve a download."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'reports/IEEE_LaTeX_Final'

def main():
    rows={r['test']:r for r in json.loads((P/'evidence/latest_app_results.json').read_text())}
    captures=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page(viewport={'width':1100,'height':1000})
        page.goto('http://127.0.0.1:7865/')
        page.get_by_text('Backend connected',exact=True).wait_for()
        def restore(ident):
            page.get_by_role('button',name='Saved collections',exact=False).click()
            page.get_by_label('Collection ID',exact=True).fill(ident)
            page.get_by_role('button',name='Load saved collection',exact=True).click()
            page.wait_for_timeout(750)
        for case in ['dataset','repository']:
            ident=rows[case]['result']['id'];restore(ident)
            page.get_by_role('button',name='Workspace',exact=False).click()
            card=page.locator('section.card').filter(has=page.get_by_role('heading',name='Collected sources',exact=True))
            table=card.get_by_role('table')
            # First observed row only; captions identify these as excerpts.
            row=table.locator('tbody tr').first
            path=P/'screenshots'/('project_'+case+'_record.png')
            row.screenshot(path=str(path))
            captures.append({'image':str(path.relative_to(P)),'collection_id':ident,
              'source_result_index':1,'scope':'actual first retained row; read-only restore; no new run',
              'displayed_text':row.inner_text()})
        restore(rows['research']['result']['id'])
        page.get_by_role('button',name='Downloads',exact=False).click()
        path=P/'screenshots/project_pending_approval.png'
        page.locator('fieldset').screenshot(path=str(path))
        captures.append({'image':str(path.relative_to(P)),'collection_id':rows['research']['result']['id'],
            'scope':'actual pending targets; no approval button pressed'})
        ident='595564c031034e21b2304d2ef6ac06dd';restore(ident)
        page.get_by_role('button',name='Downloads',exact=False).click()
        path=P/'screenshots/project_verified_source_exports.png'
        page.locator('.download-grid').screenshot(path=str(path))
        captures.append({'image':str(path.relative_to(P)),'collection_id':ident,
            'scope':'retained authorized source-file links and separate report links; no transfer initiated'})
        browser.close()
    (P/'evidence/project_image_provenance.json').write_text(json.dumps(captures,indent=2),encoding='utf-8')
    print('Captured',len(captures),'genuine project images without executing instructions or approving files.')

if __name__=='__main__':main()
