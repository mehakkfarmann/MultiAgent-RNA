# Metadata Audit Report

- Metadata: `nope.tsv`
- Metadata SHA-256: `unavailable`
- Count matrix: `data\example_clean\counts.tsv`
- Count matrix SHA-256: `120fdae3674f61bd9f92d2bb50e9c00a3f4b16de0ae90c8b2cdf0509536e78a3`
- Verdict: **ERROR**
- Blocking: 1 | Warnings: 0 | Review: 0 | Info: 0
- Checks: 1 performed, 0 passed, 2 not performed
- Ruleset: 1.2.0 | Tool: 0.1.0
- Generated: 2026-12-14T21:00:31Z

## Analysis Configuration

- Analysis type: deseq2
- Input data type: raw_counts
- Design type: paired
- Design variables: condition, batch
- Pairing variable: subject_id
- Processing description: none
- Outlier threshold: 3 MADs (proposed default: 3.0). Override with `outlier_mad`.

## Dataset Overview

- Metadata rows: unknown
- Metadata fields: unknown
- Matrix samples: unknown
- Genes: unknown

## Blocking — must fix before analysis

- **CHECK_ERROR** — The validator could not complete: FileNotFoundError: [Errno 2] No such file or directory: 'nope.tsv'
  - *Status:* UNVERIFIED | *Affected:* validator
  - *Expected:* the audit completes without an unhandled error
  - *Suggestion:* Fix the reported problem and run the validator again.

## Passed checks

No checks passed.

## Not performed

- `A2-021` — FASTQ inventory and R1/R2 pairing — Validation stopped before FASTQ inventory could run.
- `A2-022` — Repository metadata cross-check — Validation stopped before any repository lookup could run.

## Validation Provenance

- Validation date: 2026-12-14T21:00:31Z
- Rule-set version: 1.2.0
- Tool version: 0.1.0
- Environment: Python 3.13.12 | pandas 3.1.2 | pydantic 2.12.4
- Metadata SHA-256: `unavailable`
- Count matrix SHA-256: `120fdae3674f61bd9f92d2bb50e9c00a3f4b16de0ae90c8b2cdf0509536e78a3`
- Checks not performed: A2-021, A2-022

---

This verdict was produced by deterministic checks. No LLM was involved in validating the data.
