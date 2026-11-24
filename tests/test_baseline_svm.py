"""SVM verification uses only independent temporary fixtures."""
import pytest
pytest.importorskip('sklearn')
from common import ROOT, read_json, read_jsonl
from test_phase1_gate import complete_source
from train_baseline_svm import fit_baseline
import export_approved_datasets as exporter
from phase2_runtime import run_metadata


def test_svm_training_only_vocabulary_and_validation_selection(complete_source):
    import joblib
    commands, images, target = complete_source
    manifest = exporter.export_approved(commands, images, target)
    output = target.parent/'synthetic_svm'
    output.mkdir()
    result = fit_baseline(target/'nlp', output, run_metadata(manifest,'nlp',{'seed':27}),27)
    model = joblib.load(output/'best.joblib')
    assert 'val' not in model.named_steps['tfidf'].vocabulary_
    assert 'test' not in model.named_steps['tfidf'].vocabulary_
    assert result['status']=='completed' and result['test_used_for_selection'] is False
    assert len(result['validation_trials'])==3
    assert result['validation_metrics']['intent_macro_f1']==max(r['intent_macro_f1'] for r in result['validation_trials'])
