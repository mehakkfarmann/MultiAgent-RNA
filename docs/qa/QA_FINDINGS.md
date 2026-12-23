# QA findings reported by an independent tester

Everything below was reported by a tester who ran Agent 2 as a black box. It is
UNVERIFIED by you. Check each item yourself before relying on it. Some findings
are intentionally not listed here yet.

## Real-data baseline

- Dataset: Bioconductor airway (GEO GSE52778), 8 samples, 63,677 genes, raw integer counts.
- The developer's fixture data\eval_base\airway matches its Bioconductor source
  cell for cell (tester checked tarball hash, every count cell, column sums,
  and the condition and subject mapping).
- Config: analysis_type=deseq2, input_data_type=raw_counts, design_type=paired,
  design_variables=[condition], pairing_variable=subject_id.
- Result: exit 0, verdict PASS, with findings A2-008 (WARNING), A2-010 (WARNING)
  and DATA-INPUT-001 (REVIEW).

## 15 faults injected into the real airway data (script: D:\roles\qa_real\run_airway_faults.py)

11 gave exit 1 as expected: batch confounded with condition, zero library size,
case variant of a level, negative count, decimal in raw counts, NA in counts,
duplicate gene ID, blank condition, one treated sample, sample ID typo, and mixed
gene ID versions (expected only a warning, got one).

FOUR FALSE CLEARANCES (exit 0, verdict PASS), all expected to be HOLD:

1. swap_labels_across_subjects: new findings were DESIGN-PAIR-001 (REVIEW and
   WARNING), DESIGN-REP-002 (WARNING), DESIGN-REP-004 (WARNING).
2. normalized_then_rounded (counts divided by median-of-ratios size factors and
   rounded to integers): no new finding at all.
3. sex_conflict_within_subject: META-SEX-001 WARNING only.
4. uncollapsed_technical_replicate: DESIGN-REP-004 WARNING only.

## Config and file-format cases (script: D:\roles\qa_real\run_airway_cases.py)

19 cases. All 14 with an expected exit code matched. No tracebacks.
Reordering columns or rows changed no findings. The developer's input files were unchanged.

Probes with a surprising result:
- Integer raw counts declared input_data_type=tpm with analysis_type=limma_processed:
  PASS, exit 0, only REVIEW findings.
- Counts file saved comma-separated: FAIL with "Count matrix must have a
  'gene_id' column", although the column exists.
- Design variable typo ("condtion"): FAIL, message "Required column(s) missing: condtion."
  (this one is fine).

## The developer's own evaluation (eval\results.md and eval_task6.log)

- 210 rows expected-detectable: STOPPED 110, FLAGGED 89, SILENT 11.
- The harness counts FLAGGED (verdict PASS plus a new warning) as detected.
- F8b normalized_rounded: missed 10 of 10 rows.
- F7 mislabeled sex: missed in 1 of 5 seeds on synthetic data.
- Three fault types were excluded from the count as undetectable or not
  implemented (F1b, F4, F7b).

## Documentation drift

- README.md lists sex-gene and gene-ID checks under "Not in v0.1", yet
  META-SEX-001 and DATA-GENEID-001 exist in rules.py.
- META-SEX-001 only checks consistency of the sex value within one subject in the
  metadata. It is not an expression-based sex check.
- DESIGN-REP-004 has tests but is not in the README rule table.

## Fixture quality notes

- data\pydeseq2 is synthetic and has placeholder organism, genome, layout and
  strandedness values.
- data\tcga_coad\counts.tsv holds non-integer values (about 0.1 to 7), but two
  of its configs declare raw_counts.
- In the TCGA converter, biological_replicate_id is set equal to sample_id
  (an assumption).
- Airway genome=GRCh37 and library_layout=paired are hard-coded in
  generate_airway.py and not sourced in provenance.json.

## Open questions the tester could not answer from outside

Where the verdict is computed, why each false clearance happens, what the code
does in cases not tried, and how the output files are written. These are for you
to answer from the code, with evidence.
