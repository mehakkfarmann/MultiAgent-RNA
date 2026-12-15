"""Tests for DESIGN-REP-004: subject reuse within one condition."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from agent2.checks import AuditResult, check_design_subject_reuse

DATA = Path(__file__).resolve().parents[1] / "data" / "eval_base"


def run_check(md: pd.DataFrame) -> tuple[int, AuditResult]:
    result = AuditResult()
    evaluated = check_design_subject_reuse(md, result)
    return evaluated, result


def findings(result: AuditResult) -> list:
    return [issue for issue in result.issues if issue.code == "DESIGN-REP-004"]


def read_base(name: str) -> pd.DataFrame:
    return pd.read_csv(
        DATA / name / "metadata.tsv",
        sep="\t",
        dtype=str,
        keep_default_na=False,
        encoding="utf-8",
    )


def test_one_repeated_subject_is_warned_with_evidence() -> None:
    md = pd.DataFrame(
        {
            "sample_id": ["S1", "S2", "S3", "S4"],
            "condition": ["control", "control", "treated", "treated"],
            "subject_id": ["D1", "D1", "D2", "D3"],
        }
    )

    evaluated, result = run_check(md)

    assert evaluated == 2
    issues = findings(result)
    assert len(issues) == 1
    issue = issues[0]
    assert issue.rule_id == "DESIGN-REP-004"
    assert issue.severity == "WARNING"
    assert issue.status == "CONFIRMED"
    assert issue.affected == "subject_id"
    assert "1 subject-condition group(s)" in issue.message
    assert "condition 'control' / subject 'D1' (2 rows)" in issue.message
    assert (
        "Per condition: 'control' 2 sample(s) / 1 unique subject(s); "
        "'treated' 2 sample(s) / 2 unique subject(s)."
    ) in issue.message
    assert issue.observed.startswith(
        "1 affected subject-condition group(s); per condition:"
    )


def test_many_repeated_subjects_show_first_five_and_a_count() -> None:
    rows = []
    for index in range(8):
        subject = f"D{index}"
        for repeat in range(2):
            rows.append(
                {
                    "sample_id": f"{subject}_control_{repeat}",
                    "condition": "control",
                    "subject_id": subject,
                }
            )
        rows.append(
            {
                "sample_id": f"{subject}_treated",
                "condition": "treated",
                "subject_id": subject,
            }
        )

    evaluated, result = run_check(pd.DataFrame(rows))

    assert evaluated == 2
    issues = findings(result)
    assert len(issues) == 1
    message = issues[0].message
    assert "8 subject-condition group(s)" in message
    for subject in ("D0", "D1", "D2", "D3", "D4"):
        assert f"subject '{subject}'" in message
    assert "subject 'D5'" not in message
    assert "and 3 more" in message
    assert (
        "Per condition: 'control' 16 sample(s) / 8 unique subject(s); "
        "'treated' 8 sample(s) / 8 unique subject(s)."
    ) in message


@pytest.mark.parametrize("base", ["synthetic", "airway"])
def test_clean_base_has_no_finding(base: str) -> None:
    md = read_base(base)

    evaluated, result = run_check(md)

    assert evaluated == 2
    assert findings(result) == []
    assert result.checks == []


def test_paired_design_one_sample_per_condition_has_no_finding() -> None:
    md = pd.DataFrame(
        {
            "sample_id": ["D1_c", "D1_t", "D2_c", "D2_t"],
            "condition": ["control", "treated", "control", "treated"],
            "subject_id": ["D1", "D1", "D2", "D2"],
        }
    )

    evaluated, result = run_check(md)

    assert evaluated == 2
    assert findings(result) == []
    assert result.checks == []


def test_missing_subject_id_is_not_performed() -> None:
    md = pd.DataFrame(
        {
            "sample_id": ["S1", "S2"],
            "condition": ["control", "treated"],
        }
    )

    evaluated, result = run_check(md)

    assert evaluated == 0
    assert result.issues == []
    assert len(result.checks) == 1
    check = result.checks[0]
    assert check.rule_id == "DESIGN-REP-004"
    assert check.outcome == "NOT_PERFORMED"
    assert check.status == "NOT_APPLICABLE"
    assert "subject_id column is missing" in check.reason


def test_all_blank_subject_id_is_not_performed() -> None:
    md = pd.DataFrame(
        {
            "sample_id": ["S1", "S2", "S3"],
            "condition": ["control", "control", "treated"],
            "subject_id": ["", "   ", ""],
        }
    )

    evaluated, result = run_check(md)

    assert evaluated == 0
    assert result.issues == []
    assert len(result.checks) == 1
    check = result.checks[0]
    assert check.rule_id == "DESIGN-REP-004"
    assert check.outcome == "NOT_PERFORMED"
    assert check.status == "NOT_APPLICABLE"
    assert "subject_id is missing or blank in every metadata row" in check.reason
