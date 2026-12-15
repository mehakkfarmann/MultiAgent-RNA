# Metadata Audit Report

- Metadata: `scratch\PROBE_limma_processed_raw_counts\metadata.tsv`
- Metadata SHA-256: `dcc1a85f3dc5884491f934abfe52a327ddebdb231489192b510c42c6d927c359`
- Count matrix: `scratch\PROBE_limma_processed_raw_counts\counts.tsv`
- Count matrix SHA-256: `0301a32b977c7fbf44d0ca81f1bab8562ffd8b7a69b78b3eb6c2cbb1aeb21b70`
- Verdict: **FAIL**
- Blocking: 1 | Warnings: 0 | Review: 2 | Info: 4
- Checks: 32 performed, 29 passed, 7 not performed, 0 errors
- Ruleset: 1.2.0 | Tool: 0.1.0
- Generated: 2026-12-15T04:56:11Z

## Analysis Configuration

- Analysis type: limma_processed
- Input data type: raw_counts
- Design type: paired
- Design variables: condition, batch
- Pairing variable: subject_id
- Processing description: test
- Outlier threshold: 3 MADs (proposed default: 3.0). Override with `outlier_mad`.

## Dataset Overview

- Metadata rows: 8
- Metadata fields: 11
- Matrix samples: 8
- Genes: 6

## Blocking — must fix before analysis

- **DATA-INPUT-001** — analysis_type is limma_processed, but input_data_type is raw_counts; limma_processed expects processed expression.
  - *Status:* CONFLICTING | *Affected:* count matrix
  - *Expected:* processed expression for limma_processed
  - *Suggestion:* Use limma_voom for raw/estimated counts or declare the processed data type actually supplied.

## Review

- **PROCESSING-001** — Processing description provided: test
  - *Status:* UNVERIFIED | *Affected:* analysis configuration
  - *Expected:* the description matches the observed processed values
  - *Suggestion:* Confirm this description matches the matrix scale and transformation. Processed input is never auto-approved.
- **GENE_ID_VERSION** — 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
  - *Status:* UNVERIFIED | *Affected:* gene_id
  - *Expected:* Ensembl gene IDs are either all versioned or all unversioned
  - *Suggestion:* Confirm the version suffix matches the annotation used later, or strip the suffix from every ID consistently.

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
- `A2-011` — Condition levels and group sizes support a comparison — Condition levels and group sizes are usable.
- `A2-012` — Each condition has biological replicates — Each condition has at least two biological replicates.
- `A2-013` — Batch is not confounded with condition — Informational note(s): BATCH_DESIGN.
- `DESIGN-PAIR-002` — Pairing variable matches the declared design type — Pairing declaration is consistent with design_type.
- `DESIGN-REP-003` — Condition group has three or more independent units — Informational note(s): DESIGN-REP-003, DESIGN-REP-003.
- `DESIGN-REP-004` — A subject appears in more than one sample row within a condition — Subject reuse was counted within each condition.
- `DESIGN-PAIR-001` — Paired subjects have complete condition pairs — Complete pairs were counted across condition levels.
- `A2-015` — Count matrix orientation is genes-by-samples — Count matrix is genes-by-samples.
- `A2-014` — Count matrix has a gene_id column — Count matrix has a gene_id column.
- `A2-016` — Metadata and matrix sample IDs match exactly — Metadata and matrix sample IDs match exactly.
- `A2-017` — Count values are numeric and finite — Count values are numeric and finite.
- `DATA-DIST-001` — Processed per-sample distributions are consistent — Per-sample medians were compared with the median of sample medians.
- `DATA-MISS-001` — Missing expression values are reviewed for processed input — Missing expression cells were counted for the processed matrix.
- `A2-018` — Gene IDs are unique — Gene IDs are unique.
- `A2-019` — Dataset dimensions are recorded — Informational note(s): SUMMARY.
- `A2-020` — Validator completes and produces a verdict — Validator completed and produced a verdict.

## Not performed

- `A2-021` — FASTQ inventory and R1/R2 pairing — No FASTQ files are supplied with the count-matrix v1 input; FASTQ inventory and R1/R2 pairing are deferred to Phase 3.
- `A2-022` — Repository metadata cross-check — No repository accession or network lookup is configured in this deterministic v1 run.
- `DATA-INT-001` — Raw counts are integer-valued — Not applicable: analysis_type is limma_processed; the integer check is skipped for processed input.
- `DATA-RAW-001` — Raw-count-like values are non-negative — Not applicable: analysis_type is limma_processed; the raw-count check is skipped for processed input.
- `DATA-LIBSIZE-001` — Library sizes are positive — Not applicable: analysis_type is limma_processed; the library-size check is skipped for processed input.
- `DATA-SIZEFACTOR-001` — Size factors are estimable — Not applicable: analysis_type is limma_processed; the size-factor check is skipped for processed input.
- `DATA-TMM-001` — TMM normalization is applicable — Not applicable: TMM normalization is not run for processed input; the values are already normalized or transformed.

## Validation Provenance

- Validation date: 2026-12-15T04:56:11Z
- Rule-set version: 1.2.0
- Tool version: 0.1.0
- Environment: Python 3.13.12 | pandas 3.1.2 | pydantic 2.12.4
- Metadata SHA-256: `dcc1a85f3dc5884491f934abfe52a327ddebdb231489192b510c42c6d927c359`
- Count matrix SHA-256: `0301a32b977c7fbf44d0ca81f1bab8562ffd8b7a69b78b3eb6c2cbb1aeb21b70`
- Checks not performed: A2-021, A2-022, DATA-INT-001, DATA-RAW-001, DATA-LIBSIZE-001, DATA-SIZEFACTOR-001, DATA-TMM-001

---

This verdict was produced by deterministic checks. No LLM was involved in validating the data.
