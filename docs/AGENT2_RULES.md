# Agent 2 — Rules Review Against the Bioinformatician Spec

- **Date:** 2026-12-12
- **Source:** "RNA-seq Metadata Validator Agent — Agent Definition and Operating Instructions" (user-provided).
- **Current implementation:** v0.1 deterministic core, count-matrix entry point, mandatory analysis config, paired-design and processed-expression profiles (Step 3A), 172 tests passing.

This document keeps the spec's do's and don'ts, checks the current validator against
them, and lists what should be added next.

---

## 1. Do's (must keep in the validator)

1. **Evidence first.** Every finding must be traceable to a rule, an observed value,
   and a source or check.
2. **Classify findings.** Confirmed issue / potential issue / missing information /
   unverified / no issue detected.
3. **Preserve the original.** Never overwrite a value silently. Any proposed
   correction needs original -> proposed -> reason -> user confirmation.
4. **Stage-specific blocking.** Missing condition labels can block differential
   expression but must not block raw FASTQ QC. Report readiness per stage.
5. **Distinguish the data hierarchy.** Biological sample is not extracted RNA, a
   library, a sequencing run, or a FASTQ file.
6. **Context-dependent requirements.** Required fields depend on study type
   (paired, time-course, dose-response, cell line, ...) and intended analysis.
7. **Use the evidence hierarchy.** Primary study evidence > repositories
   (BioSample/SRA/GEO/ENA) > community standards (MINSEQE, nf-core) >
   literature and tool documentation.
8. **Use uncertainty labels.** UNKNOWN, MISSING, AMBIGUOUS, CONFLICTING,
   UNVERIFIED and NOT APPLICABLE are different states.
9. **Ask only necessary questions.** Explain what is missing, why it matters,
   which stage is blocked, and what exact value is needed.
10. **Continue independent checks.** A blocked stage must not stop unrelated
    checks that remain valid.
11. **Record provenance.** Validation date, rule-set version, workflow version,
    input hashes, and checks not performed.
12. **Keep the verdict deterministic.** The LLM may only ask and explain; it
    never decides pass/fail.

## 2. Don'ts (must never)

1. Never infer or invent organism, strain, genotype, tissue, disease, treatment,
   sex, age, replicate identity, donor relationships, platform, library method,
   strandedness, file identity, reference version, design, or contrasts.
2. Never treat UNKNOWN as control or healthy.
3. Never replace missing values with zero or arbitrary values.
4. Never automatically remove samples because they look unusual.
5. Never claim that metadata alone proves sample identity or RNA quality.
6. Never guarantee statistical power or biological validity from sample count.
7. Never auto-correct scientific metadata without preserving the original value
   and documenting the change.
8. Never perform differential expression unless explicitly requested with the
   required data and analysis specifications.
9. Never present a suspected problem as a confirmed error.
10. Never claim a check was performed when files, records, or tools were
    unavailable.
11. Never treat a repository record or a pipeline example as proof that every
    study must contain the same fields.
12. Never silently choose one value when two authoritative sources disagree;
    report the conflict.

## 3. Compliance matrix

Status: DONE = covered; PARTIAL = some work exists; MISSING = not implemented;
DEFERRED = intentionally out of the current v1 scope.

| Spec area | Current state | Status |
|---|---|---|
| Role and scope | Gatekeeper before analysis; no DE performed | DONE |
| No hallucination | Never invents values; placeholders/blank required fields block | DONE (policy) |
| Uncertainty labels | Rule-level status labels and PASS/REVIEW/BLOCK severity | DONE |
| Structural validation | Headers, required columns, pydantic row types, duplicates, whitespace, placeholders | DONE |
| Units and dates | No unit or date validation | MISSING |
| Biological metadata | Organism allowlist only; no tissue, disease, genotype, treatment validation | PARTIAL |
| Experimental design | Condition levels, group sizes, batch confounding, complete-pair and independent-unit counts per condition | DONE |
| Design rank and formula | Not implemented | MISSING |
| Pairing and repeated measures | Mandatory `design_type`; complete-pair counting, incomplete-subject REVIEW, unpaired-with-pairing REVIEW; no automatic removal or conversion | DONE |
| Technical vs pseudo-replicates | Independent-unit count is separate from biological_replicate_id; no collapse plan | PARTIAL |
| Sample-to-file association | Metadata IDs vs matrix columns; transposed matrix detection | PARTIAL |
| FASTQ/R1-R2/SE-PE checks | Count-matrix input only; missing FASTQ provenance fields block | DEFERRED |
| Sample/library/run/file hierarchy | Only sample, subject, biological replicate and batch | MISSING |
| Evidence hierarchy and repository checks | No external lookup | MISSING |
| Verification procedures | File readability, structural checks, design basics, declared-input comparison | PARTIAL |
| Output format (10 sections) | Report, clean metadata, data dictionary; no readiness/clarification sections | PARTIAL |
| Severity vocabulary | Canonical BLOCK / WARNING / REVIEW / PASS plus legacy display groups | DONE |
| Stop conditions | Conditional provenance and input-type blocks; not yet per analysis stage | PARTIAL |
| Traceability | Rule IDs, statuses, input hashes, rule-set version, PASS and NOT_PERFORMED records | DONE |
| Context-dependent requirements | Mandatory analysis config; provenance fields depend on input type | DONE |
| Testing and evaluation | 172 tests pass, including exact-rule-set tests for Steps 2, 2.1 and 3A; golden datasets not yet used | PARTIAL |
| Project State / event log | Not integrated | MISSING |

## 4. Recheck findings

### Solid

- Deterministic verdict; no LLM in validation.
- No invention of values; missing required values and placeholders block.
- Strong structural and ID-consistency checks, including transposed-matrix
  detection and aggregated ID mismatches.
- Design checks: condition levels, group sizes, batch confounding, complete
  pairs, incomplete-subject review and independent-unit counts.
- Count sanity: numeric/finite values, integer raw counts, non-negative
  count-like values, positive library sizes and size-factor estimability.
- Processed input: documented processing, per-sample median MAD review,
  missing-expression review, and explicit `NOT_APPLICABLE` records for checks
  that do not apply.
- Reproducible report plus clean metadata only on approval.
- Mutation tests cover 14+ injected faults and robustness cases.

### Gaps and risks

1. **Conditional provenance is fixed; other fields are still global.** `genome`,
   `library_layout` and `strandedness` now block only for FASTQ input and are
   REVIEW for count-matrix input. `sample_id`, `condition`, `organism` and
   `biological_replicate_id` remain unconditional requirements.
2. **No full stage-specific readiness or stop conditions.** The provenance rule
   is conditional, but the report still has one global verdict rather than
   separate raw-QC, alignment, exploratory and DE readiness.
3. **Report does not follow the full 10-section format.** Configuration, dataset
   overview, validation summary, issue register and provenance exist; analysis
   readiness and researcher clarifications do not.
4. **Uncertainty vocabulary is recorded per issue** (`CONFIRMED`, `POTENTIAL`,
   `MISSING`, `UNKNOWN`, `AMBIGUOUS`, `CONFLICTING`, `UNVERIFIED`,
   `NOT_APPLICABLE`). Stage-specific interpretation is still missing.
5. **Check registry is complete for the current checks.** PASS and
   NOT_PERFORMED results are recorded in `audit.json`.
6. **Biological and hierarchy validation is still thin.** No library/run/file
   fields and no biological plausibility checks. Pairing completeness is now
   validated, but repeated measures beyond two-level pairing are not modeled.
7. **FASTQ and repository checks are deferred** (by design for v1) and are
   explicitly marked `NOT_PERFORMED`.
8. **Provenance and audit trail now exist.** Input hashes, rule-set/tool
   versions, date, environment, issues, checks and configuration are recorded.
9. **Severity mapping is retained.** Canonical BLOCK/WARNING/REVIEW/PASS and the
   original blocking/warning/info display groups coexist.

## 5. What can be added (prioritized)

### P0 — Reporting and traceability

Done in Steps 1-2:

- Rule registry with rule IDs, PASS counts and NOT_PERFORMED records.
- Uncertainty labels per issue.
- Provenance: date, tool and rule-set version, SHA-256 of inputs, checks not
  performed, resolved analysis configuration.
- Existing report headings preserved.

Still to do:

- Full 10-section report skeleton: structural, biological, sample/file, design,
  issue register, readiness, clarifications.
- Stage-specific readiness: raw QC / alignment / exploratory / DE.
- Researcher clarification questions derived from blocking issues.

### P1 — Deterministic scientific checks (5-7 sessions)

- Context profiles: conditional required fields by study type and intended analysis.
- Data types, units and dates (age, dose, time point, RIN, treatment duration).
- ~~Subject/donor pairing completeness~~ (done in Step 3A); repeated-measure
  structure beyond complete two-level pairs remains open.
- Technical vs biological vs pseudo-replicates, with a collapse plan.
- Design-matrix rank, proposed formula, empty factor combinations and interactions.
- Gene-ID version suffix, species/gene-ID match, reference genome/annotation consistency.
- Sex-gene check, PCA/correlation outliers, library-size sanity (count-matrix based).
- Controlled vocabularies for sex, organism, library layout and strandedness.

### P2 — Integrations (later phases)

- FASTQ/file association checks: existence, R1/R2 pairing, SE/PE consistency,
  checksums, read counts (Phase 3).
- Repository cross-checks (BioSample/SRA/GEO/ENA) with source and access date.
- Ontology checks for tissue, disease and cell type.
- JSON Schema export and MINSEQE profiles.
- Audit log / Project State integration.
- LLM clarification layer (last).

## 6. Recommended next step

