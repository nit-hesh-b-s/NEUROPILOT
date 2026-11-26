"""Read-only model/data audit; fresh NLP validation, never test inference or training."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validation_rows(data, split):
    if split not in {"train", "val"}:
        raise ValueError("Audit may load only train/val model inputs")
    rows = [json.loads(line) for line in (data / (split + ".jsonl")).read_text(encoding="utf-8").splitlines() if line.strip()]
    if any(row.get("split") != split for row in rows):
        raise ValueError("Unexpected split in audit input")
    return rows


def check_checkpoint(path, metadata):
    actual = digest(path)
    if actual != metadata.get("checkpoint_sha256"):
        raise ValueError("Checkpoint hash does not match training provenance: " + str(path))
    return actual


def hardware():
    import torch
    result = {"torch": str(torch.__version__), "torch_cuda_build": torch.version.cuda,
              "cuda_available": torch.cuda.is_available()}
    if torch.cuda.is_available():
        try:
            x = torch.ones((128, 128), device="cuda")
            y = x @ x
            torch.cuda.synchronize()
            result["cuda_matmul"] = {"passed": bool((y == 128).all().item()),
                                     "allocated_bytes": torch.cuda.memory_allocated(),
                                     "device": torch.cuda.get_device_name(0)}
            del x, y
        except Exception as exc:
            result["cuda_matmul"] = {"passed": False, "error": type(exc).__name__ + ": " + str(exc)}
    else:
        result["cuda_matmul"] = {"attempted": False, "reason": "Installed PyTorch reports CUDA unavailable"}
    try:
        probe = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.free",
                                "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=15)
        result["nvidia_smi"] = {"returncode": probe.returncode, "stdout": probe.stdout.strip(), "stderr": probe.stderr.strip()}
    except (OSError, subprocess.SubprocessError) as exc:
        result["nvidia_smi"] = {"error": str(exc)}
    try:
        import psutil
        mem = psutil.virtual_memory()
        result["ram"] = {"total_bytes": mem.total, "available_bytes": mem.available}
    except ImportError:
        result["ram"] = {"error": "psutil not installed; RAM not measured"}
    result["packages"] = {}
    for name in ["torch", "ultralytics", "scikit-learn", "transformers", "peft", "trl",
                 "accelerate", "bitsandbytes", "gradio", "streamlit", "playwright"]:
        try:
            result["packages"][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result["packages"][name] = None
    return result


def audit():
    import torch
    from bilstm_training import load_checkpoint, evaluate
    from nlp_metrics import score
    from common import INTENTS
    import joblib
    from phase2_runtime import require_ready, check_identity
    data = ROOT / "data/processed/training_tiered"
    manifest = require_ready("nlp", tier_policy="gold-test")
    vision_manifest = require_ready("vision", tier_policy="gold-test")
    training = validation_rows(data / "nlp", "train")
    validation = validation_rows(data / "nlp", "val")
    result = {"created_at": datetime.now(timezone.utc).isoformat(), "scope": "Fresh validation-only NLP; recorded YOLO metrics; no training or test inference",
              "tier_banner": manifest["banner"], "tier_counts_inventory": manifest["tier_counts"],
              "dataset_version": manifest["dataset_version"], "hardware": hardware(), "bilstm": {}, "yolo": {}}
    for split, rows in [("train", training), ("val", validation)]:
        result.setdefault("nlp_data", {})[split] = {
            "records": len(rows), "intent_counts": dict(Counter(row["intent"] for row in rows)),
            "sources": dict(Counter(row["source"] for row in rows)),
            "label_tiers": dict(Counter(row["label_tier"] for row in rows)),
            "template_count": len({r["template_id"] for r in rows}),
            "group_count": len({r["group_id"] for r in rows}),
            "max_tokens": max(len(r["tokens"]) for r in rows),
            "unknown_tokens": sum(t == 1 for r in rows for t in r["token_ids"]),
            "total_tokens": sum(len(r["tokens"]) for r in rows)}
    result["nlp_data"]["train_val_group_overlap"] = sorted({r["group_id"] for r in training} & {r["group_id"] for r in validation})
    result["nlp_data"]["structured_goal_labels"] = sum("goal" in r or "plan" in r for r in training)
    for path in [ROOT / "data/raw/custom_commands/commands.jsonl", ROOT / "data/processed/mind2web/tasks.jsonl",
                 ROOT / "data/processed/mind2web/actions.jsonl"]:
        with path.open(encoding="utf-8") as stream:
            count = sum(bool(line.strip()) for line in stream)
        result.setdefault("source_inventory", {})[path.relative_to(ROOT).as_posix()] = {"records": count, "sha256": digest(path)}
    for name in ["bilstm_s1", "bilstm_s2", "bilstm_s3"]:
        folder = ROOT / "artifacts/phase2" / name
        metadata = read_json(folder / "run.json")
        check_identity(metadata, manifest, "nlp")
        checkpoint_hash = check_checkpoint(folder / "best.pt", metadata)
        torch.set_num_threads(2)
        started = time.perf_counter()
        model, checkpoint = load_checkpoint(folder / "best.pt", "cpu")
        if checkpoint["dataset_identity"] != metadata["dataset_identity"]:
            raise ValueError("Checkpoint dataset identity mismatch")
        for split in ["train", "val"]:
            expected = manifest["exported_file_hashes"]["nlp/" + split + ".jsonl"]
            if digest(data / "nlp" / (split + ".jsonl")) != expected:
                raise ValueError("Changed model input")
        metrics, predictions = evaluate(model, validation, checkpoint["config"], checkpoint["slot_to_id"], torch.device("cpu"))
        recorded = read_json(folder / "evaluation_val.json")["metrics"]
        result["bilstm"][name] = {"checkpoint_sha256": checkpoint_hash, "config": checkpoint["config"],
            "parameters": sum(p.numel() for p in model.parameters()), "vocabulary_size": len(checkpoint["vocabulary"]),
            "intent_classes": checkpoint["intent_to_id"], "fresh_validation_metrics": metrics,
            "matches_recorded_validation": metrics == recorded,
            "validation_cpu_seconds_including_load": time.perf_counter() - started,
            "best_epoch": metadata["best_epoch"], "epochs_completed": metadata["epochs_completed"]}
    folder = ROOT / "artifacts/phase2/svm_v1"
    meta = read_json(folder / "run.json")
    check_identity(meta, manifest, "nlp")
    ck_hash = check_checkpoint(folder / "best.joblib", meta)
    baseline = joblib.load(folder / "best.joblib")
    predicted = baseline.predict([r["text"] for r in validation]).tolist()
    metrics = score([r["intent_id"] for r in validation], predicted,
                    [[] for _ in validation], [[] for _ in validation])
    result["svm"] = {"checkpoint_sha256": ck_hash, "fresh_validation_intent_accuracy": metrics["intent_accuracy"],
                     "fresh_validation_intent_macro_f1": metrics["intent_macro_f1"], "slot_evaluation": "not applicable"}
    provenance = [json.loads(line) for line in (data / "vision/provenance.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    for split in ["train", "val"]:
        rows = [r for r in provenance if r["split"] == split]
        result.setdefault("vision_data", {})[split] = {
            "images": len(rows), "source_types": dict(Counter(r["source_type"] for r in rows)),
            "groups": dict(Counter(r["group_id"] for r in rows)),
            "boxes": sum(len(r["annotations"]) for r in rows),
            "label_tiers": dict(Counter(r["label_tier"] for r in rows))}
    for name in ["yolo_pre_v1", "yolo_random_v1"]:
        folder = ROOT / "artifacts/phase2" / name
        metadata = read_json(folder / "run.json")
        check_identity(metadata, vision_manifest, "vision")
        checkpoint_hash = check_checkpoint(folder / "detector/weights/best.pt", metadata)
        report = read_json(folder / "evaluation_val/metrics.json")
        if report["checkpoint_sha256"] != checkpoint_hash:
            raise ValueError("YOLO metric/checkpoint mismatch")
        result["yolo"][name] = {"checkpoint_sha256": checkpoint_hash, "config": metadata["config"],
                                "metric_origin": "existing saved evaluation, not rerun by this audit", "validation": report}
    # The repeated user examples are diagnostics, not independent evaluation examples.
    from neuropilot.agent.nlu import NLU
    nlu = NLU()
    cases = [
        "Find two recent papers about transformer architectures, open their abstract pages, and download the available PDFs after asking for my approval.",
        "Search for sentiment-analysis datasets, find one public dataset with a CSV or Parquet file, and prepare that file for download approval.",
        "Find three public repositories implementing LSTM text classification, list their README links, and identify any PDF documentation files.",
        "Find two public image-classification datasets, compare their file formats and sizes, and prepare one supported dataset archive for approval.",
        "Search for convolutional neural networks, open the article, scroll down, and navigate back to the previous page."]
    result["raw_neural_diagnostics"] = {"independent": False, "accuracy_reported": False,
        "description": "Repeated user examples; no workflow fallback called; not added to held-out evaluation",
        "predictions": [{"instruction": command, "raw_bilstm": nlu.predict(command)} for command in cases]}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    target = args.output.resolve()
    if target.exists():
        p.error("Use a fresh output directory; audit results are immutable")
    result = audit()
    target.mkdir(parents=True, exist_ok=False)
    (target / "baseline.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(target), "bilstm_val": {k: v["fresh_validation_metrics"]["intent_macro_f1"]
                      for k, v in result["bilstm"].items()}, "hardware": result["hardware"]["torch"],
                      "test_inference": False}))


if __name__ == "__main__":
    main()

