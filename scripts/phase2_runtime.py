"""Tier-policy checks and run provenance shared by Phase 2 entry points.

Keep this module free of ML imports. Silver train/val is permitted by gold-test;
strict requires gold, and test evaluation always requires gold.
"""
from pathlib import Path
import platform
import sys
from common import ROOT, read_json, write_json, sha256, utcnow
from review_support import fingerprint, command_source, visual_source
from export_approved_datasets import export_approved
from tiered_data import TIERED, BANNER, enforce_tiers, verify_tiered

APPROVED = ROOT / 'data/processed/training_ready'
RUNS = ROOT / 'artifacts/phase2'


def require_ready(kind, tier_policy='gold-test', purpose='train', split='val'):
    if kind not in {'nlp', 'vision'}:
        raise ValueError('Unknown dataset')
    marker = TIERED / 'tier_manifest.json'
    if not marker.exists():
        raise ValueError('Prepare inputs first: python scripts/export_approved_datasets.py --tier-policy gold-test')
    manifest = read_json(marker)
    verify_tiered(TIERED, manifest, kind)
    try:
        enforce_tiers(manifest['tier_counts'][kind], tier_policy, purpose, split)
    except ValueError:
        tier_banner(manifest, kind)
        raise
    manifest['tier_policy'] = tier_policy
    manifest['data_root'] = str(TIERED)
    return manifest


def data_root(manifest):
    return Path(manifest.get('data_root', APPROVED))


def tier_banner(manifest, kind):
    counts = manifest.get('tier_counts', {}).get(kind, {})
    text = BANNER if any(counts.get(s, {}).get('silver', 0) for s in ['train', 'val']) else 'ALL TRAIN/VAL LABELS ARE GOLD'
    print('\n' + '!' * 76 + '\n' + text + '\n' + '!' * 76, flush=True)
    return text


def dataset_identity(manifest, kind):
    """Exclude timestamps and the other dataset; include every relevant artifact."""
    source = 'command' if kind == 'nlp' else 'image'
    return fingerprint({
        'format_version': manifest['format_version'],
        'source_sha256': manifest['source_provenance'][source + '_source_sha256'],
        'files': {k: v for k, v in manifest['exported_file_hashes'].items()
                  if k.startswith(kind + '/') and '/test/' not in k and not k.endswith('/test.jsonl')},
        'schemas': manifest['schemas'],
    })


def check_identity(metadata, manifest, kind):
    if metadata.get('dataset_identity') != dataset_identity(manifest, kind):
        raise ValueError('Checkpoint dataset differs from the current approved dataset')


def new_run(path):
    path = Path(path).resolve()
    if RUNS.resolve() not in path.parents:
        raise ValueError(f'Run output must be a new directory inside {RUNS}')
    path.mkdir(parents=True, exist_ok=False)
    return path


def run_metadata(manifest, kind, config):
    return {'format_version': 1, 'created_at': utcnow(), 'dataset': kind,
            'dataset_identity': dataset_identity(manifest, kind),
            'dataset_version': manifest['dataset_version'], 'config': config,
            'python': sys.version, 'platform': platform.platform(),
            'selection_split': 'val', 'test_used_for_selection': False,
            'tier_policy': manifest.get('tier_policy', 'strict'),
            'tier_counts': manifest.get('tier_counts', {}).get(kind, {}),
            'tier_banner': tier_banner(manifest, kind)}


def checked_checkpoint(path, metadata):
    path = Path(path).resolve()
    if not path.is_file() or sha256(path) != metadata.get('checkpoint_sha256'):
        raise ValueError('Missing or changed checkpoint; training provenance does not match')
    return path


def load_config(path):
    import yaml
    config = yaml.safe_load(Path(path).read_text(encoding='utf-8'))
    if not isinstance(config, dict):
        raise ValueError('Expected a configuration mapping')
    return config


def print_preflight(manifest, kind):
    tier_banner(manifest, kind)
    trainval = {s: manifest[kind]['splits'][s] for s in ['train','val']}
    print(f'{kind}: TRAIN/VAL READY; record counts={trainval}; '
          f'dataset_identity={dataset_identity(manifest, kind)}')
