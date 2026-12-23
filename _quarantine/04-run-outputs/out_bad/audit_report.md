# Metadata Audit Report

- Metadata: `fx2\meta_bad.tsv`
- Metadata SHA-256: `2e30660584e4f8c4c57755b0ae1dbac8fea834c51af621a6dfbd0c09935c3774`
- Count matrix: `data\eval_base\airway\counts.tsv`
- Count matrix SHA-256: `407b9f8dfe619580b3b0bbaa0464aad7943e10deff4bae0e57c8a42f63ba5bb6`
- Verdict: **FAIL**
- Blocking: 2 | Warnings: 2 | Review: 1 | Info: 3
- Checks: 32 performed, 27 passed, 7 not performed, 0 errors
- Ruleset: 1.2.0 | Tool: 0.1.0
- Generated: 2026-12-16T07:58:55Z

## Analysis Configuration

- Analysis type: deseq2
- Input data type: raw_counts
- Design type: paired
- Design variables: condition
- Pairing variable: subject_id
- Processing description: none
- Outlier threshold: 3 MADs (proposed default: 3.0). Override with `outlier_mad`.

## Dataset Overview

- Metadata rows: 8
- Metadata fields: 10
- Matrix samples: 8
- Genes: 63677

## Blocking — must fix before analysis

- **DUPLICATE_SAMPLE_ID** — sample_id 'SRR1039508' appears 2 times.
  - *Status:* CONFIRMED | *Affected:* SRR1039508
  - *Expected:* each sample_id appears in exactly one row
  - *Suggestion:* Each sample must appear exactly once.
- **SAMPLE_MISSING_IN_METADATA** — Count-matrix column 'SRR1039509' has no matching metadata row.
  - *Status:* CONFIRMED | *Affected:* SRR1039509
  - *Expected:* identical sample-ID sets in metadata and count-matrix columns
  - *Suggestion:* Add this sample to the metadata or remove the column.

## Warnings — review

- **RECOMMENDED_MISSING** — Recommended column 'batch' is missing.
  - *Status:* CONFIRMED | *Affected:* batch
  - *Expected:* recommended fields are filled when the information is known
  - *Suggestion:* Add it if the information exists. Batch and subject/donor affect the design.
- **STRANDEDNESS_UNKNOWN** — Strandedness is 'unknown' for 8 sample(s).
  - *Status:* UNKNOWN | *Affected:* strandedness
  - *Expected:* known strandedness (forward, reverse or unstranded)
  - *Suggestion:* Acceptable for count-matrix input; resolve it before FASTQ alignment.

## Review

- **DATA-INPUT-001** — All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  - *Status:* UNVERIFIED | *Affected:* count matrix
  - *Expected:* raw unnormalized integer counts
  - *Suggestion:* Check that counts were not normalized, rounded, or transformed before DE analysis.

## Info

- **DESIGN-REP-003** — Condition 'control' has 4 independent units based on complete pairs in 'subject_id'.
  - *Status:* CONFIRMED | *Affected:* control
  - *Expected:* at least 3 independent units per condition group
- **DESIGN-REP-003** — Condition 'treated' has 4 independent units based on complete pairs in 'subject_id'.
  - *Status:* CONFIRMED | *Affected:* treated
  - *Expected:* at least 3 independent units per condition group
- **SUMMARY** — Metadata rows: 8; matrix samples: 8; genes: 63677.
  - *Status:* CONFIRMED | *Affected:* dataset
  - *Expected:* metadata rows, matrix samples and genes are reported

## Passed checks

