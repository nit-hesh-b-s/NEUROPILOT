"""Tiered train/validation exports. Test files are materialized only by explicit evaluation."""
from collections import Counter
from pathlib import Path
import shutil
import yaml
from common import ROOT, INTENTS, SLOTS, CLASSES, read_json, read_jsonl, write_json, write_jsonl, sha256, utcnow
from prepare_nlp import bio
from review_support import fingerprint, recorded_approval
from download_webui import to_yolo
from training_gate import source_integrity

BANNER = 'TRAIN/VAL INCLUDE SILVER LABELS'
TIERED = ROOT / 'data/processed/training_tiered'


def label_tier(row):
    return 'gold' if recorded_approval(row) else 'silver'


def tier_counts(rows):
    result = {s: {'gold': 0, 'silver': 0, 'rejected': 0}
              for s in ['train', 'val', 'test', 'natural_test']}
    for r in rows:
        result[r['split']]['rejected' if r.get('review_status') == 'rejected' else label_tier(r)] += 1
    return result


def enforce_tiers(counts, policy='gold-test', purpose='train', split='val'):
    if policy not in ['strict', 'gold-test']:
        raise ValueError('Unknown tier policy')
    requested = ['train', 'val'] if purpose == 'train' else [split]
    if policy == 'strict':
        requested = ['train', 'val', 'test'] + (['natural_test'] if split == 'natural_test' else [])
    for name in requested:
        c = counts.get(name, {})
        if not c.get('gold', 0) + c.get('silver', 0):
            raise ValueError(f'NOT READY: no usable {name} records')
        if (policy == 'strict' or name in ['test', 'natural_test']) and c.get('silver', 0):
            raise ValueError(f'NOT READY: {name} contains silver labels; gold is required')
    return True


def prepare_tiered(commands, images, target=None, root=None, natural=None):
    root, target = Path(root or ROOT), Path(target or TIERED)
    if root.resolve() not in target.resolve().parents:
        raise ValueError('Tiered export must stay in workspace')
    integrity = source_integrity(commands, images, root, active_splits={'train', 'val'})
    if any(integrity.values()):
        raise ValueError(f'Source integrity errors: {integrity}')
    counts = {'nlp': tier_counts(commands + (natural or [])), 'vision': tier_counts(images)}
    active = {kind: [{**r, 'label_tier': label_tier(r)} for r in rows
                     if r['split'] in ['train', 'val'] and r.get('review_status') != 'rejected']
              for kind, rows in [('nlp', commands), ('vision', images)]}
    signature = fingerprint(active)
    marker = target / 'tier_manifest.json'
    if marker.exists():
        old = read_json(marker)
        if old.get('signature') == signature:
            verify_tiered(target, old)
            old['tier_counts'] = counts
            write_json(marker, old)
            return old
        archive = root / 'data/interim/tiered_exports' / utcnow().replace(':', '').replace('+', '_')
        archive.parent.mkdir(parents=True, exist_ok=True)
        target.rename(archive)
    target.mkdir(parents=True, exist_ok=True)
    vocab = {'<PAD>': 0, '<UNK>': 1}
    prepared = [{**r, **bio(r)} for r in active['nlp']]
    for token in sorted({t.casefold() for r in prepared if r['split'] == 'train' for t in r['tokens']}):
        vocab[token] = len(vocab)
    intents = dict(zip(INTENTS, range(len(INTENTS))))
    tags = {name: i for i, name in enumerate(['O'] + [f'{p}-{s}' for s in SLOTS for p in ['B', 'I']])}
    for split in ['train', 'val']:
        rows = [{**r, 'token_ids': [vocab.get(t.casefold(), 1) for t in r['tokens']],
                 'intent_id': intents[r['intent']], 'slot_ids': [tags[t] for t in r['bio_tags']]}
                for r in prepared if r['split'] == split]
        write_jsonl(target / f'nlp/{split}.jsonl', rows)
    for name, mapping in [('vocabulary', vocab), ('intent_to_id', intents), ('slot_to_id', tags),
                          ('id_to_intent', {i: n for n, i in intents.items()}),
                          ('id_to_slot', {i: n for n, i in tags.items()})]:
        write_json(target / f'nlp/{name}.json', mapping)
    for split in ['train', 'val']:
        for folder in ['images', 'labels']:
            (target / f'vision/{folder}/{split}').mkdir(parents=True, exist_ok=True)
    for r in active['vision']:
        if r.get('source_dataset') == 'WebUI':
            raise ValueError('WebUI remains supplementary')
        shutil.copy2(root / r['image_path'], target / f'vision/images/{r["split"]}/{r["id"]}.png')
        lines = [str(a['class_id']) + ' ' + ' '.join(f'{v:.8f}' for v in to_yolo(a['bbox_xyxy'], r['width'], r['height']))
                 for a in r['annotations'] if a.get('review_status') != 'rejected']
        (target / f'vision/labels/{r["split"]}/{r["id"]}.txt').write_text(
            '\n'.join(lines) + ('\n' if lines else ''), encoding='utf-8')
    write_jsonl(target / 'vision/provenance.jsonl', active['vision'])
    (target / 'vision/data.yaml').write_text(yaml.safe_dump({
        'path': (target / 'vision').as_posix(), 'train': 'images/train', 'val': 'images/val',
        'names': dict(enumerate(CLASSES))}), encoding='utf-8')
    manifest = {'format_version': 3, 'dataset_version': 'tiered-' + signature[:16],
        'created_at': utcnow(), 'signature': signature, 'tier_policy': 'gold-test', 'tier_counts': counts,
        'banner': BANNER, 'test_materialized': False,
        'source_provenance': {'command_source_sha256': fingerprint(active['nlp']),
                              'image_source_sha256': fingerprint(active['vision'])},
        'schemas': {'intents': INTENTS, 'slots': SLOTS, 'visual_classes': dict(enumerate(CLASSES))},
        'source_integrity_errors': integrity,
        'exported_file_hashes': {p.relative_to(target).as_posix(): sha256(p)
                                for p in target.rglob('*') if p.is_file() and p.name != marker.name}}
    for kind in ['nlp', 'vision']:
        manifest[kind] = {'splits': {s: counts[kind][s]['gold'] + counts[kind][s]['silver']
                                    for s in ['train', 'val', 'test']}, 'decision': 'READY'}
    write_json(marker, manifest)
    verify_tiered(target, manifest)
    return manifest