Steps 1-2.1 delivered the audit artifact, rule registry, mandatory analysis
configuration, conditional provenance, role-based placeholder handling,
declared-input comparison and independent-unit checks. Step 3A adds mandatory
design type, complete-pair validation, processed-input profiling and explicit
not-applicable records. The next increment should finish the remaining P0
reporting work (stage-specific readiness and researcher clarification
questions), then move to P1 design-matrix rank/formula and content sanity. Keep
FASTQ, ontology, repository and LLM work for later phases.

## 7. Step 1 implementation note (2026-12-12)

The reporting and traceability scaffold is now in place, with no check logic
changed:

- `agent2/rules.py` holds the stable `RULES` registry (rule ID, title, default
  severity, expected condition).
- Every issue carries `rule_id`, canonical severity (`BLOCK` / `WARNING` /
  `REVIEW` / `PASS`), status label, affected, observed, expected and suggestion.
  The original group (`blocking` / `warning` / `info`) is retained for report
  compatibility.
- Every executed check records a result, including `PASS`; checks that cannot
  run are recorded as `NOT_PERFORMED`.
- `audit.json` is the source of truth and contains input SHA-256 hashes,
  rule-set/tool versions, date, Python/pandas/pydantic versions, issues, check
  results and not-performed checks. `audit_report.md` is rendered from it.
- Existing issue codes, display severities and exit codes are unchanged.
- Tests: 28 passing (25 existing + 3 audit-artifact contract tests).

## 8. Step 2 implementation note (2026-12-12)

Step 2 adds a mandatory analysis configuration and four rule families. No
existing detection logic was deleted except where a new rule explicitly replaces
it (see "Retired findings" below).

### 8.1 Mandatory configuration

The validator never guesses the analysis. All three values are required:

| Key | Allowed values |
|---|---|
| `analysis_type` | `deseq2`, `edger`, `limma_voom`, `limma_processed` |
| `input_data_type` | `raw_counts`, `estimated_counts`, `cpm`, `fpkm`, `tpm`, `log2_expression`, `vst_rlog`, `fastq` |
| `design_variables` | non-empty list of metadata column names |
| `pairing_variable` | optional metadata column name |

They can be supplied as CLI options (`--analysis-type`, `--input-data-type`,
`--design-variable NAME` repeated, `--pairing-variable NAME`) or in YAML via
`--config`. A missing mandatory value exits `2` with a clear error. There are no
defaults. The resolved configuration is written to `audit.json` under `config`
and shown in `audit_report.md`. Step 3A adds the mandatory keyword-only
`design_type`; see section 10.

### 8.2 New rules

| Rule | Behavior |
|---|---|
| `META-INPUT-001` | `genome`, `library_layout`, `strandedness`: BLOCK when `input_data_type=fastq` and missing; REVIEW provenance issue otherwise. |
| `META-NA-001` | Blank or placeholder values (`NA`, `n/a`, `none`, `null`, `nan`, `missing`): BLOCK in `sample_id`, `design_variables` and `pairing_variable`; REVIEW in every other column. A second REVIEW is emitted when missing values concentrate in one condition group. |
| `DATA-INPUT-001` | Compares the declared input type with observed values and the analysis: non-integer `raw_counts` = BLOCK/CONFLICTING; processed types with DESeq2/edgeR/limma-voom = BLOCK; processed types with `limma_processed` = REVIEW; `estimated_counts` with DESeq2 = REVIEW; integer `raw_counts` gets a REVIEW note because integers do not prove raw counts. |
| `DESIGN-REP-001` | One independent unit in a condition group = BLOCK. |
| `DESIGN-REP-002` | Two independent units = WARNING. |
| `DESIGN-REP-003` | Three or more independent units = PASS. |

Independent units are distinct `pairing_variable` values when pairing is
declared, otherwise distinct `biological_replicate_id` values. Technical
replicates do not increase the independent-unit count.

### 8.3 Retired findings

These codes are no longer emitted; their checks were replaced by the new rules:

- `PLACEHOLDER_VALUE` (formerly rule `A2-006`) -> `META-NA-001`.
- `NON_INTEGER_COUNTS` (formerly part of `A2-017`) -> `DATA-INPUT-001` for a
  declared `raw_counts` conflict. `A2-017` still reports `NON_NUMERIC_COUNTS`,
  `NEGATIVE_COUNTS` (count-like input only) and `MATRIX_EMPTY`.

`A2-006` is removed from the rule registry. The ruleset version is now `1.1.0`.

### 8.4 Existing tests whose expectations changed

Every change below is deliberate; no assertion was weakened silently.

| Test / case | Change | Why |
|---|---|---|
| `test_agent2.py::test_clean_example_is_approved` | Passes `AuditConfig`. | Configuration is mandatory. The verdict is `PASS` after the Step 2.1 rename. |
| `test_agent2.py::test_bad_example_is_blocked` | `INVALID_ROW` removed; `DATA-INPUT-001` added. | Blank `strandedness` is now REVIEW provenance for count input, not a row-schema block. Decimal counts now conflict with declared `raw_counts` under `DATA-INPUT-001`. |
| `test_mutations.py::m_drop_required_col` | Drops `condition`, not `genome`. Still expects `MISSING_COLUMNS`. | `genome` is conditional provenance now; `condition` remains an unconditional required column. This preserves the test's purpose. |
| `test_mutations.py::blank_condition` | Allowed side-effect blocking set adds `META-NA-001`. | A blank condition is both a schema failure (`INVALID_ROW`) and missing information in a declared design variable (`META-NA-001`). |
| `test_mutations.py::decimal_count` | Expected `NON_INTEGER_COUNTS` -> `DATA-INPUT-001`. | The declared-vs-observed conflict is now owned by `DATA-INPUT-001`. |
| `test_mutations.py::group_size_one` | Allowed side-effect blocking set adds `DESIGN-REP-001`. | The single-sample treated group is also a single independent unit. |
| `test_mutations.py::na_placeholder_batch` | Expected `PLACEHOLDER_VALUE` -> `META-NA-001`. | Placeholder severity is now field-role based; `batch` is declared as a design variable in the test config, so the finding blocks. |
| `test_mutations.py::test_empty_metadata_does_not_crash` | Passes `AuditConfig`. | Keeps the test focused on the empty metadata file instead of failing earlier for missing configuration. |
| `test_mutations.py::codes_by_severity` helper | Regex captures hyphenated codes. | `META-*`, `DATA-*` and `DESIGN-*` codes must be compared exactly. This strengthens the parser. |
| `test_audit_artifact.py` clean/blocked/error tests | Pass `AuditConfig`; ruleset expected `1.1.0`; blocked run expects `DATA-INPUT-001`. | Mandatory config, new ruleset version and the retired `NON_INTEGER_COUNTS` code. |
| `test_audit_artifact.py::test_clean_run_writes_canonical_audit_json` | Adds assertions on `audit["config"]`. | The resolved configuration must be traceable in the canonical artifact. |
| Other tests calling `run(...)` | Pass `AuditConfig`. | No behavior change; configuration is now an explicit input. |

New tests in `tests/test_step2_rules.py` assert the exact issue rule-ID set for
each new rule. `tests/test_config.py` covers missing configuration, YAML config,
CLI-style options and invalid values.

### 8.5 Current verification

- `python -m pytest -q` -> 52 passed.
- Clean example with the example YAML -> exit `0`, verdict `PASS`.
- Bad example with the same YAML -> exit `1`, five blocking findings:
  duplicate sample ID, batch confounding, two sample-ID mismatches and
  `DATA-INPUT-001`.
- Missing configuration -> exit `2`, `CHECK_ERROR`, clear message.

## 9. Step 2.1 regression fixes (2026-12-12)

Small reporting and deduplication fixes only. No new checks were added and no
check thresholds or scientific rules changed.

### 9.1 Changes

1. `audit_report.md` now groups issues by canonical severity:
   `## Blocking`, `## Warnings`, `## Review`, `## Info`. REVIEW findings
   (`META-NA-001` outside design columns, `DATA-INPUT-001` UNVERIFIED, etc.)
   render under `## Review`, not `## Info`.
2. `RECOMMENDED_EMPTY` is suppressed for any column already reported by
   `META-NA-001`. `RECOMMENDED_MISSING` is unchanged because a missing column
   cannot be reported by the per-column placeholder check.
3. Verdict words are now `PASS` / `FAIL` in CLI output, `audit_report.md` and
   `audit.json`. Exit codes remain `0` / `1` / `2`; `ERROR` still means the
   validator itself could not complete.
4. When `TRANSPOSED_MATRIX` or `GENE_COLUMN` fires, the `SUMMARY` issue says
   `matrix layout unrecognized` and does not report matrix rows as genes. The
   Dataset Overview shows `Matrix samples: unknown` and `Genes: unknown`.
5. The summary counts are canonical: `blocking` (BLOCK), `warnings` (WARNING),
   `reviews` (REVIEW), `info` (PASS informational findings), `checks_passed`,
   `not_performed` and `errors` (check outcomes).
6. The Markdown test helper `codes_by_severity` now parses `## Review` in
   addition to `## Blocking`, `## Warnings` and `## Info`.

### 9.2 Transposed-matrix contract

`A2-014`, `A2-016`, `A2-017`, `A2-018` and `DATA-INPUT-001` are recorded as
`NOT_PERFORMED` when `TRANSPOSED_MATRIX` is detected. They never get a `PASS`
record for that run. The only blocking issue is `TRANSPOSED_MATRIX` (rule
`A2-015`). Regression tests assert the exact blocking code set and the exact
per-rule check outcomes.

### 9.3 Existing tests whose expectations changed

