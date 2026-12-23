# Proposed amendment to AGENTS.md (owner ruling, pending owner approval)

Status: proposal only. `AGENTS.md` was not edited. This file records the
owner ruling in `docs/qa/QA_RULES.md` rule 2 for owner review.

Proposed replacement/addition for the "Project facts" section:

> **Owner ruling (overrides the "Done" wording).** `docs/spec/final_report.md`
> governs. Any finding classified **Critical error** or **Major error** requires
> **HOLD** for the affected task. A **HOLD** must produce legacy verdict
> **FAIL** and must not write `metadata_clean.tsv`. A legacy `PASS` on such a
> fault is a **FALSE CLEARANCE**, even if a warning was attached. The legacy
> `BLOCK`/`WARNING`/`REVIEW`/`PASS` fields stay intact for compatibility; the
> five-level severity vocabulary and task decisions are additive code-owned
> fields, not a conversational-agent override path.

Evidence for the ruling: `docs/qa/QA_RULES.md` lines 9-13 (owner ruling) and
`docs/spec/final_report.md` section 11.1-11.2, 11.5 and section 12.1.

Label: OBSERVED (read from `docs/qa/QA_RULES.md` and
`docs/spec/final_report.md`).
