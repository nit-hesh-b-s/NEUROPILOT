"""Evaluate a selected detector and report real/synthetic/page-group cohorts."""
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
        manifest = require_ready('vision')
        run = Path(args.run).resolve()
        metadata = read_json(run / 'run.json')
        check_identity(metadata, manifest, 'vision')
        checked_checkpoint(run / 'detector/weights/best.pt', metadata)
        from yolo_training import evaluate_run
        report = evaluate_run(APPROVED / 'vision', run, args.split, metadata)
        print(report['cohorts']['all']['metrics'])
    except (ValueError, FileNotFoundError, FileExistsError, ImportError) as exc:
        p.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
