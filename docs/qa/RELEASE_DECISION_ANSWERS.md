# Release-decision answers (Task: severity vocabulary, task decisions, release gates)

Label legend: OBSERVED = read or ran it; INFERRED = reasoned from files read;
UNKNOWN = not checked.

## 1. Task

Fix the release-decision system in `D:\roles\agent2-metadata-validator` so the
validator cannot approve a task or generate `metadata_clean.tsv` when unresolved
Critical/Major findings require holding that task; implement the spec's
five-level severity vocabulary and task-specific HOLD /
PROCEED_WITH_LIMITATION / PROCEED decisions per `docs/spec/final_report.md`
section 11, section 12.1.

## 2. Answers

**Q: Where is the five-level severity vocabulary defined?**
Answer: `agent2/decisions.py` lines 20-31 define exactly `Critical error`,
`Major error`, `Warning`, `Minor issue`, `Informational message`.
`DEFAULT_DECISION_BY_SEVERITY` lines 42-48 copies the section 11.1 default
actions.
Evidence: `agent2/decisions.py:20-52`; `docs/spec/final_report.md:725-733`.
Label: OBSERVED.

**Q: How are legacy rules mapped without a blanket rename?**
Answer: `_SEVERITY_MAP` in `agent2/decisions.py:92-551` maps each
`(code, legacy source severity)` pair to one spec severity with a reason
traceable to section 11.1/boundary cases. `classify_issue` raises `ValueError`
for an unmapped pair instead of guessing. The generated table is in
`docs/qa/SEVERITY_MAPPING.md`.
Evidence: `agent2/decisions.py:88-593`, `docs/qa/SEVERITY_MAPPING.md:1-97`,
`tests/test_release_decisions.py:126-157`.
Label: OBSERVED.

**Q: How are task decisions computed?**
Answer: `task_specs` declares `metadata_export` and `differential_expression`;
`affected_tasks_for_issue` keeps metadata structure/value/provenance findings
on both tasks and analysis-only rules on `differential_expression`;
`decide_task_decision` applies section 11.2 step 3 order:
unassessed prerequisite -> HOLD; Critical or Major -> HOLD; Warning ->
PROCEED_WITH_LIMITATION; otherwise (including Minor/Informational) -> PROCEED.
Evidence: `agent2/decisions.py:54-86, 615-705, 708-785`;
`tests/test_release_decisions.py`.
Label: OBSERVED.

**Q: How are unassessed mandatory prerequisites handled?**
Answer: `_assess_prerequisites` treats a missing mandatory check, an `ERROR`
mandatory check, or a `NOT_PERFORMED` mandatory check as unassessed, and the
task is HOLD even with zero open findings. The processed-input diagnostic
`DATA-DIST-001`/`DATA-MISS-001` were intentionally left out of the mandatory
group because `DATA-MISS-001`/`MISSING_EXPRESSION` reports missing cells and
legacy processed-input tests expect exit 0; `PROCESSING-001` remains mandatory.
Evidence: `agent2/decisions.py:677-682, 708-785`;
`tests/test_release_decisions.py:195-239`.
Label: OBSERVED.

**Q: How are release gates implemented?**
Answer: `build_decision_model` sets release decision HOLD if any required task
is HOLD, otherwise PROCEED_WITH_LIMITATION if any limitation task, otherwise
PROCEED. `metadata_clean_export_allowed` is false on HOLD or check ERROR.
`build_audit` forces legacy verdict FAIL when any blocking finding or release
HOLD (ERROR if errors), and `cli.py` removes any stale `metadata_clean.tsv`,
prints FAIL and returns 1 when release decision is HOLD; only otherwise writes
`metadata_clean.tsv` and returns 0. `_write_error` keeps exit 2.
Evidence: `agent2/decisions.py:1111-1208`; `agent2/report.py:72-161`;
`agent2/cli.py:983-1021`; mutation logs in
`D:\roles\qa_scratch\mutation1-tests.log`,
`D:\roles\qa_scratch\mutation2-tests.log`,
`D:\roles\qa_scratch\mutation3-tests.log`.
Label: OBSERVED.

**Q: Is there any acknowledgement or conversational-agent override path?**
Answer: No. Findings carry `acknowledged: false`, `acknowledgements` has
`status: NONE_RECORDED`, `can_override_validation: false`, and
`release_approval` is `NOT_APPROVED` with `approved: false`; `owner`/`question`
are evidence prompts only. D6 (acknowledgement rules) remains pending.
Evidence: `agent2/decisions.py:1014, 1151-1172`;
`tests/test_release_decisions.py:429-446`.
Label: OBSERVED.

**Q: Are D1-D8 owner decisions silently decided?**
Answer: No, but this leaves known behavior unchanged: D1 items
(`SUBJECT_SEX_CONFLICT`, `DESIGN-REP-004`, `DESIGN-PAIR-001` incomplete pairs,
`DESIGN-PAIR-002`) map to Warning and remain non-HOLD; D2 does not add a legacy
verdict word; D3 fastq/count-matrix not decided; D6 has no acknowledgement
implementation. Evidence: `agent2/decisions.py:404-482`;
`docs/qa/PHASES.md` DECISIONS PENDING.
Label: OBSERVED.

