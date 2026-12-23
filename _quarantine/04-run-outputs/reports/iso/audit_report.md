# Metadata Audit Report

- Metadata: `data\example_bad\metadata.tsv`
- Metadata SHA-256: `c64bd5f8f2bd68ed8f6084ea83c377c4376d3f8bd3d4463c5fdb5fb9a3317051`
- Count matrix: `data\example_bad\counts.tsv`
- Count matrix SHA-256: `5266e2c7df546ec523aceb304a7f342572ce2237b833deb657f5c17b984d7283`
- Verdict: **ERROR**
- Blocking: 6 | Warnings: 3 | Review: 3 | Info: 3
- Checks: 33 performed, 22 passed, 6 not performed, 2 errors
- Ruleset: 1.2.0 | Tool: 0.1.0
- Generated: 2026-12-15T04:56:57Z

## Analysis Configuration

- Analysis type: deseq2
- Input data type: raw_counts
- Design type: paired
- Design variables: condition, batch
- Pairing variable: subject_id
- Processing description: none
- Outlier threshold: 3 MADs (proposed default: 3.0). Override with `outlier_mad`.

## Dataset Overview

- Metadata rows: 9
- Metadata fields: 11
- Matrix samples: 8
- Genes: 6

## Blocking — must fix before analysis

- **DUPLICATE_SAMPLE_ID** — sample_id 'D2_treated' appears 2 times.
  - *Status:* CONFIRMED | *Affected:* D2_treated
  - *Expected:* each sample_id appears in exactly one row
  - *Suggestion:* Each sample must appear exactly once.
- **BATCH_CONFOUNDING** — Condition is perfectly confounded with batch: every batch contains only one condition.
  - *Status:* CONFIRMED | *Affected:* batch
  - *Expected:* condition remains estimable after batch adjustment
  - *Suggestion:* No statistical model can separate batch from condition. Re-design the experiment or remove the affected comparison.
- **SAMPLE_MISSING_IN_MATRIX** — Sample 'd4_control' is in the metadata but not in the count-matrix columns.
  - *Status:* CONFIRMED | *Affected:* d4_control
  - *Expected:* identical sample-ID sets in metadata and count-matrix columns
  - *Suggestion:* Case-only difference: 'd4_control' vs 'D4_control'. Use one exact spelling everywhere.
- **SAMPLE_MISSING_IN_METADATA** — Count-matrix column 'D4_control' has no matching metadata row.
  - *Status:* CONFIRMED | *Affected:* D4_control
  - *Expected:* identical sample-ID sets in metadata and count-matrix columns
  - *Suggestion:* Case-only difference: 'D4_control' vs 'd4_control'. Use one exact spelling everywhere.
- **CHECK_ERROR** — A2-017 could not complete: ZeroDivisionError: division by zero
  - *Status:* UNVERIFIED | *Affected:* count matrix
  - *Expected:* numeric, finite values in every sample column
  - *Suggestion:* Fix the validator error and run the audit again.
- **NON_INTEGER_COUNTS** — Non-integer values in column(s): ['D1_control'].
  - *Status:* CONFIRMED | *Affected:* count matrix
  - *Expected:* integer-valued raw_counts
  - *Suggestion:* Raw counts must be integer-valued; declare processed input instead if the matrix is normalized.

## Warnings — review

- **STRANDEDNESS_UNKNOWN** — Strandedness is 'unknown' for 1 sample(s).
  - *Status:* UNKNOWN | *Affected:* strandedness
  - *Expected:* known strandedness (forward, reverse or unstranded)
  - *Suggestion:* Acceptable for count-matrix input; resolve it before FASTQ alignment.
- **STRANDEDNESS_UNKNOWN** — Strandedness is blank for 1 sample(s).
  - *Status:* UNKNOWN | *Affected:* strandedness
  - *Expected:* known strandedness (forward, reverse or unstranded)
  - *Suggestion:* Acceptable for count-matrix input; resolve it before FASTQ alignment.
- **DESIGN-REP-004** — 1 subject-condition group(s) contain the same subject_id in more than one sample row: condition 'treated' / subject 'D2' (2 rows). Per condition: 'control' 4 sample(s) / 4 unique subject(s); 'treated' 5 sample(s) / 4 unique subject(s).
  - *Status:* CONFIRMED | *Affected:* subject_id
  - *Expected:* each subject_id appears in at most one sample row per condition
  - *Suggestion:* Confirm whether these rows are technical replicates or a metadata error. Reused subjects within one condition are not independent biological units; do not remove rows automatically.

## Review

- **META-INPUT-001** — Missing value(s) for strandedness; input_data_type is 'raw_counts', so these fields are provenance-only for this analysis.
  - *Status:* MISSING | *Affected:* provenance fields
  - *Expected:* provenance fields are present or confirmed not applicable
  - *Suggestion:* Record these values if available. They are not required for a count-matrix differential-expression run.
- **META-NA-001** — Column 'strandedness' contains missing/placeholder value(s) ['<blank>'] in 1 row(s).
  - *Status:* MISSING | *Affected:* strandedness
  - *Expected:* a real value, never a blank or NA/none/null
  - *Suggestion:* Replace the placeholder or blank with the real value. Never infer a missing value.
