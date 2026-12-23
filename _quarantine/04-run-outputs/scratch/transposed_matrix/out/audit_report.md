# Metadata Audit Report

- Metadata: `scratch\transposed_matrix\metadata.tsv`
- Metadata SHA-256: `dcc1a85f3dc5884491f934abfe52a327ddebdb231489192b510c42c6d927c359`
- Count matrix: `scratch\transposed_matrix\counts.tsv`
- Count matrix SHA-256: `3dfcdd38435008e553ed4cd48b1dbb82ca303f7b1330733ccab7a1d7416b315c`
- Verdict: **FAIL**
- Blocking: 1 | Warnings: 0 | Review: 0 | Info: 4
- Checks: 23 performed, 22 passed, 16 not performed, 0 errors
- Ruleset: 1.2.0 | Tool: 0.1.0
- Generated: 2026-12-15T04:56:08Z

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
- Matrix samples: unknown
- Genes: unknown

## Blocking — must fix before analysis

- **TRANSPOSED_MATRIX** — Count matrix has no 'gene_id' column, and its first column matches 8 of 8 metadata sample IDs. It looks transposed (samples as rows).
  - *Status:* POTENTIAL | *Affected:* count matrix
  - *Expected:* genes as rows and samples as columns
  - *Suggestion:* Transpose the matrix so genes are rows and samples are columns, then add a 'gene_id' column.

## Info

- **BATCH_DESIGN** — Condition is crossed with batch: both conditions appear in every batch.
  - *Status:* CONFIRMED | *Affected:* batch
  - *Expected:* condition remains estimable after batch adjustment
  - *Suggestion:* A model such as ~ batch + condition is estimable; confirm with the rank check.
- **DESIGN-REP-003** — Condition 'control' has 4 independent units based on complete pairs in 'subject_id'.
  - *Status:* CONFIRMED | *Affected:* control
  - *Expected:* at least 3 independent units per condition group
- **DESIGN-REP-003** — Condition 'treated' has 4 independent units based on complete pairs in 'subject_id'.
  - *Status:* CONFIRMED | *Affected:* treated
  - *Expected:* at least 3 independent units per condition group
- **SUMMARY** — Metadata rows: 8; matrix layout unrecognized.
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
- `A2-011` — Condition levels and group sizes support a comparison — Condition levels and group sizes are usable.
- `A2-012` — Each condition has biological replicates — Each condition has at least two biological replicates.
- `A2-013` — Batch is not confounded with condition — Informational note(s): BATCH_DESIGN.
- `DESIGN-PAIR-002` — Pairing variable matches the declared design type — Pairing declaration is consistent with design_type.
- `DESIGN-REP-003` — Condition group has three or more independent units — Informational note(s): DESIGN-REP-003, DESIGN-REP-003.
- `DESIGN-REP-004` — A subject appears in more than one sample row within a condition — Subject reuse was counted within each condition.
- `DESIGN-PAIR-001` — Paired subjects have complete condition pairs — Complete pairs were counted across condition levels.
- `A2-019` — Dataset dimensions are recorded — Informational note(s): SUMMARY.
- `A2-020` — Validator completes and produces a verdict — Validator completed and produced a verdict.

## Not performed

- `A2-021` — FASTQ inventory and R1/R2 pairing — No FASTQ files are supplied with the count-matrix v1 input; FASTQ inventory and R1/R2 pairing are deferred to Phase 3.
- `A2-022` — Repository metadata cross-check — No repository accession or network lookup is configured in this deterministic v1 run.
- `PROCESSING-001` — Processed input has a documented processing description — Skipped because the declared input is not processed; a processing description is not required.
- `A2-014` — Count matrix has a gene_id column — Skipped because TRANSPOSED_MATRIX was detected; transpose first.
- `A2-016` — Metadata and matrix sample IDs match exactly — Skipped because the count matrix is transposed.
- `A2-017` — Count values are numeric and finite — Skipped because the count matrix is transposed.
- `A2-018` — Gene IDs are unique — Skipped because the count matrix is transposed.
- `DATA-INPUT-001` — Declared input type matches observed values and analysis — Skipped because the count matrix is transposed.
- `DATA-INT-001` — Raw counts are integer-valued — Skipped because the count matrix is transposed.
- `DATA-GENEID-001` — Gene ID version suffixes are consistent — Skipped because the count matrix is transposed.
- `DATA-RAW-001` — Raw-count-like values are non-negative — Skipped because the count matrix is transposed.
- `DATA-LIBSIZE-001` — Library sizes are positive — Skipped because the count matrix is transposed.
- `DATA-SIZEFACTOR-001` — Size factors are estimable — Skipped because the count matrix is transposed.
- `DATA-DIST-001` — Processed per-sample distributions are consistent — Skipped because the count matrix is transposed.
- `DATA-MISS-001` — Missing expression values are reviewed for processed input — Skipped because the count matrix is transposed.
- `DATA-TMM-001` — TMM normalization is applicable — Not performed in count-matrix v1: TMM is an edgeR-specific normalization diagnostic delegated to the analysis engine.

## Validation Provenance

- Validation date: 2026-12-15T04:56:08Z
- Rule-set version: 1.2.0
- Tool version: 0.1.0
- Environment: Python 3.13.12 | pandas 3.1.2 | pydantic 2.12.4
- Metadata SHA-256: `dcc1a85f3dc5884491f934abfe52a327ddebdb231489192b510c42c6d927c359`
- Count matrix SHA-256: `3dfcdd38435008e553ed4cd48b1dbb82ca303f7b1330733ccab7a1d7416b315c`
- Checks not performed: A2-021, A2-022, PROCESSING-001, A2-014, A2-016, A2-017, A2-018, DATA-INPUT-001, DATA-INT-001, DATA-GENEID-001, DATA-RAW-001, DATA-LIBSIZE-001, DATA-SIZEFACTOR-001, DATA-DIST-001, DATA-MISS-001, DATA-TMM-001

---

This verdict was produced by deterministic checks. No LLM was involved in validating the data.
