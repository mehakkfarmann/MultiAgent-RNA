# Metadata Audit Report

- Metadata: `scratch\single_condition_level\metadata.tsv`
- Metadata SHA-256: `3c8334a187e66bcd40f40afab9c574c9ff00f0e0221ef621c838584b246898cf`
- Count matrix: `scratch\single_condition_level\counts.tsv`
- Count matrix SHA-256: `0301a32b977c7fbf44d0ca81f1bab8562ffd8b7a69b78b3eb6c2cbb1aeb21b70`
- Verdict: **FAIL**
- Blocking: 2 | Warnings: 1 | Review: 2 | Info: 1
- Checks: 31 performed, 26 passed, 10 not performed, 0 errors
- Ruleset: 1.2.0 | Tool: 0.1.0
- Generated: 2026-12-15T04:55:54Z

## Analysis Configuration

- Analysis type: deseq2
- Input data type: raw_counts
- Design type: paired
- Design variables: condition, batch
- Pairing variable: subject_id
- Processing description: none
- Outlier threshold: 3 MADs (proposed default: 3.0). Override with `outlier_mad`.

## Dataset Overview

- Metadata rows: 8
- Metadata fields: 11
- Matrix samples: 8
- Genes: 6

## Blocking — must fix before analysis

- **CONDITION_LEVELS** — Condition has 1 non-empty level(s): ['control'].
  - *Status:* CONFIRMED | *Affected:* condition
  - *Expected:* two or more levels and at least two samples per level
  - *Suggestion:* At least two condition levels are needed for a comparison.
- **BATCH_CONFOUNDING** — Condition is perfectly confounded with batch: every batch contains only one condition.
  - *Status:* CONFIRMED | *Affected:* batch
  - *Expected:* condition remains estimable after batch adjustment
  - *Suggestion:* No statistical model can separate batch from condition. Re-design the experiment or remove the affected comparison.

## Warnings — review

- **DESIGN-REP-004** — 4 subject-condition group(s) contain the same subject_id in more than one sample row: condition 'control' / subject 'D1' (2 rows); condition 'control' / subject 'D2' (2 rows); condition 'control' / subject 'D3' (2 rows); condition 'control' / subject 'D4' (2 rows). Per condition: 'control' 8 sample(s) / 4 unique subject(s).
  - *Status:* CONFIRMED | *Affected:* subject_id
  - *Expected:* each subject_id appears in at most one sample row per condition
  - *Suggestion:* Confirm whether these rows are technical replicates or a metadata error. Reused subjects within one condition are not independent biological units; do not remove rows automatically.

## Review

- **DATA-INPUT-001** — All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  - *Status:* UNVERIFIED | *Affected:* count matrix
  - *Expected:* raw unnormalized integer counts
  - *Suggestion:* Check that counts were not normalized, rounded, or transformed before DE analysis.
- **GENE_ID_VERSION** — 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
  - *Status:* UNVERIFIED | *Affected:* gene_id
  - *Expected:* Ensembl gene IDs are either all versioned or all unversioned
  - *Suggestion:* Confirm the version suffix matches the annotation used later, or strip the suffix from every ID consistently.

## Info

- **SUMMARY** — Metadata rows: 8; matrix samples: 8; genes: 6.
  - *Status:* CONFIRMED | *Affected:* dataset
  - *Expected:* metadata rows, matrix samples and genes are reported

## Passed checks

