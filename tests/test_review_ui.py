"""Browser acceptance/edit/reject/export tests use only independent synthetic fixtures."""
import json
import os
import shutil
import threading
from pathlib import Path
import pytest
from PIL import Image
from common import ROOT,CLASSES,INTENTS,SLOTS,write_json
from review_support import fingerprint,recorded_approval,recorded_decision
from serve_review import make_server
from review_annotations import apply_decisions
from review_commands import apply_command_decisions

@pytest.fixture
def review_browser(tmp_path,monkeypatch):
    monkeypatch.setenv('PLAYWRIGHT_BROWSERS_PATH',str(ROOT/'.tools/browsers'))
    folder=tmp_path/'data/interim/annotation_review';folder.mkdir(parents=True)
    for name in ['review_ui.html','review_ui.css','review_ui.js']:shutil.copy2(ROOT/'scripts'/name,folder/('index.html' if name.endswith('html') else name))
    image_path=tmp_path/'data/raw/custom_screenshots/synthetic.png';image_path.parent.mkdir(parents=True)
    Image.new('RGB',(600,400),'white').save(image_path)
    def image_row(name,split):
        row={'id':name,'split':split,'group_id':'synthetic_'+split,'page_family':'synthetic','width':600,'height':400,
             'image_path':'data/raw/custom_screenshots/synthetic.png','review_status':'needs_review',
             'annotations':[{'class_id':i,'bbox_xyxy':[20+i*70,20,70+i*70,60],'annotation_id':f'box{i}'} for i in range(6)]}
        row['record_sha256']=fingerprint(row);return row
    command={'id':'synthetic_command','text':'Search for solar papers','intent':'SEARCH','slots':[{'type':'QUERY','start':11,'end':23,'text':'solar papers'}],
             'split':'test','group_id':'synthetic_nlp','review_status':'pending_review','source':'test_fixture'}
    command['record_sha256']=fingerprint(command)
    write_json(folder/'review_data.json',{'workspace_key':str(tmp_path),'classes':CLASSES,'intents':INTENTS,'slots':SLOTS,
        'vision':[image_row('synthetic_test','test'),image_row('synthetic_train','train')],
        'nlp':[command],'webui':[image_row('synthetic_webui','train')]})
    server=make_server(0,tmp_path);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True);context=browser.new_context(accept_downloads=True,viewport={'width':1500,'height':1100});page=context.new_page()
        errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(f'http://127.0.0.1:{server.server_port}/data/interim/annotation_review/index.html')
        page.get_by_role('button',name='Screenshots',exact=True).click()
        page.wait_for_function('document.querySelector("canvas").width===600')
        yield page,errors,tmp_path
        context.close();browser.close()
    server.shutdown();server.server_close()

def test_visual_edit_accept_restore_reject_and_export(review_browser):
    page,errors,tmp_path=review_browser
    assert page.locator('#legend span').count()==6
    assert 'synthetic_test' in page.locator('#status').inner_text()
    page.locator('#reviewer').fill('SYNTHETIC UI TEST REVIEWER')
    boxes=json.loads(page.locator('#boxes').input_value());boxes[0]['bbox_xyxy']=[25,25,80,65]
    page.locator('#boxes').fill(json.dumps(boxes));page.locator('#redraw').click()
    page.locator('#accept').click()
    assert 'synthetic_train' in page.locator('#status').inner_text()
    page.locator('#reject').click()
    with page.expect_download() as event:page.locator('#export').click()
    download=event.value;target=tmp_path/'decisions.json';download.save_as(target)
    decisions=json.loads(target.read_text());assert len(decisions)==2
    assert {d['decision'] for d in decisions}=={'reviewed','rejected'}
    assert decisions[0]['annotations'][0]['bbox_xyxy']==[25,25,80,65]
    assert all(d['dataset']=='vision' and d['record_sha256'] for d in decisions)
    source=json.loads((tmp_path/'data/interim/annotation_review/review_data.json').read_text())['vision']
    for r in source:r.pop('record_sha256')
    imported=apply_decisions(source,decisions)
    assert {r['review_status'] for r in imported}=={'reviewed','rejected'}
    page.reload();page.get_by_role('button',name='Screenshots',exact=True).click();page.wait_for_function('document.querySelector("canvas").width===600')
    assert '2 local decisions' in page.locator('#progress').inner_text()
    assert not errors

