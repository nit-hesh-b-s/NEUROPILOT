"""Evaluate a selected detector and report real/synthetic/page-group cohorts."""
import argparse
from pathlib import Path
from common import read_json
from phase2_runtime import APPROVED, require_ready, data_root, check_identity, checked_checkpoint, tier_banner


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', required=True)
    p.add_argument('--split', choices=['val', 'test'], default='val')
    p.add_argument('--tier-policy', choices=['gold-test','strict'], default='gold-test')
    args = p.parse_args()
    try:
        manifest = require_ready('vision', tier_policy=args.tier_policy, purpose='eval', split=args.split)
        tier_banner(manifest, 'vision')
        run = Path(args.run).resolve()
        metadata = read_json(run / 'run.json')
        check_identity(metadata, manifest, 'vision')
        checked_checkpoint(run / 'detector/weights/best.pt', metadata)
        from yolo_training import evaluate_run
        data = data_root(manifest) / 'vision'
        if args.split == 'test':
            from tiered_data import export_gold_evaluation
            from review_support import visual_source
            data = run / 'evaluation_inputs/vision'
            export_gold_evaluation(visual_source(), data, args.split, 'vision')
        report = evaluate_run(data, run, args.split, metadata)
        print(report['cohorts']['all']['metrics'])
    except (ValueError, FileNotFoundError, FileExistsError, ImportError) as exc:
        p.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
