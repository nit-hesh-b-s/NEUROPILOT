"""Train a local six-class YOLO11 nano detector only after the visual gate passes."""
import argparse
from common import ROOT
from phase2_runtime import APPROVED, RUNS, require_ready, load_config, new_run, run_metadata, print_preflight


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default=str(ROOT / 'configs/yolo.yaml'))
    p.add_argument('--output', default=str(RUNS / 'yolo_v1'))
    p.add_argument('--weights', help='Optional existing local .pt; otherwise initialize packaged YAML randomly')
    p.add_argument('--device', help='cpu or 0; GPU requires a compatible torch build')
    p.add_argument('--check', action='store_true', help='Validate dataset gate without loading YOLO or training')
    args = p.parse_args()
    try:
        manifest = require_ready('vision')
        print_preflight(manifest, 'vision')
        if args.check:
            return
        config = load_config(args.config)
        if args.device:
            config['device'] = args.device
        from yolo_training import fit, validate_config, local_weights
        validate_config(config)
        weights = local_weights(args.weights)
        output = new_run(args.output)
        fit(APPROVED / 'vision/data.yaml', output, config,
            run_metadata(manifest, 'vision', config), weights)
    except (ValueError, FileExistsError, ImportError) as exc:
        p.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
