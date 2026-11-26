"""Audit must not read test examples, accept mixed splits, or trust altered models."""
import hashlib
import json
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from audit_rebuild_baseline import validation_rows,check_checkpoint,digest

def test_test_split_refused_before_files_are_opened(tmp_path):
    with pytest.raises(ValueError,match="train/val"):
        validation_rows(tmp_path,"test")
    with pytest.raises(ValueError,match="train/val"):
        validation_rows(tmp_path,"natural_test")

def test_mixed_split_file_is_refused(tmp_path):
    (tmp_path/"val.jsonl").write_text(json.dumps({"split":"train","id":"explicit_fixture"}),encoding="utf-8")
    with pytest.raises(ValueError,match="Unexpected split"):
        validation_rows(tmp_path,"val")

def test_tampered_checkpoint_is_refused(tmp_path):
    checkpoint=tmp_path/"explicit_fixture.pt"
    checkpoint.write_bytes(b"unit fixture only, not a model")
    expected=digest(checkpoint)
    assert check_checkpoint(checkpoint,{"checkpoint_sha256":expected})==expected
    checkpoint.write_bytes(b"changed fixture")
    with pytest.raises(ValueError,match="hash"):
        check_checkpoint(checkpoint,{"checkpoint_sha256":expected})

def test_existing_output_is_not_overwritten(tmp_path,monkeypatch):
    import audit_rebuild_baseline as audit
    target=tmp_path/"prior_run";target.mkdir()
    previous=target/"baseline.json";previous.write_text("preserve")
    monkeypatch.setattr(sys,"argv",["audit","--output",str(target)])
    monkeypatch.setattr(audit,"audit",lambda:pytest.fail("Must refuse before running inference"))
    with pytest.raises(SystemExit):audit.main()
    assert previous.read_text()=="preserve"

