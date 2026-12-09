"""Actual Chrome checks of the offline manual; no API calls or project execution."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1];P=ROOT/'reports/ANNDL_Interactive_Manual';checks=[]
def check(name,value,detail=None):
    checks.append({'name':name,'passed':bool(value),'detail':detail});print(name,'PASS' if value else 'FAIL',flush=True)
    assert value,(name,detail)
def main():
    errors=[]
    with sync_playwright() as p:
        b=p.chromium.launch(channel='chrome',headless=True)
        context=b.new_context(viewport={'width':1440,'height':1000},accept_downloads=True)
        page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((P/'interactive_manual.html').as_uri());page.wait_for_selector('#s1.active')
        check('Ten chapters',page.locator('.chapter').count()==10)
        check('Offline assets loaded',page.locator('img').evaluate_all('imgs=>imgs.every(i=>i.complete&&i.naturalWidth>0)'))
        for i in range(1,11):
            page.locator('nav a').nth(i-1).click();page.locator(f'#s{i}.active').wait_for()
            check('Chapter '+str(i)+' interactive study controls',page.locator(f'#s{i} .note').count()==1 and page.locator(f'#s{i} .quiz .answer').count()==3)
        page.locator('nav a').nth(0).click();page.locator('#s1 .note').fill('Automated study-state verification only; no project approvals.')
        page.locator('#s1 .read-check').check();check('Study progress',page.locator('#progress').inner_text().startswith('1 / 10'))
        page.reload();check('Study note persisted','Automated study-state' in page.locator('#s1 .note').input_value())
        check('Study checkbox persisted',page.locator('#s1 .read-check').is_checked())
        page.locator('#s1 .quiz .answer').nth(0).click();check('Study feedback', 'Correct for this study question' in page.locator('#s1 .feedback').inner_text())
        page.locator('#s1 svg g[id^="label-"]').first.click();check('Flowchart hotspot',' - ' in page.locator('#s1 .module-detail').inner_text())
        page.locator('nav a').nth(1).click();page.locator('#exampleSelect').select_option('combined');check('Recorded multi-source example','image classification' in page.locator('#exampleOutput').inner_text())
        page.locator('nav a').nth(2).click();page.locator('#outcomeCohort').select_option('latest');check('Outcome cohort selector','Latest per-case' in page.locator('#outcomeChart').inner_text())
        page.locator('nav a').nth(6).click();page.locator('#modelSelect').select_option('candidate');check('Unpromoted model shown','249,432' in page.locator('#modelOutput').inner_text() and 'Not promoted' in page.locator('#modelOutput').inner_text())
        page.locator('nav a').nth(7).click();page.locator('#cohortSelect').select_option('source_external_website');check('Actual external AP50','0.0435' in page.locator('#metricOutput').inner_text())
        page.locator('#metricSelect').select_option('metrics/mAP50-95(B)');check('Actual external AP50-95','0.0092' in page.locator('#metricOutput').inner_text())
        page.locator('#caseStatus').select_option('FAIL');check('Failure filter','1 matching recorded cases' in page.locator('#caseTable').inner_text())
        page.locator('#caseStatus').select_option('');page.locator('#caseFilter').fill('phrasing');check('Text filter','5 matching recorded cases' in page.locator('#caseTable').inner_text())
        with page.expect_download() as event:page.locator('#exportCases').click()
        f=P/'_qa/filtered_results.csv';event.value.save_as(f);check('Actual filtered CSV export',len(f.read_text().splitlines())==6)
        with page.expect_download() as event:page.locator('#exportNotes').click()
        f=P/'_qa/study_notes_test.json';event.value.save_as(f);notes=json.loads(f.read_text());check('Study notes export',notes['read']['1'] is True and 'no application approvals' in notes['scope'])
        page.locator('nav a').nth(9).click();page.locator('#referenceSearch').fill('LSTM');check('Reference search',page.locator('.reference:visible').count()==1)
        check('Next disabled at last chapter',page.locator('#next').is_disabled())
        for width,name in [(1440,'desktop'),(768,'tablet'),(390,'mobile')]:
            page.set_viewport_size({'width':width,'height':1000});page.locator('nav a').nth(7).click()
            check('No page overflow '+name,page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
            page.screenshot(path=str(P/'_qa'/('interactive_'+name+'.png')),full_page=True)
        check('No JavaScript errors',not errors,errors)
        # Remove the synthetic study entries from this verification browser only.
        page.evaluate("localStorage.removeItem('neuropilot_manual_study_v1')")
        b.close()
    (P/'_qa/interactive_checks.json').write_text(json.dumps({'checks':checks,'errors':errors},indent=2),encoding='utf-8')

if __name__=='__main__':
    try:main()
    finally:(P/'_qa/interactive_checks.json').write_text(json.dumps({'checks':checks},indent=2),encoding='utf-8')
