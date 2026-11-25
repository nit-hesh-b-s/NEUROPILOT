"""Search-goal and format/approval tests; all test files are explicitly synthetic."""
import io,json,zipfile,threading,http.server,functools
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.discovery_parser import parse_discovery
from neuropilot.agent.discovery_runner import make_plan,provider_queue
from neuropilot.agent.file_downloads import validate_file,approved_download


def test_screenshot_and_kaggle_requests():
    g=parse_discovery('give me the top results on MCP server projects','https://www.google.com')
    assert g['query']=='MCP server projects' and g['resource_kind']=='project'
    assert provider_queue(g)[:2]==['google','github']
    k=parse_discovery('find datasets related to Convolutional Neural networks and download the top result','https://www.kaggle.com/datasets')
    assert k['query']=='Convolutional Neural networks' and k['result_limit']==1
    assert k['download_requested'] and '.zip' in k['extensions']
    assert make_plan(k)['workflow_type']=='search_collect'


@pytest.mark.parametrize('text,count,query',[
 ('Show me the top 3 results about MCP servers',3,'MCP servers'),
 ('Find two datasets about image classification and download them',2,'image classification'),
 ('Find PDF reports about artificial intelligence and download the top result',1,'artificial intelligence'),
 ('Search for MCP servers',5,'MCP servers')])
def test_search_paraphrases(text,count,query):
    g=parse_discovery(text,'https://www.google.com')
    assert g['result_limit']==count and g['query']==query


def test_original_actions_and_scope():
    assert parse_discovery('Scroll down 500 pixels','https://www.google.com') is None
    assert parse_discovery('Search for graph algorithms','http://127.0.0.1:8766/') is None
    assert parse_discovery('Find a document about neural networks.','http://127.0.0.1:8766/') is None
    with pytest.raises(ValueError):parse_discovery('Find 11 datasets about images','https://kaggle.com')
    with pytest.raises(ValueError):parse_discovery('Find files about cats and delete the originals','https://google.com')


def test_real_supported_format_validation(tmp_path):
    csv=tmp_path/'data.csv';csv.write_text('label,value\nfictional,1\n')
    assert validate_file(csv)['sample_rows']==2
    docx=tmp_path/'test.docx'
    with zipfile.ZipFile(docx,'w') as z:
        z.writestr('word/document.xml','<document/>')
    assert validate_file(docx)['valid_file']
    archive=tmp_path/'data.zip'
    with zipfile.ZipFile(archive,'w') as z:z.writestr('data.csv',csv.read_bytes())
    assert validate_file(archive)['entries']==1
    bad=tmp_path/'bad.zip'
    with zipfile.ZipFile(bad,'w') as z:z.writestr('../escape.csv','no')
    with pytest.raises(ValueError,match='path-traversal'):validate_file(bad)
    html=tmp_path/'fake.csv';html.write_text('<html>Login required</html>')
    with pytest.raises(ValueError,match='HTML'):validate_file(html)
    invalid=tmp_path/'bad.pdf';invalid.write_bytes(b'not a pdf')
    with pytest.raises(ValueError):validate_file(invalid)


def test_exact_approval_streaming_and_duplicates(tmp_path,monkeypatch):
    from neuropilot.agent import file_downloads
    root=tmp_path/'downloads';root.mkdir();monkeypatch.setattr(file_downloads,'APPROVED_DOWNLOAD_ROOT',root)
    calls=[]
    class Response(io.BytesIO):
        headers={'Content-Type':'text/csv','Content-Length':'22'}
    body=b'label,value\nfiction,1\n'
    def request(*a,**kw):
        calls.append(a)
        r=Response(body);r.headers={'Content-Type':'text/csv','Content-Length':str(len(body))};return r
    monkeypatch.setattr(file_downloads,'open_url',request)
    target=root/'data.csv'
    pending={'url':'https://example.invalid/data.csv','destination':str(target),'extension':'.csv','max_bytes':1000}
    with pytest.raises(ValueError,match='confirmation'):approved_download(pending,None)
    with pytest.raises(ValueError,match='differs'):approved_download(pending,{'confirmed':True,'url':'https://example.invalid/changed.csv','destination':str(target)})
    assert not calls
    result=approved_download(pending,{'confirmed':True,'url':pending['url'],'destination':str(target)})
    assert result['status']=='verified' and target.read_bytes()==body
    with pytest.raises(ValueError,match='duplicate'):approved_download(pending,{'confirmed':True,'url':pending['url'],'destination':str(target)})
    assert len(calls)==1


def test_size_budget_and_bad_payload_leave_no_verified_file(tmp_path,monkeypatch):
    from neuropilot.agent import file_downloads
    root=tmp_path/'downloads';root.mkdir();monkeypatch.setattr(file_downloads,'APPROVED_DOWNLOAD_ROOT',root)
    class Response(io.BytesIO):
        headers={'Content-Type':'text/csv','Content-Length':'1000'}
    monkeypatch.setattr(file_downloads,'open_url',lambda *a,**k:Response(b'col\n1\n'))
    p={'url':'https://example.invalid/data.csv','destination':str(root/'data.csv'),'extension':'.csv','max_bytes':10}
    with pytest.raises(ValueError,match='size'):approved_download(p,{'confirmed':True,'url':p['url'],'destination':p['destination']})
    assert not list(root.iterdir())


def test_api_metadata_and_relevance_are_not_invented(monkeypatch):
    from neuropilot.agent import discovery_sources as source
    monkeypatch.setattr(source,'get_json',lambda url:{'items':[{'full_name':'unit/mcp-server','html_url':'https://github.com/unit/mcp-server','description':'Explicit fictional MCP server metadata unit test','default_branch':'main'}]})
    goal=parse_discovery('Give me the top results on MCP server projects','https://github.com')
    result=source.api_search('github',goal)
    rows=source.ranked(result['rows'],goal)
    assert len(rows)==1 and rows[0]['title']=='unit/mcp-server'
    assert rows[0]['term_coverage']==1
    assert rows[0]['files'][0]['extension']=='.zip'


def test_internal_prepositions_and_original_pdf_command():
    g=parse_discovery('Show me results about research on computer vision','https://google.com')
    assert g['query']=='research on computer vision'
    assert parse_discovery('Download the PDF.','http://127.0.0.1:8766/paper.html') is None


def test_documents_and_mixed_files_do_not_become_only_legacy_doc():
    goal=parse_discovery('Find docs about CNN image classification and download the top result','https://google.com')
    assert {'.doc','.docx','.pdf'}<=set(goal['extensions'])
    mixed=parse_discovery('Find datasets and documents about image classification and download the top result','https://google.com')
    assert {'.csv','.zip','.docx','.pdf'}<=set(mixed['extensions'])
