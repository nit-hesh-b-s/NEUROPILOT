"""Train a six-class YOLO11 detector under the selected label-tier policy."""
import argparse
from common import ROOT
from phase2_runtime import APPROVED, RUNS, require_ready, data_root, load_config, new_run, run_metadata, print_preflight


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default=str(ROOT / 'configs/yolo.yaml'))
    p.add_argument('--output', default=str(RUNS / 'yolo_v1'))
    p.add_argument('--weights', help='Existing local .pt or authorized one-time yolo11n.pt download; otherwise random YAML')
    p.add_argument('--device', help='cpu or 0; GPU requires a compatible torch build')
    p.add_argument('--check', action='store_true', help='Validate dataset gate without loading YOLO or training')
    p.add_argument('--tier-policy', choices=['gold-test','strict'], default='gold-test')
    p.add_argument('--epochs', type=int)
    p.add_argument('--imgsz', type=int)
    p.add_argument('--batch', type=int)
    args = p.parse_args()
    try:
        manifest = require_ready('vision', tier_policy=args.tier_policy)
        print_preflight(manifest, 'vision')
        if args.check:
            return
        config = load_config(args.config)
        if args.device:
            config['device'] = args.device
        for key in ['epochs','imgsz','batch']:
            if getattr(args,key) is not None:
                config[key] = getattr(args,key)
        from yolo_training import fit, validate_config, local_weights
        validate_config(config)
        weights = local_weights(args.weights)
        output = new_run(args.output)
        fit(data_root(manifest) / 'vision/data.yaml', output, config,
            run_metadata(manifest, 'vision', config), weights)
    except (ValueError, FileExistsError, ImportError) as exc:
        p.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