- **GENE_ID_VERSION** — 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
  - *Status:* UNVERIFIED | *Affected:* gene_id
  - *Expected:* Ensembl gene IDs are either all versioned or all unversioned
  - *Suggestion:* Confirm the version suffix matches the annotation used later, or strip the suffix from every ID consistently.

## Info

- **DESIGN-REP-003** — Condition 'control' has 4 independent units based on complete pairs in 'subject_id'.
  - *Status:* CONFIRMED | *Affected:* control
  - *Expected:* at least 3 independent units per condition group
- **DESIGN-REP-003** — Condition 'treated' has 4 independent units based on complete pairs in 'subject_id'.
  - *Status:* CONFIRMED | *Affected:* treated
  - *Expected:* at least 3 independent units per condition group
- **SUMMARY** — Metadata rows: 9; matrix samples: 8; genes: 6.
  - *Status:* CONFIRMED | *Affected:* dataset
  - *Expected:* metadata rows, matrix samples and genes are reported

## Errors

- `A2-017` — Count values are numeric and finite — ZeroDivisionError: division by zero
- `A2-020` — Validator completes and produces a verdict — One or more checks raised an exception; see the ERROR check(s).

## Passed checks

- `A2-001` — Input headers contain no duplicate columns — Metadata header has no duplicate columns.
- `A2-001` — Input headers contain no duplicate columns — Count-matrix header has no duplicate columns.
- `A2-002` — All required metadata columns are present — All required metadata columns are present.
- `A2-003` — Every metadata row satisfies the value contract — Every metadata row satisfies the value contract.
- `A2-005` — Design values have no leading or trailing whitespace — No leading or trailing whitespace found.
- `META-SEX-001` — A subject has one consistent sex value — Sex values are consistent within each subject.
- `A2-007` — Factor levels use one exact spelling — No case or spacing variants of factor levels found.
- `A2-008` — Recommended fields are present and filled — Recommended fields are present and filled.
- `A2-009` — Organism is within supported scope — Organism is within supported scope.
- `A2-011` — Condition levels and group sizes support a comparison — Condition levels and group sizes are usable.
- `A2-012` — Each condition has biological replicates — Each condition has at least two biological replicates.
- `DESIGN-PAIR-002` — Pairing variable matches the declared design type — Pairing declaration is consistent with design_type.
- `DESIGN-REP-003` — Condition group has three or more independent units — Informational note(s): DESIGN-REP-003, DESIGN-REP-003.
- `DESIGN-PAIR-001` — Paired subjects have complete condition pairs — Complete pairs were counted across condition levels.
- `A2-015` — Count matrix orientation is genes-by-samples — Count matrix is genes-by-samples.
- `A2-014` — Count matrix has a gene_id column — Count matrix has a gene_id column.
- `DATA-INPUT-001` — Declared input type matches observed values and analysis — Declared input type was compared with observed values.
- `DATA-RAW-001` — Raw-count-like values are non-negative — raw-count check completed.
- `DATA-LIBSIZE-001` — Library sizes are positive — library-size check completed.
- `DATA-SIZEFACTOR-001` — Size factors are estimable — size-factor check completed.
- `A2-018` — Gene IDs are unique — Gene IDs are unique.
- `A2-019` — Dataset dimensions are recorded — Informational note(s): SUMMARY.

## Not performed

- `A2-021` — FASTQ inventory and R1/R2 pairing — No FASTQ files are supplied with the count-matrix v1 input; FASTQ inventory and R1/R2 pairing are deferred to Phase 3.
- `A2-022` — Repository metadata cross-check — No repository accession or network lookup is configured in this deterministic v1 run.
- `PROCESSING-001` — Processed input has a documented processing description — Skipped because the declared input is not processed; a processing description is not required.
- `DATA-DIST-001` — Processed per-sample distributions are consistent — Skipped because the input is not processed; the per-sample MAD distribution check applies to processed input.
- `DATA-MISS-001` — Missing expression values are reviewed for processed input — Skipped because the input is not processed; missing-expression review applies to processed input.
- `DATA-TMM-001` — TMM normalization is applicable — Not performed in count-matrix v1: TMM is an edgeR-specific normalization diagnostic delegated to the analysis engine.

## Validation Provenance

- Validation date: 2026-12-15T04:56:57Z
- Rule-set version: 1.2.0
- Tool version: 0.1.0
- Environment: Python 3.13.12 | pandas 3.1.2 | pydantic 2.12.4
- Metadata SHA-256: `c64bd5f8f2bd68ed8f6084ea83c377c4376d3f8bd3d4463c5fdb5fb9a3317051`
- Count matrix SHA-256: `5266e2c7df546ec523aceb304a7f342572ce2237b833deb657f5c17b984d7283`
- Checks not performed: A2-021, A2-022, PROCESSING-001, DATA-DIST-001, DATA-MISS-001, DATA-TMM-001

---

This verdict was produced by deterministic checks. No LLM was involved in validating the data.