| Test / case | Change | Why |
|---|---|---|
| `test_agent2.py::test_clean_example_is_approved` | Report assertion changed from `APPROVED` to the exact line `- Verdict: **PASS**`. | Verdict word rename; the new assertion is narrower than a substring search. |
| `test_audit_artifact.py::test_clean_run_writes_canonical_audit_json` | `audit["verdict"]` changed from `APPROVED` to `PASS`; added `summary["info"] == 4` and `summary["reviews"] == 1`. | Verdict rename and canonical Review/Info counts. |
| `test_audit_artifact.py::test_blocked_run_keeps_exit_code_and_issue_codes` | `audit["verdict"]` changed from `NEEDS FIX` to `FAIL`. | Verdict rename; exit code remains `1`. |
| `test_mutations.py::codes_by_severity` | Adds the `review` key and `## Review` heading. | The report now has a Review section; exact set comparisons must include it. |
| `test_mutations.py::test_transposed_matrix_is_one_blocking_issue` | Extended with exact check-outcome and summary assertions. | Requirement 5; the existing blocking-set assertion is preserved, not weakened. |
| `test_step2_rules.py::test_meta_na_001_blocks_blank_pairing_variable` | Expected rule set no longer includes `A2-008`. | `RECOMMENDED_EMPTY` is deliberately suppressed because `META-NA-001` already reports `subject_id`. |

New tests in `tests/test_step21_regressions.py` cover the Review heading and
ordering, the `RECOMMENDED_EMPTY` suppression, CLI/audit/report verdict words,
and the transposed/missing-`gene_id` summary and NOT_PERFORMED contract.

### 9.4 Current verification

- `python -m pytest -q` -> 52 passed at the end of Step 2.1.
- pydeseq2 run (`data/pydeseq2`, `data/pydeseq2/config.yaml`):
  blocking `0`, warning `0`, review `4`, info `4`, passed checks `22`,
  not performed `2`; verdict `PASS`.
- Transposed matrix: `FAIL`, one blocking issue `TRANSPOSED_MATRIX`, and the
  five layout-dependent checks are `NOT_PERFORMED`.

## 10. Step 3A — design type and processed data (2026-12-12)

Step 3A adds two independent capabilities: mandatory paired/unpaired design
validation and a processed-expression input profile. The ruleset version is
`1.2.0`; the tool version remains `0.1.0`.

### 10.1 Mandatory design type

| Key | Required | Behavior |
|---|---|---|
| `design_type` | yes | `unpaired` or `paired`; keyword-only `AuditConfig` field, CLI `--design-type`, YAML key. |
| `pairing_variable` | when paired | Subject/donor column. Paired without it exits `2` with a clear message. |
| `processing_description` | when processed | Free text. Absent = BLOCK; present = REVIEW. |
| `outlier_mad` | no | Positive number; proposed default `3.0`, shown in the report. |

`design_type` is keyword-only so an older positional `AuditConfig(...)` call
cannot silently place a value in the wrong field. Unpaired with a
`pairing_variable` is not an error: it produces one REVIEW (`DESIGN-PAIR-002`)
and leaves the design unchanged.

### 10.2 New and changed rules

| Rule | Outcome | Behavior |
|---|---|---|
| `DATA-INT-001` | BLOCK | `raw_counts` must be integer-valued. This check applies only to raw counts; `estimated_counts` may be fractional. Not run for processed input. |
| `DATA-RAW-001` | BLOCK | `raw_counts` and `estimated_counts` must be non-negative. Not run for processed input; negatives are valid for log/processed data. |
| `DATA-LIBSIZE-001` | BLOCK | Every count-like sample must have a positive total. Not run for processed input. |
| `DATA-SIZEFACTOR-001` | WARNING | At least one gene must be positive in every sample for median-of-ratios size factors. Not run for processed input. |
| `DATA-TMM-001` | NOT_PERFORMED | TMM diagnostics are not implemented in count-matrix v1; they are delegated to edgeR. Recorded explicitly for every input type. |
| `DATA-DIST-001` | REVIEW | Processed input only: flag sample medians more than `outlier_mad` MADs from the median of sample medians. Uses the unnormalized median absolute deviation of the sample medians. |
| `DATA-MISS-001` | REVIEW | Processed input only: count missing expression cells (blank/`NA`/`n/a`/`none`/`null`/`missing`). Literal `NaN` and `Inf` are blocking under `A2-017`, not accepted as missing. |
| `PROCESSING-001` | BLOCK / REVIEW | Processed input: absent `processing_description` = BLOCK; present = REVIEW with the text echoed in the issue and report. Never PASS. |
| `DESIGN-PAIR-001` | BLOCK / WARNING / REVIEW | Paired only: `0` or `1` complete pair = BLOCK, `2` = WARNING, `3+` = PASS check record. Any incomplete subject = one aggregated REVIEW with the count and up to 5 sorted examples. No subject is removed and the design is never converted to unpaired. |
| `DESIGN-PAIR-002` | REVIEW | `design_type=unpaired` with a `pairing_variable` = REVIEW. Paired declarations are recorded as a PASS check. |

`DESIGN-REP-001/002/003` now use complete-pair counts when
`design_type=paired`. A subject is complete only when it has every observed
non-empty condition level. Blank/placeholder subjects are excluded here because
`META-NA-001` owns those findings.

### 10.3 Processed-input profile

Processed input means `analysis_type=limma_processed` **or** one of
`input_data_type` = `cpm`, `fpkm`, `tpm`, `log2_expression`, `vst_rlog`.

For processed input, the following are recorded as
`NOT_PERFORMED` / `NOT_APPLICABLE` with a reason in `audit.json`; they are never
silently skipped and never recorded as PASS:

- `DATA-INT-001`
- `DATA-RAW-001`
- `DATA-LIBSIZE-001`
- `DATA-SIZEFACTOR-001`
- `DATA-TMM-001` (with a processed-specific reason)

Still executed for processed input:

- sample-ID checks and matrix/metadata matching (`A2-016`)
- numeric and finite checks (`A2-017`)
- gene-identifier checks (`A2-014`, `A2-018`)
- missing-expression REVIEW (`DATA-MISS-001`)
- replicate structure (`DESIGN-REP-001/002/003`)
- batch confounding (`A2-013`)
- pairing completeness (`DESIGN-PAIR-001`)
- per-sample distribution (`DATA-DIST-001`)
- processing description (`PROCESSING-001`)

Literal `NaN` is classified as non-finite (`NON_FINITE_COUNTS`) for processed
input. Other missing placeholders are allowed through `A2-017` and reported by
`DATA-MISS-001`, so the missing-value decision stays visible instead of being
filled or blocked as text.

`DATA-DIST-001` computes `median(sample_medians)` and
`MAD = median(|sample_median - center|)`. A sample is flagged when
`|sample_median - center| / MAD > outlier_mad`. If `MAD` is zero, any sample
median different from the center is flagged. The report prints the threshold as
`<value> MADs (proposed default: 3.0)`. The check reviews; it never removes a
sample.

### 10.4 Existing tests whose expectations changed

Every change is deliberate; no assertion was weakened silently.

| Test / case | Change | Why |
|---|---|---|
| All existing `AuditConfig(...)` constructions | Add `design_type`, usually `"paired"`. | The field is mandatory and keyword-only. Test fixtures keep their paired subject columns. |
| `test_agent2.py::test_bad_example_is_blocked` | Blocking code `DATA-INPUT-001` -> `NON_INTEGER_COUNTS`. | Integer ownership moved to `DATA-INT-001`; `DATA-INPUT-001` now covers declared-type/analysis conflicts. |
| `test_audit_artifact.py::test_clean_run_writes_canonical_audit_json` | Ruleset `1.1.0` -> `1.2.0`; config assertions add `design_type`, `processing_description`, `outlier_mad`; `not_performed` exact set grows to 6; summary `not_performed` `2` -> `6`. | New ruleset and config fields; `DATA-TMM-001`, `DATA-DIST-001`, `DATA-MISS-001` and `PROCESSING-001` are explicitly N/A for count input. |
| `test_audit_artifact.py::test_blocked_run_keeps_exit_code_and_issue_codes` | `DATA-INPUT-001` -> `NON_INTEGER_COUNTS`. | Same integer-ownership change as above. |
| `test_mutations.py::decimal_count` | Expected `DATA-INPUT-001` -> `NON_INTEGER_COUNTS`. | Decimal `raw_counts` is now owned by `DATA-INT-001`. |
| `test_mutations.py::group_size_one` | Allowed side-effect blocking set adds `DESIGN-PAIR-001`. | The mutation leaves one complete subject, so complete-pair BLOCK also fires in paired mode. |
| `test_step2_rules.py::test_meta_na_001_blocks_blank_pairing_variable` | Expected set adds `DESIGN-PAIR-001`. | Blanking `subject_id` leaves that subject with only one condition level. |
| `test_step2_rules.py::test_meta_na_001_uses_field_role` (`pairing_variable` case) | Expected set adds `DESIGN-PAIR-001`. | Same incomplete-subject review; the `design_variable` and non-critical cases are unchanged. |
| `test_step2_rules.py::test_design_rep_001_blocks_one_independent_unit` | Expected set removes `DESIGN-REP-003` and adds `DESIGN-PAIR-001`. | Paired `DESIGN-REP` now counts complete pairs; a group with fewer than two complete pairs cannot also PASS the independent-unit check. |
| `test_step2_rules.py::test_design_rep_002_warns_two_independent_units` | Fixture changed from `T1/T2` to shared `D1/D2`; expected set adds `DESIGN-PAIR-001`. | Without shared subjects the fixture had zero complete pairs and would block; the change preserves the test's purpose (two independent units -> WARNING). |
| `test_step2_rules.py::test_data_input_001_compares_declared_and_observed` | Parametrization adds expected rule/rule set. Decimal `raw_counts` expects `DATA-INT-001`; processed cases add `PROCESSING-001`; the decimal fixture value is `120.5`. | Integer ownership moved; processed input always gets `PROCESSING-001`; the larger decimal remains clearly non-integer. |
| `test_step21_regressions.py::LAYOUT_DEPENDENT_CHECKS` | Adds `DATA-INT-001`, `DATA-RAW-001`, `DATA-LIBSIZE-001`, `DATA-SIZEFACTOR-001`. | These new matrix checks must be `NOT_PERFORMED` on a transposed layout, never PASS. |
| `test_config.py::test_yaml_config_is_loaded_and_recorded` | Exact config dict adds `design_type`, `processing_description`, `outlier_mad`. | The resolved configuration is traceable in `audit.json`. |
| `test_config.py::test_invalid_analysis_type_exits_2` | Constructed config adds `design_type`. | Mandatory field; the test still targets an invalid `analysis_type`. |