def verify_tiered(target, manifest, kind=None):
    target = Path(target)
    expected = manifest['exported_file_hashes']
    actual = {p.relative_to(target).as_posix() for p in target.rglob('*')
              if p.is_file() and p.name != 'tier_manifest.json'}
    if actual != set(expected):
        raise ValueError('Tiered export file inventory changed')
    for relative, digest in expected.items():
        if kind and not relative.startswith(kind + '/'):
            continue
        if '/test/' in relative or relative.endswith('/test.jsonl') or 'natural_test' in relative:
            raise ValueError('Test input found in training export')
        if sha256(target / relative) != digest:
            raise ValueError(f'Tiered export hash mismatch: {relative}')
    for dataset in [kind] if kind else ['nlp', 'vision']:
        rows = (read_jsonl(target / 'vision/provenance.jsonl') if dataset == 'vision'
                else read_jsonl(target / 'nlp/train.jsonl') + read_jsonl(target / 'nlp/val.jsonl'))
        actual_counts = tier_counts(rows)
        for split in ['train', 'val']:
            for tier in ['gold', 'silver']:
                if actual_counts[split][tier] != manifest['tier_counts'][dataset][split][tier]:
                    raise ValueError('Tier manifest differs from actual approvals')
        if any(r.get('label_tier') != label_tier(r) for r in rows):
            raise ValueError('Claimed tier differs from recorded approval')
    return True


def export_gold_evaluation(rows, target, split, kind, vocabulary=None):
    """Explicit evaluation only; never called by training or model selection."""
    selected = [r for r in rows if r['split'] == split and r.get('review_status') != 'rejected']
    enforce_tiers(tier_counts(selected), purpose='eval', split=split)
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    if kind == 'nlp':
        intents = {n: i for i, n in enumerate(INTENTS)}
        tags = {n: i for i, n in enumerate(['O'] + [f'{p}-{s}' for s in SLOTS for p in ['B', 'I']])}
        prepared = []
        for r in selected:
            encoded = bio({**r, 'split': 'test'})
            prepared.append({**r, **encoded, 'label_tier': 'gold',
                'token_ids': [vocabulary.get(t.casefold(), 1) for t in encoded['tokens']],
                'intent_id': intents[r['intent']], 'slot_ids': [tags[t] for t in encoded['bio_tags']]})
        write_jsonl(target / f'{split}.jsonl', prepared)
    else:
        for folder in ['images', 'labels']:
            (target / folder / split).mkdir(parents=True, exist_ok=True)
        for r in selected:
            shutil.copy2(ROOT / r['image_path'], target / f'images/{split}/{r["id"]}.png')
            lines = [str(a['class_id']) + ' ' + ' '.join(f'{v:.8f}' for v in to_yolo(a['bbox_xyxy'], r['width'], r['height']))
                     for a in r['annotations'] if a.get('review_status') != 'rejected']
            (target / f'labels/{split}/{r["id"]}.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
        write_jsonl(target / 'provenance.jsonl', [{**r, 'label_tier': 'gold'} for r in selected])
    return selected
