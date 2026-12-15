# Metadata Audit Report

- Metadata: `data\tcga_coad\metadata_pass2.tsv`
- Metadata SHA-256: `91293b205b551c4e321dec4cbc18a41c37c77477aff6bc4def8d2329c762506a`
- Count matrix: `data\tcga_coad\counts.tsv`
- Count matrix SHA-256: `70c8c51eede4ecbae9e62d7bcde518afd2efcd7d2f24c1fdb2ee770267557195`
- Verdict: **PASS**
- Blocking: 0 | Warnings: 2 | Review: 13 | Info: 3
- Checks: 30 performed, 23 passed, 7 not performed
- Ruleset: 1.2.0 | Tool: 0.1.0
- Generated: 2026-12-14T04:39:16Z

## Analysis Configuration

- Analysis type: limma_processed
- Input data type: log2_expression
- Design type: paired
- Design variables: condition
- Pairing variable: subject_id
- Processing description: Log-scale expression table from TCGA-COAD; exact transformation not yet confirmed
- Outlier threshold: 3 MADs (proposed default: 3.0). Override with `outlier_mad`.

## Dataset Overview

- Metadata rows: 523
- Metadata fields: 19
- Matrix samples: 523
- Genes: 5

## Warnings — review

- **STRANDEDNESS_UNKNOWN** — Strandedness is 'unknown' for 523 sample(s).
  - *Status:* UNKNOWN | *Affected:* strandedness
  - *Expected:* known strandedness (forward, reverse or unstranded)
  - *Suggestion:* Acceptable for count-matrix input; resolve it before FASTQ alignment.
- **DESIGN-REP-004** — 14 subject-condition group(s) contain the same subject_id in more than one sample row: condition 'Tumor' / subject 'TCGA-A6-2672' (2 rows); condition 'Tumor' / subject 'TCGA-A6-2674' (3 rows); condition 'Tumor' / subject 'TCGA-A6-2677' (3 rows); condition 'Tumor' / subject 'TCGA-A6-2684' (3 rows); condition 'Tumor' / subject 'TCGA-A6-3809' (3 rows); and 9 more. Per condition: 'Normal' 41 sample(s) / 41 unique subject(s); 'Tumor' 482 sample(s) / 458 unique subject(s).
  - *Status:* CONFIRMED | *Affected:* subject_id
  - *Expected:* each subject_id appears in at most one sample row per condition
  - *Suggestion:* Confirm whether these rows are technical replicates or a metadata error. Reused subjects within one condition are not independent biological units; do not remove rows automatically.

## Review

- **META-NA-001** — Column 'batch' contains missing/placeholder value(s) ['<blank>'] in 523 row(s).
  - *Status:* MISSING | *Affected:* batch
  - *Expected:* a real value, never a blank or NA/none/null
  - *Suggestion:* Replace the placeholder or blank with the real value. Never infer a missing value.
- **META-NA-001** — Column 'sex' contains missing/placeholder value(s) ['<blank>'] in 523 row(s).
  - *Status:* MISSING | *Affected:* sex
  - *Expected:* a real value, never a blank or NA/none/null
  - *Suggestion:* Replace the placeholder or blank with the real value. Never infer a missing value.
- **META-NA-001** — Column 'OS.time' contains missing/placeholder value(s) ['NA'] in 523 row(s).
  - *Status:* MISSING | *Affected:* OS.time
  - *Expected:* a real value, never a blank or NA/none/null
  - *Suggestion:* Replace the placeholder or blank with the real value. Never infer a missing value.
- **META-NA-001** — Column 'OS' contains missing/placeholder value(s) ['NA'] in 523 row(s).
  - *Status:* MISSING | *Affected:* OS
  - *Expected:* a real value, never a blank or NA/none/null
  - *Suggestion:* Replace the placeholder or blank with the real value. Never infer a missing value.
- **META-NA-001** — Column 'OS.time.years' contains missing/placeholder value(s) ['NA'] in 523 row(s).
  - *Status:* MISSING | *Affected:* OS.time.years
  - *Expected:* a real value, never a blank or NA/none/null
  - *Suggestion:* Replace the placeholder or blank with the real value. Never infer a missing value.
- **META-NA-001** — Column 'vital_status' contains missing/placeholder value(s) ['NA'] in 523 row(s).
  - *Status:* MISSING | *Affected:* vital_status
  - *Expected:* a real value, never a blank or NA/none/null
  - *Suggestion:* Replace the placeholder or blank with the real value. Never infer a missing value.
- **META-NA-001** — Column 'age_at_diagnosis' contains missing/placeholder value(s) ['NA'] in 523 row(s).
  - *Status:* MISSING | *Affected:* age_at_diagnosis
  - *Expected:* a real value, never a blank or NA/none/null
  - *Suggestion:* Replace the placeholder or blank with the real value. Never infer a missing value.
