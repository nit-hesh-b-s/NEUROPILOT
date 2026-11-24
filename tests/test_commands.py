import copy
import pytest
from common import read_jsonl,write_jsonl,canonical
from prepare_nlp import validate_command
import common

def test_jsonl_roundtrip(tmp_path,command):
    file=tmp_path/'commands.jsonl';write_jsonl(file,[command]);assert read_jsonl(file)==[command]

@pytest.mark.parametrize('field,value',[('intent','CLICK'),('text',' '),('review_status','approved')])
def test_invalid_fields(command,field,value):
    command[field]=value
    with pytest.raises(ValueError):validate_command(command)

def test_required_field(command):
    del command['source']
    with pytest.raises(ValueError):validate_command(command)

def test_duplicate_normalization():assert canonical('  OPEN  GitHub!')==canonical('open github.')

def test_slot_type(command):
    command['slots'][0]['type']='SOMETHING'
    with pytest.raises(ValueError):validate_command(command)

def test_oos_slots(command):
    command['intent']='OUT_OF_SCOPE'
    with pytest.raises(ValueError):validate_command(command)

def test_pending_user_edits_are_preserved(tmp_path,monkeypatch,command):
    monkeypatch.setattr(common,'ROOT',tmp_path)
    path=tmp_path/'raw/commands.jsonl'
    common.safe_generated(path,[command])
    common.write_jsonl(path,[{**command,'text':'A pending user correction'}])
    with pytest.raises(FileExistsError):common.safe_generated(path,[command])
