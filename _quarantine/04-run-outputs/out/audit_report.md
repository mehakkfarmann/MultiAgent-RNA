# Metadata Audit Report

- Metadata: `meta.tsv`
- Metadata SHA-256: `unavailable`
- Count matrix: `counts.tsv`
- Count matrix SHA-256: `unavailable`
- Verdict: **ERROR**
- Blocking: 1 | Warnings: 0 | Review: 0 | Info: 0
- Checks: 1 performed, 0 passed, 2 not performed, 0 errors
- Ruleset: 1.2.0 | Tool: 0.1.0
- Generated: 2026-12-16T07:39:56Z

## Analysis Configuration

- Analysis type: deseq2
- Input data type: raw_counts
- Design type: unpaired
- Design variables: condition
- Pairing variable: none
- Processing description: none
- Outlier threshold: 3 MADs (proposed default: 3.0). Override with `outlier_mad`.

## Dataset Overview

- Metadata rows: unknown
- Metadata fields: unknown
- Matrix samples: unknown
- Genes: unknown

## Blocking — must fix before analysis

- **CHECK_ERROR** — The validator could not complete: FileNotFoundError: [Errno 2] No such file or directory: 'meta.tsv'
  - *Status:* UNVERIFIED | *Affected:* validator
  - *Expected:* the audit completes without an unhandled error
  - *Suggestion:* Fix the reported problem and run the validator again.

## Passed checks

No checks passed.

## Not performed

- `A2-021` — FASTQ inventory and R1/R2 pairing — Validation stopped before FASTQ inventory could run.
- `A2-022` — Repository metadata cross-check — Validation stopped before any repository lookup could run.

## Validation Provenance

- Validation date: 2026-12-16T07:39:56Z
- Rule-set version: 1.2.0
- Tool version: 0.1.0
- Environment: Python 3.13.12 | pandas 3.1.2 | pydantic 2.12.4
- Metadata SHA-256: `unavailable`
- Count matrix SHA-256: `unavailable`
- Checks not performed: A2-021, A2-022

---

This verdict was produced by deterministic checks. No LLM was involved in validating the data.