New tests live in `tests/test_step3a_rules.py`. Each Step 3A rule has an
exact rule-ID-set test or a directly paired positive/negative case, including:

- mandatory `design_type`; paired without `pairing_variable` exits `2`
- unpaired with `pairing_variable` REVIEW
- `DESIGN-PAIR-001` `0`, `1`, `2`, `3+` complete pairs and incomplete subjects
- complete-pair `DESIGN-REP` counting
- `PROCESSING-001` absent/present and report echo
- processed `NOT_PERFORMED` records for all five skipped checks
- negative processed values and literal `NaN`/`Inf` blocking
- `DATA-DIST-001` MAD outlier, default label and override
- `DATA-MISS-001` missing-expression REVIEW
- one exact-rule-ID-set case for each data-profile rule

### 10.5 Current verification

- `python -m pytest -q` -> 74 passed.
- pydeseq2 run (`data/pydeseq2`, `data/pydeseq2/config.yaml`, output
  `reports/pydeseq2_step3a`): verdict `PASS`; blocking `0`, warning `0`,
  review `4`, info `4`, passed checks `27`, not performed `7`.
- Processed profile: the five count-like checks are recorded as
  `NOT_PERFORMED` with reasons; `PROCESSING-001` is BLOCK when the description
  is absent and REVIEW when it is present; no skipped check is reported as PASS.
- Transposed matrix: `FAIL`, one blocking issue `TRANSPOSED_MATRIX`; all
  layout-dependent checks are `NOT_PERFORMED`.

## 11. V13 Step 1a — R bridge and safe formula restriction (2026-12-28)

Ruleset version `1.3.0`; tool version remains `0.1.0`. This section implements
Step 1a only: Rscript discovery/verification, R and DESeq2 version recording,
and formula syntax restriction in R before evaluation. Rank, residual df,
contrast estimability and nested LRT are deliberately not implemented, so V13
remains `PARTIAL`.

### 11.1 New configuration fields

Both fields are optional and keyword-only on `AuditConfig`:

| Key | Behavior |
|---|---|
| `design_formula` | Right-hand-side-only formula string validated in R. When supplied, `DESIGN-MODEL-002` and `DESIGN-MODEL-003` are mandatory analysis prerequisites. For `deseq2` it is mandatory: when absent, R discovery is not run, `DESIGN-MODEL-003` is `NOT_PERFORMED` / `UNVERIFIED` with a reason telling the user to supply `design_formula` (the validator never guesses one), and only `differential_expression` is held. Other analysis types, including `limma_processed`, are unchanged. |
| `rscript_path` | Explicit Rscript executable. If absent, discovery tries `RSCRIPT`, then all `PATH` entries; no unverified executable is accepted. |

Existing `design_variables` column checks are unchanged and are never treated as
a formula. A formula config with a passing Step 1a check remains held for
`differential_expression` because `DESIGN-MODEL-003` records that the remaining
V13 model/rank/contrast/LRT checks were not performed. A `deseq2` config
without `design_formula` is held for `differential_expression` through the same
rule without running R discovery. Metadata export decisions stay independent
through `ANALYSIS_ONLY_RULES`.

### 11.2 New checks

| Rule | Outcome | Behavior |
|---|---|---|
| `DESIGN-MODEL-002` | PASS / BLOCK / NOT_PERFORMED | Discovers and verifies Rscript with `--version` and a fixed R helper smoke probe; records R version, platform and DESeq2 version; calls the fixed R helper for formula AST validation before any evaluation. The probe loads DESeq2 only through `requireNamespace("DESeq2", quietly = TRUE)`; a missing or unloadable package is recorded as `deseq2_available: false` / `deseq2_version: null` and reported as `NOT_PERFORMED` / `UNVERIFIED`. Formula validation does not reload DESeq2. The R helper timeout is 60 s with a measurement-based comment in `agent2/r_bridge.py`. Missing R/Rscript, missing or unloadable DESeq2 for `deseq2`, helper failure/timeout or unusable metadata reports `NOT_PERFORMED` / `UNVERIFIED` and holds only `differential_expression`. Unsafe syntax (`FORMULA_UNSAFE`), unknown columns (`FORMULA_UNKNOWN_COLUMN`), missing/placeholder values (`FORMULA_MISSING_VALUE`) and non-finite values (`FORMULA_NONFINITE_VALUE`) are blocking findings. |
| `DESIGN-MODEL-003` | NOT_PERFORMED | Records that V13 is not cleared because rank, residual degrees of freedom, contrast estimability and nested LRT are not implemented in Step 1a. For `deseq2` without `design_formula` it also records that the required formula was not supplied, asks the user to supply it without guessing, and is a mandatory analysis prerequisite that holds only `differential_expression`. |

The formula text and metadata values travel as hex-encoded request fields in a
temporary file, never interpolated into R source or a shell command. R parses
the formula and walks its AST before evaluation; allowed syntax is RHS-only
`~`, bare symbols matching metadata columns, `+`, `*`, `:`, `0`/`1`/`-1`
intercept constants. Function calls, `$`, `[[`, `[`, `@`, `::`, `:::`, `.`,
strings, assignments, braces, control flow, semicolons, arbitrary numeric
constants, response formulas and unknown symbols are rejected. There is no
Python formula parser and no Python/NumPy/SciPy/LAPACK model or rank fallback.

The DESeq2 availability probe loads the namespace with
`requireNamespace("DESeq2", quietly = TRUE)` rather than `find.package()`, so a
present-but-unloadable package is recorded as unavailable instead of being
mistaken for usable. Measured fresh-process `requireNamespace` load time on the
reference machine (R 4.5.3 / DESeq2 1.50.2) was 12.6-18.6 s plus ~1-2 s startup;
`R_TIMEOUT_SECONDS = 60.0` allows about 3x headroom and bounds a hung candidate.
Formula validation itself does not reload DESeq2. Actual DESeq2 fitting, rank,
residual df, contrasts and nested LRT belong to a later V13 step and remain
unimplemented here.

### 11.3 Existing tests whose expectations changed

