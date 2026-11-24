"""Local YOLO11 training and cohort evaluation; no automatic weight downloads."""
from pathlib import Path
import math
import os
import shutil
from common import ROOT, CLASSES, read_jsonl, write_json, sha256


def validate_config(config):
    required = {'seed', 'architecture', 'imgsz', 'batch', 'workers', 'epochs', 'patience',
                'device', 'amp', 'deterministic', 'cache', 'optimizer', 'lr0', 'mosaic',
                'mixup', 'fliplr', 'flipud', 'degrees', 'translate', 'scale', 'fraction'}
    optional = {'hsv_h','hsv_s','hsv_v'}
    if set(config) - optional != required:
        raise ValueError(f'Configuration keys differ: {set(config) ^ required}')
    if config['architecture'] != 'yolo11n.yaml':
        raise ValueError('This baseline supports the packaged yolo11n.yaml architecture')
    for key in ['seed', 'workers', 'imgsz', 'batch', 'epochs', 'patience']:
        if type(config[key]) is not int or config[key] < (0 if key in {'seed', 'workers'} else 1):
            raise ValueError(f'Invalid {key}')
    if config['imgsz'] % 32:
        raise ValueError('imgsz must be divisible by stride 32')
    # Disable AMP checks because Ultralytics may acquire a reference model for them.
    if config['amp'] is not False or config['cache'] is not False or config['fraction'] != 1.0:
        raise ValueError('Require amp=false, cache=false, fraction=1.0 for this baseline')
    for key in ['lr0', 'mosaic', 'mixup', 'fliplr', 'flipud', 'degrees', 'translate', 'scale']:
        if not math.isfinite(config[key]) or config[key] < 0:
            raise ValueError(f'Invalid {key}')
    if config['lr0'] <= 0:
        raise ValueError('lr0 must be positive')
    return config


def get_yolo():
    # Keep package settings and caches inside this workspace; disable integrations.
    os.environ['YOLO_CONFIG_DIR'] = str(ROOT / '.tools/ultralytics')
    os.environ['YOLO_OFFLINE'] = 'true'
    # Ultralytics otherwise tries to fetch Arial for plots. Use the font already
    # bundled with matplotlib, with its original name and license beside it.
    import matplotlib
    font_dir = Path(os.environ['YOLO_CONFIG_DIR'])
    font_dir.mkdir(parents=True, exist_ok=True)
    bundled = Path(matplotlib.get_data_path()) / 'fonts/ttf/DejaVuSans.ttf'
    if not (font_dir / 'Arial.ttf').exists():
        shutil.copy2(bundled, font_dir / 'Arial.ttf')
        shutil.copy2(bundled, font_dir / 'DejaVuSans.ttf')
        license_file = bundled.with_name('LICENSE_DEJAVU')
        if license_file.exists():
            shutil.copy2(license_file, font_dir / license_file.name)
    from ultralytics import YOLO, settings
    settings.update({'sync': False, 'wandb': False, 'comet': False,
                     'mlflow': False, 'clearml': False, 'neptune': False,
                     'hub': False, 'tensorboard': False})
    return YOLO


def local_weights(path):
    if path is None:
        return None
    if str(path) == 'yolo11n.pt' and not Path(path).is_file():
        # Explicitly authorized, one-time acquisition of the official small checkpoint.
        import urllib.request
        target = ROOT / 'artifacts/weights/yolo11n.pt'
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            url = 'https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt'
            temp = target.with_suffix('.pt.part')
            with urllib.request.urlopen(url, timeout=60) as response, temp.open('wb') as stream:
                shutil.copyfileobj(response, stream)
            temp.replace(target)
        write_json(target.with_suffix('.source.json'), {
            'source_url': 'https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt',
            'sha256': sha256(target), 'license_note': 'Ultralytics YOLO11: AGPL-3.0; https://www.ultralytics.com/license'})
        print('Official YOLO11n weights:', target, 'SHA256:', sha256(target), 'AGPL-3.0', flush=True)
        return target
    path = Path(path).resolve()
    if path.suffix != '.pt' or not path.is_file():
        raise ValueError('Weights must be an existing local .pt file; remote names/URLs are unsupported')
    return path


def train_options(data_yaml, output, config):
    options = {k: v for k, v in config.items() if k != 'architecture'}
    options.update({'data': str(data_yaml), 'project': str(output), 'name': 'detector',
                    'exist_ok': False, 'pretrained': False, 'save': True,
                    'val': True, 'plots': True, 'resume': False})
    return options


def stage_data(data_yaml, output):
    """Ultralytics writes label caches even with cache=false; isolate all inputs."""
    import yaml
    source = Path(data_yaml).resolve().parent
    target = output / 'dataset'
    shutil.copytree(source, target, ignore=lambda folder, names: [n for n in names if n in ['test','natural_test']])
    if (target / 'provenance.jsonl').exists():
        from common import write_jsonl
        write_jsonl(target / 'provenance.jsonl', [r for r in read_jsonl(target / 'provenance.jsonl') if r['split'] in ['train','val']])
    config = yaml.safe_load((target / 'data.yaml').read_text(encoding='utf-8'))
    config['path'] = target.as_posix()
    config.pop('test', None)
    (target / 'data.yaml').write_text(yaml.safe_dump(config), encoding='utf-8')
    return target / 'data.yaml'


