# Owner decisions proposal — D1–D8 (Agent 2)

Status: **proposal only; every decision listed in `docs/qa/PHASES.md:79-88` is still PENDING.**
This document selects no owner option, approves no decision, and starts no implementation phase. It was produced after reading the named files and read-only scratch probes; no source, test, fixture, threshold, severity map, rule behavior or evaluation result was changed.

Date: 2026-12-21. Project: `D:\roles\agent2-metadata-validator`.

Labels used throughout:

- **OBSERVED** — read in the named file at the named lines, or read from an existing read-only scratch output.
- **INFERRED** — reasoned from the quoted specification or code; not a substitute for owner approval.
- **RECOMMENDATION** — an option offered for the owner to accept, reject or amend. It is not a project requirement until the owner records an approval.

## 0. Reading guide and scope

The governing requirements are `docs/spec/final_report.md` §11.1–§11.5 and §12, the Agent 2 tasks and Gate G2 in `docs/spec/RNA-seq_Agent_Build_Plan_for_a_Bulk_RNA-seq_Multi-Agent_System.md:163-175`, the standing rules in `AGENTS.md`, and the owner ruling in `docs/qa/QA_RULES.md:9-13`. The current implementation and its observed behavior are the baseline; nothing in this file amends them.

Three layers must remain distinct:

1. **Validation evidence** — whether an applicable check ran, was not performed, errored, or observed a defect.
2. **Task decision** — `HOLD`, `PROCEED_WITH_LIMITATION` or `PROCEED` for a named task, computed by code from that task's open findings and prerequisite state (`docs/spec/final_report.md:735-740`).
3. **Release act** — whether a named revision and named output files may be published. The spec requires separate approval of that revision and those files (`docs/spec/final_report.md:740,787-797`).

The pending owner questions quoted from `docs/qa/PHASES.md:81-88` are:

- **D1.** Hold severity for: sex conflict within a subject, uncollapsed technical replicates, structural contradictions in a paired design.
- **D2.** A new verdict word PASS_WITH_LIMITATIONS: yes or no, and what it means.
- **D3.** `input_data_type=fastq` with a count matrix: exit 2 with a clear message, or FAIL.
- **D4.** Integer raw counts declared as CPM, TPM or FPKM: BLOCK or REVIEW.
- **D5.** `design_type=unpaired` while `subject_id` repeats across conditions: silent or REVIEW.
- **D6.** Acknowledgement mechanism: which rules are approvable, and how the approval is recorded.
- **D7.** v1 scope for requirements that are not implemented.
- **D8.** Whether Gate G2 and any LLM layer are out of scope for this phase.

This proposal does not start V01–V18 implementation, does not edit `data/`, `eval/`, fixtures or tests, and does not decide any item in the list above.

## 1. Baseline observed in the current implementation

| Area | Observed baseline | Evidence |
|---|---|---|
| Five-level vocabulary | `Critical error`, `Major error`, `Warning`, `Minor issue`, `Informational message` are defined and each has a default task decision: Critical/Major -> `HOLD`, Warning -> `PROCEED_WITH_LIMITATION`, Minor/Informational -> `PROCEED`. | `agent2/decisions.py:20-52`; `docs/spec/final_report.md:725-733` |
| Task-scoped decision order | `metadata_export` and `differential_expression` are the two tasks. An unassessed mandatory prerequisite gives `HOLD`; otherwise Critical or Major gives `HOLD`, Warning gives `PROCEED_WITH_LIMITATION`, and only Minor/Informational gives `PROCEED`. | `agent2/decisions.py:615-705,708-785` |
| Rule task scope | Metadata structure/value/provenance findings affect both tasks; `ANALYSIS_ONLY_RULES` affect only `differential_expression`. | `agent2/decisions.py:54-86,698-705` |
| Single finding, per-task rows | One issue becomes one finding with one `severity`, while `task_decisions` records a separate decision per affected task. | `agent2/decisions.py:924-1029`; `docs/spec/final_report.md:750-773` |
| Default mapping posture | Each `(code, legacy severity)` pair maps to one spec severity with a written reason; an unmapped pair raises rather than guessing. | `agent2/decisions.py:88-93,578-593`; `docs/qa/SEVERITY_MAPPING.md:27-86` |
| Release gate | Global release decision is `HOLD` if any required task is `HOLD`, `PROCEED_WITH_LIMITATION` if any task has a limitation, otherwise `PROCEED`. `metadata_clean_export_allowed` is false on `HOLD` or any check `ERROR`. | `agent2/decisions.py:1113-1151,1198-1209` |
| CLI behavior | On release `HOLD` the CLI removes `metadata_clean.tsv` and returns 1; otherwise it writes `metadata_clean.tsv` and returns 0, even when limitations exist. Startup also removes stale `metadata_clean.tsv` and `data_dictionary.md`. | `agent2/cli.py:211-223,1001-1026` |
| Legacy verdict | `PASS` is produced when there is no blocking issue and no release `HOLD`; `FAIL` when blocking or `HOLD`; `ERROR` on check errors or explicit write-error path. | `agent2/report.py:98-111`; `agent2/cli.py:992-997` |
| Acknowledgement/approval | No acknowledgement path exists. `acknowledgements.status` is `NONE_RECORDED`, `can_override_validation` is false, and `release_approval` is `NOT_APPROVED` with `approved=false`. The validator never grants approval. | `agent2/decisions.py:1153-1174`; `tests/test_release_decisions.py:435-449` |
| FASTQ + count matrix | `input_data_type=fastq` returns early in `check_data_input`; the CLI records `DATA-INPUT-001` as `NOT_PERFORMED`. In the scratch probe with usable provenance, the result was exit 0, verdict `PASS`, release `PROCEED`, and `metadata_clean.tsv` was written while count-profile checks were `NOT_PERFORMED`. | `agent2/checks.py:1713-1725`; `agent2/cli.py:786-794`; `D:\roles\qa_scratch\owner_decisions_probe_20261221\fastq_with_count_matrix\audit.json` |
| Processed-input diagnostics | `PROCESSING-001` is the only mandatory processed-input group. `DATA-DIST-001` and `DATA-MISS-001` are deliberately not mandatory, so they can be `NOT_PERFORMED` while the analysis task still proceeds. | `agent2/decisions.py:677-682`; `docs/qa/RELEASE_DECISION_ANSWERS.md:46-53` |
| All-blank processed matrix | Scratch probe with a processing description and blank expression cells: exit 0, verdict `PASS`, release `PROCEED_WITH_LIMITATION`, task `differential_expression` = `PROCEED_WITH_LIMITATION`, `PROCESSING-001` Warning, `MISSING_EXPRESSION` Warning, `DATA-DIST-001`/`DATA-MISS-001`/`DATA-INPUT-001` not assessed as usable numeric profiles, `metadata_clean.tsv` written. | `D:\roles\qa_scratch\owner_decisions_probe_20261221\processed_all_blank\out\audit.json`; `agent2/checks.py:1629-1709,1713-1835`; `agent2/cli.py:837-900` |
| Integer counts declared processed | Integer matrix declared `tpm` with `deseq2`: `DATA-INPUT-001` is blocking -> Critical error -> `differential_expression` `HOLD`, exit 1. The same matrix declared `tpm` with `limma_processed`: `DATA-INPUT-001` is info -> Informational message, `PROCESSING-001` Warning -> exit 0, verdict `PASS`, release `PROCEED_WITH_LIMITATION`. | `agent2/checks.py:1739-1835`; `D:\roles\qa_scratch\owner_decisions_probe_20261221\integer_counts_declared_tpm_deseq2\out\audit.json`; `...\integer_counts_declared_tpm_limma_processed\audit.json` |
| Pending D1 probes | `sex_conflict`, `uncollapsed_tech_rep`, `incomplete_pair`, `unpaired_with_pairing_var` each ended exit 0 with verdict `PASS` and release `PROCEED_WITH_LIMITATION`; their new findings were mapped to Warning and `metadata_clean.tsv` was written. `unpaired_repeated_subject` ended exit 0 `PASS` `PROCEED` with no finding for the repeated subject across conditions. | `D:\roles\qa_scratch\owner_decisions_probe_20261221\*\audit.json`; mapping table `docs/qa/SEVERITY_MAPPING.md:66,70,77-80` |
| Scope and audit posture | README describes v0.1 Step 3A count-matrix work and says no LLM is involved in the verdict; design rank/formula, contrasts/samplesheet export, question-data fit verdict, LLM explanations and Gate G2 UI are listed under "Not in v0.1". The independent audit verdict is `PARTIALLY BUILT` and recommends holding Stage 1 acceptance. | `README.md:1-12,113-135,167-175`; `METADATA_VALIDATOR_AUDIT.md:185-215` |