| Test / case | Change | Why |
|---|---|---|
| `tests/test_config.py::test_yaml_config_is_loaded_and_recorded` | Exact config dict adds `design_formula: None`, `rscript_path: None`; clean `deseq2` run now exits 1. | New optional config fields are recorded in the audit; missing `design_formula` holds `differential_expression`. |
| `tests/test_config.py::test_cli_style_options_are_accepted` | Clean `deseq2` run exits 1. | Missing `design_formula` holds `differential_expression`. |
| `tests/test_audit_artifact.py::test_clean_run_writes_canonical_audit_json` | Ruleset `1.2.0` -> `1.3.0`; clean `deseq2` run exits 1 with verdict `FAIL`, `held_tasks == ["differential_expression"]`, `DESIGN-MODEL-003` in `not_performed` and `summary.not_performed == 7`. | New rules `DESIGN-MODEL-002`/`DESIGN-MODEL-003` are registered; missing formula holds only differential expression. |
| `tests/test_agent2.py::test_clean_example_is_approved`, `test_error_run_removes_stale_dictionary` | Clean runs exit 1, report `FAIL`, no `metadata_clean.tsv`; data dictionary behavior unchanged. | Missing formula holds `differential_expression`; release gate withholds metadata export. |
| `tests/test_mutations.py::test_clean_base_is_approved`, `test_extra_annotation_column_in_counts` | Clean cases exit 1 with no blocking/warning findings and no `metadata_clean.tsv`. | Same gap-1 hold; metadata validation remains clean. |
| `tests/test_mutations.py::test_stale_clean_file_removed` | Verifies stale `metadata_clean.tsv` is removed on a held clean run and on a later duplicate-sample run. | Clean `deseq2` no longer exports without `design_formula`. |
| `tests/test_release_decisions.py::test_clean_data_proceeds_with_only_informational_messages` | Now expects exit 1, verdict/validation `FAIL`, release `HOLD`, `held_tasks == ["differential_expression"]`, `metadata_export` `PROCEED`, export withheld. | Missing formula is now a held mandatory prerequisite; metadata export decision still independent. |
| `tests/test_release_decisions.py::test_analysis_warning_yields_limitation_not_hold` | Now expects exit 1/release `HOLD` with warning limitation reason preserved on the held analysis task and no export. | Missing formula holds analysis; Warning still recorded as Proceed-with-limitation reason. |
| `tests/test_release_decisions.py::test_metadata_warning_allows_limitation_for_both_tasks_and_export` | Now expects metadata task `PROCEED_WITH_LIMITATION`, analysis task `HOLD`, release `HOLD`, no export; finding task decisions mapped per task. | Metadata Warning limitation unchanged; missing formula adds analysis hold. |
| `tests/test_release_decisions.py::test_minor_issue_does_not_become_critical_blocker` | Now expects exit 1/release `HOLD`, metadata task `PROCEED`, analysis task `HOLD`, no export. | Minor issue still does not hold metadata export; missing formula holds analysis only. |
| `tests/test_release_decisions.py::test_audit_decisions_are_deterministic_except_generated_at` | Clean runs now expect exit 1. | Same missing-formula hold; audit/report determinism check unchanged. |
| `tests/test_g05_identity.py` clean cases (`test_clean_manifest_match_verifies_identity_and_passes`, `test_identity_manifest_path_and_sha256_are_recorded_in_audit`, `test_exact_numeric_equality_ignores_trailing_zero_without_rounding`, `test_reordered_gene_rows_match_manifest_in_both_files`, `test_intact_columns_moved_with_metadata_rows_match_manifest`, `test_cli_identity_manifest_option_clean_and_swapped`) | Now expect exit 1 / verdict `FAIL` while identity check remains `PASS`; clean release is `HOLD` with no `metadata_clean.tsv`. | Missing `design_formula` holds only differential expression; identity checks unchanged. |
| `tests/test_step21_regressions.py::test_review_findings_render_between_warnings_and_info`, `test_recommended_empty_is_not_duplicated_for_meta_na_columns` | Clean metadata cases exit 1. | Missing formula holds `differential_expression`; report/issue assertions unchanged. |
| `tests/test_step21_regressions.py::test_cli_and_artifacts_use_pass_and_fail` | PASS branch uses clean processed `limma_processed` input; FAIL branch also uses that config. | Clean `deseq2` without formula cannot exit 0; `limma_processed` behavior is unchanged and still exercises CLI PASS artifacts. |
| `tests/test_step2_rules.py::test_meta_input_001_is_conditional_on_fastq`, `test_meta_na_001_uses_field_role[non_critical_concentrated]`, `test_design_rep_002_warns_two_independent_units`, `test_design_rep_003_passes_three_or_more_units`, `test_design_rep_falls_back_to_biological_replicate_id` | Clean/review `deseq2` cases exit 1; rule/severity/status assertions unchanged. | Missing `design_formula` holds `differential_expression`. |
| `tests/test_step2_rules.py::test_data_input_001_compares_declared_and_observed` | `deseq2` rows previously expecting exit 0 (`estimated_counts`, `raw_counts` non-decimal) now expect exit 1; `limma_processed` rows unchanged. | Missing formula holds `deseq2`; rule/severity/status assertions unchanged. |
| `tests/test_step3a_rules.py::test_unpaired_with_pairing_variable_reviews`, `test_design_pair_001_two_complete_pairs_warns`, `test_design_pair_001_three_complete_pairs_passes`, `test_paired_design_rep_counts_only_complete_pairs`, `test_three_complete_pairs_review_two_incomplete_subjects`, `test_data_sizefactor_001_exact_rule_set`, `test_data_tmm_001_is_explicitly_not_performed` | `deseq2` cases exit 1; clean-export row-retention assertions become no-export plus `audit.dataset.metadata_rows`/review evidence assertions. | Missing formula holds `differential_expression` and withholds export; incomplete subjects are still reported. |
| `tests/test_t30_method_adapter.py::test_supported_analysis_type_clean_control_proceeds` | Now expects exit 1/release `HOLD`, `metadata_export` `PROCEED`, analysis `HOLD` with `DESIGN-MODEL-003` prerequisite, `DESIGN-MODEL-001` remains `PASS`, no export. | Adapter is supported, but missing `design_formula` holds analysis only. |

New tests live in `tests/test_v13_step1a_r_bridge.py`; fixtures are generated
by `scripts/generate_v13_step1a_fixtures.py` into `data/v13_step1a_fixtures/`.
Fault-present and clean cases are tested for each new check, plus
`test_deseq2_without_design_formula_is_not_performed_held_and_asks` and
`test_unloadable_deseq2_package_is_recorded_unavailable_and_held`. Mutation
checks are recorded in the task report.

## 12. V13 Step 2 — design matrix, rank and residual df in R (2026-12-29)

Step 2 builds the design matrix in R for runs that declare `design_formula`
and checks matrix dimensions, QR rank, residual degrees of freedom, sample
alignment and declared column types. Contrast estimability and nested LRT
remain unimplemented, and `DESIGN-MODEL-003` still records that V13 is not
cleared. Ruleset version remains `1.3.0` (`agent2/rules.py:12`); this step
does not bump it.

### 12.1 New configuration fields

| Key | Behavior |
|---|---|
| `column_types` | Optional mapping metadata column -> `factor` or `numeric` (`agent2/config.py:64`). Keys must be non-empty without whitespace and values one of `factor`/`numeric` (`agent2/config.py:250-267`). Declared types decide how R codes formula columns; the validator never guesses a type. |
| `--column-type COLUMN=TYPE` | Repeatable CLI pair writing the same mapping (`agent2/cli.py:2160`, parsed at `:2228-2243`); each pair must use `factor` or `numeric`. |

### 12.2 New rule and finding codes

`DESIGN-MODEL-004` "Design matrix dimensions, rank and residual degrees of
freedom match R" is BLOCK with handler `check_design_matrix_r`
(`agent2/rules.py:439-451`) and is mandatory whenever `design_formula` is
declared. Expected text: "metadata columns are typed explicitly, rows align
to the count-matrix sample order without dropping rows, model.matrix() uses
the declared formula, QR rank is not below the column count and residual df
is positive". Finding codes mapped to `DESIGN-MODEL-004`
(`agent2/rules.py:536-547`): `COLUMN_TYPE_UNDECLARED`,
`COLUMN_TYPE_UNKNOWN_COLUMN`, `DESIGN_NUMERIC_INVALID`,
`DESIGN_SAMPLE_MISMATCH`, `DESIGN_MATRIX_FAILED`,
`DESIGN_MATRIX_RANK_DEFICIENT`, `DESIGN_MATRIX_NO_RESIDUAL_DF`,
`DESIGN_MATRIX_RANK_UNSTABLE`. The rule is in `ANALYSIS_ONLY_RULES`
(`agent2/decisions.py:92`), so its findings hold only
`differential_expression` and metadata export stays independent.

### 12.3 R-side behavior

`agent2/r_helper.R` builds the model matrix from decoded columns with the
declared formula and runs `qr(design_matrix, LAPACK = FALSE, tol =
rank_tolerance)` with `rank_tolerance <- 1e-7` (`agent2/r_helper.R:973`,
`:979`); `DesignMatrixResult.rank_tolerance` defaults to `1e-7`
(`agent2/r_bridge.py:99`) and is parsed from the response (`:602-603`).
Rank is recomputed at `tol/10` and `tol*10` as a sensitivity probe; the
comment in `agent2/r_helper.R` states the factor-of-10 probe is an arbitrary
engineering default, not from a paper or R documentation, and needs review. A
rank change under the probe flags review only (`DESIGN_MATRIX_RANK_UNSTABLE`,
info, status `POTENTIAL`, `agent2/cli.py:1003-1023`) and never changes the
reported rank automatically. `residual_df <- n - rank`. The result records
coefficient names, sample order, factor levels, reference levels, symbol
types and declarations, `contrast_coding = "contr.treatment"`, scaling
"none; columns used as supplied, no centering or standardization" and
unitless design-matrix coding. Non-finite matrix entries are rejected before
rank is computed.

### 12.4 CLI decision flow

- `rank < p`: blocking `DESIGN_MATRIX_RANK_DEFICIENT` — the requested model
  effects are not jointly estimable (`agent2/cli.py:959-984`).
- `residual_df == 0`: blocking `DESIGN_MATRIX_NO_RESIDUAL_DF`
  (`agent2/cli.py:985-1002`).
- Helper failure, timeout or missing Rscript: `DESIGN-MODEL-004`
  `NOT_PERFORMED` / `UNVERIFIED` (`agent2/cli.py:836-843`, `:1110-1119`),
  never PASS.
- Matrix result rejected before construction: blocking finding plus
  `DESIGN-MODEL-004` "Design matrix rejected before construction"
  (`agent2/cli.py:1086-1109`).
- The audit `design_matrix` record (`agent2/cli.py:930-954`) carries
  `symbol_types`, `symbol_declarations`, `contrast_coding`, contrast fields,
  `rank_tolerance`, `unstable_rank`, `qr_method`, `scaling` and `units`.

### 12.5 Tests

`tests/test_v13_step2_design_matrix.py` (25 test functions) covers rule
registration and code mapping, the mandatory prerequisite for declared-formula
runs, `column_types` roundtrip and invalid values, dimensions and rank
matching R, undeclared numeric-looking columns held with a request to
declare, declared factor/numeric behavior, numeric invalid/missing/non-finite
values rejected before the matrix, rows following the count-matrix sample
order (an extra row is not dropped, a missing sample is rejected),
rank-deficient and zero-residual-df critical holds on
`differential_expression` only, the near-boundary rank flag and stable-rank
cases, the `design_matrix` audit record fields, `limma_processed` without
formula held and with formula built, PASS not clearing V13 (the remaining
reasons must mention contrast and LRT; the test also asserts the `V13` row
of `docs/qa/GAP_TABLE.md` stays `| PARTIAL |`, `:861-867`), and helper
failure/timeout and missing Rscript as `NOT_PERFORMED` holds. Fixtures are
generated by `scripts/generate_v13_step2_fixtures.py` into
`data/v13_step2_fixtures/`.

## 13. V13 Step 3a — explicit contrast declaration (2026-12-30)

Step 3a makes the contrast an explicit user declaration for `deseq2` runs
with `design_formula`: the factor `column`, the `numerator` (test group) and
the `denominator` (reference group). The validator never guesses direction
from alphabetical order or names such as control. There is no DESeq2 run and
no estimability check in this step; numeric and interaction contrasts remain
on hold. `DESIGN-MODEL-003` still records that V13 is not cleared. This is
V13 Step 3a (contrast), not the older "Step 3A — design type and processed
data" in section 10 above.