def verify_staged_data(data, staged):
    """Caches may exist in the run; every canonical input must still match."""
    expected_files = {p.relative_to(data).as_posix() for p in data.rglob('*')
                      if p.is_file() and p.name != 'data.yaml' and not {'test','natural_test'} & set(p.relative_to(data).parts)}
    actual_files = {p.relative_to(staged).as_posix() for p in staged.rglob('*')
                    if p.is_file() and p.name != 'data.yaml' and p.suffix != '.cache'}
    if expected_files != actual_files:
        raise ValueError('Staged dataset differs from approved file inventory')
    for source in data.rglob('*'):
        if source.is_file() and source.name != 'data.yaml' and not {'test','natural_test'} & set(source.relative_to(data).parts):
            copy = staged / source.relative_to(data)
            if source.name == 'provenance.jsonl':
                if read_jsonl(copy) != [r for r in read_jsonl(source) if r['split'] in ['train','val']]:
                    raise ValueError('Staged provenance differs from train/val source')
                continue
            if not copy.is_file() or sha256(source) != sha256(copy):
                raise ValueError(f'Staged dataset differs from approved data: {source.name}')
    import yaml
    expected = yaml.safe_load((data / 'data.yaml').read_text(encoding='utf-8'))
    actual = yaml.safe_load((staged / 'data.yaml').read_text(encoding='utf-8'))
    expected['path'] = staged.as_posix()
    expected.pop('test', None)
    if actual != expected:
        raise ValueError('Staged dataset configuration differs from approved data')


def fit(data_yaml, output, config, metadata, weights=None):
    validate_config(config)
    weights = local_weights(weights)
    YOLO = get_yolo()
    import torch
    import ultralytics
    metadata.update({'status': 'running', 'torch': str(torch.__version__),
                     'ultralytics': str(ultralytics.__version__), 'initialization':
                     {'type': 'local_weights', 'path': str(weights), 'sha256': sha256(weights),
                      'license_note': 'Ultralytics YOLO11 AGPL-3.0'}
                     if weights else {'type': 'random_from_packaged_yaml', 'pretrained': False}})
    write_json(output / 'run.json', metadata)
    staged_yaml = stage_data(data_yaml, output)
    verify_staged_data(Path(data_yaml).resolve().parent, staged_yaml.parent)
    model = YOLO(str(weights) if weights else config['architecture'], task='detect')
    options = train_options(staged_yaml, output, config)
    if weights:
        options['pretrained'] = str(weights)
    model.train(**options)
    checkpoint = output / 'detector/weights/best.pt'
    if not checkpoint.is_file():
        raise ValueError('Training did not produce the expected best checkpoint')
    metadata.update({'status': 'completed', 'checkpoint_sha256': sha256(checkpoint)})
    write_json(output / 'run.json', metadata)
    return metadata


def cohort_rows(data, split):
    rows = [r for r in read_jsonl(data / 'provenance.jsonl') if r['split'] == split]
    groups = {'all': rows}
    # Record both the real/synthetic distinction and the original page-family group.
    for row in rows:
        for key in [f'source_{row["source_type"]}', f'group_{row["group_id"]}']:
            groups.setdefault(key, []).append(row)
    return groups


def metric_report(metrics, rows):
    indices = [int(i) for i in metrics.box.ap_class_index]
    return {'images': len(rows), 'groups': sorted({r['group_id'] for r in rows}),
            'metrics': {k: float(v) for k, v in metrics.results_dict.items()},
            'per_class': {CLASSES[i]: {'precision': float(metrics.box.p[n]),
                                      'recall': float(metrics.box.r[n]),
                                      'map50': float(metrics.box.ap50[n]),
                                      'map50_95': float(metrics.box.ap[n])}
                          for n, i in enumerate(indices)},
            'classes_without_ground_truth': [name for i, name in enumerate(CLASSES) if i not in indices]}


def evaluate_run(data, run, split, metadata):
    import yaml
    if split == 'val':
        verify_staged_data(data, run / 'dataset')
        data = run / 'dataset'
    YOLO = get_yolo()
    config = metadata['config']
    model = YOLO(str(run / 'detector/weights/best.pt'), task='detect')
    evaluation = run / f'evaluation_{split}'
    # Refuse overwrite: preserve each test protocol and its outputs.
    evaluation.mkdir(exist_ok=False)
    report = {'split': split, 'dataset_identity': metadata['dataset_identity'],
              'checkpoint_sha256': metadata['checkpoint_sha256'], 'cohorts': {}}
    for index, (name, rows) in enumerate(cohort_rows(data, split).items()):
        if not rows:
            continue
        images = evaluation / f'cohort_{index}.txt'
        images.write_text('\n'.join((data / f'images/{split}/{r["id"]}.png').as_posix()
                                    for r in rows) + '\n', encoding='utf-8')
        dataset = evaluation / f'cohort_{index}.yaml'
        dataset.write_text(yaml.safe_dump({'path': data.as_posix(),
            'train': (run / 'dataset/images/train').as_posix(),
            'val': str(images) if split == 'val' else (run / 'dataset/images/val').as_posix(),
            **({'test': str(images)} if split == 'test' else {}),
            'names': dict(enumerate(CLASSES))}), encoding='utf-8')
        result = model.val(data=str(dataset), split=split, imgsz=config['imgsz'],
                           batch=config['batch'], device=config['device'], workers=0,
                           half=False, plots=True, project=str(evaluation), name=f'cohort_{index}',
                           exist_ok=False, save_json=False)
        report['cohorts'][name] = metric_report(result, rows)
    write_json(evaluation / 'metrics.json', report)
    return report