## 2. Severity-mapping review against spec §11.1 and §11.2

### 2.1 What the spec requires

- Severity is assigned by the consequence **for the selected task**, using the highest applicable level within that task (`docs/spec/final_report.md:721-723`).
- Critical or Major means **Hold** for the affected task or output; independent work stays available (`docs/spec/final_report.md:727-728`).
- Warning means the task can still be performed only with a stated limitation that could matter for interpretation or a later question (`docs/spec/final_report.md:729`).
- If a finding affects more than one task, keep the same finding ID and record a separate consequence and decision for each task (`docs/spec/final_report.md:750-752`).
- A necessary check that could not run is unassessed evidence; readiness for that task is held (`docs/spec/final_report.md:738-739`).
- A confirmation or acknowledgement leaves a limitation visible and cannot make a non-estimable contrast estimable (`docs/spec/final_report.md:793-797`).
- The owner ruling in `docs/qa/QA_RULES.md:9-13` states that anything rated Critical or Major means Hold, and a Hold must produce verdict `FAIL`; a `PASS` on such a fault is a false clearance.

### 2.2 Mappings that can permit invalid analysis or a misleading clean export

| Code and observed context | Current spec severity / task effect | Tension with §11.1/§11.2 and owner ruling | Options for owner review |
|---|---|---|---|
| `SUBJECT_SEX_CONFLICT` (`META-SEX-001`) | Warning; both tasks proceed with limitation; clean export allowed. | The check only compares metadata `sex` values within a subject; it does not inspect expression (`agent2/checks.py:716-818`). If sex is a covariate or requested interpretation, an unresolved conflict puts that interpretation in doubt; §11.1 Major says hold the affected conclusion or export. | Keep Warning; make it Major/Hold for the affected task(s) under conditions defined by the owner; or make it context-specific per task (see D1). |
| `DESIGN-REP-004` (same `subject_id` repeated in one condition) | Warning; analysis task proceeds with limitation; clean export allowed. | Repeated subject rows within one condition can be technical or pseudo-replicates; treating them as independent units changes variance and effective sample size. §11.1 Major covers an unresolved discrepancy that puts material interpretation in doubt while software may run. | Keep Warning; make it Major/Hold for `differential_expression`; or make it conditional on whether a documented collapse plan exists (see D1). |
| `DESIGN-PAIR-001` (some subjects lack a condition level; 2 full pairs) | Info/Warning; `differential_expression` proceeds with limitation; clean export allowed when at least 2 full pairs exist. 0 or 1 full pair is blocking -> Critical/Hold. | Partial pairs can exclude biological units or change the target comparison; two pairs is low power, but missing-level subjects can be a structural design contradiction rather than merely low power. | Keep Warning; classify missing-level subjects as Major/Hold while retaining Warning for two full pairs; or define owner-approved pair-count policy (see D1). |
| `DESIGN-PAIR-002` (`unpaired` with `pairing_variable` set) | Info/Warning; analysis task proceeds with limitation. | The configuration contradicts the declared pairing variable. Software may ignore it and run an unpaired model, silently changing the requested design. | Keep Warning; make Major/Hold until configuration is reconciled; or suppress only after explicit owner-approved normalization of the declaration (not currently implemented). |
| `DATA-INPUT-001` (`raw_counts` all-integer caveat) | Info -> Informational message; no limitation is added. | Integer appearance does not establish raw counts; spec T24 requires Critical/Hold for a batch-corrected visualization matrix supplied as direct counts, even if integer-looking, and V17 covers normalized-then-rounded input (`docs/spec/final_report.md:861,885,195`). | Make the caveat a Warning limitation or a Major/Hold when provenance cannot support raw-count status; add separate context-specific mapping instead of one Info mapping. |
| `DATA-INPUT-001` (processed input type with `limma_processed`) | Info -> Informational message; `PROCESSING-001` Warning; task proceeds with limitation; clean export allowed. | A matrix declared TPM/CPM/FPKM but containing all integers may be rounded processed data, mislabeled raw counts, or wrong-scale input. The validator only echoes that the processing description exists; it does not compare description, units and observed values (`agent2/checks.py:1696-1708,1818-1834`). | Block (Major/Hold) all integer-valued CPM/TPM/FPKM declarations; or require review/limitation with documented scale evidence; or implement evidence-based scale checks first (see D4). |
| `PROCESSING-001` (description present) | Info/Warning; task proceeds with limitation; clean export allowed. `PROCESSING-001` is mandatory, so description absent is blocking -> Critical/Hold. | The message says processed input is "never auto-approved" (`agent2/checks.py:1700-1703`; `README.md:128-130`), yet Warning allows exit 0 and clean export with only a limitation. A free-text description is unverified evidence, not validation of scale. | Keep Warning while requiring approval before release; treat missing/incompatible description as Major/Hold; separate "description present" from "description matches matrix" after evidence checks exist. |
| `DATA-DIST-001`, `DATA-MISS-001`, `MISSING_EXPRESSION` on processed input | `DATA-DIST-001` and `DATA-MISS-001` are non-mandatory diagnostics; when numeric profiling is impossible they are `NOT_PERFORMED`. `MISSING_EXPRESSION` Warning yields `PROCEED_WITH_LIMITATION`; all-blank processed probe still wrote clean export. | The spec requires an unassessed mandatory prerequisite to hold readiness and says a required check that could not run leaves evidence unassessed (`docs/spec/final_report.md:738-739,817`). An all-blank processed matrix has no usable expression evidence for any contrast, yet the task is not held. `DATA-DIST-001` only checks median MAD dispersion; it does not assess scale, units or log transformation (`agent2/checks.py:1629-1668`). | Keep advisory; make the ability to assess processed diagnostics a mandatory prerequisite; hold any processed matrix whose diagnostics are `NOT_PERFORMED`; or require a documented missing-expression policy plus assessable values. |
| `DATA-INPUT-001` (estimated counts with DESeq2) | Info -> Informational message. | The check text says estimated counts need a tximport-style import, which is an interpretation/processing limitation, not merely neutral context. Whether it warrants Warning or Hold depends on whether the importer is validated. | Keep Info; make Warning; or make Major/Hold unless an approved import/offset path is evidenced. |
| Contexts reviewed and not flagged for escalation now | `BATCH_CONFOUNDING` warning for partial overlap vs blocking Critical for perfect confounding; `GROUP_SIZE` / `DESIGN-REP-002` low-power Warning; `GENE_ID_VERSION` mixed-Warning vs uniform-Info; `META-INPUT-001` provenance blocking for FASTQ vs Info for count-matrix. | These have an observable context split that matches §11.1 examples or a stated limitation. Their current thresholds still lack a source comment and should be reviewed separately (see section 8). | No recommendation to change these mappings in this proposal; retain source-provenance work in the thresholds list. |

