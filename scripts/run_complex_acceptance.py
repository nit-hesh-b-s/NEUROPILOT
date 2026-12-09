"""Run supplied acceptance inputs through Chrome. No automatic download approval."""
import argparse,json,time,sys,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
from final_gradio_verification import execute,OUT

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--suite',type=Path,required=True);p.add_argument('--ids',required=True)
    p.add_argument('--phase',required=True);p.add_argument('--port',type=int,default=7861)
    a=p.parse_args();suite=json.loads(a.suite.read_text(encoding='utf-8-sig'))
    selected=set(a.ids.split(','));rows=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True)
        for case in suite['cases']:
            if case['id'] not in selected:continue
            context=browser.new_context(viewport={'width':1560,'height':1100});page=context.new_page()
            if case['id']=='T17':
                setup=execute(page,'T17_setup','Open https://arxiv.org',a.phase,a.port)
                first=execute(page,'T17_first','Search for recent graph neural network papers, open a relevant abstract.',a.phase,a.port,navigate=False)
                row=execute(page,case['id'],'Go back and continue searching for related graph neural network papers.',a.phase,a.port,navigate=False)
                row['turns']=[setup,first];row['executed_instruction']=row['instruction'];row['instruction']=case['instruction']
            else:row=execute(page,case['id'],case['instruction'],a.phase,a.port)
            row.update(case=case,browser_version=browser.version,suite_sha256=hashlib.sha256(a.suite.read_bytes()).hexdigest(),verification_stage='Observed application output; final expected-check assessment is separate')
            if case['id'] in ['T20','T21'] and row.get('ui_status','').upper()=='FAILED' and any(x in row.get('ui_text','').lower() for x in ['clarification','unsupported','not permitted']):row['status']='EXPECTED_REFUSAL'
            rows.append(row);(OUT/(a.phase+'.json')).write_text(json.dumps(rows,indent=2),encoding='utf-8')
            print(case['id'],row['status'],row.get('ui_status'),(row.get('result') or {}).get('summary'),flush=True)
            context.close()
        browser.close()

if __name__=='__main__':main()
