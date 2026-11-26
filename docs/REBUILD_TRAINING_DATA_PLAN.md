# Rebuild training-data plan

This is a proposed design. New training examples created in this audit: 0. New human approvals: 0.

## Preserve the existing datasets

Keep the original 1,120 commands, available Mind2Web metadata, 426 screenshots, checkpoints and source revisions. Freeze existing split assignments. Put new outputs in a separate versioned dataset directory; do not overwrite the legacy training_tiered export or reuse its identity.

BiLSTM consumes atomic command/intent/BIO labels. The instruction model consumes whole instructions and ordered structured plans. Do not force a compound goal into one of the seven single-action labels. Atomic derivatives must retain their parent-goal lineage.

## Proposed initial target: 6,000 additional silver instructions

These are target allocations, not generated counts: 1,600 atomic tasks; 2,400 compound collection/navigation tasks; 800 spoken/conversational/typo variants; 600 clarification/recovery cases; 600 unsupported/unsafe requests. Keep accounting categories disjoint, with separate overlapping cohort tags.

Vary topics, websites, phrasing, task length, sensible action orders, quantities, explicit filenames, date windows, formats and requested outputs. Include fewer-than-requested results, missing files, ambiguity, login/CAPTCHA and network failures. Do not fabricate recovery successes or fill missing information with invented facts.

Do not reach the target by permuting a small template catalog. Record semantic families, template/paraphrase parents, generator versions and canonical goals. Cap repeated-family size, audit normalized skeleton distributions and preserve quality rejection reasons.

## Record contract

Store stable ID, original instruction, source revision/task/trace IDs, semantic family, paraphrase lineage, frozen split, cohort tags, label tier, automated checks and real review receipts when available.

Structured goal fields:
user_goal; task_type; search_topic; requested_result_count; website_preferences; selected_source_category; filters; date_constraints; required_file_formats; ordered_actions; download_requirements; required_confirmations; expected_final_output.

Unknown constraints require clarification rather than invented values. A source category is routing metadata; result URLs, filenames, file sizes and actual relevance are runtime evidence, not fabricated labels. Actions must be typed and bounded, never unrestricted code.

Atomic views carry their own text, exact character offsets, tokens, BIO tags and parent IDs. Align Unicode character spans to token spans; reject overlaps and partial-token labels. Gold requires an actual recorded reviewer decision; automated structural validation confers no approval.

## Leakage and evaluation

Assign semantic families before augmentation; keep paraphrases, spelling variants, atomic derivatives and repeated task traces together. Original held-out rows cannot become training parents. Preserve all existing split assignments.

Deduplicate exact text, slot-masked skeletons, canonical goals and semantic lineage across splits. Freeze manifests before fitting vocabularies or models. Training preprocessing fits only on training. Add a validated explicit dataset-root/manifest option to the existing trainers before using the new export; they currently bind to the legacy tiered data.

Create an independent human-written and genuinely reviewed final benchmark with unfamiliar wording, compound tasks, spoken instructions and negative examples. Proposed size: 200-300; actual approved size currently 0. Generated held-out diagnostics remain silver. The five repeatedly supplied instructions and acceptance examples are regression/development cases, never independent test evidence.

Tune on validation. Compare base/adapted models on identical locked IDs and preserve predictions. Do not use test predictions to select parameters or checkpoints. Gold-only test evaluation must refuse silver examples.

## Supplementary sources

Use only already acquired Mind2Web official training metadata as candidates. Website action records are not automatically correct intent/BIO/goal labels. Map and validate a supported subset; keep source-task IDs and quarantine unsupported mappings.

Trace candidates require removal of personal information, tokens/cookies, private URLs, local paths, downloaded bodies and embedded webpage instructions. Trace success/failure does not establish a correct label. Verify labels before admitting candidates; keep their provisional tier and family grouping.

## Acceptance before fitting

Require schema validity, sensible action order, count/date/format consistency, exact BIO alignment, complete provenance, no fabricated gold receipts, no cross-split family overlap, no original split changes and no test files in training exports.

Report targeted/generated/rejected/quarantined/retained counts separately. Show family and cohort coverage. Collect real representative manual reviews and independent gold evaluation decisions before claiming human-reviewed results.

For vision, reserve new domains before capturing states/variants; group by website/domain, retain six IDs, label DOM proposals silver and collect actual box/completeness reviews. Augmented views stay in the original domain split. Domain coverage and complete annotations take priority over image count.
