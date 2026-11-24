"""Import human-authored commands as an independent gold natural_test split."""
import argparse
import csv
import json
from pathlib import Path
from common import ROOT, read_jsonl, write_jsonl, sha256, canonical
from prepare_nlp import bio
from training_gate import semantic_contract
from review_commands import apply_command_decisions
from review_support import fingerprint, command_source


def import_records(records, reviewer, existing_training=()):
    if not reviewer or not reviewer.strip():
        raise ValueError('An actual reviewer name is required')
    seen = {canonical(r['text']) for r in existing_training}
    rows = []
    for item in records:
        text = item['command'].strip()
        if not text or canonical(text) in seen:
            raise ValueError('Empty or duplicate/leaking natural command')
        seen.add(canonical(text))
        slots = json.loads(item['slots']) if isinstance(item['slots'], str) else item['slots']
        row = {'id': 'natural_' + fingerprint({'text': text})[:16], 'text': text,
               'intent': item['intent'].strip(), 'slots': slots, 'source': 'human_written_natural_test',
               'split': 'test', 'group_id': 'natural_test_human', 'review_status': 'pending_review'}
        bio(row)
        semantic_contract(row)
        decision = {'id': row['id'], 'dataset': 'nlp', 'reviewer': reviewer.strip(),
                    'decision': 'reviewed', 'record_sha256': fingerprint(row)}
        accepted = apply_command_decisions([row], [decision], require_fingerprint=True)[0]
        accepted.update(split='natural_test', label_tier='gold')
        rows.append(accepted)
    if not rows:
        raise ValueError('No human-written commands found; an empty template cannot become gold')
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, required=True)
    p.add_argument('--reviewer', required=True)
    args = p.parse_args()
    target = ROOT / 'data/interim/annotation_review/natural_test.jsonl'
    try:
        if target.exists():
            raise ValueError('natural_test already imported; preserve it and explicitly review changes')
        with args.input.open(encoding='utf-8-sig', newline='') as stream:
            records = list(csv.DictReader(stream))
        rows = import_records(records, args.reviewer, command_source())
        for row in rows:
            row['human_source_file_sha256'] = sha256(args.input)
        write_jsonl(target, rows)
        print(f'Imported {len(rows)} gold natural_test commands; OUT_OF_SCOPE={sum(r["intent"]=="OUT_OF_SCOPE" for r in rows)}')
        print('Independent split only. Not added to train/val. No evaluation performed.')
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        p.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    main()