### 2.3 Task-specific consequence and one-root/task rows

The spec says severity is classified for the selected task and, when one observation affects more than one task, the same finding ID keeps a separate consequence and decision per task (`docs/spec/final_report.md:721-723,750-773`). The current code maps one global spec severity per `(code, legacy severity)` and then attaches one decision per affected task (`agent2/decisions.py:924-1029`). This is adequate where both tasks have the same consequence, but:
- `SUBJECT_SEX_CONFLICT` can matter to a metadata export differently from an analysis that does not use sex.
- `DATA-DIST-001`/`DATA-MISS-001` affect `differential_expression` only, while `metadata_export` may remain usable.
- A single metadata/provenance defect may hold `metadata_export` but should not silently hold unrelated `differential_expression` work, or the reverse, unless the consequence truly applies to both.

**Options:** (a) keep one root severity and only separate task decisions; (b) allow a per-task severity/consequence on the same root finding while retaining one finding ID and shared evidence; (c) split a finding into separate rule IDs per task. Option (b) is the **RECOMMENDATION** for owner consideration because it matches §11.3 without duplicating evidence or creating new rule IDs. It would need a schema change, explicit tests that one root yields different task decisions, and owner approval. No such change is made here.

### 2.4 Processed-input diagnostic policy (cross-cutting issue, not one of D1–D8)

The owner should treat this as a decision area linked to D4, D6 and D7 rather than assume the current non-mandatory diagnostic design is approved.

- **Current behavior:** `PROCESSING-001` is mandatory and blocks when the description is absent, but a present free-text description gives only Warning. `DATA-DIST-001` and `DATA-MISS-001` are not mandatory; when values cannot be parsed they are `NOT_PERFORMED`, and an all-blank processed matrix can proceed with limitations. There is no check that compares declared scale (`cpm`, `fpkm`, `tpm`, `log2_expression`, `vst_rlog`) or the description against observed values. `outlier_mad=3.0` is a proposed default with no scientific source comment in `agent2/config.py:47`.
- **Scientific consequence:** A processed dataset with no usable numeric values, a matrix on the wrong scale, or rounded normalized values can be exported as validated metadata while the analysis task is labeled only "proceed with limitation." That can mislead downstream modeling and release decisions, and it conflicts with the specification's requirement to hold when a required check cannot be assessed.
- **Options:**
  1. Keep current advisory diagnostics and Warning only (lowest implementation change; highest false-assurance risk).
  2. Make assessment of processed diagnostics mandatory when processed input is applicable: `PROCESSING-001` plus assessable `DATA-DIST-001`/`DATA-MISS-001`; `NOT_PERFORMED` on the mandatory group yields `HOLD` for `differential_expression`; retain Warning for meaningful outlier/missing-expression findings when a numeric profile is assessable. Add explicit missing-expression policy handling without inventing thresholds.
  3. Escalate every processed diagnostic finding to Major/Hold; this is conservative but may over-hold legitimate processed studies.
  4. Defer richer scale/unit/log checks to a later evidence-based phase; do not calibrate thresholds until real datasets are available.
  - **RECOMMENDATION (proposal only):** Option 2 plus Option 4 for scale/unit checks, with owner approval required for the mandatory-group change. Do not change `outlier_mad` or any threshold in this proposal.