- **META-NA-001** — Column 'gender' contains missing/placeholder value(s) ['NA'] in 523 row(s).
  - *Status:* MISSING | *Affected:* gender
  - *Expected:* a real value, never a blank or NA/none/null
  - *Suggestion:* Replace the placeholder or blank with the real value. Never infer a missing value.
- **META-NA-001** — Column 'tumor_stage' contains missing/placeholder value(s) ['NA'] in 523 row(s).
  - *Status:* MISSING | *Affected:* tumor_stage
  - *Expected:* a real value, never a blank or NA/none/null
  - *Suggestion:* Replace the placeholder or blank with the real value. Never infer a missing value.
- **DESIGN-PAIR-001** — 417 paired subject(s) are incomplete across condition levels ['Normal', 'Tumor']; examples (sorted): ['TCGA-3L-AA1B', 'TCGA-4N-A93T', 'TCGA-4T-AA8H', 'TCGA-5M-AAT4', 'TCGA-5M-AAT5'].
  - *Status:* CONFIRMED | *Affected:* subject_id
  - *Expected:* every paired subject has all contrast condition levels
  - *Suggestion:* Do not remove subjects or convert the design to unpaired. Confirm whether the missing sample exists or whether the metadata is wrong.
- **PROCESSING-001** — Processing description provided: Log-scale expression table from TCGA-COAD; exact transformation not yet confirmed
  - *Status:* UNVERIFIED | *Affected:* analysis configuration
  - *Expected:* the description matches the observed processed values
  - *Suggestion:* Confirm this description matches the matrix scale and transformation. Processed input is never auto-approved.
- **DATA-INPUT-001** — input_data_type is log2_expression with limma_processed; confirm the pre-processing and scale before modeling.
  - *Status:* POTENTIAL | *Affected:* count matrix
  - *Expected:* processed input used with a documented limma workflow
  - *Suggestion:* Document the normalization/transformation and verify the design matrix is appropriate for processed values.
- **DATA-DIST-001** — 22 sample median(s) are more than 3 MADs from the median of sample medians: ['TCGA-5M-AAT6-01A-11R-A41B-07', 'TCGA-A6-2674-01A-02R-0821-07', 'TCGA-A6-2679-01A-02R-1410-07', 'TCGA-A6-5659-01B-04R-A277-07', 'TCGA-A6-6142-01A-11R-1774-07'].
  - *Status:* POTENTIAL | *Affected:* count matrix
  - *Expected:* sample medians within 3 MADs of the median of sample medians
  - *Suggestion:* Inspect these samples. Do not remove them automatically; confirm the processing and sample identity first.

## Info

- **DESIGN-REP-003** — Condition 'Tumor' has 41 independent units based on complete pairs in 'subject_id'.
  - *Status:* CONFIRMED | *Affected:* Tumor
  - *Expected:* at least 3 independent units per condition group
- **DESIGN-REP-003** — Condition 'Normal' has 41 independent units based on complete pairs in 'subject_id'.
  - *Status:* CONFIRMED | *Affected:* Normal
  - *Expected:* at least 3 independent units per condition group
- **SUMMARY** — Metadata rows: 523; matrix samples: 523; genes: 5.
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
- `A2-007` — Factor levels use one exact spelling — No case or spacing variants of factor levels found.
- `A2-008` — Recommended fields are present and filled — Recommended fields are present and filled.
- `A2-009` — Organism is within supported scope — Organism is within supported scope.
- `A2-011` — Condition levels and group sizes support a comparison — Condition levels and group sizes are usable.
- `A2-012` — Each condition has biological replicates — Each condition has at least two biological replicates.
- `A2-013` — Batch is not confounded with condition — Batch is not confounded with condition.
- `DESIGN-PAIR-002` — Pairing variable matches the declared design type — Pairing declaration is consistent with design_type.
- `DESIGN-REP-003` — Condition group has three or more independent units — Informational note(s): DESIGN-REP-003, DESIGN-REP-003.
- `A2-015` — Count matrix orientation is genes-by-samples — Count matrix is genes-by-samples.
- `A2-014` — Count matrix has a gene_id column — Count matrix has a gene_id column.
- `A2-016` — Metadata and matrix sample IDs match exactly — Metadata and matrix sample IDs match exactly.
- `A2-017` — Count values are numeric and finite — Count values are numeric and finite.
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

- Validation date: 2026-12-14T04:39:16Z
- Rule-set version: 1.2.0
- Tool version: 0.1.0
- Environment: Python 3.13.12 | pandas 3.1.2 | pydantic 2.12.4
- Metadata SHA-256: `91293b205b551c4e321dec4cbc18a41c37c77477aff6bc4def8d2329c762506a`
- Count matrix SHA-256: `70c8c51eede4ecbae9e62d7bcde518afd2efcd7d2f24c1fdb2ee770267557195`
- Checks not performed: A2-021, A2-022, DATA-INT-001, DATA-RAW-001, DATA-LIBSIZE-001, DATA-SIZEFACTOR-001, DATA-TMM-001

---

This verdict was produced by deterministic checks. No LLM was involved in validating the data.
