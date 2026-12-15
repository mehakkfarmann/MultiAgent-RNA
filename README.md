# Agent 2 — Metadata Validator (v0.1, Step 3A)

Deterministic gatekeeper for a bulk RNA-seq pipeline. It checks a metadata TSV
and a genes-by-samples expression matrix before any analysis runs. Step 3A adds
paired-design validation and a processed-expression profile (`limma_processed`
and cpm/FPKM/TPM/log2/VST input).

**No LLM is involved in the verdict.** Rules live in `agent2/schema.py`,
`agent2/config.py`, `agent2/rules.py` and `agent2/checks.py`. An LLM layer
(asking the user for missing fields, explaining the report) is planned for a
later milestone. The rule-by-rule contract and change log are in
[`docs/AGENT2_RULES.md`](docs/AGENT2_RULES.md).

## What v0.1 checks

| Check | Severity when it fails |
|---|---|
| Required columns exist | blocking |
| Required values valid (pydantic) | blocking |
| Duplicate sample IDs | blocking |
| Whitespace in design fields (`sample_id`, `condition`, `batch`, ...) | blocking |
| Whitespace in other columns | warning |
| Blank or `NA` / `none` / `null` values in `sample_id`, design variables or pairing variable | blocking |
| Blank or `NA` / `none` / `null` values in any other column | review |
| Missing values concentrated in one condition group | review |
| `genome`, `library_layout`, `strandedness` for FASTQ input | blocking when missing |
| Same provenance fields for count-matrix input | review |
| Declared input type conflicts with observed values or analysis | blocking or review (`DATA-INPUT-001`) |
| `raw_counts` are integer-valued | blocking (`DATA-INT-001`) |
| `raw_counts` and `estimated_counts` are non-negative | blocking (`DATA-RAW-001`) |
| Every count-like sample has a positive library size | blocking (`DATA-LIBSIZE-001`) |
| Size factors are estimable (at least one all-positive gene) | warning (`DATA-SIZEFACTOR-001`) |
| TMM normalization diagnostics | explicit not performed; delegated to edgeR (`DATA-TMM-001`) |
| One independent unit in a condition group | blocking (`DESIGN-REP-001`) |
| Two independent units in a condition group | warning (`DESIGN-REP-002`) |
| Three or more independent units in a condition group | pass (`DESIGN-REP-003`) |
| Paired subject has all contrast condition levels | blocking (`0-1` pairs), warning (`2`), review (incomplete subjects) (`DESIGN-PAIR-001`) |
| `pairing_variable` is set while `design_type=unpaired` | review (`DESIGN-PAIR-002`) |
| Processed input has a processing description | blocking when absent, review when present (`PROCESSING-001`) |
| Processed sample medians are within the MAD threshold | review (`DATA-DIST-001`) |
| Processed input contains missing expression cells | review (`DATA-MISS-001`) |
| Case/spacing variants of one level (`Control` vs `control`) | blocking |
| Sample IDs match matrix columns exactly | blocking |
| Duplicate raw headers | blocking |
| Condition has 2+ levels, groups have 2+ samples | blocking |
| 2 distinct biological replicate IDs per condition | blocking |
| Perfect condition/batch confounding | blocking |
| Values are numeric and finite in every sample column | blocking (`A2-017`) |
| Annotation columns in the matrix (`gene_name`, `chromosome`, ...) | ignored, not treated as samples |
| Recommended fields missing/empty | warning |
| `unknown` strandedness | warning |
| Organism outside human/mouse | warning |
| Duplicate gene IDs | blocking |
| Batch crossed with condition | info |

## Layout

```
agent2-metadata-validator/
├── agent2/
│   ├── schema.py      # required/recommended fields, allowed values
│   ├── config.py      # mandatory analysis configuration (CLI or YAML)
│   ├── rules.py       # stable rule registry (IDs, titles, severities)
│   ├── loaders.py     # TSV readers
│   ├── checks.py      # every deterministic check
│   ├── report.py      # audit.json + audit_report.md + data_dictionary.md
│   └── cli.py         # python -m agent2
├── data/
│   ├── example_config.yaml
│   ├── example_clean/ # should be PASS
│   └── example_bad/   # deliberately corrupted, should be FAIL
└── tests/
```

## Run it

The analysis configuration is **mandatory**. The validator will not guess it.

