import pytest
from nlp_metrics import entities, score


def test_exact_entity_boundaries_and_invalid_transitions():
    spans, invalid = entities(['O', 'B-QUERY', 'I-QUERY', 'B-WEBSITE', 'I-WEBSITE', 'O', 'I-URL'])
    assert spans == {('QUERY', 1, 3), ('WEBSITE', 3, 5), ('URL', 6, 7)}
    assert invalid == 1
    metrics = score([1], [1], [['O', 'B-QUERY', 'I-QUERY']], [['O', 'B-QUERY', 'O']])
    assert metrics['intent_accuracy'] == 1
    assert metrics['slot_entity_f1'] == 0  # partial overlap is not a correct entity
    assert metrics['intent_macro_f1'] == pytest.approx(1 / 7)
    assert metrics['slot_token_accuracy'] == pytest.approx(2 / 3)


def test_metric_alignment_and_empty_entities():
    with pytest.raises(ValueError, match='alignment'):
        score([0], [0], [['O']], [[]])
    result = score([4], [4], [['O']], [['O']])
    assert result['slot_entity_f1'] == 0 and result['gold_entities'] == 0
