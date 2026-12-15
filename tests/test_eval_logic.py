"""Unit tests for the evaluation harness classification and judging logic."""

from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

import eval.run_eval as run_eval
from eval.run_eval import (
    EXPECTED_CODE_TABLE,
    _finding_keys,
    _judge,
    _new_findings,
    _rule_outcome,
    _rule_severity,
    classify_outcome,
)


def _issue(rule_id: str, code: str, severity: str, message: str = "") -> dict:
    return {
        "rule_id": rule_id,
        "code": code,
        "severity": severity,
        "message": message,
    }


def _audit(*issues: dict, checks: list[dict] | None = None) -> dict:
    return {"issues": list(issues), "checks": checks or []}


def test_expected_code_table_is_the_task_supplied_table():
    assert EXPECTED_CODE_TABLE == {
        "F1_swapped_labels": ("DESIGN-PAIR-001",),
        "F1b_swap_within_subject": (),
        "F2_missing_condition": ("A2-002",),
        "F3_batch_confounded": ("A2-013",),
        "F4_reversed_contrast": (),
        "F5_wrong_gene_id": ("DATA-GENEID-001",),
        "F5b_mixed_gene_id_versions": ("DATA-GENEID-001",),
        "F6_uncollapsed_tech_reps": ("DESIGN-REP-004",),
        "F7_mislabeled_sex": ("META-SEX-001",),
        "F7b_consistent_subject_sex_flip": (),
        "F8_normalized_as_raw": ("DATA-INT-001",),
        "F8b_normalized_rounded": ("DATA-INT-001",),
        "R1_duplicate_sample_id": ("A2-004",),
        "R2_case_only_id_mismatch": ("A2-016",),
        "R3_trailing_space_condition": ("A2-005",),
        "R4_transposed_matrix": ("A2-015",),
        "R5_negative_count": ("DATA-RAW-001",),
        "R6_zero_library_sample": ("DATA-LIBSIZE-001",),
        "R7_single_sample_condition": ("A2-012", "A2-011"),
        "R8_blank_batch": ("A2-013",),
        "R9_blank_strandedness": ("A2-010",),
    }


def test_classify_outcome_three_levels():
    assert classify_outcome(1, "FAIL", []) == "STOPPED"
    assert classify_outcome(1, "PASS", []) == "STOPPED"
    assert (
        classify_outcome(
            0, "PASS", [_issue("A2-005", "WHITESPACE", "WARNING")]
        )
        == "FLAGGED"
    )
    assert (
        classify_outcome(
            0, "PASS", [_issue("DATA-INPUT-001", "DATA-INPUT-001", "REVIEW")]
        )
        == "FLAGGED"
    )
    assert classify_outcome(0, "PASS", []) == "SILENT"
    assert classify_outcome(2, "ERROR", []) == "ERROR"


def test_new_findings_are_relative_to_clean_finding_keys():
    clean = [_issue("DATA-INPUT-001", "DATA-INPUT-001", "REVIEW")]
    clean_keys = _finding_keys(clean)
    same = _issue("DATA-INPUT-001", "DATA-INPUT-001", "REVIEW", "different text")
    escalated = _issue("DATA-INPUT-001", "DATA-INPUT-001", "WARNING")
    unrelated = _issue("A2-005", "WHITESPACE", "WARNING")

    new = _new_findings(
        _audit(same, escalated, unrelated), clean_keys
    )
    assert [issue["severity"] for issue in new] == ["WARNING", "WARNING"]
    assert {issue["rule_id"] for issue in new} == {
        "DATA-INPUT-001",
        "A2-005",
    }


def test_rule_outcome_and_severity_read_checks_and_issues():
    check_only = _audit(
        checks=[{"rule_id": "A2-013", "outcome": "PASS"}]
    )
    assert _rule_outcome(check_only, "A2-013") == "PASS"
    assert _rule_severity(check_only, "A2-013") == "PASS"

    not_performed = _audit(
        checks=[{"rule_id": "A2-013", "outcome": "NOT_PERFORMED"}]
    )
    assert _rule_outcome(not_performed, "A2-013") == "NOT_PERFORMED"
    assert _rule_severity(not_performed, "A2-013") == "NOT_PERFORMED"

    issue_only = _audit(_issue("A2-010", "STRANDEDNESS_UNKNOWN", "WARNING"))
    assert _rule_severity(issue_only, "A2-010") == "WARNING"


def test_correct_code_uses_only_new_rule_ids():
    audit = _audit(
        _issue("DATA-INPUT-001", "DATA-INPUT-001", "REVIEW"),
        _issue("A2-004", "DUPLICATE_SAMPLE_ID", "BLOCK"),
    )
    correct, met, behavior = _judge(
        fault_id="R1_duplicate_sample_id",
        expected_codes=("A2-004",),
        new_rule_ids={"A2-004"},
        detected="yes",
        audit=audit,
        same_strandedness_severity=None,
    )
    assert (correct, met, behavior) == ("yes", "yes", "code")

    correct, met, behavior = _judge(
        fault_id="R1_duplicate_sample_id",
        expected_codes=("A2-004",),
        new_rule_ids={"A2-999"},
        detected="yes",
        audit=audit,
        same_strandedness_severity=None,
    )
    assert (correct, met, behavior) == ("no", "no", "code")


