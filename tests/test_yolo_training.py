"""Test wrapper contracts and actual packaged six-class construction, no data training."""
import pytest
from common import ROOT, read_json, write_json, write_jsonl
from phase2_runtime import load_config
import yolo_training as training
from test_phase1_gate import complete_source


@pytest.fixture(autouse=True)
def local_package_settings(monkeypatch):
    monkeypatch.setenv('YOLO_CONFIG_DIR', str(ROOT / '.tools/ultralytics'))
    monkeypatch.setenv('YOLO_OFFLINE', 'true')


def test_options_use_approved_yaml_without_test_selection_or_downloads(tmp_path):
    config = training.validate_config(load_config(ROOT / 'configs/yolo.yaml'))
    options = training.train_options(tmp_path / 'approved/data.yaml', tmp_path / 'run', config)
    assert options['pretrained'] is False and options['amp'] is False
    assert options['data'] == str(tmp_path / 'approved/data.yaml')
    assert options['fraction'] == 1.0 and options['val'] is True
    assert options['workers'] == 0 and 'split' not in options
    with pytest.raises(ValueError, match='existing local'):
        training.local_weights('https://example.invalid/model.pt')
    with pytest.raises(ValueError, match='amp=false'):
        training.validate_config({**config, 'amp': True})


def test_yolo_wrapper_records_selected_checkpoint_without_network(tmp_path, monkeypatch):
    calls = []
    class FakeYOLO:
        def __init__(self, model, task):
            calls.append((model, task))
        def train(self, **kwargs):
            calls.append(kwargs)
            path = tmp_path / 'detector/weights/best.pt'
            path.parent.mkdir(parents=True)
            path.write_bytes(b'SYNTHETIC UNIT TEST CHECKPOINT')
    # Package availability is asserted separately by the actual architecture check.
    pytest.importorskip('torch')
    pytest.importorskip('ultralytics')
    monkeypatch.setattr(training, 'get_yolo', lambda: FakeYOLO)
    config = load_config(ROOT / 'configs/yolo.yaml')
    data = tmp_path / 'approved'
    data.mkdir()
    (data / 'data.yaml').write_text('path: original\ntrain: images/train\nval: images/val\ntest: images/test\n')
    run = tmp_path / 'run'
    run.mkdir()
    # Fake trainer emits its synthetic checkpoint in the selected run directory.
    original_train = FakeYOLO.train
    def train(self, **kwargs):
        original_train(self, **kwargs)
        source = tmp_path / 'detector'
        source.rename(run / 'detector')
    monkeypatch.setattr(FakeYOLO, 'train', train)
    result = training.fit(data / 'data.yaml', run, config, {'dataset_identity': 'synthetic'})
    assert result['status'] == 'completed'
    assert result['initialization']['type'] == 'random_from_packaged_yaml'
    assert calls[0] == ('yolo11n.yaml', 'detect')
    assert result['checkpoint_sha256'] == read_json(run / 'run.json')['checkpoint_sha256']
    assert calls[1]['data'] == str(run / 'dataset/data.yaml')
    assert (data / 'data.yaml').read_text().startswith('path: original')


def test_staged_labels_and_caches_do_not_change_approved_inputs(tmp_path):
    data = tmp_path / 'approved'
    data.mkdir()
    (data / 'data.yaml').write_text('path: original\ntrain: images/train\nval: images/val\ntest: images/test\n')
    labels = data / 'labels/train'
    labels.mkdir(parents=True)
    (labels / 'image.txt').write_text('0 .5 .5 .2 .2\n')
    run = tmp_path / 'run'
    staged = training.stage_data(data / 'data.yaml', run).parent
    (staged / 'labels/train.cache').write_bytes(b'synthetic cache')
    training.verify_staged_data(data, staged)
    assert not (data / 'labels/train.cache').exists()
    (staged / 'labels/train/image.txt').write_text('1 .5 .5 .2 .2\n')
    with pytest.raises(ValueError, match='Staged dataset differs'):
        training.verify_staged_data(data, staged)


def test_cohorts_keep_real_and_synthetic_page_groups_separate(tmp_path):
    rows = [{'id': 'real', 'split': 'test', 'source_type': 'external_website', 'group_id': 'NumPy'},
            {'id': 'fixture', 'split': 'test', 'source_type': 'local_fixture', 'group_id': 'challenge'},
            {'id': 'train', 'split': 'train', 'source_type': 'local_fixture', 'group_id': 'training'}]
    write_jsonl(tmp_path / 'provenance.jsonl', rows)
    groups = training.cohort_rows(tmp_path, 'test')
    assert len(groups['all']) == 2
    assert groups['source_external_website'][0]['id'] == 'real'
    assert groups['group_challenge'][0]['id'] == 'fixture'
    assert all(r['split'] == 'test' for values in groups.values() for r in values)


