"""Tier-policy and held-out isolation tests use independent temporary fixtures."""
import copy
import csv
import pytest
from common import read_json, read_jsonl, write_json
from review_support import recorded_approval
from tiered_data import label_tier, tier_counts, enforce_tiers, prepare_tiered, verify_tiered, export_gold_evaluation
from test_phase1_gate import complete_source


def silver_train_val(commands, images):
    for row in commands + images:
        if row['split'] in ['train', 'val']:
            row.pop('review_history', None)
            row['review_status'] = 'pending_review' if 'text' in row else 'needs_review'


def test_silver_train_val_gold_test_passes_and_strict_refuses(complete_source):
    commands, images, target = complete_source
    silver_train_val(commands, images)
    for rows in [commands, images]:
        counts = tier_counts(rows)
        assert enforce_tiers(counts, 'gold-test', 'train')
        assert enforce_tiers(counts, 'gold-test', 'eval', 'test')
        with pytest.raises(ValueError, match='silver'):
            enforce_tiers(counts, 'strict', 'train')


def test_any_silver_test_record_refuses_evaluation(complete_source):
    commands, images, target = complete_source
    for rows in [commands, images]:
        row = next(r for r in rows if r['split'] == 'test')
        row.pop('review_history')
        row['review_status'] = 'pending_review'
        counts = tier_counts(rows)
        with pytest.raises(ValueError, match='test contains silver'):
            enforce_tiers(counts, purpose='eval', split='test')
        assert enforce_tiers(counts, purpose='train')


def test_declaring_gold_does_not_create_an_approval(command):
    command['label_tier'] = 'gold'
    assert label_tier(command) == 'silver'


def test_training_export_does_not_open_test_images_or_tokenize_test(complete_source, monkeypatch):
    import training_gate
    import tiered_data
    commands, images, target = complete_source
    silver_train_val(commands, images)
    image_open, original_bio = training_gate.Image.open, tiered_data.bio
    def guarded_image(path, *args, **kwargs):
        assert not str(path).endswith('test.png'), 'Training opened a test image'
        return image_open(path, *args, **kwargs)
    def guarded_bio(row):
        assert row['split'] != 'test', 'Training tokenized test text'
        return original_bio(row)
    monkeypatch.setattr(training_gate.Image, 'open', guarded_image)
    monkeypatch.setattr(tiered_data, 'bio', guarded_bio)
    manifest = prepare_tiered(commands, images, target, target.parents[2])
    assert manifest['tier_counts']['nlp']['train']['silver'] == 7
    assert not (target/'nlp/test.jsonl').exists()
    assert not (target/'vision/images/test').exists()
    assert 'test' not in __import__('yaml').safe_load((target/'vision/data.yaml').read_text())
    assert verify_tiered(target, manifest)
    exported = read_jsonl(target/'nlp/train.jsonl')
    assert all(r['label_tier']=='silver' for r in exported)


def test_tier_tampering_and_hash_changes_are_rejected(complete_source):
    commands, images, target = complete_source
    silver_train_val(commands, images)
    manifest = prepare_tiered(commands, images, target, target.parents[2])
    bad = copy.deepcopy(manifest)
    bad['tier_counts']['nlp']['train']['gold'] = 7
    with pytest.raises(ValueError, match='actual approvals'):
        verify_tiered(target, bad)
    (target/'nlp/train.jsonl').write_text('tampered')
    with pytest.raises(ValueError, match='hash mismatch'):
        verify_tiered(target, manifest)


def test_gold_evaluation_refuses_silver_even_if_metadata_claims_gold(command, tmp_path):
    command.update(split='test', label_tier='gold')
    with pytest.raises(ValueError, match='silver'):
        export_gold_evaluation([command], tmp_path, 'test', 'nlp', {'<UNK>':1})
    assert not list(tmp_path.glob('*.jsonl'))


def test_natural_template_is_empty_and_import_requires_real_input(tmp_path):
    from make_natural_test_template import make_template
    from import_natural_test import import_records
    path = make_template(tmp_path/'commands.csv')
    with path.open(newline='') as stream:
        assert list(csv.DictReader(stream)) == []
    with pytest.raises(ValueError, match='No human-written'):
        import_records([], 'SYNTHETIC TEST ONLY')
    with pytest.raises(ValueError, match='actual reviewer'):
        import_records([], '')


def test_natural_import_is_independent_gold_and_checks_spans(complete_source):
    from import_natural_test import import_records
    commands, images, target = complete_source
    # Reuse an existing synthetic unit record; no real human commands are authored here.
    source = next(r for r in commands if r['split']=='val')
    item = {'command': source['text'], 'intent': source['intent'], 'slots': source['slots']}
    reviewer = source['review_history'][-1]['reviewer']
    rows = import_records([item], reviewer)
    assert rows[0]['split'] == 'natural_test' and recorded_approval(rows[0])
    with pytest.raises(ValueError, match='duplicate'):
        import_records([item], reviewer, commands)


def test_yolo_staging_excludes_all_test_images_labels_and_provenance(tmp_path):
    from yolo_training import stage_data, verify_staged_data
    from common import write_jsonl
    data = tmp_path/'source'
    data.mkdir()
    (data/'data.yaml').write_text('path: source\ntrain: images/train\nval: images/val\ntest: images/test\n')
    for split in ['train','val','test']:
        for folder, suffix in [('images','.png'),('labels','.txt')]:
            path = data/folder/split/('record'+suffix)
            path.parent.mkdir(parents=True)
            path.write_bytes(b'synthetic unit fixture')
    write_jsonl(data/'provenance.jsonl',[{'id':s,'split':s} for s in ['train','val','test']])
    staged = stage_data(data/'data.yaml',tmp_path/'run').parent
    assert not (staged/'images/test').exists() and not (staged/'labels/test').exists()
    assert all(r['split']!='test' for r in read_jsonl(staged/'provenance.jsonl'))
    verify_staged_data(data,staged)