def test_command_slot_edit_and_export(review_browser):
    page,errors,tmp_path=review_browser
    page.get_by_role('button',name='Commands',exact=True).click()
    page.locator('#reviewer').fill('SYNTHETIC NLP TEST REVIEWER')
    page.locator('#command-text').fill('Search for lunar papers')
    page.locator('#slots').fill(json.dumps([{'type':'QUERY','start':12,'end':23,'text':'unar papers'}]))
    page.locator('#validate-command').click();assert 'splits a token' in page.locator('#notice').inner_text()
    page.locator('#slots').fill(json.dumps([{'type':'QUERY','start':11,'end':23,'text':'lunar papers'}]))
    page.locator('#validate-command').click();assert 'align' in page.locator('#notice').inner_text()
    page.locator('#accept').click()
    with page.expect_download() as event:page.locator('#export').click()
    target=tmp_path/'nlp.json';event.value.save_as(target);decision=json.loads(target.read_text())[0]
    assert decision['dataset']=='nlp' and decision['text']=='Search for lunar papers' and decision['slots'][0]['text']=='lunar papers'
    source=json.loads((tmp_path/'data/interim/annotation_review/review_data.json').read_text())['nlp']
    source[0].pop('record_sha256')
    assert apply_command_decisions(source,[decision])[0]['text']=='Search for lunar papers'
    assert not errors

def test_browser_draw_and_update_box(review_browser):
    page,errors,_=review_browser
    page.locator('#class').select_option('5');page.locator('#draw').click()
    rect=page.locator('#canvas').bounding_box()
    page.mouse.move(rect['x']+40,rect['y']+150);page.mouse.down();page.mouse.move(rect['x']+150,rect['y']+200);page.mouse.up()
    assert len(json.loads(page.locator('#boxes').input_value()))==7
    page.locator('#class').select_option('1');page.locator('#update-box').click()
    assert json.loads(page.locator('#boxes').input_value())[-1]['class_id']==1
    page.locator('#delete-box').click();assert len(json.loads(page.locator('#boxes').input_value()))==6
    assert not errors

def test_priority_dashboard_and_keyboard_never_approve(review_browser):
    page,errors,_=review_browser
    page.locator('[data-priority="nlp:test"]').click()
    assert page.locator('#split').input_value()=='test' and 'synthetic_command' in page.locator('#status').inner_text()
    assert 'Approved 0' in page.locator('#dashboard').inner_text()
    page.get_by_role('button',name='Screenshots',exact=True).click()
    page.keyboard.press('Alt+ArrowRight')
    assert 'synthetic_train' in page.locator('#status').inner_text()
    assert 'Approved 0' in page.locator('#dashboard').inner_text()
    assert not errors

def test_unaccepted_editing_draft_export_restore(review_browser):
    page,errors,tmp_path=review_browser
    page.locator('[data-priority="nlp:test"]').click()
    page.locator('#command-text').fill('Unfinished editing draft')
    page.locator('#save-draft').click()
    assert 'No approval recorded' in page.locator('#notice').inner_text()
    with page.expect_download() as event:page.locator('#export-drafts').click()
    target=tmp_path/'unaccepted.json';event.value.save_as(target)
    assert json.loads(target.read_text())[0]['decision']=='draft'
    page.evaluate('localStorage.clear()');page.reload()
    page.wait_for_function('document.querySelector("#command-text").value.length>0')
    page.locator('#import').set_input_files(target)
    page.wait_for_function('document.querySelector("#command-text").value==="Unfinished editing draft"')
    assert 'Approved 0' in page.locator('#dashboard').inner_text()
    assert not errors

def test_zoom_keeps_original_image_coordinates(review_browser):
    page,errors,_=review_browser
    page.locator('#zoom').select_option('2');page.locator('#canvas').scroll_into_view_if_needed()
    page.locator('#draw').click();rect=page.locator('#canvas').bounding_box()
    page.mouse.move(rect['x']+100,rect['y']+200);page.mouse.down();page.mouse.move(rect['x']+240,rect['y']+300);page.mouse.up()
    box=json.loads(page.locator('#boxes').input_value())[-1]['bbox_xyxy']
    assert box==pytest.approx([50,100,120,150],abs=.01)
    assert not errors

def test_applied_decision_reconciles_browser_draft_and_dashboard(review_browser):
    page,errors,tmp_path=review_browser
    page.locator('#reviewer').fill('SYNTHETIC IMPORT FIXTURE')
    page.locator('#accept').click()
    with page.expect_download() as event:page.locator('#export').click()
    target=tmp_path/'applied.json';event.value.save_as(target);decisions=json.loads(target.read_text())
    payload_path=tmp_path/'data/interim/annotation_review/review_data.json';data=json.loads(payload_path.read_text());source=data['vision']
    for row in source:row.pop('record_sha256')
    source=apply_decisions(source,decisions,require_fingerprint=True)
    for row in source:
        row['record_sha256']=fingerprint(row);row['recorded_decision_valid']=recorded_decision(row);row['recorded_approval_valid']=recorded_approval(row)
    data['vision']=source;write_json(payload_path,data)
    page.reload();page.get_by_role('button',name='Screenshots',exact=True).click()
    page.wait_for_function('document.querySelector("canvas").width===600')
    assert '0 local decisions' in page.locator('#progress').inner_text()
    assert 'Approved 1' in page.locator('#dashboard').inner_text()
    assert not errors
