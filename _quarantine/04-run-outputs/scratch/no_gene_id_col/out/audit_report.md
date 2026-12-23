# Metadata Audit Report

- Metadata: `scratch\no_gene_id_col\metadata.tsv`
- Metadata SHA-256: `dcc1a85f3dc5884491f934abfe52a327ddebdb231489192b510c42c6d927c359`
- Count matrix: `scratch\no_gene_id_col\counts.tsv`
- Count matrix SHA-256: `9442d35879b433449eaf8d7f0b2a22951634c900481609d13d0391f81319cfe8`
- Verdict: **FAIL**
- Blocking: 1 | Warnings: 0 | Review: 0 | Info: 4
- Checks: 24 performed, 23 passed, 15 not performed, 0 errors
- Ruleset: 1.2.0 | Tool: 0.1.0
- Generated: 2026-12-15T04:56:04Z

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

- **GENE_COLUMN** — Count matrix must have a 'gene_id' column.
  - *Status:* CONFIRMED | *Affected:* count matrix
  - *Expected:* a gene_id column on a genes-by-samples matrix
  - *Suggestion:* Export genes as rows with a 'gene_id' header.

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
- `A2-015` — Count matrix orientation is genes-by-samples — Count matrix is genes-by-samples.
- `A2-019` — Dataset dimensions are recorded — Informational note(s): SUMMARY.
- `A2-020` — Validator completes and produces a verdict — Validator completed and produced a verdict.

## Not performed

- `A2-021` — FASTQ inventory and R1/R2 pairing — No FASTQ files are supplied with the count-matrix v1 input; FASTQ inventory and R1/R2 pairing are deferred to Phase 3.
- `A2-022` — Repository metadata cross-check — No repository accession or network lookup is configured in this deterministic v1 run.
- `PROCESSING-001` — Processed input has a documented processing description — Skipped because the declared input is not processed; a processing description is not required.
- `A2-016` — Metadata and matrix sample IDs match exactly — Skipped because sample_id or gene_id is missing.
- `A2-017` — Count values are numeric and finite — Skipped because the gene_id column is missing.
- `DATA-INPUT-001` — Declared input type matches observed values and analysis — Skipped because the gene_id column is missing.
- `DATA-INT-001` — Raw counts are integer-valued — Skipped because the gene_id column is missing.
- `DATA-RAW-001` — Raw-count-like values are non-negative — Skipped because the gene_id column is missing.
- `DATA-LIBSIZE-001` — Library sizes are positive — Skipped because the gene_id column is missing.
- `DATA-SIZEFACTOR-001` — Size factors are estimable — Skipped because the gene_id column is missing.
- `DATA-DIST-001` — Processed per-sample distributions are consistent — Skipped because the gene_id column is missing.
- `DATA-MISS-001` — Missing expression values are reviewed for processed input — Skipped because the gene_id column is missing.
- `A2-018` — Gene IDs are unique — Skipped because the gene_id column is missing.
- `DATA-GENEID-001` — Gene ID version suffixes are consistent — Skipped because the gene_id column is missing.
- `DATA-TMM-001` — TMM normalization is applicable — Not performed in count-matrix v1: TMM is an edgeR-specific normalization diagnostic delegated to the analysis engine.

## Validation Provenance

- Validation date: 2026-12-15T04:56:04Z
- Rule-set version: 1.2.0
- Tool version: 0.1.0
- Environment: Python 3.13.12 | pandas 3.1.2 | pydantic 2.12.4
- Metadata SHA-256: `dcc1a85f3dc5884491f934abfe52a327ddebdb231489192b510c42c6d927c359`
- Count matrix SHA-256: `9442d35879b433449eaf8d7f0b2a22951634c900481609d13d0391f81319cfe8`
- Checks not performed: A2-021, A2-022, PROCESSING-001, A2-016, A2-017, DATA-INPUT-001, DATA-INT-001, DATA-RAW-001, DATA-LIBSIZE-001, DATA-SIZEFACTOR-001, DATA-DIST-001, DATA-MISS-001, A2-018, DATA-GENEID-001, DATA-TMM-001

---

This verdict was produced by deterministic checks. No LLM was involved in validating the data.
