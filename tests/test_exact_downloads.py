"""Source files must belong to displayed results and stay separate from reports."""
import hashlib,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.discovery_runner import bind_selected_files
from neuropilot.agent import presentation as view

def test_extra_inspected_result_cannot_supply_a_substitute_file():
    selected=[{'title':'Selected dataset','url':'https://example.invalid/selected'}]
    files=[{'url':'https://example.invalid/extra.csv','source_page':'https://example.invalid/extra'},
        {'url':'https://example.invalid/exact.csv','result_url':selected[0]['url'],'source_page':'https://example.invalid/files'}]
    bound=bind_selected_files(files,selected)
    assert len(bound)==1 and bound[0]['url'].endswith('/exact.csv')
    assert bound[0]['result_index']==1 and bound[0]['result_title']=='Selected dataset'
    assert bind_selected_files(files[:1],selected)==[]

def test_actual_source_files_are_not_report_exports(tmp_path,monkeypatch):
    from neuropilot.agent import executor
    root=tmp_path/'approved';root.mkdir();monkeypatch.setattr(executor,'APPROVED_DOWNLOAD_ROOT',root)
    source=root/'actual.csv';source.write_bytes(b'label,value\nsynthetic,1\n')
    report=tmp_path/'results.csv';report.write_text('title,url\n')
    row={'approval_status':'approved','download_status':'verified','file_path':str(source),
        'source_page':'https://example.invalid/selected','verification':{'sha256':hashlib.sha256(source.read_bytes()).hexdigest()}}
    state={'status':'SUCCESS','results':[{'title':'Selected','url':row['source_page']}],'files':[row], 'reports':{'csv':str(report)}}
    assert view.source_downloads(state)==[str(source)]
    assert view.exports(state)==[str(report)]
    row['approval_status']='available';assert view.source_downloads(state)==[]
    row['approval_status']='approved';row['source_page']='https://example.invalid/extra'
    assert view.source_downloads(state)==[]
    row['source_page']=state['results'][0]['url'];source.write_bytes(b'changed')
    assert view.source_downloads(state)==[]


def test_unmatched_legacy_file_is_not_eligible_for_batch_approval():
    from neuropilot.agent.collection_workflow import pending_targets
    assert pending_targets({'files':[{'approval_status':'available','binding_error':'No displayed result'}]})==[]