```bash
python -m pip install -r requirements.txt

# YAML file
python -m agent2 --metadata data/example_clean/metadata.tsv \
  --counts data/example_clean/counts.tsv \
  --config data/example_config.yaml \
  --out reports/clean

# Same values as CLI options
python -m agent2 --metadata data/example_clean/metadata.tsv \
  --counts data/example_clean/counts.tsv \
  --analysis-type deseq2 --input-data-type raw_counts \
  --design-variable condition --design-variable batch \
  --design-type paired --pairing-variable subject_id \
  --out reports/clean
```

Configuration keys:

| Key | Required | Allowed values |
|---|---|---|
| `analysis_type` | yes | `deseq2`, `edger`, `limma_voom`, `limma_processed` |
| `input_data_type` | yes | `raw_counts`, `estimated_counts`, `cpm`, `fpkm`, `tpm`, `log2_expression`, `vst_rlog`, `fastq` |
| `design_variables` | yes | non-empty list of metadata columns |
| `design_type` | yes | `unpaired` or `paired` |
| `pairing_variable` | when paired | subject column; omitted for unpaired |
| `processing_description` | when processed | free text describing normalization/transformation |
| `outlier_mad` | no | positive number; proposed default `3.0` |

`design_type=paired` without `pairing_variable` exits `2`. `design_type=unpaired`
with `pairing_variable` produces a REVIEW (`DESIGN-PAIR-002`); the validator does
not change the design.

Exit code is `0` when the verdict is `PASS`, `1` when it is `FAIL`, and `2` when
the validator cannot read the inputs or the mandatory configuration is missing
or invalid. Missing configuration never gets a default.

### Processed input

Processed input is `analysis_type=limma_processed` or any of
`cpm`, `fpkm`, `tpm`, `log2_expression`, `vst_rlog`. For these runs:

- Integer, non-negative-count, library-size, size-factor and TMM checks are
  **not run**. Each is recorded as `NOT_PERFORMED` / `NOT_APPLICABLE` with a
  reason in `audit.json`; none is silently skipped or marked `PASS`.
- Negative values remain valid for processed/log data. They still block for
  `raw_counts` and `estimated_counts`.
- `PROCESSING-001` blocks when `processing_description` is absent and returns a
  REVIEW when it is present. The text is echoed in the report. Processed input
  therefore never gets a silent PASS; it always carries a `PROCESSING-001`
  finding (BLOCK or REVIEW).
- `DATA-DIST-001` compares every sample median with the median of sample
  medians. A sample more than `outlier_mad` MADs away is a REVIEW. `outlier_mad`
  defaults to `3.0`, labelled as a proposed default in the report.
- `DATA-MISS-001` reports missing expression cells (`NA`, blanks, `none`,
  etc.) as a REVIEW. Literal `NaN`/`Inf` remain blocking under `A2-017`.

### Paired designs

When `design_type=paired`, independent units are complete pairs: a subject must
have every observed condition level. `DESIGN-PAIR-001` blocks with `0` or `1`
complete pair, warns with `2`, and passes with `3` or more. Incomplete subjects
are reported as one aggregated REVIEW with the count and up to 5 sorted
examples. No subject is removed and the design is never converted to unpaired.
`DESIGN-REP-001/002/003` use the same complete-pair count.

`audit_report.md` groups findings as `## Blocking`, `## Warnings`, `## Review`
and `## Info`. REVIEW findings are the ones that need attention or confirmation
before analysis; PASS-canonical informational notes stay under `## Info`.

Every run writes `audit.json` and renders `audit_report.md` from it. The JSON is
the source of truth and records the verdict, resolved analysis configuration,
rule-set version, input SHA-256 hashes, tool versions, every issue, every check
result (including PASS), and checks that could not run (`NOT_PERFORMED`, e.g.
FASTQ inventory and repository lookups in count-matrix v1).

Every run that completes an audit (`PASS` or `FAIL`) also writes
`data_dictionary.md`. Approved (`PASS`) runs additionally write:

- `metadata_clean.tsv`

## Tests

```bash
python -m pytest
```

## Not in v0.1 (next milestones)

- design-matrix rank check and proposed formula
- sex-gene and PCA/correlation sanity checks
- gene-ID version suffix / species checks
- contrasts + nf-core samplesheet export
- question-data fit verdict
- LLM gap-filling and explanations
- Gate G2 UI

## Design rule

The validator may ask for missing values. It never invents them. Unknown stays
unknown until the user confirms it.