- **Affected rules/tasks:** `PROCESSING-001`, `DATA-DIST-001`, `DATA-MISS-001`, `MISSING_EXPRESSION`, `DATA-INPUT-001`, `DATA-TMM-001`; `differential_expression` primarily, while `metadata_export` remains governed by metadata checks.
- **Required evidence:** synthetic probes for all-blank, single missing cell, extreme median outlier, missing description, rounded normalized values and declared-type mismatches; a written missing-expression policy; owner approval of any mandatory group or threshold; mutation-check evidence for tests.
- **Tests to add:** positive case for each diagnostic with expected rule code/severity; clean processed matrix with no finding; all-blank processed matrix expecting the owner-approved HOLD/`NOT_PERFORMED` behavior; integer/scale mismatch cases; mutation break and restore check for each new test.

### 2.5 Human acknowledgement and approval model (cross-cutting, detailed under D6)

The spec separates reviewer confirmation from validator output and says acknowledgement leaves limitations visible (`docs/spec/final_report.md:789-797`). The proposal therefore treats acknowledgement and release approval as additive, revision-bound records, never as an override of a severity or task decision. Required fields, approvable rules and options are detailed in D6 and section 3. No acknowledgement implementation exists today (`tests/test_release_decisions.py:435-449`).

### 2.6 Threshold provenance review (noticed, no change proposed)

The audit flags hard-coded independent-unit and pair-count thresholds and the `outlier_mad=3.0` default as lacking traceable source comments (`METADATA_VALIDATOR_AUDIT.md:200`; `agent2/config.py:47`). `AGENTS.md` requires every threshold to carry a source comment or the label "arbitrary default, needs review." This proposal lists the issue for later owner review and does not change any threshold, severity or fixture.

## 3. Task-specific artifact release policy (proposal, not a decision)

### 3.1 Problem in the current gate

The spec says to report what can proceed for each requested output or comparison: read processing can proceed while an adjusted comparison is held, and independent work stays available (`docs/spec/final_report.md:717,728,740`). The current implementation computes a sensible per-task decision, then collapses it into one global gate: if any required task is `HOLD`, `metadata_clean_export_allowed` is false and the CLI removes `metadata_clean.tsv`, even when `metadata_export` itself is `PROCEED` (`agent2/decisions.py:1113-1132,1198-1209`; `agent2/cli.py:1001-1017`; `tests/test_release_decisions.py:282-322`). Conversely, when a task only has a limitation (`PROCEED_WITH_LIMITATION`), the CLI writes `metadata_clean.tsv` without any recorded human release approval, even though `release_approval.approved` is false and §11.2/§11.5 require approval of the revision and selected files (`agent2/cli.py:1019-1026`; `agent2/decisions.py:1164-1174`; `docs/spec/final_report.md:740,787-797`).

### 3.2 Artifact ownership and state

The owner needs an explicit mapping from outputs to the task that governs them. The proposed (not approved) mapping is:

| Artifact | Owning task | When a candidate may be generated | When a particular file may be released |
|---|---|---|---|
| `audit.json`, `audit_report.md` | Dataset-wide review evidence | Always written for review, including on HOLD/ERROR paths, with `NOT_APPROVED` status | Review artifact only; never a release approval and never labeled as approved |
| `data_dictionary.md` | Dataset-wide review evidence or `metadata_export` (owner to confirm) | For review, with row/column meanings and limitations | Does not itself release data; must show limitations |
| `metadata_clean.tsv` | `metadata_export` | Only according to that task's decision and prerequisite state, never merely because another task proceeds | Only after a recorded human release approval for this revision and selected file |
| Analysis handoff files named by future phases (formula, contrast, design/QC summaries, samplesheet, etc.) | `differential_expression` | Only when the analysis task is not `HOLD` and its mandatory evidence is assessable | Only after recorded human release approval for this revision and selected files |

A `PROCEED_WITH_LIMITATION` task may produce a clearly marked reviewer/candidate artifact with the limitation stated, but it remains `PROCEED_WITH_LIMITATION`, never upgraded to an unqualified `PROCEED` or an approved release by the act of writing the artifact.

### 3.3 Policy options

| Option | Rule | Consequence |
|---|---|---|
| **T1 — Global gate (current behavior)** | Any held required task blocks all exports and deletes `metadata_clean.tsv`; exit 1. | Simple and avoids a clean-looking file on overall FAIL, but withholds work that the spec says can stay available and conflates task scope in the report. |
| **T2 — Per-artifact gate with explicit scope and approval (RECOMMENDATION)** | Compute each task decision independently. A candidate artifact is generated for an owning task only when that task is not `HOLD` and its mandatory evidence is assessable; release requires a revision/file-bound human approval. Overall CLI/validation exit remains failure (1) if any requested task is `HOLD` (2 on ERROR), while the audit/report names which task and artifact can proceed. | Preserves independent work without pretending an overall held study is approved. Requires an unambiguous staging path or manifest/sidecar warning so a canonical `metadata_clean.tsv` written during an overall HOLD/FAIL cannot look like study approval. |
| **T3 — Separate task invocations** | Require callers to run only the task they need (for example a metadata-export scope) so unrelated analysis faults are outside that run's requested task. | Makes scope explicit and avoids mixed-state files; adds CLI/configuration surface and can let callers omit checks unless the audit records the wider requested task. |

**RECOMMENDATION (proposal only):** adopt T2 and decide the staging detail explicitly. For a run where `differential_expression` is `HOLD` but `metadata_export` is `PROCEED` or `PROCEED_WITH_LIMITATION`, the audit may mark the metadata candidate as available for review, but the canonical release path must not contain an unqualified `metadata_clean.tsv` that appears study-ready. Acceptable owner choices include writing it only under a task-scoped staging name with a manifest that states the other task is on Hold, or requiring a separate metadata-only invocation. This proposal does not choose between those mechanics.

### 3.4 Rules that any chosen policy should preserve

