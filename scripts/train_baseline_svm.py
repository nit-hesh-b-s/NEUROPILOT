"""Train TF-IDF + LinearSVC intent baseline using train/validation only."""
import argparse
import time
from common import ROOT, INTENTS, read_jsonl, write_json, sha256
from phase2_runtime import require_ready, data_root, new_run, RUNS, run_metadata, print_preflight


def fit_baseline(data, output, metadata, seed=20261112):
    import joblib
    import sklearn
    from sklearn.pipeline import Pipeline
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.svm import LinearSVC
    from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
    start = time.perf_counter()
    train, val = read_jsonl(data / 'train.jsonl'), read_jsonl(data / 'val.jsonl')
    labels = {n: i for i, n in enumerate(INTENTS)}
    y_train = [labels[r['intent']] for r in train]
    y_val = [labels[r['intent']] for r in val]
    best, chosen, trials = -1.0, None, []
    for c in [0.1, 1.0, 10.0]:
        model = Pipeline([('tfidf', TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
                          ('svm', LinearSVC(C=c, random_state=seed, dual='auto', max_iter=5000))])
        model.fit([r['text'] for r in train], y_train)
        predicted = model.predict([r['text'] for r in val])
        result = {'C': c, 'intent_accuracy': float(accuracy_score(y_val, predicted)),
                  'intent_macro_f1': float(f1_score(y_val, predicted, labels=list(range(len(INTENTS))),
                                                   average='macro', zero_division=0)),
                  'confusion_matrix': confusion_matrix(y_val, predicted, labels=list(range(len(INTENTS)))).tolist()}
        trials.append(result)
        if result['intent_macro_f1'] > best:
            best, chosen, best_metrics = result['intent_macro_f1'], model, result
    joblib.dump(chosen, output / 'best.joblib')
    metadata.update(status='completed', sklearn=sklearn.__version__, checkpoint_sha256=sha256(output / 'best.joblib'),
                    elapsed_seconds=time.perf_counter()-start, validation_metrics=best_metrics,
                    validation_trials=trials, train_examples=len(train), validation_examples=len(val))
    write_json(output / 'run.json', metadata)
    write_json(output / 'validation_metrics.json', best_metrics)
    print(best_metrics)
    return metadata


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', default=str(RUNS / 'svm_v1'))
    p.add_argument('--tier-policy', choices=['strict','gold-test'], default='gold-test')
    p.add_argument('--seed', type=int, default=20261112)
    args = p.parse_args()
    try:
        manifest = require_ready('nlp', tier_policy=args.tier_policy)
        print_preflight(manifest, 'nlp')
        fit_baseline(data_root(manifest) / 'nlp', new_run(args.output),
                     run_metadata(manifest, 'nlp', {'seed': args.seed, 'C_grid': [0.1,1.0,10.0]}), args.seed)
    except (ValueError, ImportError, FileExistsError) as exc:
        p.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    main()
