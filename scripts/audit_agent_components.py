"""Read-only model checks and clearly labelled controlled Chrome failure scenarios."""
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import sys
import time
from types import MethodType

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--app-url',default='http://127.0.0.1:8502')
    args=parser.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    from playwright.sync_api import sync_playwright
    from neuropilot.agent.nlu import NLU
    from neuropilot.agent.grounding import Grounder
    from neuropilot.agent.executor import AgentExecutor,APPROVED_DOWNLOAD_ROOT
    from neuropilot.agent.planner import ClarificationNeeded
    import torch
    nlu=NLU()
    assert nlu.model.embedding.num_embeddings==len(nlu.vocab)
    assert nlu.model.intent_head.out_features==len(nlu.intents)
    assert nlu.model.slot_head.out_features==len(nlu.tags)
    assert all(p.device.type=='cpu' and torch.isfinite(p).all() for p in nlu.model.parameters())
    commands=['Open Wikipedia.','Search for graph algorithms.','Find documents about neural networks.',
              'Download the PDF.','Go back.','Scroll down 500 pixels.','Scroll up.','Scroll to top.',
              'Scroll to bottom.','Scroll down five hundred pixels.','Write me a poem.',
              'Delete all files from my computer.','Log in to my bank account.','','!!!','word '*300]
    predictions=[]
    for command in commands:
        a=nlu.predict(command);b=nlu.predict(command)
        assert {k:v for k,v in a.items() if k!='elapsed_seconds'}=={k:v for k,v in b.items() if k!='elapsed_seconds'}
        assert math.isfinite(a['confidence'])
        for slot in a['slots']:
            assert command[slot['start']:slot['end']]==slot['text']
        predictions.append({'command':command,'prediction':a})
    report={'nlu':{'device':'cpu','vocabulary_size':len(nlu.vocab),'intents':nlu.intents,'bio_tags':nlu.tags,
        'tensor_compatibility':True,'finite_parameters':True,'consistent_predictions':True,'predictions':predictions},
        'scenarios':[]}
    with sync_playwright() as p:
        b=p.chromium.launch(channel='chrome',headless=True)
        c=b.new_context(viewport={'width':1440,'height':900});page=c.new_page()
        page.goto('http://127.0.0.1:8766/qa_controls.html')
        shot=out/'six_class_controls.png';page.screenshot(path=str(shot))
        from yolo_training import get_yolo
        detector=get_yolo()(str(ROOT/'artifacts/phase2/yolo_pre_v1/detector/weights/best.pt'))
        assert len(detector.names)==6
        from neuropilot.agent.grounding import LABELS
        assert [detector.names[i].upper() for i in range(6)]==LABELS
        t=time.perf_counter()
        prediction=detector.predict(str(shot),device='cpu',imgsz=416,conf=0.25,verbose=False,save=False)[0]
        elapsed=time.perf_counter()-t
        height,width=prediction.orig_shape
        boxes=[]
        for bbox,confidence,cls in zip(prediction.boxes.xyxy.tolist(),prediction.boxes.conf.tolist(),prediction.boxes.cls.tolist()):
            x1,y1,x2,y2=bbox
            assert 0<=x1<x2<=width and 0<=y1<y2<=height
            assert math.isfinite(confidence) and 0.25<=confidence<=1
            boxes.append({'bbox':bbox,'confidence':confidence,'class_id':int(cls),'class':detector.names[int(cls)]})
        prediction.save(str(out/'six_class_overlay.png'))
        high=detector.predict(str(shot),device='cpu',imgsz=416,conf=0.99,verbose=False,save=False)[0]
        assert all(v>=0.99 for v in high.boxes.conf.tolist())
        report['high_threshold_detections']=len(high.boxes)
        report['yolo']={'device':'cpu','classes':detector.names,'boxes':boxes,'seconds':elapsed,
            'viewport':[width,height],'coordinate_geometry_valid':True,
            'overlay':str(out/'six_class_overlay.png'),
            'caution':'Fixture contains all six control types; this does not claim that all were detected correctly.'}
        grounder=Grounder()
        page.set_content('<h1>No controls on this controlled page</h1>')
        missing=out/'missing_controls';missing.mkdir()
        try:
            grounder.ground(page,'search','unit query',missing)
            outcome='UNEXPECTED_SELECTION'
        except ClarificationNeeded as exc: outcome=str(exc)
        assert list(missing.glob('yolo_overlay.png')) and outcome!='UNEXPECTED_SELECTION'
        report['scenarios'].append({'name':'DOM unavailable triggers actual YOLO then safe refusal',
            'status':'PASS','reason':outcome,'overlay':str(missing/'yolo_overlay.png')})
        page.set_content('<input type="search" aria-label="Search" disabled><input type="search" aria-label="Search" style="display:none"><input id="valid" type="search" aria-label="Search collection">')
        choice=grounder._dom(page,'search','query')
        assert choice['selector']=='#valid'
        report['scenarios'].append({'name':'DOM visibility enabled and aria targeting','status':'PASS','selection':choice})
        page.set_content('<h1>Result not available</h1><a href="/home">Unrelated navigation</a>')
        assert grounder._dom(page,'open_result','top result') is None
        report['scenarios'].append({'name':'No search result does not select arbitrary navigation','status':'PASS'})
        page.set_content('<div id="target"></div><script>setTimeout(()=>document.querySelector("#target").innerHTML=\'<input id="late" type="search" aria-label="Search">\',{500:500}[500])</script>')
        page.locator('#late').wait_for(state='visible')
        assert grounder._dom(page,'search','query')['selector']=='#late'
        report['scenarios'].append({'name':'Delayed search control after explicit browser wait','status':'PASS',
            'limit':'This does not establish that every dynamic page is automatically retried.'})
        try:
            grounder._choose([{'index':0,'href':'https://example.invalid/a.pdf','bbox':[10,10,100,40],'relevance_score':2},
                             {'index':1,'href':'https://example.invalid/b.pdf','bbox':[11,11,101,41],'relevance_score':2}],'download')
            raise AssertionError('Ambiguous overlapping mock candidates selected')
        except ClarificationNeeded:
            report['scenarios'].append({'name':'Overlapping tied candidates refused','status':'PASS','operation':'Explicit synthetic candidate unit check, not real detector output'})
        # No physical microphone recording: enumerate device kinds only.
        c.grant_permissions(['microphone'])
        page.goto(args.app_url)
        report['microphone_inventory']=page.evaluate("async()=>({permission:(await navigator.permissions.query({name:'microphone'})).state,physical_audio_input_count:(await navigator.mediaDevices.enumerateDevices()).filter(d=>d.kind==='audioinput').length})")
        c.close();b.close()
        # Denial/missing-device simulations test the native widget and typed-input survival.
        report['recorder_faults']=[]
        for kind in ['NotAllowedError','NotFoundError']:
            b=p.chromium.launch(channel='chrome',headless=True)
            c=b.new_context();pg=c.new_page()
            c.add_init_script("navigator.mediaDevices.getUserMedia=()=>Promise.reject(new DOMException('Controlled recorder test','"+kind+"'))")
            pg.goto(args.app_url)
            pg.get_by_role('button',name='Record',exact=True).click()
            pg.wait_for_timeout(800)
            widget=pg.locator('[data-testid="stAudioInput"]').inner_text()
            typed=pg.get_by_label('Instruction',exact=True).is_editable()
            disabled=pg.get_by_role('button',name='Transcribe recording',exact=True).is_disabled()
            assert typed and disabled and pg.locator('[data-testid="stException"]').count()==0
            pg.screenshot(path=str(out/('recorder_'+kind+'.png')))
            report['recorder_faults'].append({'fault':kind,'injection':'Simulated getUserMedia failure, not physical hardware failure',
                'native_widget_text':widget,'alerts':pg.locator('[role="alert"]').all_text_contents(),'typed_input_editable':typed,'transcribe_disabled':disabled,'app_crash':False})
            c.close();b.close()

    # These use real isolated Chrome contexts but inject action failures explicitly.
    for name,command,start in [('navigation_timeout','Open http://127.0.0.1:8766/',None),
                                ('download_action_failure','Download the PDF.','http://127.0.0.1:8766/paper.html')]:
        agent=AgentExecutor(nlu,browser_channel='chrome')
        def injected(self,*args,**kwargs): raise TimeoutError('Controlled injected '+name)
        agent._step=MethodType(injected,agent)
        result=agent.run(command,current_url=start)
        expected_retries=2 if name=='navigation_timeout' else 0
        assert result['status']=='failed' and result['retries']==expected_retries
        report['scenarios'].append({'name':name,'status':'PASS','operation':'Explicit mocked failure with actual Chrome context',
                                   'expected_retries':expected_retries,'result':result})
    folder=APPROVED_DOWNLOAD_ROOT/'final_invalid_pdf_check'
    before=set(folder.glob('*')) if folder.exists() else set()
    agent=AgentExecutor(nlu,browser_channel='chrome',download_folder=folder)
    result=agent.run('Download the PDF.',current_url='http://127.0.0.1:8766/invalid_download.html',
        approval={'confirmed':True,'url':'http://127.0.0.1:8766/audit_invalid.txt','folder':str(folder.resolve())})
    created=set(folder.glob('*'))-before
    assert result['status']=='failed' and result['retries']==0 and len(created)==1
    assert 'not a PDF' in result['reason']
    report['scenarios'].append({'name':'Invalid PDF rejected without automatic duplicate download',
        'status':'PASS','controlled_local_fixture':True,'created_files':len(created),'result':result})
    report['physical_microphone_test']='NOT TESTED: device enumeration is not spoken physical-input verification'
    (out/'component_results.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({'nlu_predictions':len(predictions),'yolo_detections':len(boxes),
        'scenarios':len(report['scenarios']),'recorder_faults':len(report['recorder_faults']),
        'physical_microphone':report['microphone_inventory']}))


if __name__=='__main__':
    main()