def test_actual_yolo11_six_class_forward_without_weight_download(monkeypatch):
    torch = pytest.importorskip('torch')
    pytest.importorskip('ultralytics')
    import ultralytics.utils.downloads as downloads
    def no_download(*args, **kwargs):
        pytest.fail('Architecture smoke test attempted to download weights')
    monkeypatch.setattr(downloads, 'safe_download', no_download)
    torch.set_num_threads(1)
    YOLO = training.get_yolo()
    base = YOLO('yolo11n.yaml', task='detect')
    from ultralytics.nn.tasks import DetectionModel
    model = DetectionModel(base.model.yaml, ch=3, nc=6, verbose=False).eval()
    with torch.inference_mode():
        output = model(torch.zeros(1, 3, 64, 64))
    predictions = output[0] if isinstance(output, tuple) else output
    assert model.model[-1].nc == 6
    assert predictions.shape[1] == 10  # xywh + six class scores
    from ultralytics.cfg import get_cfg
    model.args = get_cfg()
    model.train()
    loss, components = model({'img': torch.rand(2, 3, 64, 64),
                              'cls': torch.tensor([[0.], [5.]]),
                              'bboxes': torch.tensor([[.5, .5, .25, .25], [.5, .5, .4, .4]]),
                              'batch_idx': torch.tensor([0., 1.])})
    assert torch.isfinite(loss).all() and torch.isfinite(components).all()
    loss.sum().backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.parameters())


def test_actual_synthetic_yolo_epoch_and_cohort_evaluation(complete_source, monkeypatch):
    """One tiny temp-only epoch verifies the installed engine, not dataset accuracy."""
    torch = pytest.importorskip('torch')
    pytest.importorskip('ultralytics')
    import export_approved_datasets as exporter
    from phase2_runtime import run_metadata
    import ultralytics.utils.downloads as downloads
    def no_download(*args, **kwargs):
        pytest.fail('Synthetic engine check attempted a download')
    monkeypatch.setattr(downloads, 'safe_download', no_download)
    torch.set_num_threads(1)
    commands, images, target = complete_source
    manifest = exporter.export_approved(commands, images, target)
    config = load_config(ROOT / 'configs/yolo.yaml')
    config.update(imgsz=64, batch=1, epochs=1, patience=1)
    output = target.parent / 'synthetic_yolo_run'
    output.mkdir()
    metadata = training.fit(target / 'vision/data.yaml', output, config,
                            run_metadata(manifest, 'vision', config))
    assert metadata['status'] == 'completed' and metadata['test_used_for_selection'] is False
    # Validation only: do not consume test even in the integration fixture.
    report = training.evaluate_run(target / 'vision', output, 'val', metadata)
    assert report['cohorts']['all']['images'] == 1
    assert 'source_local_fixture' in report['cohorts']
    assert not list((target / 'vision').rglob('*.cache'))
    assert exporter.verify_artifacts(target, manifest) == []


def test_validation_cohort_yaml_does_not_alias_test_or_training(tmp_path, monkeypatch):
    import yaml
    source = tmp_path / 'source'
    source.mkdir()
    (source / 'data.yaml').write_text(yaml.safe_dump({'path': str(source), 'train': 'images/train', 'val': 'images/val'}))
    write_jsonl(source / 'provenance.jsonl', [
        {'id': 'synthetic_val', 'split': 'val', 'source_type': 'local_fixture', 'group_id': 'synthetic_val'}])
    run = tmp_path / 'run'
    training.stage_data(source / 'data.yaml', run)
    seen = []
    class FakeYOLO:
        def __init__(self, *args, **kwargs):
            pass
        def val(self, **kwargs):
            config = yaml.safe_load(__import__('pathlib').Path(kwargs['data']).read_text())
            assert 'test' not in config
            assert config['train'] == (run / 'dataset/images/train').as_posix()
            assert kwargs['split'] == 'val'
            assert config['val'] != config['train']
            seen.append(config)
            return None
    monkeypatch.setattr(training, 'get_yolo', lambda: FakeYOLO)
    monkeypatch.setattr(training, 'metric_report', lambda metrics, rows: {'images': len(rows), 'metrics': {}})
    training.evaluate_run(source, run, 'val', {'config': load_config(ROOT/'configs/yolo.yaml'),
                                             'dataset_identity': 'synthetic', 'checkpoint_sha256': 'synthetic'})
    assert seen
