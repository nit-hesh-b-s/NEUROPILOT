"""Export only recorded paper, approval, browser and file outcomes."""
import csv
import io
import json
from pathlib import Path

FIELDS=['arxiv_id','title','authors','published_date','abstract_url','pdf_url','source',
        'abstract_status','approval_status','download_status','file_path','valid_pdf','error']


def report_rows(state):
    rows=[]
    for p in state.get('papers',[]):
        rows.append({**{k:p.get(k,'') for k in FIELDS},'authors':'; '.join(p.get('authors',[])),
                     'abstract_status':p.get('abstract_verification',{}).get('status','not_requested'),
                     'valid_pdf':p.get('download',{}).get('postcondition',{}).get('valid_pdf',False)})
    return rows


def csv_bytes(state):
    stream=io.StringIO(newline='')
    writer=csv.DictWriter(stream,fieldnames=FIELDS,extrasaction='ignore')
    writer.writeheader();writer.writerows(report_rows(state))
    return stream.getvalue().encode('utf-8-sig')


def save_reports(state,directory):
    directory=Path(directory)
    (directory/'collection.csv').write_bytes(csv_bytes(state))
    (directory/'collection.json').write_text(json.dumps(state,indent=2,ensure_ascii=False),encoding='utf-8')
    text='# Research collection\n\nSource: '+state.get('source','unknown')+'\n\nStatus: '+state['status']+'\n\n'
    if state.get('error'):text+='Error: '+state['error']+'\n\n'
    for p in report_rows(state):
        text+='- '+p['title']+' ('+p['published_date']+'); abstract: '+p['abstract_status']+'; approval: '+p['approval_status']+'; download: '+p['download_status']+'\n  '+str(p['abstract_url'])+'\n  '+str(p['pdf_url'])+'\n  '+str(p['file_path'])+'\n'
    (directory/'collection.md').write_text(text,encoding='utf-8')
    return {k:str(directory/('collection.'+k)) for k in ['csv','json','md']}
