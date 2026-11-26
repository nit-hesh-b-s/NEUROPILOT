"""Chrome UI checks; no external files are approved or downloaded."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from neuropilot.agent.instruction_guide import EXAMPLES
from playwright.sync_api import sync_playwright
out=ROOT/'artifacts/instruction_expansion'
records=[];errors=[]
def save():
    (out/'chrome.json').write_text(json.dumps({'checks':records,'page_errors':errors,'scope':'Guide rendering and plan previews only; no external search/download success implied.'},indent=2),encoding='utf-8')
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    page=browser.new_page(viewport={'width':1500,'height':1000})
    page.on('pageerror',lambda exc:errors.append(str(exc)))
    def settle():
        page.wait_for_timeout(140)
        page.wait_for_function("document.querySelector('[data-testid=stApp]')?.getAttribute('data-test-script-state')==='notRunning'",timeout=30000)
    assert page.goto('http://127.0.0.1:8502/').status==200
    settle()
    page.get_by_role('button',name='Instruction guide and examples',exact=True).click()
    page.get_by_text('How to give an instruction',exact=True).wait_for()
    assert page.get_by_role('button',name='Download instruction guide',exact=True).is_visible()
    page.screenshot(path=str(out/'guide.png'))
    records.append({'check':'guide visible and downloadable','status':'PASS','browser':browser.version})
    page.keyboard.press('Escape')
    for label,url,command in EXAMPLES:
        field=page.get_by_label('Starting page URL',exact=True)
        field.fill(url);field.press('Enter');settle()
        field=page.get_by_label('Instruction',exact=True)
        field.fill(command);field.press('Tab');settle()
        page.get_by_role('button',name='Preview prediction and plan',exact=True).click();settle()
        buttons=page.get_by_role('button',name='Run search and collect',exact=True)
        if not buttons.count():buttons=page.get_by_role('button',name='Run research collection',exact=True)
        if not buttons.count():buttons=page.get_by_role('button',name='Run plan',exact=True)
        assert buttons.count() and buttons.first.is_enabled(),(label,page.locator('body').inner_text()[-3000:])
        assert not page.locator('[data-testid=stException]').count()
        records.append({'check':'preview','application':label,'status':'PASS','run_button':buttons.first.inner_text()})
        save()
    page.screenshot(path=str(out/'expanded_preview.png'))
    assert not errors,errors
    save()
    print(json.dumps({'preview_count':len(records)-1,'guide':'PASS','page_errors':errors}),flush=True)
    browser.close()
