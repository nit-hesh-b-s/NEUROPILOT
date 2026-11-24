"""Training gates must precede ML imports and keep fixed dataset provenance."""
import builtins
import importlib
import sys
import pytest
import phase2_runtime as runtime
from common import read_json


@pytest.mark.parametrize('entry', ['train_bilstm', 'train_yolo', 'evaluate_bilstm', 'evaluate_yolo'])
def test_missing_approvals_stop_before_ml_imports(entry, monkeypatch, tmp_path):
    module = importlib.import_module(entry)
    def blocked(_):
        raise ValueError('NOT READY: synthetic missing approval')
    monkeypatch.setattr(module, 'require_ready', blocked)
    argv = [entry, '--run', str(tmp_path)] if entry.startswith('evaluate') else [entry, '--output', str(tmp_path / 'uncreated')]
    monkeypatch.setattr(sys, 'argv', argv)
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        if name.split('.')[0] in {'torch', 'ultralytics', 'bilstm_training', 'yolo_training'}:
            pytest.fail('ML imported before approval gate passed')
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', guarded)
    with pytest.raises(SystemExit) as exc:
        module.main()
    assert exc.value.code == 1
    assert not (tmp_path / 'uncreated').exists()


def test_gate_recomputes_instead_of_trusting_cached_ready(monkeypatch):
    result = {'nlp': {'decision': 'NOT READY', 'blockers': ['missing recorded review']}}
    calls = []
    monkeypatch.setattr(runtime, 'command_source', lambda: ['current commands'])
    monkeypatch.setattr(runtime, 'visual_source', lambda: ['current images'])
    def export(commands, images, target):
        calls.append((commands, images, target))
        return result
    monkeypatch.setattr(runtime, 'export_approved', export)
    with pytest.raises(ValueError, match='missing recorded review'):
        runtime.require_ready('nlp')
    assert calls[0][:2] == (['current commands'], ['current images'])


def test_run_output_cannot_overwrite_datasets_or_prior_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, 'RUNS', tmp_path / 'artifacts')
    with pytest.raises(ValueError, match='inside'):
        runtime.new_run(tmp_path / 'data')
    path = runtime.new_run(tmp_path / 'artifacts/run')
    with pytest.raises(FileExistsError):
        runtime.new_run(path)


def test_identity_tracks_artifacts_and_ignores_export_timestamp():
    manifest = {'format_version': 2, 'schemas': {}, 'exported_file_hashes': {'nlp/train.jsonl': 'a', 'vision/data.yaml': 'b'},
                'source_provenance': {'command_source_sha256': 'source'}}
    identity = runtime.dataset_identity(manifest, 'nlp')
    manifest['exported_at'] = 'later'
    manifest['exported_file_hashes']['vision/data.yaml'] = 'changed unrelated vision'
    assert runtime.dataset_identity(manifest, 'nlp') == identity
    manifest['exported_file_hashes']['nlp/train.jsonl'] = 'changed labels'
    with pytest.raises(ValueError, match='differs'):
        runtime.check_identity({'dataset_identity': identity}, manifest, 'nlp')


def test_checkpoint_hash_is_checked(tmp_path):
    checkpoint = tmp_path / 'weights.pt'
    checkpoint.write_bytes(b'synthetic checkpoint')
    with pytest.raises(ValueError, match='changed'):
        runtime.checked_checkpoint(checkpoint, {'checkpoint_sha256': 'wrong hash'})
