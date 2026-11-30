"""Deterministic joint NLP training/evaluation over already verified approved files."""
import math
import random
from pathlib import Path
import torch
from torch.utils.data import DataLoader
from common import read_json, read_jsonl, write_json, write_jsonl, sha256
from bilstm_model import JointBiLSTM, collate, joint_loss
from nlp_metrics import score


def validate_config(config):
    required = {'seed', 'embedding_dim', 'hidden_size', 'dropout', 'max_tokens', 'batch_size',
                'learning_rate', 'weight_decay', 'slot_loss_weight', 'gradient_clip',
                'epochs', 'patience', 'device', 'threads'}
    if set(config) != required:
        raise ValueError(f'Configuration keys differ: {set(config) ^ required}')
    for key in ['seed', 'embedding_dim', 'hidden_size', 'max_tokens', 'batch_size', 'epochs', 'patience', 'threads']:
        if type(config[key]) is not int or config[key] < (0 if key == 'seed' else 1):
            raise ValueError(f'Invalid {key}')
    for key in ['learning_rate', 'slot_loss_weight', 'gradient_clip']:
        if not math.isfinite(config[key]) or config[key] <= 0:
            raise ValueError(f'Invalid {key}')
    if not 0 <= config['dropout'] < 1 or not math.isfinite(config['weight_decay']) or config['weight_decay'] < 0:
        raise ValueError('Invalid dropout/weight_decay')
    return config


def initialize(config):
    import os
    os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
    random.seed(config['seed'])
    torch.manual_seed(config['seed'])
    torch.set_num_threads(config['threads'])
    torch.use_deterministic_algorithms(True)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(config['seed'])
    device = torch.device(config['device'])
    if device.type == 'cuda' and not torch.cuda.is_available():
        raise ValueError('CUDA requested but unavailable in this environment')
    return device


def load_rows(path, max_tokens):
    rows = read_jsonl(path)
    if not rows:
        raise ValueError(f'No approved records: {path}')
    for row in rows:
        if not 0 < len(row['token_ids']) <= max_tokens:
            raise ValueError(f'{row["id"]}: sequence length outside 1..{max_tokens}; no automatic truncation')
    return rows


def make_model(vocabulary, config):
    return JointBiLSTM(len(vocabulary), embedding_dim=config['embedding_dim'],
                       hidden_size=config['hidden_size'], dropout=config['dropout'])


def on_device(batch, device):
    return {k: v.to(device) if isinstance(v, torch.Tensor) and k != 'lengths' else v
            for k, v in batch.items()}


@torch.inference_mode()
def evaluate(model, rows, config, tag_map, device):
    model.eval()
    labels = {i: name for name, i in tag_map.items()}
    gold_i, pred_i, gold_t, pred_t, predictions = [], [], [], [], []
    for batch in DataLoader(rows, batch_size=config['batch_size'], shuffle=False, collate_fn=collate):
        moved = on_device(batch, device)
        intents, slots = model(moved['tokens'], batch['lengths'])
        intents, slots = intents.argmax(-1).cpu().tolist(), slots.argmax(-1).cpu().tolist()
        for row, intent, tags in zip(batch['rows'], intents, slots):
            tags = [labels[t] for t in tags[:len(row['token_ids'])]]
            gold_i.append(row['intent_id']); pred_i.append(intent)
            gold_t.append(row['bio_tags']); pred_t.append(tags)
            predictions.append({'id': row['id'], 'intent_id': intent, 'bio_tags': tags,
                                'tokens': row['tokens'], 'token_offsets': row['token_offsets']})
    return score(gold_i, pred_i, gold_t, pred_t), predictions