### 13.1 New configuration fields and CLI options

| Key | Behavior |
|---|---|
| `contrast` | Optional mapping with exactly the keys `column`, `numerator`, `denominator` (`agent2/config.py:67`). `_normalize_contrast` (`agent2/config.py:137-173`) rejects unknown or missing keys, empty strings and leading/trailing whitespace; the error text names the CLI `--contrast COLUMN=NUMERATOR/DENOMINATOR` (or `--contrast-column`, `--contrast-numerator`, `--contrast-denominator`) and the YAML form `contrast: {column, numerator, denominator}`. |
| Resolution order | Explicit parameter > file `contrast:` mapping > flat YAML keys `contrast_column`/`contrast_numerator`/`contrast_denominator`; partial flat keys are rejected (`agent2/config.py:344-385`). |
| CLI | `--contrast COLUMN=NUMERATOR/DENOMINATOR` or the three split flags (`agent2/cli.py:2169-2189`, `_parse_cli_contrast` `:2053-2059`); CLI overrides YAML; parse errors exit 2. |
| Audit | The contrast is recorded through `CONTRAST_KEYS` only when declared (`agent2/config.py:87-95`), so an audit without a contrast keeps its earlier shape. |

### 13.2 New rule and finding codes

`DESIGN-CONTRAST-001` "Declared contrast uses an observed factor column and
two distinct groups" is BLOCK with handler `check_contrast`
(`agent2/rules.py:453-466`) and is mandatory only for `deseq2` with a
formula. Expected text: the contrast column exists in metadata and
`design_formula`, is a categorical factor, numerator and denominator are
observed levels that differ, the denominator is used as the reference level
in the design matrix, and numeric and interaction contrasts remain on hold.
Finding codes mapped to `DESIGN-CONTRAST-001` (`agent2/rules.py:548-555`):
`CONTRAST_MISSING`, `CONTRAST_COLUMN_UNKNOWN`,
`CONTRAST_COLUMN_NOT_IN_FORMULA`, `CONTRAST_NUMERIC_UNSUPPORTED`,
`CONTRAST_INTERACTION_UNSUPPORTED`, `CONTRAST_NUMERATOR_EQUALS_DENOMINATOR`,
`CONTRAST_LEVEL_UNKNOWN`, and `CONTRAST_NO_INTERCEPT_UNSUPPORTED` (added
2027-01-01, see 13.5). The rule is in `ANALYSIS_ONLY_RULES`
(`agent2/decisions.py:93`).

### 13.3 CLI decision flow

- No contrast supplied: blocking `CONTRAST_MISSING` status `MISSING`
  (`agent2/cli.py:772-809`). The message lists the factor columns and
  observed levels in the declared formula via `_format_factor_columns`
  (`agent2/cli.py:182-187`; at most 5 columns and 5 levels each, offending
  items capped at 5 plus a count), asks the user to choose the factor column,
  numerator and denominator, and states the validator does not guess
  direction from alphabetical order or names such as control.
- Formula not usable: `DESIGN-CONTRAST-001` `NOT_PERFORMED` / `UNVERIFIED`
  with reasons keyed by formula state (`deseq2_unavailable`, `empty`,
  `rejected`, `helper_error`; `agent2/cli.py:744-771`, `:1121-1130`), never
  PASS.
- Invalid contrast: blocking with the matching `CONTRAST_*` code and a clear
  message (`agent2/cli.py:1147-1162`).
- Valid contrast: the denominator becomes the design-matrix reference level
  (R side `contrast_coding = "contr.treatment"`), and the contrast is
  recorded in the `design_matrix` audit record (`agent2/cli.py:930-954`).
  With three groups the reference level is the declared denominator, not the
  alphabetically first level.

### 13.4 Tests

`tests/test_v13_step3a_contrast.py` (19 test functions) covers
registration and code mapping, mandatory only for `deseq2` with a formula,
YAML mapping and flat keys loaded and recorded, no-contrast keeping the
earlier audit shape, CLI forms parsing to one mapping, CLI parse errors and
invalid YAML exiting 2, CLI overriding YAML, missing contrast held and
asking, invalid contrast held, the valid contrast using the denominator as
reference with an audit record, three groups, numeric and interaction
unsupported, `deseq2` unavailable / rejected formula / Rscript unavailable
as `NOT_PERFORMED`, and the factor-column preview capped at five with a
count. Fixtures are generated by
`scripts/generate_v13_step3a_contrast_fixtures.py` into
`data/v13_step3a_contrast_fixtures/`.

### 13.5 No-intercept formula hold for a declared contrast (2027-01-01)

A design formula written without an intercept (`~ 0 + condition` or
`~ -1 + condition`; `~ condition - 1` is rejected earlier as `FORMULA_UNSAFE`
because binary minus is outside the safe R AST subset of 1a) builds a design
matrix with no `(Intercept)` column, so the declared denominator has no
reference-level coefficient and the contrast cannot be evaluated as
specified. When a contrast is declared and the built matrix has no
`(Intercept)` column, the CLI holds `differential_expression` with blocking
code `CONTRAST_NO_INTERCEPT_UNSUPPORTED` (`agent2/cli.py:1189-1231`,
`agent2/rules.py:555`) instead of recording `DESIGN-CONTRAST-001` as PASS:
`DESIGN-CONTRAST-001` records `BLOCK` with that issue code. The check runs
after matrix construction and before the contrast PASS branch
(`agent2/cli.py:1232-1256`), so a no-intercept matrix whose recorded
reference levels would otherwise match can never produce a false PASS. The
message names the observed coefficient names (capped at 5 plus a count via
`_preview_list`, `agent2/cli.py:134-139`), tells the user to write the
formula without 0 or -1 so the intercept is kept, and states the validator
never changes the formula; the suggestion repeats the fix
(`agent2/cli.py:248-251`). The formula is never changed and no value in the
user's data is touched. `DESIGN-MODEL-004` still PASSes because the matrix
itself was built at full rank; the hold comes only from
`DESIGN-CONTRAST-001`. The rule stays in `ANALYSIS_ONLY_RULES`
(`agent2/decisions.py:93`), so `metadata_export` still proceeds. An
intercept formula (`~ condition`) with the same contrast still passes
`DESIGN-CONTRAST-001`. Severity mapping: row
`CONTRAST_NO_INTERCEPT_UNSUPPORTED` / `blocking` / Critical error
(`docs/qa/SEVERITY_MAPPING.md`; `agent2/decisions.py:524-533`). Tests:
`tests/test_v13_no_intercept_hold.py`, reusing
`data/v13_step3a_contrast_fixtures/two_groups` read-only; no new fixture
data was created.

## 14. DATA-SUMMARY-001 — summary rows in gene_id (2026-12-29)

Count matrices must contain gene features only. Aligner/quantifier summary
rows in `gene_id` are not gene features and hold `differential_expression`.

### 14.1 Rule and behavior

`DATA-SUMMARY-001` "Count matrix gene_id excludes summary rows" is BLOCK
with handler `check_summary_rows` (`agent2/rules.py:297-304`); finding code
`SUMMARY_ROW` maps to it (`agent2/rules.py:522`). `SUMMARY_ROW_NAMES`
(`agent2/checks.py:71-83`) lists `N_unmapped`, `N_multimapping`,
`N_noFeature`, `N_ambiguous` (featureCounts/HTSeq-style summaries) and
`__no_feature`, `__ambiguous`, `__too_low_aQual`, `__not_aligned`,
`__alignment_not_unique` (STAR-style summaries). `check_summary_rows`
(`agent2/checks.py:2287`) returns early when there is no `gene_id` column;
otherwise it collects the unique stripped `gene_id` values that are in the set
and records a blocking finding "N summary row(s) found in gene_id: {preview}.
These are not gene features; remove them from the count matrix before
differential expression." The suggestion says to remove the rows and rerun,
and that the validator never removes or changes rows automatically. The
preview is capped at 5 offending items (`SUMMARY_ROW_PREVIEW_LIMIT`,
`agent2/checks.py:86`) followed by "; ... and N more". The CLI wires the rule
with `performed=has_gene_id` and the reason "Skipped because the gene_id
column is missing." (`agent2/cli.py:1906-1915`), so a matrix without
`gene_id` reports the rule as not performed, never PASS. The rule is in
`ANALYSIS_ONLY_RULES` (`agent2/decisions.py:75`): the finding holds only
`differential_expression` and metadata export stays independent.

### 14.2 Tests

`tests/test_summary_rows.py` (4 test functions) covers each summary row name
held as its own finding (parametrized, `:102`), normal gene IDs not triggering
(`:152`), the preview showing at most five items while the input file is
preserved (`:175`), and the finding holding expression when prerequisites are
assessed (`:210`). Fixtures are built inline in the test module
(`tests/test_summary_rows.py:17-63`); no generator script is involved.

## 15. Mixed-type formula column hold (2026-12-29)

A formula column whose values look numeric, or that mixes numeric and
non-numeric values, must have a declared type before the design matrix is
built; the validator neither guesses nor silently treats such a column as
text groups.

### 15.1 Behavior

In `agent2/r_helper.R`, a formula column whose values all parse as numbers
but is not declared in `column_types` is rejected with `COLUMN_TYPE_UNDECLARED`
("Column '%s' in the design formula looks numeric (%d value(s) parse as
numbers) but is not declared in column_types; it was not guessed as factor or
numeric", `agent2/r_helper.R:863-877`). A column mixing numeric and
non-numeric values without a declaration is rejected with the same code
("Column '%s' in the design formula mixes numeric and non-numeric values (%d
non-numeric of %d value(s)) but is not declared in column_types; it was not
silently treated as text groups", `agent2/r_helper.R:895`), with per-item
evidence of the non-numeric rows. An all-text undeclared column keeps the
default factor behavior. A mixed column declared `factor` is allowed as
factor; declared `numeric` with non-numeric values is still rejected. A mixed
column that is not in the formula does not block the matrix.

