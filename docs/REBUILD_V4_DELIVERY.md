# NeuroPilot dataset improvement and actual training delivery

Date: 2026-11-26 (Asia/Calcutta). Continued from 83ae04c on codex/model-rebuild-20261126. The initial audit was not repeated.

## Result and scope

Actual dataset expansion, six final BiLSTM experiments (three configuration pilots plus three final seeds), a new SVM baseline, frozen old-versus-new comparisons, a Qwen cloud-training workflow, and a real screenshot collection batch are complete.
No UI or existing application-model routing was changed. Qwen fine-tuning has NOT run. YOLO retraining has NOT started. No paid resources were used.

## 1. Dataset size, provenance and quality

The frozen instruction corpus contains **7,329 instructions**: **6,018 atomic commands** and **1,311 compound instructions**.

| Format | Train | Validation | Held-out silver diagnostic |
|---|---:|---:|---:|
| All instruction/goal records | 6714 | 436 | 179 |
| Compatible seven-intent/eight-slot BiLSTM | 5574 | 328 | 116 |
| Balanced Qwen export | 3420 | 436 | 179 |

Source composition: 6,209 new generated instructions, 168 adapted licensed Mind2Web search actions, and 952 original train/validation commands (784/168). All original 1,120 commands remain on disk with unchanged assignments; the 168 original test commands were not exported into this experiment or evaluated.
Mind2Web adaptations retain source task/action IDs and revisions, use only its official training metadata and conservatively select TYPE actions into search-labelled controls while rejecting obvious location/contact/password fields and sensitive-looking values. These are automatically derived silver labels, not original human annotations. Attribution: [Mind2Web, Deng et al., CC-BY-4.0](https://huggingface.co/datasets/osunlp/Mind2Web).

All 7,329 instruction annotations are SILVER, with 0 human approvals. The new diagnostic partitions are family/template- and entity-disjoint from final fitting; they are not independent human-authored gold benchmarks. Generated data quality is not equivalent to natural real-world performance.

Generation considered 12,104 candidates, removed 320 exact duplicates, quarantined 160 candidates near original held-out scaffolds and excluded 5,247 nonmatching task/template partition cells. These partition exclusions are not failed human reviews.
Independent checks passed: file hashes; schema-valid goals; preserved label IDs; exact character/token/BIO alignment; no duplicate text; no cross-split group or generated entity overlap; training-only vocabulary. Entity separation was checked across 408 generated task/entity groups. Existing source hashes were preserved.

The corpus uses controlled authored scaffolds and entity combinations. It covers conversational/short/longer commands, automatic source categories, explicit website preferences, quantities, dates, formats, ranking/comparison, conditions, clarification and refusals, but it is not an unconstrained human language dataset. Human annotation and wider independent evaluation remain necessary.

## 2. Actual BiLSTM training

**TRAIN/VAL INCLUDE SILVER LABELS**

Three pilots varied embedding and hidden dimensions, dropout, learning rate and batch size. Pilots used at most 16 epochs/patience 4; the chosen configuration ran three seeds with at most 35 epochs/patience 6. Only validation joint F1 selected configurations/checkpoints.

| Pilot | Embedding | Hidden | Dropout | LR | Batch | Validation joint F1 |
|---|---:|---:|---:|---:|---:|---:|
| compact | 96 | 96 | 0.15 | 0.0015 | 64 | 0.834214 |
| wide | 192 | 160 | 0.25 | 0.001 | 48 | 0.825046 |
| regularized | 128 | 128 | 0.4 | 0.0007 | 32 | 0.830953 |

| Final seed | Best epoch | Epochs completed | Val macro-F1 | Val slot-span F1 |
|---|---:|---:|---:|---:|
| 20261126 | 11 | 17 | 0.888124 | 0.780303 |
| 20261127 | 10 | 16 | 0.899108 | 0.736031 |
| 20261128 | 14 | 20 | 0.775421 | 0.696223 |

Selected seed: 20261126. Original checkpoint was not overwritten. The candidate is saved separately at artifacts/model_rebuild/bilstm_v4_candidate/best.pt.
Checkpoint SHA-256: a27a3ad22dd12e6e7e5de071ba11a4111f92698b7cb1b9ad25e863c5652f6621.

## 3. Old-versus-new results on identical inputs

| Evaluation / model | Examples | Intent accuracy | Macro-F1 | Exact slot-span F1 |
|---|---:|---:|---:|---:|
| Silver validation / old BiLSTM | 328 | 0.862805 | 0.860324 | 0.591876 |
| Silver validation / new BiLSTM | 328 | 0.887195 | 0.888124 | 0.780303 |
| Frozen silver diagnostic / old BiLSTM | 116 | 0.689655 | 0.679573 | 0.159624 |
| Frozen silver diagnostic / new BiLSTM | 116 | 0.931034 | 0.914190 | 0.873362 |
| Frozen silver diagnostic / newly trained TF-IDF SVM | 116 | 0.956897 | 0.947299 | not applicable |

Character-span F1 equals token-span F1 on these aligned records. Confusion matrices and actual errors are saved in comparison_v4_silver_test.json, bilstm_v4_confusion_matrices.png and bilstm_old/new_silver_error_examples.jsonl.
The new SVM outperforms the new BiLSTM on intent classification alone; it has no slot head. The BiLSTM improvements are specific to these silver benchmarks, not a claim that it is the best intent model or a reliable multi-step planner.

### Material regressions and investigation

Legacy 168-command validation macro-F1 decreased from 0.945677 to 0.883184; legacy slot F1 decreased from 0.848249 to 0.785185. On the 160 new validation commands, macro-F1 increased from 0.763878 to 0.894328 and slot F1 from 0.338462 to 0.775194.
Across all 328 validation commands, SEARCH F1 decreased from 0.765432 to 0.666667 and OUT_OF_SCOPE recall decreased from 0.979167 to 0.854167. Validation errors include unfamiliar lookup phrasings rejected as OOS and ambiguous requests such as “Fix that ... thing” accepted as search. Sparse unfamiliar-word coverage and the single-intent word-level architecture remain limitations.
On the new 116-command diagnostic, FIND_DOCUMENT recall remains 0.5. Reference spans are silver; metric keys named gold_entities mean reference spans, NOT human-gold annotations.
No models were tuned or retrained after viewing the final diagnostic. The existing app model remains active because legacy/safety regressions and absent independent gold evaluation prevent a production promotion claim.

Early rebuild_v2 training was superseded when stronger task/entity separation was added. Its artifacts/logs remain preserved and were excluded from final claims. Every final v4 fit initialized from scratch; no superseded weights or original held-out samples were used. The current diagnostic is held out from final model fitting and selection, not a claim of never-exposed human benchmark material.

## 4. Qwen instruction-to-plan dataset and workflow

The separate Qwen export uses all retained compound training goals and caps atomic dominance. Targets are schema-valid JSON; automatic normalizations preserve exact-URL/destination approvals and distinguish one requested file from multiple search results. No generated annotation was called human-reviewed.

Model: [Qwen/Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct), revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306, Apache-2.0.
Local data/GPU preflight passed data checks and reported torch 2.7.1+cpu, CUDA unavailable. No suitable connected cloud GPU executor was available. No Qwen weights, fine-tuning or base-model metrics are claimed.

notebooks/NeuroPilot_Qwen_QLoRA.ipynb supplies an isolated pinned environment, GPU/VRAM/matmul preflight, real base evaluation, NF4 QLoRA training, early stopping, resume instructions, matching-ID adapter evaluation and hashed export. Its cells compile locally but the GPU run remains UNEXECUTED.
The cloud bundle contains train/validation only; its 179-record local silver diagnostic is excluded. Notebook uploads are manual to a free runtime; no paid resources are launched. Package/GPU execution must still be verified in that runtime.

## 5. YOLO improvement batch

48 real captures (47 unique image SHA-256 values), across six open-source documentation projects and five domain groups. New split counts: train 24, validation 16, test 8. Existing 426 screenshot records and split assignments were not changed.
There are 1,238 provisional boxes: LINK 1,190; BUTTON 42; DOWNLOAD_CONTROL 6. Download controls require an explicit download attribute or a file target verified by HTTP HEAD; generic buttons were not relabelled as downloads.
Image-label matching, normalized bounds and class-ID checks passed with 0 geometry errors. Source URLs, licensing references, robots evidence and hashes are recorded. All six class IDs are preserved, but SEARCH_INPUT, TAB and MENU have no current proposals.
The conservative DOM extractor misses ordinary text-type search fields visible in some screenshots; this is an explicit completeness issue, not evidence that the pages contain no search boxes. One exact duplicate pair and one cross-split perceptual similarity flag remain; split assignments were not moved to hide them.
All images/boxes remain unapproved silver proposals. Compact overlays and a blank human_review_queue.csv are prepared; 0 human reviews/approvals were fabricated. YOLO training remains blocked on complete class/layout coverage, duplicate review, annotation cleanup and independent gold evaluation.

## 6. Verification and preservation

Full regression: **223 passed, 0 failed, 0 errors**, 5 CPU pinned-memory warnings; 61.792 seconds. An earlier full run had 222 passes and one transient Windows file-replacement PermissionError in a OneDrive temporary test path; the successful rerun used C:/tmp. No application logic was changed to bypass the test.
Targeted pipeline run: 26 passed. These overlap the full suite and are not added to its total. Production model training is separate from synthetic training smoke tests.
Old BiLSTM SHA, old YOLO SHA and the original annotated source SHA all match preservation checks. Existing application source files were not modified.

## 7. Exact source files and artifact locations

New source files:
- scripts/rebuild_dataset.py
- scripts/validate_rebuild_dataset.py
- scripts/train_rebuild_bilstm.py
- scripts/export_qwen_dataset.py
- scripts/train_qwen_goals.py
- scripts/collect_rebuild_vision.py
- scripts/prepare_rebuild_vision_review.py
- tests/test_rebuild_training_pipeline.py
- configs/rebuild_visual_sources.json
- requirements-qwen-cloud.txt
- notebooks/NeuroPilot_Qwen_QLoRA.ipynb

Primary generated artifacts:
- data/processed/rebuild_v4/: frozen instruction/atomic corpus, schemas, mappings, quarantine and provenance manifest.
- artifacts/model_rebuild/bilstm_v4/: six runs, selection.json, histories, learning curves, comparisons and error examples.
- artifacts/model_rebuild/bilstm_v4_candidate/: selected checkpoint, vocabulary, label mappings and candidate manifest.
- artifacts/model_rebuild/svm_v4/: real trained intent baseline and validation/diagnostic results.
- data/processed/qwen_rebuild_v4/: normalized JSON goals and frozen splits.
- artifacts/model_rebuild/qwen_rebuild_v4_cloud_bundle.zip: train/validation-only cloud package.
- artifacts/model_rebuild/qwen_v4_preflight/hardware.json: actual local CUDA/data preflight outcome.
- data/raw/rebuild_vision_v1/: 48 images, proposals, provisional YOLO labels, licensing/domain manifest and original overlays.
- data/interim/rebuild_vision_v1/: compact overlays and blank review queue.
- reports/model_rebuild/: actual metrics, confusion matrices, error examples, dataset quality, preservation checks and pytest XML.

## 8. Next steps

1. Obtain genuine independent human reviews/written commands and address legacy/OOS regressions using development data; do not tune against the now-viewed diagnostic.
2. Run the prepared notebook on an actually allocated free GPU, then return/hash-verify the adapter and compare base/adapted plans on identical locked inputs. Until then fine-tuned planning remains unavailable.
3. Collect varied public application layouts with true search, menu and tab controls, improve completeness, resolve duplicate flags and record actual annotation decisions before YOLO retraining.
4. Keep the current working app/model selection in place until measured validation, safety and independent evaluation justify integration.

Exact rerun/cloud commands are in docs/REBUILD_V4_COMMANDS.md. Reusing existing output directories is intentionally refused.
