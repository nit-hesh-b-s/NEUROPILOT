"""Explicitly fictional, local-only research workflow fixtures. Never live arXiv data."""
from datetime import date,timedelta
import html
import json
from urllib.parse import urlparse,parse_qs

BASE='http://127.0.0.1:8766'
LABEL='FICTIONAL LOCAL TEST PAPER'


def records(today=None):
    today=today or date.today()
    rows=[]
    for i,days in [(1,2),(2,5),(3,10),(4,20),(5,25),(6,1),(7,800),(8,8),(9,9)]:
        title=f'{LABEL} {i}: CNN-based image classification experiment'
        abstract=f'{LABEL}. Synthetic CNN convolutional neural network image classification data for software tests only.'
        if i==6:title=f'{LABEL}: Quantum chemistry';abstract='Unrelated synthetic chemistry test.'
        if i==8:title=f'{LABEL}: Ambiguous document';abstract='Ambiguous synthetic document for a deliberate ID mismatch test.'
        if i==9:title=f'{LABEL}: Delayed document';abstract='Delayed synthetic document for a browser loading test.'
        ident=f'TEST.{i:03d}'
        rows.append({'id':ident,'title':title,'abstract':abstract,'authors':['Fictional Test Author '+str(i)],
            'date':(today-timedelta(days=days)).isoformat(),'abstract_url':BASE+'/research/abs/'+ident,
            'pdf_url':None if i==4 else BASE+'/research/pdf/'+ident+'.pdf'})
    return rows


def respond(handler,root):
    path=urlparse(handler.path).path
    if not path.startswith('/research'):return False
    rows=records();code=200;kind='text/html; charset=utf-8'
    if path=='/research/api':
        if 'network_failure' in handler.path:
            handler.send_error(503,'Controlled local metadata failure');return True
        from xml.sax.saxutils import escape
        entries=[]
        for r in rows:
            entry='<entry><id>'+r['abstract_url']+'</id><title>'+escape(r['title'])+'</title><summary>'+escape(r['abstract'])+'</summary><published>'+r['date']+'T00:00:00Z</published><updated>'+r['date']+'T00:00:00Z</updated><author><name>'+r['authors'][0]+'</name></author>'
            if r['pdf_url']:entry+='<link title="pdf" type="application/pdf" href="'+r['pdf_url']+'"/>'
            entries.append(entry+'</entry>')
        body=('<feed xmlns="http://www.w3.org/2005/Atom"><title>FICTIONAL LOCAL TEST DATA ONLY</title>'+''.join(entries)+'</feed>').encode();kind='application/atom+xml'
    elif path.startswith('/research/pdf/'):
        ident=path.rsplit('/',1)[-1].removesuffix('.pdf')
        if ident=='TEST.004':handler.send_error(404,'Controlled unavailable PDF');return True
        body=b'Not a PDF: deliberately corrupt local test' if ident=='TEST.005' else (root/'sample.pdf').read_bytes()
        kind='application/pdf'
    elif path.startswith('/research/abs/'):
        ident=path.rsplit('/',1)[-1];r=next((r for r in rows if r['id']==ident),None)
        if not r:handler.send_error(404);return True
        if ident=='TEST.009':
            import time;time.sleep(.3)
        shown='TEST.WRONG' if ident=='TEST.008' else ident
        body=('<!doctype html><html><meta name="citation_arxiv_id" content="'+shown+'"><title>FICTIONAL LOCAL RESEARCH FIXTURE</title><body><strong>FICTIONAL LOCAL TEST DATA ONLY — not arXiv</strong><h1>'+html.escape(r['title'])+'</h1><p>'+shown+'</p><p>'+r['date']+'</p><blockquote>'+html.escape(r['abstract'])+'</blockquote>'+('<a href="'+r['pdf_url']+'">Download PDF</a>' if r['pdf_url'] else '<p>No PDF available</p>')+'</body></html>').encode()
    else:
        body=('<h1>FICTIONAL LOCAL RESEARCH FIXTURE</h1><p>These are synthetic software test papers, not real research.</p>'+''.join('<p><a href="'+r['abstract_url']+'">'+html.escape(r['title'])+'</a> '+r['date']+'</p>' for r in rows)).encode()
    handler.send_response(code);handler.send_header('Content-Type',kind);handler.send_header('Content-Length',str(len(body)));handler.end_headers();handler.wfile.write(body)
    return True