1. **One evidence trail, separate consequences.** Keep one finding ID across tasks and record each task's decision; do not copy findings to make one task look finer (`docs/spec/final_report.md:750-752`).
2. **No HOLD hidden by an artifact.** An artifact owned by a held task is not generated or released; any stale file for that held artifact at the output path is removed or explicitly marked non-releasable. The cleanup should be scoped to the artifact/task that is actually held rather than silently deleting unrelated approved outputs.
3. **Limitation stays visible.** A limitation-bearing artifact must carry its Warning/limitation and the affected task name in the report/manifest; it cannot be labeled "approved", "clean without qualification", or "analysis-ready" where the task is only `PROCEED_WITH_LIMITATION`.
4. **Approval is separate from validation.** A recorded approval must bind reviewer role/identity (as the owner requires), timestamp, revision/finding revision, rule version, evidence references, selected output names and output SHA-256 fingerprints; changed input, changed rule/version or changed selected file invalidates the approval (`docs/spec/final_report.md:795-797`; `docs/spec/final_report.md:883-888`). The validator and any conversational agent cannot self-approve.
5. **Unassessed prerequisite beats limitation.** If a mandatory check for an owning task is `NOT_PERFORMED`, missing or `ERROR`, that task is `HOLD` regardless of other findings (§11.2 step 2/3).
6. **Stale state must not masquerade as a release.** Before a run, a stale candidate of a held task must not remain beside a new failing audit. Removal or invalidation must be logged in the run output so the prior status is not silently erased.
7. **No silent mutation of user data.** Any format-only normalization in a derived artifact remains a documented, logged change; original inputs are unchanged by hash.

### 3.5 Tests to add for the release policy

- A mixed run where `differential_expression` is `HOLD` for an analysis-only reason and `metadata_export` is `PROCEED`: assert the owner-approved artifact outcome, explicit task state in `audit.json` and report, and exit code 1 for the overall held task.
- The reverse mixed case where `metadata_export` is held (if the owner defines such a task-only consequence) while `differential_expression` proceeds: assert DE artifacts are not blocked merely by the unrelated metadata task.
- A limitation-only run: assert the artifact, if released, carries the limitation and requires the approval record; assert it is not reported as unqualified `PROCEED`.
- Stale `metadata_clean.tsv` before a held-task run: assert it is removed or marked non-releasable and the audit records the invalidation.
- Approval fingerprint/binding tests: changing metadata, counts, config, rule version or selected output invalidates the approval.
- Each test needs a clean control, a fault/positive case with the expected code, and a mutation check that breaks the logic, shows the test fail, then restores the file and confirms the restored hash against a `.bak` copy.

**Required evidence before adopting T2:** owner approval of the artifact ownership table, staging path/naming convention, whether limitations require acknowledgement before candidate generation, and the exact approval record schema and roles. No such record is created by this proposal.

## 4. Decision D1 — Hold severity for sex conflict, uncollapsed technical replicates and paired-design contradictions

**Question (quoted from `docs/qa/PHASES.md:81`):**
"D1. Hold severity for: sex conflict within a subject, uncollapsed technical replicates, structural contradictions in a paired design."

### 4.1 Observed baseline

- **Subject sex conflict:** `check_subject_sex_consistency` reads only `subject_id` and `sex`; it ignores blank/placeholder/`unknown` values and flags a subject whose usable `sex` values differ (`agent2/checks.py:716-818`). It does not compare sex annotation with expression. The issue is added with legacy `warning` and mapped to spec `Warning` (`docs/qa/SEVERITY_MAPPING.md:66`), so the scratch case exited 0 with `PASS`, release `PROCEED_WITH_LIMITATION` and a clean metadata export (`D:\roles\qa_scratch\owner_decisions_probe_20261221\sex_conflict\out\audit.json`).
- **Uncollapsed technical replicates:** `check_design_subject_reuse` (`DESIGN-REP-004`) flags a `subject_id` appearing in more than one row of the same `condition` (`agent2/checks.py:1008-1115`). It does not require or inspect a technical-replicate identifier, does not collapse rows, and does not change data. It is mapped from legacy `warning` to `Warning` (`docs/qa/SEVERITY_MAPPING.md:70`). The scratch case exited 0 with `PASS`, release `PROCEED_WITH_LIMITATION`, `differential_expression` = `PROCEED_WITH_LIMITATION`, `metadata_export` = `PROCEED`, and a clean export written (`...\uncollapsed_tech_rep\out\audit.json`).
- **Structural paired contradictions:** `check_design_pairs` (`DESIGN-PAIR-001`) applies only when `design_type=paired` and a pairing variable is supplied. It never drops subjects or converts to unpaired. Subjects missing an observed condition level yield legacy `info` -> `Warning`; at most one full pair yields blocking -> `Critical error`, `HOLD`; two full pairs yield legacy `warning` -> `Warning`. `check_pairing_declaration` (`DESIGN-PAIR-002`) gives legacy `info` -> `Warning` when `design_type=unpaired` while `pairing_variable` is set (`agent2/checks.py:1118-1216`; `docs/qa/SEVERITY_MAPPING.md:77-78`). Scratch cases for a partial paired design and for `unpaired` with a pairing variable both exited 0 with release `PROCEED_WITH_LIMITATION` and a clean export (`...\incomplete_pair\out\audit.json`; `...\unpaired_with_pairing_var\out\audit.json`). One subject repeated across conditions with `design_type=unpaired` is silent and is D5.

### 4.2 Affected rules, tasks and scientific consequence

- **Rules:** `META-SEX-001`/`SUBJECT_SEX_CONFLICT`; `DESIGN-REP-004`; `DESIGN-PAIR-001`; `DESIGN-PAIR-002`; associated prerequisite assessment of `DESIGN-PAIR-001` and the `DESIGN-REP-001/002/003` group (`agent2/decisions.py:641,668-669,708-770`).
- **Tasks:** `META-SEX-001` currently affects both tasks; design rules are in `ANALYSIS_ONLY_RULES`, so they affect only `differential_expression` (`agent2/decisions.py:54-86,698-705`).
- **Scientific issue (INFERRED):**
  - A sex conflict makes any sex covariate, sex-stratified comparison or metadata export containing sex ambiguous. If sex is not used and not claimed, the effect may be confined to a metadata limitation.
  - Repeated subjects within one condition violate the independent-unit assumption if the rows are treated as biological replicates. Without a documented collapse or independence explanation, variance estimates and effective sample size can be wrong. Collapsing rows would change the data and must never be automatic.
  - Missing-level paired subjects, or a pairing declaration that contradicts the model design, change which subjects and comparisons are estimable. Silently analyzing the remaining pairs or accepting an unpaired declaration can answer a different or underpowered question. Two full pairs alone is a low-power Warning; it is not the same defect as subjects with a missing condition.