def test_no_code_faults_judge_detection_only(monkeypatch):
    # Independent of the real table: force an empty expectation for this fault.
    monkeypatch.setitem(run_eval.EXPECTED_CODE_TABLE, "F5_wrong_gene_id", ())
    correct, met, behavior = _judge(
        fault_id="F5_wrong_gene_id",
        expected_codes=(),
        new_rule_ids=set(),
        detected="no",
        audit=None,
        same_strandedness_severity=None,
    )
    assert (correct, met, behavior) == ("NA", "no", "no_code")

    correct, met, behavior = _judge(
        fault_id="F5_wrong_gene_id",
        expected_codes=(),
        new_rule_ids={"A2-999"},
        detected="yes",
        audit=None,
        same_strandedness_severity=None,
    )
    assert (correct, met, behavior) == ("NA", "yes", "no_code")


def test_not_counted_faults_are_not_judged():
    correct, met, behavior = _judge(
        fault_id="F1b_swap_within_subject",
        expected_codes=(),
        new_rule_ids=set(),
        detected="NA",
        audit=None,
        same_strandedness_severity=None,
    )
    assert (correct, met, behavior) == ("NA", "NA", "not_counted")


def test_r8_expected_behavior_is_not_performed_or_review_never_pass():
    pass_audit = _audit(
        checks=[{"rule_id": "A2-013", "outcome": "PASS"}]
    )
    correct, met, behavior = _judge(
        fault_id="R8_blank_batch",
        expected_codes=("A2-013",),
        new_rule_ids=set(),
        detected="yes",
        audit=pass_audit,
        same_strandedness_severity=None,
    )
    assert (correct, met, behavior) == ("NA", "no", "batch_not_pass")

    not_performed_audit = _audit(
        checks=[{"rule_id": "A2-013", "outcome": "NOT_PERFORMED"}]
    )
    correct, met, behavior = _judge(
        fault_id="R8_blank_batch",
        expected_codes=("A2-013",),
        new_rule_ids=set(),
        detected="yes",
        audit=not_performed_audit,
        same_strandedness_severity=None,
    )
    assert (correct, met, behavior) == ("NA", "yes", "batch_not_pass")

    review_audit = _audit(
        _issue("A2-013", "BATCH_CONFOUNDING", "REVIEW")
    )
    correct, met, behavior = _judge(
        fault_id="R8_blank_batch",
        expected_codes=("A2-013",),
        new_rule_ids={"A2-013"},
        detected="yes",
        audit=review_audit,
        same_strandedness_severity=None,
    )
    assert (correct, met, behavior) == ("NA", "yes", "batch_not_pass")


def test_r9_expected_behavior_compares_blank_and_unknown_severity():
    correct, met, behavior = _judge(
        fault_id="R9_blank_strandedness",
        expected_codes=("A2-010",),
        new_rule_ids=set(),
        detected="yes",
        audit=None,
        same_strandedness_severity=False,
    )
    assert (correct, met, behavior) == ("NA", "no", "same_strandedness_severity")

    correct, met, behavior = _judge(
        fault_id="R9_blank_strandedness",
        expected_codes=("A2-010",),
        new_rule_ids=set(),
        detected="yes",
        audit=None,
        same_strandedness_severity=True,
    )
    assert (correct, met, behavior) == ("NA", "yes", "same_strandedness_severity")


def test_work_dir_is_per_process_and_cleanup_is_scoped(tmp_path, monkeypatch):
    assert run_eval.WORK_DIR.name == f"_work_{os.getpid()}"
    own = tmp_path / f"_work_{os.getpid()}"
    sibling = tmp_path / "_work_999999"
    own.mkdir()
    sibling.mkdir()
    (own / "marker.txt").write_text("own", encoding="utf-8")
    (sibling / "marker.txt").write_text("sibling", encoding="utf-8")

    monkeypatch.setattr(run_eval, "WORK_DIR", own)
    run_eval._remove_own_work_dir()

    assert not own.exists()
    assert (sibling / "marker.txt").read_text(encoding="utf-8") == "sibling"


def test_run_evaluation_removes_own_work_dir_on_failure(tmp_path, monkeypatch):
    own = tmp_path / f"_work_{os.getpid()}"
    monkeypatch.setattr(run_eval, "WORK_DIR", own)

    def fail_clean(dataset: str) -> dict:
        raise FileNotFoundError(f"clean_run3 for {dataset}")

    monkeypatch.setattr(run_eval, "_run_clean", fail_clean)
    with pytest.raises(FileNotFoundError, match="clean_run3"):
        run_eval.run_evaluation()

    assert not own.exists()


def test_lock_refuses_live_pid_and_takes_over_stale_pid(tmp_path):
    lock = tmp_path / "run_eval.lock"
    lock.write_text(str(os.getpid()), encoding="utf-8")

    assert run_eval._acquire_run_lock(lock) is False
    assert lock.read_text(encoding="utf-8") == str(os.getpid())

    lock.write_text("2147483647", encoding="utf-8")
    assert run_eval._pid_is_running(2147483647) is False
    assert run_eval._acquire_run_lock(lock) is True
    assert lock.read_text(encoding="utf-8") == str(os.getpid())

    run_eval._release_run_lock(lock)
    assert not lock.exists()