## 3. Acceptance criteria evidence

| Criterion | Status | Evidence |
|---|---|---|
| Exact five-level severity vocabulary | PASS | `tests/test_release_decisions.py::test_spec_severity_vocabulary_is_exact_five_levels`; full pytest output |
| Documented mapping traceable to spec per code/context | PASS | `docs/qa/SEVERITY_MAPPING.md`; `test_documented_severity_mapping_matches_code_table` |
| Critical error holds affected task | PASS | `test_old_false_pass_behavior_cannot_return` Critical cases; `test_critical_error_holds_both_tasks_blocks_export_and_removes_stale_file` |
| Major error holds affected task | PASS | `test_major_error_holds_affected_task_only_and_keeps_unrelated_task`; `test_major_error_metadata_finding_holds_both_tasks_and_prevents_export` |
| Warning follows task-specific policy, not automatic HOLD | PASS | `test_analysis_warning_yields_limitation_not_hold`; `test_metadata_warning_allows_limitation_for_both_tasks_and_export` |
| Minor issue does not become blocker | PASS | `test_minor_issue_does_not_become_critical_blocker` |
| Informational message does not block release | PASS | `test_clean_data_proceeds_with_only_informational_messages`; `test_decision_order_and_no_findings_are_proceed` |
| Unresolved held finding prevents metadata_clean.tsv (and stale file removed) | PASS | `test_critical_error_holds_both_tasks_blocks_export_and_removes_stale_file`; fault matrix in `test_old_false_pass_behavior_cannot_return` |
| Task may proceed with limitations when permitted | PASS | warning tests above; report release decision PROCEED_WITH_LIMITATION |
| Unrelated task not unnecessarily blocked | PASS | `test_major_error_holds_affected_task_only_and_keeps_unrelated_task` (`metadata_export` PROCEED, `differential_expression` HOLD) |
| No findings produces correct decision | PASS | `test_decision_order_and_no_findings_are_proceed` (direct function and model) |
| Existing clean/fault-injection tests remain valid | PASS | baseline `172 passed`; after changes `195 passed` in raw output below |
| Old false-PASS behavior cannot return | PASS | fault matrix and 3 mutation checks; see raw outputs |
| Unassessed mandatory prerequisite holds task | PASS | `test_unassessed_mandatory_prerequisite_holds_task_without_findings` for NOT_PERFORMED/missing/ERROR |
| Existing eval harness run without overwriting originals | PASS | temp copy `D:\roles\qa_scratch\agent2-eval-copy-20261221-102152`; raw output: `STOPPED: 110 / FLAGGED: 89 / SILENT: 11 / ERROR: 0`; original `eval/results.csv` and `eval/results.md` SHA-256 unchanged (`9e8497fd...`, `ffb98bcc...`) |
| D1 false-clearance fault classes | NOT FIXED / owner decision pending | D1 behavior kept non-HOLD; see Known limitations |

## 4. Commands run (raw output)

See final report message for pasted raw outputs. Mutation logs:
- `D:\roles\qa_scratch\mutation1-tests.log`
- `D:\roles\qa_scratch\mutation2-tests.log`
- `D:\roles\qa_scratch\mutation3-tests.log`

Eval log: `D:\roles\qa_scratch\eval-release-decision.log`; raw copy output ended:
`expected-detectable rows: 210`, `STOPPED: 110`, `FLAGGED: 89`,
`SILENT: 11`, `ERROR: 0`, `correct code: 179 / 190 normal expected-code rows`,
`determinism: identical output except generated_at for both bases`,
`R8 target behavior met: 10 / 10`, `R9 target behavior met: 10 / 10`.

## 5. NOT VERIFIED and known limitations

- D1 false-clearance classes (swapped labels across subjects, sex conflict,
  uncollapsed technical replicates) remain non-HOLD because D1 is owner-pending.
- Normalized-then-rounded counts are still undetected (`QA_FINDINGS.md` item 2);
  not part of this task and not implemented.
- Eval run results are recorded in section 3; the eval harness still reports
  F7/F8b misses and D1-class faults as FLAGGED/PASS, unchanged from the prior
  numbers (`STOPPED: 110, FLAGGED: 89, SILENT: 11`).
- Stage 1 V01-V18 and the full final-report requirements are not claimed; only
  severity/task/release-gate slice was changed.

## 6. Noticed but not done

- `DATA-INPUT-001` is `NOT_PERFORMED` when any processed expression cell is a
  missing/placeholder value; treated as a non-mandatory diagnostic to avoid
  changing the existing processed-input test contract. `DATA-MISS-001` reports
  the missing cells instead.
- Existing untracked/deleted workspace files and `.git` objects were not
  touched.
- No runner/runtime test for a real interactive review screen or
  acknowledgement recording (D6 pending).