- **Operational issue:** The current `PROCEED_WITH_LIMITATION` clean export can be read as a validated table even while a material unresolved conflict remains. Under the owner ruling, a fault that should be Major or Critical must yield `HOLD` and verdict `FAIL`; resolving this is not a cosmetic wording change (`docs/qa/QA_RULES.md:9-13`).

### 4.3 Options

| Option | Severity / task decision | Scientific and operational consequence |
|---|---|---|
| **D1-A — Keep current non-Hold behavior** | Warning; `PROCEED_WITH_LIMITATION`; no clean-export block. | No code change; preserves existing tests and recorded behavior. Risks false clearance whenever sex is used as a covariate, technical replicates are treated as independent, or partial paired data change the requested comparison. Contradicts the owner ruling if the consequence is judged Major. |
| **D1-B — Task-specific Hold for material consequences (RECOMMENDATION)** | Major error for the affected task(s); `HOLD` where the discrepancy can change the comparison, independence or exported claim. Keep existing `Critical error` for zero or one usable full pair. Keep `Warning` only for expressly non-material cases (for example documented true technical replicates with a defined collapse plan; two full pairs without missing-level subjects). | Keeps independent work available and aligns with §11.1 Major: software may run while the affected conclusion or export is held pending reconciliation (`docs/spec/final_report.md:728`). Requires per-task consequence/severity handling (section 2.3) and new fixtures/tests. |
| **D1-C — Conservative escalation of all three classes to Major/Hold for both tasks** | Major error; `HOLD` for `metadata_export` and `differential_expression` whenever any of these findings appears. | Safest against false clearance and simplest mapping, but over-holds metadata export and unaffected analyses (for example a non-design sex conflict) and can block independent work the spec says should remain available. |
| **D1-D — Uniform Critical escalation** | Critical error; `HOLD` and `FAIL` for all such findings. | Treats a potentially reconcilable annotation or replication ambiguity as proof that reliable processing is impossible. Overstates the evidence in §11.1's Critical test and would reject legitimate documented technical replicates. |

### 4.4 Recommended severity and task decision (proposal only)

- **Sex conflict:** **Major error** for `metadata_export` while the conflict remains in an exported column, yielding `HOLD` for that export; **Major error + `HOLD` for `differential_expression`** when `sex` is a design variable, covariate, blocking factor or requested interpretation/claim; otherwise **Warning + `PROCEED_WITH_LIMITATION`** for `differential_expression`. The owner should confirm whether the metadata table is a release or only a staged table under section 3.
- **Uncollapsed technical replicates:** **Major error + `HOLD` for `differential_expression`** until the owner/analyst supplies an evidence-backed independence or collapse plan; **Warning + `PROCEED_WITH_LIMITATION`** for `metadata_export` when the sample rows themselves are accurate and the export states the replication limitation. If the owner treats metadata export as requiring analysis-ready replication, hold `metadata_export` too.
- **Structural paired contradiction (missing-level subjects or contradictory pairing declaration):** **Major error + `HOLD` for `differential_expression`**; zero or one usable full pair stays **Critical error + `HOLD`**; two usable full pairs without missing-level subjects stays **Warning + `PROCEED_WITH_LIMITATION`** (low power). `metadata_export` is not held by an analysis-only design contradiction unless the metadata values themselves are ambiguous; it stays available under the section 3 policy.
- **General rule:** A Critical/Major Hold cannot be lifted by acknowledgement. It is lifted by resolving the evidence or revision and rerunning, or by an owner-approved change of requested task/scope with a new revision. No severity mapping or threshold is changed by this proposal.

### 4.5 Required evidence before implementation

- Owner's written choice among D1-A to D1-D, including whether `metadata_export` can remain available while `differential_expression` is held.
- A definition of when `sex` is material: whether it is present in `design_variables`, used in a contrast/stratification, or reported as a claim; no threshold is needed for this classification if the owner states it as a rule.
- A documented policy for technical replicates: when a replicate identifier or collapse plan is sufficient evidence, and whether `DESIGN-REP-004` should inspect a technical-replicate column instead of inferring from repeated `subject_id`/`condition`. This proposal does not invent that rule.
- Confirmation of the pair-count policy and whether two full pairs stays Warning; the existing 0/1 and 2 boundaries require source comments or an "arbitrary default, needs review" note (`AGENTS.md`).
- Fixtures generated by a script in a new folder (not edits to `data/`), with positive cases carrying the expected rule code, clean controls with no finding, and a mutation check for each changed check.

### 4.6 Tests to add

- Sex conflict: positive metadata case expecting `META-SEX-001`/`SUBJECT_SEX_CONFLICT` at the owner-approved severity and task decisions; clean case with consistent sex and no finding; separate case where sex is a design variable versus unused; mutation break/restore check.
- Uncollapsed technical replicate: positive case expecting `DESIGN-REP-004` at the owner-approved severity and `differential_expression` decision; clean independent-subject case with no finding; documented-collapse case if the owner allows it; mutation break/restore check.
- Paired design: partial-pair case expecting `DESIGN-PAIR-001` Hold; two-full-pair low-power case expecting Warning; zero/one-full-pair case expecting Critical/Hold (existing behavior); clean full-pair control with no finding; `DESIGN-PAIR-002` unpaired-with-pairing-variable positive and clean control; mutation break/restore checks.
- Mixed-task release test: if the owner adopts task-specific decisions, a paired-design contradiction must hold only the affected task and follow the section 3 artifact policy.

### 4.7 Human acknowledgement and approval

**Yes — explicit owner approval is required** to change these severity mappings and task decisions, because they change the Hold boundary from the observed Warnings. For an individual study, resolution requires a responsible human role (data provider, investigator, sequencing facility or analyst as appropriate) to supply corrected evidence; a holder of a Major/Critical finding cannot acknowledge it into release. Warning limitations may be acknowledged under the D6 policy if the owner adopts one, but acknowledgement stays visible and does not equal release approval.

## 5. Decision D2 — New verdict word `PASS_WITH_LIMITATIONS`