- `A2-001` — Input headers contain no duplicate columns — Metadata header has no duplicate columns.
- `A2-001` — Input headers contain no duplicate columns — Count-matrix header has no duplicate columns.
- `A2-002` — All required metadata columns are present — All required metadata columns are present.
- `META-INPUT-001` — Provenance fields are present when the input requires them — Provenance fields are complete when required.
- `A2-003` — Every metadata row satisfies the value contract — Every metadata row satisfies the value contract.
- `A2-005` — Design values have no leading or trailing whitespace — No leading or trailing whitespace found.
- `META-NA-001` — Placeholder values are handled according to field role — No placeholder values found.
- `META-SEX-001` — A subject has one consistent sex value — Sex values are consistent within each subject.
- `A2-007` — Factor levels use one exact spelling — No case or spacing variants of factor levels found.
- `A2-009` — Organism is within supported scope — Organism is within supported scope.
- `A2-011` — Condition levels and group sizes support a comparison — Condition levels and group sizes are usable.
- `A2-012` — Each condition has biological replicates — Each condition has at least two biological replicates.
- `DESIGN-PAIR-002` — Pairing variable matches the declared design type — Pairing declaration is consistent with design_type.
- `DESIGN-REP-003` — Condition group has three or more independent units — Informational note(s): DESIGN-REP-003, DESIGN-REP-003.
- `DESIGN-REP-004` — A subject appears in more than one sample row within a condition — Subject reuse was counted within each condition.
- `DESIGN-PAIR-001` — Paired subjects have complete condition pairs — Complete pairs were counted across condition levels.
- `A2-015` — Count matrix orientation is genes-by-samples — Count matrix is genes-by-samples.
- `A2-014` — Count matrix has a gene_id column — Count matrix has a gene_id column.
- `A2-017` — Count values are numeric and finite — Count values are numeric and finite.
- `DATA-INT-001` — Raw counts are integer-valued — integer check completed.
- `DATA-RAW-001` — Raw-count-like values are non-negative — raw-count check completed.
- `DATA-LIBSIZE-001` — Library sizes are positive — library-size check completed.
- `DATA-SIZEFACTOR-001` — Size factors are estimable — size-factor check completed.
- `A2-018` — Gene IDs are unique — Gene IDs are unique.
- `DATA-GENEID-001` — Gene ID version suffixes are consistent — Gene ID version suffixes were counted.
- `A2-019` — Dataset dimensions are recorded — Informational note(s): SUMMARY.
- `A2-020` — Validator completes and produces a verdict — Validator completed and produced a verdict.

## Not performed

- `A2-021` — FASTQ inventory and R1/R2 pairing — No FASTQ files are supplied with the count-matrix v1 input; FASTQ inventory and R1/R2 pairing are deferred to Phase 3.
- `A2-022` — Repository metadata cross-check — No repository accession or network lookup is configured in this deterministic v1 run.
- `A2-013` — Batch is not confounded with condition — Skipped because batch or condition is missing.
- `PROCESSING-001` — Processed input has a documented processing description — Skipped because the declared input is not processed; a processing description is not required.
- `DATA-DIST-001` — Processed per-sample distributions are consistent — Skipped because the input is not processed; the per-sample MAD distribution check applies to processed input.
- `DATA-MISS-001` — Missing expression values are reviewed for processed input — Skipped because the input is not processed; missing-expression review applies to processed input.
- `DATA-TMM-001` — TMM normalization is applicable — Not performed in count-matrix v1: TMM is an edgeR-specific normalization diagnostic delegated to the analysis engine.

## Validation Provenance

- Validation date: 2026-12-16T07:58:55Z
- Rule-set version: 1.2.0
- Tool version: 0.1.0
- Environment: Python 3.13.12 | pandas 3.1.2 | pydantic 2.12.4
- Metadata SHA-256: `2e30660584e4f8c4c57755b0ae1dbac8fea834c51af621a6dfbd0c09935c3774`
- Count matrix SHA-256: `407b9f8dfe619580b3b0bbaa0464aad7943e10deff4bae0e57c8a42f63ba5bb6`
- Checks not performed: A2-021, A2-022, A2-013, PROCESSING-001, DATA-DIST-001, DATA-MISS-001, DATA-TMM-001

---

This verdict was produced by deterministic checks. No LLM was involved in validating the data.
