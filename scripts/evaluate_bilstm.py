"""Evaluate a fixed approved-data checkpoint on validation or an explicit test split."""
import argparse
from pathlib import Path
from common import read_json
from phase2_runtime import APPROVED, require_ready, check_identity, checked_checkpoint


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', required=True)
    p.add_argument('--split', choices=['val', 'test'], default='val')
    args = p.parse_args()
    try:
        manifest = require_ready('nlp')
        run = Path(args.run).resolve()
        metadata = read_json(run / 'run.json')
        check_identity(metadata, manifest, 'nlp')
        checked_checkpoint(run / 'best.pt', metadata)
        from bilstm_training import evaluate_run
        report = evaluate_run(APPROVED / 'nlp', run, args.split, metadata)
        print(report['metrics'])
    except (ValueError, FileNotFoundError, ImportError) as exc:
        p.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