**Question (quoted from `docs/qa/PHASES.md:82`):**
"D2. A new verdict word PASS_WITH_LIMITATIONS: yes or no, and what it means."

### 5.1 Observed baseline

- `build_audit` keeps three validation verdicts: `ERROR` when a check errored, `FAIL` when there is a blocking issue or release `HOLD`, and `PASS` otherwise (`agent2/report.py:98-111`). A release decision of `PROCEED_WITH_LIMITATION` therefore still yields verdict `PASS` and exit 0; the CLI prints `PASS: no blocking issues.` and writes `metadata_clean.tsv` (`agent2/cli.py:1019-1026`).
- The additive task vocabulary already contains `PROCEED_WITH_LIMITATION` and the spec's five severity levels (`agent2/decisions.py:20-52`). The legacy verdict note says task decisions and release decision are separate code-owned fields (`agent2/decisions.py:1176-1180`).
- `audit.json` carries `verdict`, `validation_status`, `task_decisions`, `release_decision` and `release_approval` (`agent2/report.py:132-169`; `agent2/decisions.py:1198-1209`).

### 5.2 Affected rules and tasks

This is a vocabulary/presentation policy affecting every rule that maps to Warning and every task that can be `PROCEED_WITH_LIMITATION`, including the pending D1 and D4/D5 mappings. It also affects CLI output, `audit_report.md`, `audit.json` schema, exit-code documentation, and any downstream consumer that reads the verdict string. It does not change which checks run by itself.

### 5.3 Options

| Option | Meaning | Consequences |
|---|---|---|
| **D2-A — No new verdict word (RECOMMENDATION)** | Keep validation verdicts `PASS`, `FAIL`, `ERROR` about validation execution and blocking/hold outcome. `PASS` means "validation ran and no blocking/Hold condition was found"; it does **not** mean approved, limitation-free or analysis-ready. Task decisions (`PROCEED_WITH_LIMITATION`, `HOLD`, `PROCEED`) and `release_approval` carry the actionable meaning; the report/CLI lead with the task decisions and state any limitation and that release is not approved. | Preserves compatibility with existing consumers and the current test vocabulary. Requires changing presentation so a Warning-only `PASS` cannot be read as an unqualified clearance; no new schema enum. Does not by itself decide which faults are Warnings versus Holds — D1/D4/D5 still govern that. |
| **D2-B — Add `PASS_WITH_LIMITATIONS` as a top-level validation verdict** | Use it when there is no `HOLD`/`ERROR` and at least one Warning limitation: validation ran, affected tasks are `PROCEED_WITH_LIMITATION`, and the stated limitation must accompany the result; it is not a release approval. Critical/Major/unassessed remains `HOLD`/`FAIL`; no findings remains `PASS`. | Makes limitation visible in the verdict token. Breaks or complicates consumers/tests that accept only `PASS`/`FAIL`/`ERROR`; requires schema versioning, exit-code definition (likely 0, which can still be read as success), report changes, and careful wording that it is not approval. Could distract from per-task decisions when tasks differ. |
| **D2-C — Add `PASS_WITH_LIMITATIONS` only as a display label** | Machine-readable validation status stays `PASS`; human report/CLI displays `PASS_WITH_LIMITATIONS` when any task is `PROCEED_WITH_LIMITATION`. | Visible to humans, compatible JSON, but two names for one state can drift; requires golden-output checks to keep label and task decisions consistent. |
| **D2-D — Keep current behavior unchanged** | Warning-only runs remain plain `PASS`/`PASS: no blocking issues.` with no special presentation requirement. | Lowest change, but the existing wording can mislead readers into treating a limitation-bearing run or clean export as an unqualified clearance. |

### 5.4 Recommended severity and task decision (proposal only)

D2 does not itself assign a severity; it defines how Warning outcomes are displayed. **RECOMMENDATION:** choose **D2-A**. Recommended meaning to document: `PASS` = validation executed without a blocking or Hold condition; limitations, task decisions and approval remain separate; a task with a Warning is `PROCEED_WITH_LIMITATION`, not plain `PROCEED`. Recommended task decisions remain unchanged: Critical/Major/unassessed -> `HOLD`; Warning -> `PROCEED_WITH_LIMITATION`; Minor/Informational -> `PROCEED`. If the owner prefers a distinct human token, D2-C is the narrower alternative; D2-B is the broadest compatibility change.

### 5.5 Required evidence before implementation

- Owner decision on whether any new token is allowed in the machine-readable verdict enum.
- Inventory of downstream readers of `verdict`/exit code (not established in this proposal; treat as unknown until checked).
- Agreed report wording that states validation status, task decision(s), limitations and release-approval status without implying approval.
- If D2-B/C is chosen, a schema version change and an explicit mapping table for every combination of validation errors, task holds and limitations.

### 5.6 Tests to add

- Warning-only case under D2-A: assert validation verdict `PASS`, affected task `PROCEED_WITH_LIMITATION`, report/CLI visibly names the limitation and `NOT_APPROVED`, and no label reads as approval.
- Same case under D2-B/C (if chosen): assert exact new token/label only where expected, and verify `HOLD`/`FAIL` and `ERROR` paths do not emit it.
- Clean case: `PASS`/`PROCEED`, no limitation token.
- Hold case: `FAIL`/`HOLD`, no `PASS_WITH_LIMITATIONS`.
- Error case: `ERROR`/exit 2.
- Mutation check: break the mapping from Warning to `PROCEED_WITH_LIMITATION` or the presentation condition, show the test fail, restore from `.bak`, and compare SHA-256.

### 5.7 Human acknowledgement and approval

**Yes — owner approval is required** for any verdict vocabulary or schema change. A human reviewer still provides the separate release approval; no wording change makes `PASS_WITH_LIMITATIONS` an approval.

## 6. Decision D3 — `input_data_type=fastq` with a count matrix

**Question (quoted from `docs/qa/PHASES.md:83`):**
"D3. input_data_type=fastq with a count matrix: exit 2 with a clear message, or FAIL."

### 6.1 Observed baseline

