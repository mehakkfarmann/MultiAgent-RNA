# Metadata Audit Report

- Metadata: `fx\meta.tsv`
- Metadata SHA-256: `69719647779751b9113e5e65a00cff34050c055d1d53efe945261fc3530dcd28`
- Count matrix: `fx\counts.tsv`
- Count matrix SHA-256: `da86047b44efbe01d2a758097953c3083a5f34284b6f416f2af1e22eaf7a5935`
- Verdict: **FAIL**
- Blocking: 3 | Warnings: 4 | Review: 1 | Info: 1
- Checks: 16 performed, 10 passed, 25 not performed, 0 errors
- Ruleset: 1.2.0 | Tool: 0.1.0
- Generated: 2026-12-16T07:41:05Z

## Analysis Configuration

- Analysis type: deseq2
- Input data type: raw_counts
- Design type: unpaired
- Design variables: condition
- Pairing variable: none
- Processing description: none
- Outlier threshold: 3 MADs (proposed default: 3.0). Override with `outlier_mad`.

## Dataset Overview

- Metadata rows: 4
- Metadata fields: 3
- Matrix samples: unknown
- Genes: unknown

## Blocking — must fix before analysis

- **MISSING_COLUMNS** — Required column(s) missing: sample_id, biological_replicate_id, organism.
  - *Status:* CONFIRMED | *Affected:* metadata schema
  - *Expected:* all required columns exist
  - *Suggestion:* Add these columns to the metadata table, or remove them from design_variables/pairing_variable.
- **BATCH_CONFOUNDING** — Condition is perfectly confounded with batch: every batch contains only one condition.
  - *Status:* CONFIRMED | *Affected:* batch
  - *Expected:* condition remains estimable after batch adjustment
  - *Suggestion:* No statistical model can separate batch from condition. Re-design the experiment or remove the affected comparison.
- **GENE_COLUMN** — Count matrix must have a 'gene_id' column.
  - *Status:* CONFIRMED | *Affected:* count matrix
  - *Expected:* a gene_id column on a genes-by-samples matrix
  - *Suggestion:* Export genes as rows with a 'gene_id' header.

## Warnings — review

- **RECOMMENDED_MISSING** — Recommended column 'subject_id' is missing.
  - *Status:* CONFIRMED | *Affected:* subject_id
  - *Expected:* recommended fields are filled when the information is known
  - *Suggestion:* Add it if the information exists. Batch and subject/donor affect the design.
- **RECOMMENDED_MISSING** — Recommended column 'tissue' is missing.
  - *Status:* CONFIRMED | *Affected:* tissue
  - *Expected:* recommended fields are filled when the information is known
  - *Suggestion:* Add it if the information exists. Batch and subject/donor affect the design.
- **RECOMMENDED_MISSING** — Recommended column 'sex' is missing.
  - *Status:* CONFIRMED | *Affected:* sex
  - *Expected:* recommended fields are filled when the information is known
  - *Suggestion:* Add it if the information exists. Batch and subject/donor affect the design.
- **GROUP_SIZE** — Smallest condition group has 2 samples; power is low.
  - *Status:* POTENTIAL | *Affected:* condition
  - *Expected:* two or more levels and at least two samples per level
  - *Suggestion:* 3 or more biological replicates per group is recommended.

## Review

- **META-INPUT-001** — Missing value(s) for genome, library_layout, strandedness; input_data_type is 'raw_counts', so these fields are provenance-only for this analysis.
  - *Status:* MISSING | *Affected:* provenance fields
  - *Expected:* provenance fields are present or confirmed not applicable
  - *Suggestion:* Record these values if available. They are not required for a count-matrix differential-expression run.

## Info

- **SUMMARY** — Metadata rows: 4; matrix layout unrecognized.
  - *Status:* CONFIRMED | *Affected:* dataset
  - *Expected:* metadata rows, matrix samples and genes are reported

## Passed checks

- `A2-001` — Input headers contain no duplicate columns — Metadata header has no duplicate columns.
- `A2-001` — Input headers contain no duplicate columns — Count-matrix header has no duplicate columns.
- `A2-003` — Every metadata row satisfies the value contract — Every metadata row satisfies the value contract.
- `A2-005` — Design values have no leading or trailing whitespace — No leading or trailing whitespace found.
- `META-NA-001` — Placeholder values are handled according to field role — No placeholder values found.
- `A2-007` — Factor levels use one exact spelling — No case or spacing variants of factor levels found.
- `DESIGN-PAIR-002` — Pairing variable matches the declared design type — Pairing declaration is consistent with design_type.
- `A2-015` — Count matrix orientation is genes-by-samples — Count matrix is genes-by-samples.
- `A2-019` — Dataset dimensions are recorded — Informational note(s): SUMMARY.
- `A2-020` — Validator completes and produces a verdict — Validator completed and produced a verdict.

## Not performed

- `A2-021` — FASTQ inventory and R1/R2 pairing — No FASTQ files are supplied with the count-matrix v1 input; FASTQ inventory and R1/R2 pairing are deferred to Phase 3.
- `A2-022` — Repository metadata cross-check — No repository accession or network lookup is configured in this deterministic v1 run.
- `A2-004` — Sample IDs are unique — Skipped because the sample_id column is missing.
- `META-SEX-001` — A subject has one consistent sex value — Skipped because the subject_id column is missing.
- `A2-009` — Organism is within supported scope — Skipped because the organism column is missing.
- `A2-010` — Library strandedness is resolved — Skipped because the strandedness column is missing.
- `A2-012` — Each condition has biological replicates — Skipped because biological_replicate_id or condition is missing.
- `DESIGN-REP-001` — Condition group has only one independent unit — Skipped because condition or the independent-unit column 'biological_replicate_id' is missing.
- `DESIGN-REP-002` — Condition group has two independent units — Skipped because condition or the independent-unit column 'biological_replicate_id' is missing.
- `DESIGN-REP-003` — Condition group has three or more independent units — Skipped because condition or the independent-unit column 'biological_replicate_id' is missing.
- `DESIGN-REP-004` — A subject appears in more than one sample row within a condition — Skipped because the subject_id column is missing.
- `DESIGN-PAIR-001` — Paired subjects have complete condition pairs — Skipped because design_type is 'unpaired'; paired completeness is not applicable.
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

- Validation date: 2026-12-16T07:41:05Z
- Rule-set version: 1.2.0
- Tool version: 0.1.0
- Environment: Python 3.13.12 | pandas 3.1.2 | pydantic 2.12.4
- Metadata SHA-256: `69719647779751b9113e5e65a00cff34050c055d1d53efe945261fc3530dcd28`
- Count matrix SHA-256: `da86047b44efbe01d2a758097953c3083a5f34284b6f416f2af1e22eaf7a5935`
- Checks not performed: A2-021, A2-022, A2-004, META-SEX-001, A2-009, A2-010, A2-012, DESIGN-REP-001, DESIGN-REP-002, DESIGN-REP-003, DESIGN-REP-004, DESIGN-PAIR-001, PROCESSING-001, A2-016, A2-017, DATA-INPUT-001, DATA-INT-001, DATA-RAW-001, DATA-LIBSIZE-001, DATA-SIZEFACTOR-001, DATA-DIST-001, DATA-MISS-001, A2-018, DATA-GENEID-001, DATA-TMM-001

---

This verdict was produced by deterministic checks. No LLM was involved in validating the data.
