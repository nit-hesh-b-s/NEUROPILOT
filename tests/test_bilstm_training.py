"""Neural checks use tiny synthetic fixtures only, never workspace datasets."""
import pytest
torch = pytest.importorskip('torch', reason='Install requirements-training.txt in .venv-training')
from common import ROOT, read_json, read_jsonl
from bilstm_model import JointBiLSTM, collate, joint_loss
from bilstm_training import fit, load_checkpoint, evaluate, load_rows
from phase2_runtime import run_metadata
from test_phase1_gate import complete_source
import export_approved_datasets as exporter


def synthetic_batch():
    return collate([{'token_ids': [2, 3, 4], 'slot_ids': [0, 1, 2], 'intent_id': 1},
                    {'token_ids': [5], 'slot_ids': [0], 'intent_id': 4}])


def test_variable_lengths_padding_invariance_and_real_gradient():
    torch.set_num_threads(1)
    torch.manual_seed(27)
    model = JointBiLSTM(8, embedding_dim=8, hidden_size=6, dropout=0)
    batch = synthetic_batch()
    model.eval()
    intent, tags = model(batch['tokens'], batch['lengths'])
    solo_i, solo_t = model(batch['tokens'][1:2, :1], torch.tensor([1]))
    assert intent.shape == (2, 7) and tags.shape == (2, 3, 17)
    assert torch.allclose(intent[1], solo_i[0], atol=1e-6)
    assert torch.allclose(tags[1, 0], solo_t[0, 0], atol=1e-6)
    loss = joint_loss(intent, tags, batch)
    modified = tags.detach().clone()
    modified[1, 1:] = 100  # padded logits do not affect the loss
    assert torch.allclose(loss, joint_loss(intent, modified, batch))
    loss.backward()
    assert model.embedding.weight.grad[2].abs().sum() > 0
    assert model.embedding.weight.grad[0].abs().sum() == 0
    assert model.slot_head.weight.grad.abs().sum() > 0
    assert batch['slots'][1].tolist() == [0, -100, -100]


def test_no_silent_token_truncation(tmp_path):
    from common import write_jsonl
    path = tmp_path / 'too_long.jsonl'
    write_jsonl(path, [{'id': 'synthetic', 'token_ids': [1] * 65}])
    with pytest.raises(ValueError, match='no automatic truncation'):
        load_rows(path, 64)


def test_synthetic_fit_checkpoint_roundtrip_and_no_test_selection(complete_source, monkeypatch):
    import bilstm_training as training
    commands, images, target = complete_source
    manifest = exporter.export_approved(commands, images, target)
    config = read_json_config()
    config.update(embedding_dim=8, hidden_size=6, dropout=0.0, epochs=2, batch_size=4, threads=1)
    original = training.load_rows
    def forbid_test(path, maximum):
        assert path.name != 'test.jsonl', 'Training touched the held-out test corpus'
        return original(path, maximum)
    monkeypatch.setattr(training, 'load_rows', forbid_test)
    output = target.parent / 'synthetic_run'
    output.mkdir()
    metadata = fit(target / 'nlp', output, config, run_metadata(manifest, 'nlp', config))
    assert metadata['status'] == 'completed' and metadata['test_used_for_selection'] is False
    model, checkpoint = load_checkpoint(output / 'best.pt')
    assert checkpoint['epoch'] in {1, 2} and checkpoint['dataset_identity'] == metadata['dataset_identity']
    rows = read_jsonl(target / 'nlp/val.jsonl')
    result1, pred1 = evaluate(model, rows, config, checkpoint['slot_to_id'], 'cpu')
    model2, _ = load_checkpoint(output / 'best.pt')
    result2, pred2 = evaluate(model2, rows, config, checkpoint['slot_to_id'], 'cpu')
    assert pred1 == pred2 and result1 == result2


def read_json_config():
    import yaml
    return yaml.safe_load((ROOT / 'configs/bilstm.yaml').read_text())