### 15.2 Severity and suggestions

`COLUMN_TYPE_UNDECLARED` and `COLUMN_TYPE_UNKNOWN_COLUMN` are CRITICAL
("Spec 11.1 Critical: a formula column has numeric or mixed numeric/non-numeric
values but no declared factor/numeric type, so the model matrix coding is
ambiguous and the validator will not guess it.",
`agent2/decisions.py:399-415`) and map to `DESIGN-MODEL-004`
(`agent2/rules.py:536-547`). CLI suggestions (`agent2/cli.py:1048-1059`):
fix the value(s) or declare the column as factor or numeric in
`column_types` or with `--column-type COLUMN=TYPE`; the validator will not
guess or change data.

### 15.3 Tests

`tests/test_v13_mixed_type_formula_columns.py` (6 test functions) covers the
mixed undeclared column holding differential expression with evidence
(`:136`), the bridge reporting no matrix (`:215`), all-text undeclared keeping
default factor behavior (`:238`), declared factor mixed allowed (`:263`),
declared numeric mixed still rejected (`:292`), and a mixed column outside the
formula not blocking the matrix (`:327`). Fixtures (cases `mixed_dose`,
`text_group`) are generated by `scripts/generate_v13_mixed_type_fixtures.py`
into `data/v13_mixed_type_fixtures/`.

## 16. V13 Step 4a — optional reduced formula (2027-01-01)

Step 4a adds an optional `reduced_formula` declaration for `deseq2` runs
with a `design_formula`. The reduced formula goes through the same safe R
AST restriction as the design formula (section 11), is recorded in the
audit, and an invalid or unsafe reduced formula holds
`differential_expression`. Nesting, rank and nested-LRT checks are NOT
implemented in this step: no LRT is run, no nesting relation is checked, and
`DESIGN-MODEL-003` still records that V13 is not cleared. The validator
never guesses, derives or changes a formula.

### 16.1 New configuration fields and CLI options

| Key | Behavior |
|---|---|
| `reduced_formula` | Optional string (`agent2/config.py:65`). `validate_config` (`agent2/config.py:251-263`) rejects a non-string or blank value ("reduced_formula must be a non-empty string when supplied.") and a reduced formula without a design formula ("reduced_formula requires design_formula: supply both formulas or neither. The validator will not guess or derive a reduced formula from the design formula."). |
| Resolution order | Explicit parameter > YAML `reduced_formula:` key (`agent2/config.py:362-364`); CLI overrides YAML. |
| CLI | `--reduced-formula FORMULA` (`agent2/cli.py:2266`); passed through `run(..., reduced_formula=...)` (`agent2/cli.py:511`, `:566`, `:2376`). A prepared `AuditConfig` combined with config options (including `reduced_formula`) exits 2 with "Pass either a prepared AuditConfig or config options, not both." (`agent2/cli.py:533-553`). |
| Audit | Recorded only when declared: `audit["config"]["reduced_formula"]` (`agent2/config.py:102-103`, so an audit without it keeps its earlier shape) and `audit["design_matrix"]["reduced_formula"]` (null when undeclared; `agent2/cli.py:973`). |

### 16.2 New finding code and decision flow

`REDUCED_FORMULA_REJECTED` maps to `DESIGN-MODEL-002`
(`agent2/rules.py:540`); severity mapping row `blocking` / Critical error
(`agent2/decisions.py:399-410`; `docs/qa/SEVERITY_MAPPING.md:68`). The rule
stays in `ANALYSIS_ONLY_RULES`, so only `differential_expression` is held
and `metadata_export` proceeds independently. In the CLI (`agent2/cli.py:695-758`),
after the design formula validates OK:

- Reduced formula valid (`r_bridge.validate_formula` status `ok`): the
  `DESIGN-MODEL-002` observed text records that the reduced formula passed
  the R AST restriction and that nesting, rank and LRT checks are not
  implemented yet (`agent2/cli.py:704-710`).
- Reduced formula rejected: blocking `REDUCED_FORMULA_REJECTED` with the
  rejected formula, the exact R rejection message, and evidence carrying
  both formulas and the R rejection code (`agent2/cli.py:711-737`);
  `DESIGN-MODEL-002` records `BLOCK`. The suggestion says the validator does
  not guess, replace or change a formula.
- Reduced formula helper error (helper failed for the reduced formula only):
  `DESIGN-MODEL-002` `NOT_PERFORMED` / `UNVERIFIED` (`agent2/cli.py:738-752`),
  never PASS.
- A reduced formula without a design formula, or blank: `ConfigError` before
  evaluation, exit 2 (`agent2/config.py:251-263`).

### 16.3 Tests

`tests/test_v13_step4a_reduced_formula.py` (14 test functions) covers code
registration and severity mapping, a good reduced formula via CLI and via
YAML recorded unchanged with `DESIGN-MODEL-002` PASS and `DESIGN-MODEL-003`
still `NOT_PERFORMED`, CLI overriding YAML, an undeclared reduced formula
keeping the earlier audit shape, four bad formulas (function call, unknown
column, LHS formula, numeric constant other than 0/1) each held with
`REDUCED_FORMULA_REJECTED` and evidence, reduced-without-design and blank
values exiting 2 through `validate_config`, the prepared-config path, the
CLI path and YAML, and the prepared-config-plus-options conflict. Fixtures
reuse `data/v13_step3a_contrast_fixtures/two_groups` read-only; no new
fixture data was created. Nesting, rank and LRT behavior remains not
implemented and is not tested here.

## 17. V13 Step 4b — reduced design matrix and nested/rank audit keys (2027-01-01)

The fixed R helper builds the reduced design matrix from the same metadata
rows, in the same row order, with the same variable types and reference
levels as the full matrix, and never changes a formula
(`agent2/r_helper.R`; rank via `qr(..., LAPACK = FALSE, tol = 1e-7)`,
`rank_tolerance` at `agent2/r_helper.R:1093`, reduced-side QR at
`agent2/r_helper.R:1189,1198`). No DESeq2 fit is performed and no hold rule
fires in this step; `DESIGN-MODEL-003` stays `NOT_PERFORMED`.

### 17.1 Audit keys

The `design_matrix` block of `audit.json` records reduced keys whenever a
reduced formula was declared (gated on `reduced_status != "not_requested"`,
`agent2/cli.py:1037-1066`):

| Key | Meaning |
|---|---|
| `reduced_status` | `not_requested` / `ok` / `failed` (`agent2/r_bridge.py` contract) |
| `reduced_p` | column count of the reduced design matrix (required int when `ok`) |
| `reduced_rank` | QR rank of the reduced matrix (required int when `ok`) |
| `nested` | `rank(cbind(X_full, X_reduced)) == rank(X_full)` as true/false (required bool when `ok`) |
| `rank_difference` | `rank(full) − rank(reduced)`; may be 0 or negative — a recorded value, not an error |
| `reduced_coefficient_names` | column names of the reduced design matrix |
| `reduced_error_code` / `reduced_message` | on `failed`: `REDUCED_DESIGN_FAILED` and the R message |
| `nested_criterion` | text of the criterion: `rank(cbind(X_full, X_reduced)) == rank(X_full)` and `rank_difference = rank − rank_reduced` |

A rank-deficient reduced matrix does not fail the reduced side:
`reduced_status` stays `ok` with `reduced_rank < reduced_p` (this is the
input `REDUCED_RANK_DEFICIENT` checks in Step 4c). Reduced-side failures
produce `reduced_status = "failed"` plus `REDUCED_DESIGN_FAILED`; the
timeout path keeps the existing full-matrix `NOT_PERFORMED` behavior.
`r_bridge` treats missing or wrongly typed fields on the `ok` path as a
protocol error.

### 17.2 Tests

`tests/test_v13_step4b_nested_rank.py` (7 test functions): nested
comparison recorded (`:163`), not-nested recorded with `rank_difference`
`-1` (`:208`), same model recorded with difference 0 (`:248`), helper
reduced-failure path holds via unmet prerequisite (`:283`), helper timeout
path (`:342`), Step 4a validation-error path never sends the reduced
formula (`:380`), direct `r_bridge.build_design_matrix` returns the reduced
fields (`:425`). Fixtures reuse
`data/v13_step3a_contrast_fixtures/two_groups` read-only; no new fixture
data was created.

## 18. V13 Step 4c — hold rules for the reduced formula (2027-01-01)

Four blocking codes, each with its own code, all mapped to the new rule
`DESIGN-MODEL-005` "Reduced formula forms a valid nested likelihood-ratio
comparison" (`agent2/rules.py:453-467`; `CODE_TO_RULE` entries at
`agent2/rules.py:564-567`). The rule is in `ANALYSIS_ONLY_RULES`
(`agent2/decisions.py:93`), so its findings hold `differential_expression`
only. Severity mapping: `blocking` → `Critical error` with a "Spec 11"
reason (`agent2/decisions.py:545-585`; `docs/qa/SEVERITY_MAPPING.md`).

