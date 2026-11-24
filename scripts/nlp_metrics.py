"""Fixed-label intent metrics and exact BIO entity spans, independent of torch."""
from common import INTENTS


def entities(tags):
    """Return (type, first-token, exclusive-last-token); repair orphan I as B.

    Invalid transitions are also counted explicitly so repair is never silent.
    """
    spans, active, start, invalid = [], None, 0, 0
    for i, tag in enumerate([*tags, 'O']):
        prefix, kind = ('O', None) if tag == 'O' else tag.split('-', 1)
        continuation = prefix == 'I' and kind == active
        if active is not None and not continuation:
            spans.append((active, start, i))
            active = None
        if prefix in {'B', 'I'} and not continuation:
            invalid += prefix == 'I'
            active, start = kind, i
    return set(spans), invalid


def score(gold_intents, predicted_intents, gold_tags, predicted_tags):
    if not (len(gold_intents) == len(predicted_intents) == len(gold_tags) == len(predicted_tags)):
        raise ValueError('Prediction count differs from gold')
    matrix = [[0] * len(INTENTS) for _ in INTENTS]
    per_intent = {}
    tp = gold_count = predicted_count = token_correct = token_count = invalid = 0
    for actual, prediction, gold, predicted in zip(gold_intents, predicted_intents, gold_tags, predicted_tags):
        if len(gold) != len(predicted):
            raise ValueError('Token alignment differs')
        matrix[actual][prediction] += 1
        gs, _ = entities(gold)
        ps, bad = entities(predicted)
        tp += len(gs & ps)
        gold_count += len(gs)
        predicted_count += len(ps)
        invalid += bad
        token_correct += sum(a == b for a, b in zip(gold, predicted))
        token_count += len(gold)
    for i, name in enumerate(INTENTS):
        support = sum(matrix[i])
        predicted = sum(row[i] for row in matrix)
        precision = matrix[i][i] / predicted if predicted else 0.0
        recall = matrix[i][i] / support if support else 0.0
        per_intent[name] = {'support': support, 'precision': precision, 'recall': recall,
                            'f1': 2 * precision * recall / (precision + recall) if precision + recall else 0.0}
    return {'examples': len(gold_intents), 'intent_accuracy':
            sum(matrix[i][i] for i in range(len(INTENTS))) / len(gold_intents) if gold_intents else 0.0,
            'intent_macro_f1': sum(v['f1'] for v in per_intent.values()) / len(INTENTS),
            'intent_per_class': per_intent, 'confusion_matrix': matrix,
            'slot_entity_precision': tp / predicted_count if predicted_count else 0.0,
            'slot_entity_recall': tp / gold_count if gold_count else 0.0,
            'slot_entity_f1': 2 * tp / (gold_count + predicted_count) if gold_count + predicted_count else 0.0,
            'gold_entities': gold_count, 'predicted_entities': predicted_count,
            'slot_token_accuracy': token_correct / token_count if token_count else 0.0,
            'invalid_predicted_bio_transitions': invalid}