def test_stale_lock_from_killed_process_is_cleared(tmp_path):
    lock = tmp_path / "run_eval.lock"
    script = (
        "import os, pathlib, sys, time; "
        "pathlib.Path(sys.argv[1]).write_text("
        "str(os.getpid()), encoding='utf-8'); "
        "time.sleep(60)"
    )
    process = subprocess.Popen(
        [sys.executable, "-c", script, str(lock)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(200):
            if lock.exists():
                break
            time.sleep(0.05)
        assert lock.exists(), "lock holder did not write the lock file"
        dead_pid = int(lock.read_text(encoding="utf-8"))
        assert dead_pid == process.pid
    finally:
        process.kill()
        process.wait(timeout=10)

    assert run_eval._pid_is_running(dead_pid) is False
    assert lock.exists(), "killed process should leave the lock file"
    assert run_eval._acquire_run_lock(lock) is True
    assert lock.read_text(encoding="utf-8") == str(os.getpid())

    run_eval._release_run_lock(lock)
    assert not lock.exists()


def test_main_stops_before_results_when_another_run_is_active(
    tmp_path, monkeypatch, capsys
):
    lock = tmp_path / "run_eval.lock"
    lock.write_text(str(os.getpid()), encoding="utf-8")
    csv_path = tmp_path / "results.csv"
    md_path = tmp_path / "results.md"
    csv_path.write_text("old csv", encoding="utf-8")
    md_path.write_text("old md", encoding="utf-8")

    monkeypatch.setattr(run_eval, "LOCK_PATH", lock)
    monkeypatch.setattr(run_eval, "RESULTS_CSV", csv_path)
    monkeypatch.setattr(run_eval, "RESULTS_MD", md_path)

    def must_not_run() -> None:
        raise AssertionError("run_evaluation must not be called")

    monkeypatch.setattr(run_eval, "run_evaluation", must_not_run)

    assert run_eval.main([]) == 0
    captured = capsys.readouterr()
    assert "ANOTHER RUN ACTIVE" in captured.out
    assert csv_path.read_text(encoding="utf-8") == "old csv"
    assert md_path.read_text(encoding="utf-8") == "old md"


def test_main_failure_prepends_failed_line_and_renames_csv(
    tmp_path, monkeypatch, capsys
):
    lock = tmp_path / "run_eval.lock"
    csv_path = tmp_path / "results.csv"
    stale_path = tmp_path / "results.csv.stale"
    md_path = tmp_path / "results.md"
    csv_path.write_text("old csv", encoding="utf-8")
    md_path.write_text("# old report\n", encoding="utf-8")

    monkeypatch.setattr(run_eval, "LOCK_PATH", lock)
    monkeypatch.setattr(run_eval, "RESULTS_CSV", csv_path)
    monkeypatch.setattr(run_eval, "RESULTS_MD", md_path)
    monkeypatch.setattr(run_eval, "STALE_CSV", stale_path)

    def fail_run() -> None:
        raise FileNotFoundError("clean_run3")

    monkeypatch.setattr(run_eval, "run_evaluation", fail_run)

    assert run_eval.main([]) == 0
    assert not csv_path.exists()
    assert stale_path.read_text(encoding="utf-8") == "old csv"
    text = md_path.read_text(encoding="utf-8")
    assert text.splitlines()[0] == "RUN FAILED: FileNotFoundError: clean_run3"
    assert "# old report" in text
    assert not lock.exists()
    captured = capsys.readouterr()
    assert "RUN FAILED: FileNotFoundError: clean_run3" in captured.out


def test_main_failure_overwrites_csv_when_rename_fails(
    tmp_path, monkeypatch, capsys
):
    lock = tmp_path / "run_eval.lock"
    csv_path = tmp_path / "results.csv"
    md_path = tmp_path / "results.md"
    csv_path.write_text("old csv", encoding="utf-8")
    md_path.write_text("# old report\n", encoding="utf-8")

    monkeypatch.setattr(run_eval, "LOCK_PATH", lock)
    monkeypatch.setattr(run_eval, "RESULTS_CSV", csv_path)
    monkeypatch.setattr(run_eval, "RESULTS_MD", md_path)

    def fail_run() -> None:
        raise PermissionError("rename blocked")

    def fail_rename() -> None:
        raise PermissionError("rename blocked")

    monkeypatch.setattr(run_eval, "run_evaluation", fail_run)
    monkeypatch.setattr(run_eval, "_rename_stale_csv", fail_rename)

    assert run_eval.main([]) == 0
    assert csv_path.read_text(encoding="utf-8").startswith("RUN FAILED:")
    assert (
        md_path.read_text(encoding="utf-8").splitlines()[0]
        == "RUN FAILED: PermissionError: rename blocked"
    )
    captured = capsys.readouterr()
    assert "RUN FAILED while renaming results.csv" in captured.err