| Code | Fires when | Order |
|---|---|---|
| `REDUCED_NOT_NESTED` | `nested` is `False`: `rank(cbind(X_full, X_reduced)) < rank(X_full)` | first (`agent2/cli.py:1169`) |
| `REDUCED_SAME_MODEL` | `nested` is `True` and `rank_difference == 0` (`agent2/cli.py:1193-1196`) | second (`agent2/cli.py:1199`) |
| `REDUCED_RANK_DEFICIENT` | `reduced_rank < reduced_p` (`agent2/cli.py:1230`) | third |
| `REDUCED_NO_INTERCEPT_UNSUPPORTED` | `(Intercept)` not in `reduced_coefficient_names`; the reduced formula uses `0` or `-1` and version 1 does not support a no-intercept reduced model | fourth (`agent2/cli.py:1265`) |

The four are independent `if` statements; a single declaration can trigger
several codes, but the same-model check is gated on `nested is True`, so the
not-nested case (which can also have `rank_difference == 0`) fires only
`REDUCED_NOT_NESTED`. `DESIGN-MODEL-005` is recorded once per run
(`agent2/cli.py:1294`): PASS when no Step 4c finding fired, `BLOCK`
otherwise. The spec basis for the contract is section 8.2 of
`docs/spec/final_report.md` (nested via `rank(cbind(X_full, X_reduced)) ==
rank(X_full)`, positive full-minus-reduced rank difference, package
full-rank requirement for both fits).

Gating and unusable input:

- The block runs only when the full matrix status is `ok` and
  `reduced_status == "ok"` (`agent2/cli.py:1157`).
- `reduced_status = "failed"`: `DESIGN-MODEL-005` is absent from
  `audit.json` `checks` entirely — a check with no usable input never
  reports PASS. The hold comes from the unmet `DESIGN-MODEL-003`
  prerequisite.
- `DESIGN-MODEL-003` stays `NOT_PERFORMED` throughout; Step 4c adds no new
  `NOT_PERFORMED` entry.

Full-matrix rank deficiency is not a Step 4c code: it is already held by
the existing `DESIGN_MATRIX_RANK_DEFICIENT` under `DESIGN-MODEL-004`
(blocking, `Critical error`). Step 4c covers the reduced side only; when the
full side is rank deficient and the reduced side is clean,
`DESIGN-MODEL-005` passes and `DESIGN-MODEL-004` blocks.

The validator never changes, replaces, substitutes or derives a formula;
suggestions tell the user to re-declare a valid reduced formula or hold the
comparison.

### 18.1 Fixtures

`scripts/generate_v13_step4c_fixtures.py` →
`data/v13_step4c_hold_fixtures/rank_deficient_pair`: 6 samples (D1–D3 drug,
V1–V3 vehicle), `dose` varies 1–3, `score` is constant 7, both declared
numeric via `--column-type`. Full `~ condition + batch + dose` is p=4,
rank=4, residual df=2; reduced `~ condition + batch + score` is p=4,
rank=3 (`score` = 7 × intercept) → `REDUCED_RANK_DEFICIENT` only. Swapped:
full `~ condition + batch + score` is rank=3 →
`DESIGN_MATRIX_RANK_DEFICIENT`; reduced `~ condition` is clean and nested,
difference 1 → no Step 4c finding. `data/v13_step3a_contrast_fixtures/two_groups`
is reused read-only for the spec T26 cases.

### 18.2 Tests

`tests/test_v13_step4c_hold_rules.py` (8 test functions): T26 good nested
`~ batch + condition` vs `~ batch` passes `DESIGN-MODEL-005` (`:200`), T26
bad not-nested `~ condition` vs `~ batch` held with
`REDUCED_NOT_NESTED` (`:227`), same-model `~ condition + batch` vs
`~ batch + condition` held with `REDUCED_SAME_MODEL` (`:266`), reduced
rank-deficient matrix held with `REDUCED_RANK_DEFICIENT` (`:301`), full
rank-deficient held by `DESIGN-MODEL-004` and not by Step 4c (`:345`),
no-intercept reduced `~ 0 + condition` held with
`REDUCED_NO_INTERCEPT_UNSUPPORTED` (`:386`), static mapping of the four
codes to `DESIGN-MODEL-005` and `Critical error` (`:430`), reduced-failure
path records no `DESIGN-MODEL-005` check (`:457`). Mutation check: breaking
the same-model gate (`rank_difference == 0` → `== -1` at
`agent2/cli.py:1195`) makes
`test_same_model_reduced_formula_is_held` fail; restoring from the `.bak`
copy confirmed by SHA-256 makes it pass again. No old test was edited.

## 19. V13 Step 3b — contrast estimability (2027-01-02)

For a contrast accepted by `DESIGN-CONTRAST-001` (Step 3a), the fixed R
helper builds the contrast vector c from the design matrix columns and
checks it is estimable: `c'β` is estimable if and only if c lies in the row
space of X, that is `rank(rbind(X, c)) == rank(X)`, under the same QR
method and tolerance as Step 2 (`qr(..., LAPACK = FALSE, tol = 1e-7)`,
`rank_tolerance` at `agent2/r_helper.R:1105`; estimability block at
`agent2/r_helper.R:1232-1275`). The new rule is `DESIGN-CONTRAST-002`
"Declared contrast vector is estimable under the design matrix"
(`agent2/rules.py:484`), default severity BLOCK, check
`check_contrast_estimability`; `CODE_TO_RULE` maps
`CONTRAST_NOT_ESTIMABLE` to it (`agent2/rules.py:590`). The rule is in
`ANALYSIS_ONLY_RULES` (`agent2/decisions.py:95`), so findings hold
`differential_expression` only, and it is a mandatory group in the deseq2
task specs whenever a formula is declared
(`agent2/decisions.py:924`). `DESIGN-MODEL-003` stays `NOT_PERFORMED`.

If the design matrix has full column rank, every contrast vector c passes;
the check can only fail when X is rank-deficient and c is not in row(X).
c is built from the same sample-reordered metadata columns the design
matrix was built from: the indicator vector of the numerator level is
compared against each design matrix column (`design_matrix[, j]`,
`agent2/r_helper.R:1241` — column extraction, not linear `[[j]]` element
indexing); the first exact value match gives the reported coefficient name
(`make.names(paste0(column, numerator))`). If no column matches the
indicator vector, the estimability side fails with
`CONTRAST_ESTIMABILITY_VECTOR_NOT_FOUND` while the full design matrix
result is unaffected.

### 19.1 Audit keys

The `design_matrix` block of `audit.json` records estimability keys
whenever a contrast was actually sent for assessment (gated on
`estimability_status != "not_requested"`, `agent2/cli.py:1067-1097`):

| Key | Meaning |
|---|---|
| `estimability_status` | `not_requested` / `ok` / `failed` (`agent2/r_bridge.py` contract) |
| `estimable` | true/false when `ok`; JSON null on the failed path |
| `contrast_rank` | `rank(rbind(X, c))` when `ok`; JSON null on the failed path |
| `estimability_coefficient` | design matrix coefficient the vector was built for |
| `estimability_error_code` / `estimability_message` | on `failed`: `CONTRAST_ESTIMABILITY_VECTOR_NOT_FOUND` and the reason |
| `estimability_criterion` | text of the criterion: rank(rbind(X, c)) == rank(X) under qr(LAPACK=FALSE, tol=...) |

### 19.2 Hold behavior

`agent2/cli.py:1587-1722` records `DESIGN-CONTRAST-002` on every path of
the block:

- contrast accepted and estimable → check PASS (CONFIRMED) with the observed
  ranks and coefficient;
- contrast accepted and not estimable → blocking `CONTRAST_NOT_ESTIMABLE`
  issue (`Critical error` in the severity mapping,
  `agent2/decisions.py:546-555`) plus the check record;
  `differential_expression` is held;
- contrast accepted but the estimability computation failed →
  `NOT_PERFORMED` with status `UNVERIFIED` and the failure reason; the
  unassessed mandatory group still holds `differential_expression`;
- contrast not accepted (for example the no-intercept hold
  `CONTRAST_NO_INTERCEPT_UNSUPPORTED`) or not validated → `NOT_PERFORMED`
  with status `UNVERIFIED`; `DESIGN-CONTRAST-001` is the sole authority on
  acceptance. A check without a usable input never reports PASS.

The validator never changes the formula, the data or the contrast.

### 19.3 Fixtures

`scripts/generate_v13_step3b_estimability.py` →
`data/v13_step3b_estimability_fixtures/confounded_batch`: 6 samples
(D1–D3 drug, V1–V3 vehicle) with condition perfectly confounded with batch
(D1–D3 in batch2, V1–V3 in batch1), so `~ condition + batch` gives a 6×3
design with rank 2 and `c = (0, 1, 0)` for `conditiondrug` is not in
row(X): `rank(rbind(X, c)) = 3 > 2 = rank(X)`. The good case reuses
`data/v13_step3a_contrast_fixtures/two_groups` read-only (`~ condition +
batch` is p=3, rank=3, coefficient `conditiondrug`).

### 19.4 Tests

`tests/test_v13_step3b_estimability.py` (6 test functions): good case
estimable with `DESIGN-CONTRAST-002` PASS and `DESIGN-MODEL-003`
`NOT_PERFORMED` (`:213`), confounded case not estimable with exactly one
`CONTRAST_NOT_ESTIMABLE` issue held (`:249`), helper failure records
`NOT_PERFORMED`/`UNVERIFIED` and never PASS (`:314`), no-intercept contrast
not accepted skips estimability (`:366`), static code→rule→severity mapping
including the `SEVERITY_MAPPING_TABLE` row (`:399`), task specs make
estimability mandatory only for deseq2 with a formula (`:432`). Mutation
check: replacing `estimable <- contrast_rank == rank` with `estimable <-
TRUE` at `agent2/r_helper.R:1273` makes
`test_bad_case_confounded_contrast_is_not_estimable` fail (`assert True is
False` at `tests/test_v13_step3b_estimability.py:271`); restoring from the
`.bak` copy confirmed by SHA-256 makes it pass again. No old test was
edited.