def fit(data, output, config, metadata, sampling_weights=None):
    """Read training and validation only. Test data never selects a checkpoint."""
    config = validate_config(config)
    device = initialize(config)
    vocabulary = read_json(data / 'vocabulary.json')
    intents = read_json(data / 'intent_to_id.json')
    tags = read_json(data / 'slot_to_id.json')
    training = load_rows(data / 'train.jsonl', config['max_tokens'])
    validation = load_rows(data / 'val.jsonl', config['max_tokens'])
    model = make_model(vocabulary, config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=config['learning_rate'], weight_decay=config['weight_decay'])
    generator = torch.Generator().manual_seed(config['seed'])
    sampler=None
    if sampling_weights is not None:
        if len(sampling_weights)!=len(training) or any(not math.isfinite(w) or w<=0 for w in sampling_weights):
            raise ValueError('Invalid training-only sampling weights')
        sampler=torch.utils.data.WeightedRandomSampler(sampling_weights,len(training),replacement=True,generator=generator)
    loader = DataLoader(training, batch_size=config['batch_size'], shuffle=sampler is None,sampler=sampler,
                        generator=generator, collate_fn=collate, num_workers=0)
    metadata.update({'torch': str(torch.__version__), 'device': str(device), 'status': 'running',
                     'gpu': torch.cuda.get_device_name(device) if device.type == 'cuda' else None})
    write_json(output / 'run.json', metadata)
    import time
    started = time.perf_counter()
    best, stale, history = -1.0, 0, []
    for epoch in range(1, config['epochs'] + 1):
        model.train()
        loss_total = 0.0
        for batch in loader:
            batch = on_device(batch, device)
            optimizer.zero_grad(set_to_none=True)
            intent_logits, slot_logits = model(batch['tokens'], batch['lengths'])
            loss = joint_loss(intent_logits, slot_logits, batch, config['slot_loss_weight'])
            if not torch.isfinite(loss):
                raise ValueError('Non-finite training loss')
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), config['gradient_clip'], error_if_nonfinite=True)
            optimizer.step()
            loss_total += loss.item() * len(batch['rows'])
        metrics, _ = evaluate(model, validation, config, tags, device)
        selection = (metrics['intent_macro_f1'] + metrics['slot_entity_f1']) / 2
        history.append({'epoch': epoch, 'train_loss': loss_total / len(training),
                        'selection_score': selection, 'val': metrics})
        write_json(output / 'history.json', history)
        print(f'epoch={epoch} loss={history[-1]["train_loss"]:.5f} val_joint_f1={selection:.5f}')
        if selection > best:
            best, stale = selection, 0
            checkpoint = {'format_version': 1, 'state_dict': model.state_dict(), 'config': config,
                          'vocabulary': vocabulary, 'intent_to_id': intents, 'slot_to_id': tags,
                          'dataset_identity': metadata['dataset_identity'], 'epoch': epoch,
                          'validation_metrics': metrics}
            temp = output / 'best.pt.tmp'
            torch.save(checkpoint, temp)
            temp.replace(output / 'best.pt')
            metadata.update({'best_epoch': epoch, 'validation_selection_score': best})
        else:
            stale += 1
        if stale >= config['patience']:
            break
    metadata.update({'status': 'completed', 'epochs_completed': len(history),
                     'elapsed_seconds': time.perf_counter()-started,
                     'checkpoint_sha256': sha256(output / 'best.pt')})
    write_json(output / 'run.json', metadata)
    return metadata


def load_checkpoint(path, device='cpu'):
    # These checkpoints contain tensors and plain data only.
    checkpoint = torch.load(path, map_location=device, weights_only=True)
    if checkpoint.get('format_version') != 1:
        raise ValueError('Unsupported checkpoint format')
    model = make_model(checkpoint['vocabulary'], checkpoint['config']).to(device)
    model.load_state_dict(checkpoint['state_dict'])
    model.eval()
    return model, checkpoint


def evaluate_run(data, run, split, metadata):
    device = initialize(metadata['config'])
    model, checkpoint = load_checkpoint(run / 'best.pt', device)
    if checkpoint['dataset_identity'] != metadata['dataset_identity']:
        raise ValueError('Checkpoint/run identity mismatch')
    rows = load_rows(data / f'{split}.jsonl', metadata['config']['max_tokens'])
    metrics, predictions = evaluate(model, rows, metadata['config'], checkpoint['slot_to_id'], device)
    report = {'dataset_identity': metadata['dataset_identity'], 'checkpoint_sha256': sha256(run / 'best.pt'),
              'split': split, 'metrics': metrics, 'cohorts': {}}
    # Keep generated command sources visible rather than implying external generalization.
    for source in sorted({row['source'] for row in rows}):
        subset = [row for row in rows if row['source'] == source]
        report['cohorts'][source], _ = evaluate(model, subset, metadata['config'], checkpoint['slot_to_id'], device)
    write_json(run / f'evaluation_{split}.json', report)
    write_jsonl(run / f'predictions_{split}.jsonl', predictions)
    return report
