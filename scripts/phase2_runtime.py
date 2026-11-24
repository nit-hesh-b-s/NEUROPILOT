"""Approval gates and run provenance shared by Phase 2 entry points.

Keep this module free of ML imports: missing approvals must stop execution before
model construction, package initialization or weight acquisition.
"""
from pathlib import Path
import platform
import sys
from common import ROOT, read_json, write_json, sha256, utcnow
from review_support import fingerprint, command_source, visual_source
from export_approved_datasets import export_approved

APPROVED = ROOT / 'data/processed/training_ready'
RUNS = ROOT / 'artifacts/phase2'


def require_ready(kind):
    if kind not in {'nlp', 'vision'}:
        raise ValueError('Unknown dataset')
    manifest = export_approved(command_source(), visual_source(), APPROVED)
    if manifest[kind]['decision'] != 'READY':
        raise ValueError('NOT READY: ' + '; '.join(manifest[kind]['blockers']))
    return manifest


def dataset_identity(manifest, kind):
    """Exclude timestamps and the other dataset; include every relevant artifact."""
    source = 'command' if kind == 'nlp' else 'image'
    return fingerprint({
        'format_version': manifest['format_version'],
        'source_sha256': manifest['source_provenance'][source + '_source_sha256'],
        'files': {k: v for k, v in manifest['exported_file_hashes'].items()
                  if k.startswith(kind + '/')},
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
            'selection_split': 'val', 'test_used_for_selection': False}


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
    print(f'{kind}: READY; approved splits={manifest[kind]["splits"]}; '
          f'dataset_identity={dataset_identity(manifest, kind)}')