- `INPUT_DATA_TYPES` includes `fastq`, and `validate_config` checks only membership in the allowed tuple; it does not reject `fastq` when the supplied input path is a count matrix (`agent2/config.py:15-26,101-158`).
- `check_data_input` returns early when `input_data_type == "fastq"` (`agent2/checks.py:1721-1722`). The CLI records `DATA-INPUT-001` as `NOT_PERFORMED` with the reason that FASTQ input is not applicable to count-matrix comparison in v1 (`agent2/cli.py:786-794`).
- For `fastq` input, `task_specs` does not add the count-profile mandatory groups such as integer/raw/library-size checks; the scratch probe with usable provenance produced exit 0, verdict `PASS`, release `PROCEED`, both tasks `PROCEED`, and `metadata_clean.tsv` written, while `DATA-INPUT-001`, `DATA-INT-001`, `DATA-RAW-001`, `DATA-LIBSIZE-001`, `DATA-SIZEFACTOR-001`, `DATA-DIST-001`, `DATA-MISS-001` and `DATA-TMM-001` were `NOT_PERFORMED` (`agent2/decisions.py:670-682`; `...\fastq_with_count_matrix\audit.json`).
- No FASTQ inventory or read validation runs in this code path; `A2-021` and `A2-022` are recorded `NOT_PERFORMED` (`agent2/cli.py:163-172`, error path, and normal completed runs include the same not-performed records). The count-matrix checks that do run operate on the supplied TSV, not on FASTQ files.

### 6.2 Affected rules, tasks and consequences

- **Rules:** `DATA-INPUT-001`, the count-profile checks gated off by input type (`DATA-INT-001`, `DATA-RAW-001`, `DATA-LIBSIZE-001`, `DATA-SIZEFACTOR-001`), `A2-021`/`A2-022` FASTQ/provenance checks, and prerequisite assessment for `differential_expression`.
- **Tasks:** primarily `differential_expression` (the declared FASTQ-to-analysis path cannot be assessed); `metadata_export` may still be independently valid if the metadata TSV itself passes, depending on the section 3 policy.
- **Scientific/operational consequence (INFERRED):** A count matrix declared as FASTQ is not a FASTQ dataset, and the validator has no FASTQ processing path. Reporting `PASS` tells the caller that a task proceeded while its declared input mode was never validated. It can also mislead a pipeline about which input artifacts exist, and it uses `NOT_PERFORMED` checks as if they were acceptable for the task. The existing Critical mapping for a blocking `DATA-INPUT-001` is already present (`docs/qa/SEVERITY_MAPPING.md:58`), while the current branch bypasses any finding.

### 6.3 Options

| Option | Behavior | Consequences |
|---|---|---|
| **D3-A — Exit 2 with a clear message** | Reject the combination as an invalid invocation/config-input-mode before running a validation verdict: no `PASS`, no `metadata_clean.tsv`; clear message that the count-matrix v1 CLI cannot consume FASTQ and that `input_data_type=fastq` requires a FASTQ-capable workflow/phase. Could write an error audit (`verdict=ERROR`) for traceability, subject to owner choice. | Fast fail; consistent with README's use of exit 2 for invalid configuration/read errors (`README.md:113-115`). Avoids inventing a scientific severity for a mode mismatch. Does not produce task decisions/Hold findings unless an error audit is written; must still guarantee no clean file and no stale file. |
| **D3-B — FAIL with Critical error and Hold (RECOMMENDATION)** | Emit a Critical `DATA-INPUT-001` (or owner-approved dedicated code; new rule IDs need owner approval) for the fastq/count-matrix combination, hold `differential_expression`, keep audit/report/task decisions, exit 1. If the metadata task is independently valid, section 3 decides whether a metadata candidate remains available; the overall run is still FAIL. | Preserves evidence and the owner ruling that Critical/Major -> `HOLD` -> `FAIL` (`docs/qa/QA_RULES.md:9-13`). Makes the task decision explicit and testable. Treats a mode mismatch as a validation finding rather than an invocation error; requires `task_specs`/check changes and tests. |
| **D3-C — Keep current behavior** | Exit 0/PASS/PROCEED with `DATA-INPUT-001` not performed. | Lowest code churn but leaves the observed silent clearance of an unassessed declared input mode. Not recommended. |

### 6.4 Recommended severity and task decision (proposal only)

**RECOMMENDATION:** **D3-B** — Critical error for the incompatible `input_data_type=fastq` + count-matrix combination, with `HOLD` for `differential_expression` and verdict `FAIL` (exit 1), leaving `metadata_export` to its own task checks under section 3. If the owner instead classifies this as an invalid CLI invocation rather than a finding, choose **D3-A** and require an explicit error record and cleanup; in either case the current `PASS` path should not remain. Under D3-A the task decision is "not reached/ERROR" rather than `PROCEED`; under D3-B it is `HOLD` for the declared analysis task. No new rule ID is proposed without owner approval; the existing `DATA-INPUT-001` Critical branch can carry the finding if the owner accepts its use.

### 6.5 Required evidence before implementation

- Owner choice between exit 2 and FAIL/Hold, including whether `fastq` is still an allowed v1 config value for any purpose (ties to D7/D8).
- Confirmation that no FASTQ inventory/read check exists in this phase (observed; `A2-021`/`A2-022` are not performed).
- Exact error/finding wording and whether metadata export may remain available on this run.
- Tests using a generated count-matrix fixture with complete provenance so the result is driven by the mode mismatch, not by missing metadata.

### 6.6 Tests to add

- Positive case: usable count matrix + usable metadata + `input_data_type=fastq` yields the owner-approved exit code; under D3-B expect `DATA-INPUT-001` with Critical error, `differential_expression` `HOLD`, verdict `FAIL`, no clean export for the held task; under D3-A expect exit 2, clear message, no `PASS`, no clean file.
- Clean control: `input_data_type=raw_counts` with matching count matrix remains unchanged and produces its expected decision.
- Stale-output case: pre-existing `metadata_clean.tsv` is removed or marked non-releasable on this failure path.
- Meta/input task case: verify whether metadata export remains independent and that any written candidate follows section 3's approval/staging rules.
- Mutation check: temporarily restore the early-return/`NOT_PERFORMED` path, show the new test fails, restore from `.bak` and compare SHA-256.

### 6.7 Human acknowledgement and approval

**Yes — owner approval is required** for D3 and for any new/changed rule code or config rejection policy. No acknowledgement may turn this combination into `PROCEED`; a human can correct the declared input type or supply the proper input mode and rerun. Any output still requires separate release approval.

<!-- APPEND -->
