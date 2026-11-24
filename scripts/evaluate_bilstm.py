"""Evaluate a fixed approved-data checkpoint on validation or an explicit test split."""
import argparse
from pathlib import Path
from common import read_json, read_jsonl, ROOT
from phase2_runtime import APPROVED, require_ready, data_root, check_identity, checked_checkpoint, tier_banner


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', required=True)
    p.add_argument('--split', choices=['val', 'test', 'natural_test'], default='val')
    p.add_argument('--tier-policy', choices=['gold-test','strict'], default='gold-test')
    args = p.parse_args()
    try:
        manifest = require_ready('nlp', tier_policy=args.tier_policy, purpose='eval', split=args.split)
        tier_banner(manifest, 'nlp')
        run = Path(args.run).resolve()
        metadata = read_json(run / 'run.json')
        check_identity(metadata, manifest, 'nlp')
        checked_checkpoint(run / 'best.pt', metadata)
        from bilstm_training import evaluate_run
        data = data_root(manifest) / 'nlp'
        if args.split in ['test','natural_test']:
            from tiered_data import export_gold_evaluation
            from review_support import command_source
            source = read_jsonl(ROOT/'data/interim/annotation_review/natural_test.jsonl') if args.split=='natural_test' else command_source()
            data = run / 'evaluation_inputs/nlp'
            export_gold_evaluation(source, data, args.split, 'nlp', read_json(data_root(manifest)/'nlp/vocabulary.json'))
        report = evaluate_run(data, run, args.split, metadata)
        print(report['metrics'])
    except (ValueError, FileNotFoundError, ImportError) as exc:
        p.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
