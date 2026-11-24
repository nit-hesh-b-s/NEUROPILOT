"""Train the joint BiLSTM under the selected gold/silver tier policy."""
import argparse
import os
from common import ROOT
from phase2_runtime import APPROVED, RUNS, require_ready, data_root, load_config, new_run, run_metadata, print_preflight


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default=str(ROOT / 'configs/bilstm.yaml'))
    p.add_argument('--output', default=str(RUNS / 'bilstm_v1'))
    p.add_argument('--device', help='cpu or cuda:0; CUDA requires a compatible torch build')
    p.add_argument('--check', action='store_true', help='Validate dataset gate without loading torch or training')
    p.add_argument('--tier-policy', choices=['gold-test','strict'], default='gold-test')
    p.add_argument('--seed', type=int)
    p.add_argument('--epochs', type=int)
    args = p.parse_args()
    try:
        manifest = require_ready('nlp', tier_policy=args.tier_policy)
        print_preflight(manifest, 'nlp')
        if args.check:
            return
        config = load_config(args.config)
        if args.device:
            config['device'] = args.device
        if args.seed is not None:
            config['seed'] = args.seed
        if args.epochs is not None:
            config['epochs'] = args.epochs
        os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
        from bilstm_training import fit, validate_config
        validate_config(config)
        output = new_run(args.output)
        fit(data_root(manifest) / 'nlp', output, config, run_metadata(manifest, 'nlp', config))
    except (ValueError, FileExistsError, ImportError) as exc:
        p.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
