"""Validate the delivered PDF, including canonical form values and a separate fill test."""
from pathlib import Path
import hashlib,json
from pypdf import PdfReader,PdfWriter
from pypdf.generic import NameObject
ROOT=Path(__file__).resolve().parents[1];P=ROOT/'reports/ANNDL_Interactive_Manual';checks=[]
def check(name,ok,detail=None):
    checks.append({'name':name,'passed':bool(ok),'detail':detail})
    print(name,'PASS' if ok else 'FAIL',flush=True)
    assert ok,(name,detail)
def annots(page):
    arr=page.get('/Annots',[])
    return [x.get_object() for x in arr.get_object() if x.get_object().get('/Subtype')=='/Widget'] if hasattr(arr,'get_object') else []
def main():
    source=Path(r'C:\Users\nithe\Downloads\NeuroPilot_ANNDL_Manual_Enhanced.pdf')
    check('Original manual unchanged',hashlib.sha256(source.read_bytes()).hexdigest()=='553e4fc0105579a6046b34cfff0741b2b2e57ef7738ce6b3bd89b25546e29890')
    r=PdfReader(P/'NeuroPilot_ANNDL_Full_Page_Interactive.pdf');fields=r.get_fields() or {}
    check('Ten A4 pages',len(r.pages)==10 and all(abs(float(x.mediabox.width)-595.276)<1 and abs(float(x.mediabox.height)-841.89)<1 for x in r.pages))
    expected={f'{prefix}{i}' for i in range(1,11) for prefix in ['read','revisit','note']}
    check('Thirty uniquely named fields',len(fields)==30 and set(fields)==expected)
    check('Ten text fields and twenty checkboxes',sum(v.get('/FT')=='/Tx' for v in fields.values())==10 and sum(v.get('/FT')=='/Btn' for v in fields.values())==20)
    check('Delivered study fields blank',all(v.get('/V')==('' if k.startswith('note') else '/Off') for k,v in fields.items()))
    check('Three widgets on every page',all(len(annots(x))==3 for x in r.pages))
    canonical={f.get_object().get('/T'):f for f in r.trailer['/Root']['/AcroForm']['/Fields']}
    check('Widgets linked to canonical field tree',all(w.get('/T') in canonical and (w.indirect_reference==canonical[w['/T']] or w.get('/Parent')==canonical[w['/T']]) for p in r.pages for w in annots(p)))
    check('Form geometry inside page',all(0<=float(w['/Rect'][0])<float(w['/Rect'][2])<=float(p.mediabox.width) and 0<=float(w['/Rect'][1])<float(w['/Rect'][3])<=float(p.mediabox.height) for p in r.pages for w in annots(p)))
    check('Ten chapter bookmarks',len(r.outline)==10)
    check('All ten navigation destinations',all(f'p{i}' in r.named_destinations for i in range(1,11)))
    targets=[]
    for p in r.pages:
        for ref in p.get('/Annots',[]).get_object():
            a=ref.get_object();action=a.get('/A',{})
            if action.get('/S')=='/GoTo':targets.append(str(action.get('/D')))
    check('Internal links resolve',len(targets)>=130 and all(t in r.named_destinations for t in targets),{'internal_links':len(targets)})
    check('Vendor-neutral document text','gemini' not in ''.join(p.extract_text() for p in r.pages).lower())
    log=(P/'main.log').read_text(errors='replace')
    check('No overfull or missing-glyph warnings',not any(x in log for x in ['Overfull','Missing character','undefined references']))
    w=PdfWriter();w.clone_document_from_reader(r)
    w.update_page_form_field_values(w.pages[0],{'read1':NameObject('/Yes'),'note1':'QA sample only - not project approval.'},auto_regenerate=False)
    out=P/'_qa/form_fill_test.pdf'
    with out.open('wb') as f:w.write(f)
    filled=PdfReader(out);ff=filled.get_fields()
    check('Saved canonical fill values',ff['read1']['/V']=='/Yes' and ff['note1']['/V']=='QA sample only - not project approval.')
    widgets={x['/T']:x for x in annots(filled.pages[0])}
    check('Saved widget values agree',widgets['read1']['/V']=='/Yes' and widgets['read1']['/AS']=='/Yes' and widgets['note1']['/V']==ff['note1']['/V'])
    check('Filled appearance streams exist',bool(widgets['note1']['/AP']['/N'].get_data()) and bool(widgets['read1']['/AP']['/N']['/Yes'].get_data()))
    return {'pdf_pages':len(r.pages),'study_fields':len(fields),'internal_links':len(targets),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest()}
if __name__=='__main__':
    stats={}
    try:stats=main()
    finally:(P/'_qa/pdf_checks.json').write_text(json.dumps({'checks':checks,**stats},indent=2),encoding='utf-8')