- `A2-001` — Input headers contain no duplicate columns — Metadata header has no duplicate columns.
- `A2-001` — Input headers contain no duplicate columns — Count-matrix header has no duplicate columns.
- `A2-002` — All required metadata columns are present — All required metadata columns are present.
- `META-INPUT-001` — Provenance fields are present when the input requires them — Provenance fields are complete when required.
- `A2-003` — Every metadata row satisfies the value contract — Every metadata row satisfies the value contract.
- `A2-004` — Sample IDs are unique — All sample IDs are unique.
- `A2-005` — Design values have no leading or trailing whitespace — No leading or trailing whitespace found.
- `META-NA-001` — Placeholder values are handled according to field role — No placeholder values found.
- `META-SEX-001` — A subject has one consistent sex value — Sex values are consistent within each subject.
- `A2-007` — Factor levels use one exact spelling — No case or spacing variants of factor levels found.
- `A2-008` — Recommended fields are present and filled — Recommended fields are present and filled.
- `A2-009` — Organism is within supported scope — Organism is within supported scope.
- `A2-010` — Library strandedness is resolved — Strandedness is resolved.
- `A2-012` — Each condition has biological replicates — Each condition has at least two biological replicates.
- `DESIGN-PAIR-002` — Pairing variable matches the declared design type — Pairing declaration is consistent with design_type.
- `A2-015` — Count matrix orientation is genes-by-samples — Count matrix is genes-by-samples.
- `A2-014` — Count matrix has a gene_id column — Count matrix has a gene_id column.
- `A2-016` — Metadata and matrix sample IDs match exactly — Metadata and matrix sample IDs match exactly.
- `A2-017` — Count values are numeric and finite — Count values are numeric and finite.
- `DATA-INT-001` — Raw counts are integer-valued — integer check completed.
- `DATA-RAW-001` — Raw-count-like values are non-negative — raw-count check completed.
- `DATA-LIBSIZE-001` — Library sizes are positive — library-size check completed.
- `DATA-SIZEFACTOR-001` — Size factors are estimable — size-factor check completed.
- `A2-018` — Gene IDs are unique — Gene IDs are unique.
- `A2-019` — Dataset dimensions are recorded — Informational note(s): SUMMARY.
- `A2-020` — Validator completes and produces a verdict — Validator completed and produced a verdict.

## Not performed

- `A2-021` — FASTQ inventory and R1/R2 pairing — No FASTQ files are supplied with the count-matrix v1 input; FASTQ inventory and R1/R2 pairing are deferred to Phase 3.
- `A2-022` — Repository metadata cross-check — No repository accession or network lookup is configured in this deterministic v1 run.
- `DESIGN-REP-001` — Condition group has only one independent unit — Skipped because no non-empty condition group was found.
- `DESIGN-REP-002` — Condition group has two independent units — Skipped because no non-empty condition group was found.
- `DESIGN-REP-003` — Condition group has three or more independent units — Skipped because no non-empty condition group was found.
- `DESIGN-PAIR-001` — Paired subjects have complete condition pairs — Skipped because fewer than two non-empty condition levels were found; there is no pair contrast.
- `PROCESSING-001` — Processed input has a documented processing description — Skipped because the declared input is not processed; a processing description is not required.
- `DATA-DIST-001` — Processed per-sample distributions are consistent — Skipped because the input is not processed; the per-sample MAD distribution check applies to processed input.
- `DATA-MISS-001` — Missing expression values are reviewed for processed input — Skipped because the input is not processed; missing-expression review applies to processed input.
- `DATA-TMM-001` — TMM normalization is applicable — Not performed in count-matrix v1: TMM is an edgeR-specific normalization diagnostic delegated to the analysis engine.

## Validation Provenance

- Validation date: 2026-12-15T04:55:54Z
- Rule-set version: 1.2.0
- Tool version: 0.1.0
- Environment: Python 3.13.12 | pandas 3.1.2 | pydantic 2.12.4
- Metadata SHA-256: `3c8334a187e66bcd40f40afab9c574c9ff00f0e0221ef621c838584b246898cf`
- Count matrix SHA-256: `0301a32b977c7fbf44d0ca81f1bab8562ffd8b7a69b78b3eb6c2cbb1aeb21b70`
- Checks not performed: A2-021, A2-022, DESIGN-REP-001, DESIGN-REP-002, DESIGN-REP-003, DESIGN-PAIR-001, PROCESSING-001, DATA-DIST-001, DATA-MISS-001, DATA-TMM-001

---

This verdict was produced by deterministic checks. No LLM was involved in validating the data.
