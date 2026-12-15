"""Tests for META-SEX-001: one sex value per subject."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

from agent2.checks import AuditResult, check_subject_sex_consistency

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_BASE = PROJECT_ROOT / "data" / "eval_base" / "synthetic"


def _metadata(rows: list[tuple[str, str, str]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["sample_id", "subject_id", "sex"])


def _issues(result: AuditResult) -> list:
    return [issue for issue in result.issues if issue.rule_id == "META-SEX-001"]


def _checks(result: AuditResult) -> list:
    return [check for check in result.checks if check.rule_id == "META-SEX-001"]


def test_conflicting_sex_warns_with_evidence() -> None:
    result = AuditResult()
    md = _metadata(
        [
            ("S1_a", "S1", "male"),
            ("S1_b", "S1", "female"),
            ("S2_a", "S2", "female"),
            ("S2_b", "S2", "female"),
        ]
    )

    assert check_subject_sex_consistency(md, result) is True

    issues = _issues(result)
    assert len(issues) == 1
    issue = issues[0]
    assert issue.code == "SUBJECT_SEX_CONFLICT"
    assert issue.severity == "WARNING"
    assert "1 subject_id value(s) have conflicting sex values" in issue.message
    assert "'S1' -> ['female', 'male']" in issue.message


def test_consistent_sex_has_no_finding() -> None:
    result = AuditResult()
    md = _metadata(
        [
            ("S1_a", "S1", "male"),
            ("S1_b", "S1", "male"),
            ("S2_a", "S2", "female"),
            ("S2_b", "S2", "female"),
        ]
    )

    assert check_subject_sex_consistency(md, result) is True
    assert result.issues == []


def test_case_only_difference_is_not_a_conflict() -> None:
    result = AuditResult()
    md = _metadata(
        [
            ("S1_a", "S1", "Male"),
            ("S1_b", "S1", "male"),
            ("S2_a", "S2", "FEMALE"),
            ("S2_b", "S2", "female"),
        ]
    )

    assert check_subject_sex_consistency(md, result) is True
    assert result.issues == []


def test_blank_and_placeholder_sex_values_are_ignored() -> None:
    result = AuditResult()
    md = _metadata(
        [
            ("S1_a", "S1", "male"),
            ("S1_b", "S1", ""),
            ("S1_c", "S1", "NA"),
            ("S1_d", "S1", "unknown"),
            ("S1_e", "S1", "none"),
            ("S2_a", "S2", "female"),
            ("S2_b", "S2", "female"),
        ]
    )

    assert check_subject_sex_consistency(md, result) is True
    assert result.issues == []


def test_missing_columns_are_not_performed() -> None:
    result = AuditResult()
    md = pd.DataFrame({"sample_id": ["a"], "sex": ["male"]})
    assert check_subject_sex_consistency(md, result) is False
    checks = _checks(result)
    assert len(checks) == 1
    assert checks[0].outcome == "NOT_PERFORMED"
    assert checks[0].reason == "Skipped because the subject_id column is missing."

    result = AuditResult()
    md = pd.DataFrame({"sample_id": ["a"], "subject_id": ["S1"]})
    assert check_subject_sex_consistency(md, result) is False
    checks = _checks(result)
    assert len(checks) == 1
    assert checks[0].outcome == "NOT_PERFORMED"
    assert checks[0].reason == "Skipped because the sex column is missing."


def test_no_usable_sex_value_is_not_performed() -> None:
    result = AuditResult()
    md = _metadata(
        [
            ("S1_a", "S1", ""),
            ("S1_b", "S1", "NA"),
            ("S1_c", "S1", "unknown"),
        ]
    )

    assert check_subject_sex_consistency(md, result) is False
    assert result.issues == []
    checks = _checks(result)
    assert len(checks) == 1
    assert checks[0].outcome == "NOT_PERFORMED"
    assert checks[0].reason == "Skipped because no usable sex value was found."


def test_single_row_subjects_are_not_performed() -> None:
    result = AuditResult()
    md = _metadata(
        [
            ("S1_a", "S1", "male"),
            ("S2_a", "S2", "female"),
        ]
    )

    assert check_subject_sex_consistency(md, result) is False
    assert result.issues == []
    checks = _checks(result)
    assert len(checks) == 1
    assert checks[0].outcome == "NOT_PERFORMED"
    assert "no subject_id has more than one usable sex row" in checks[0].reason


def test_conflict_evidence_lists_first_five_only() -> None:
    rows = []
    for index in range(6):
        rows.append((f"S{index}_a", f"S{index}", "male"))
        rows.append((f"S{index}_b", f"S{index}", "female"))
    result = AuditResult()

    assert check_subject_sex_consistency(_metadata(rows), result) is True

    issues = _issues(result)
    assert len(issues) == 1
    message = issues[0].message
    assert "6 subject_id value(s) have conflicting sex values" in message
    for index in range(5):
        assert f"'S{index}'" in message
    assert "'S5'" not in message


def test_cli_reports_conflicting_subject_sex(tmp_path: Path) -> None:
    input_dir = tmp_path / "synthetic"
    input_dir.mkdir()
    for name in ("metadata.tsv", "counts.tsv", "config.yaml"):
        shutil.copy2(SYNTHETIC_BASE / name, input_dir / name)

    metadata_path = input_dir / "metadata.tsv"
    md = pd.read_csv(
        metadata_path,
        sep="\t",
        dtype=str,
        keep_default_na=False,
        encoding="utf-8",
    )
    selected = md["sample_id"] == "S01_treated"
    assert int(selected.sum()) == 1
    md.loc[selected, "sex"] = "female"
    md.to_csv(
        metadata_path,
        sep="\t",
        index=False,
        encoding="utf-8",
        lineterminator="\n",
    )

    out_dir = tmp_path / "out"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent2",
            "--metadata",
            str(metadata_path),
            "--counts",
            str(input_dir / "counts.tsv"),
            "--config",
            str(input_dir / "config.yaml"),
            "--out",
            str(out_dir),
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    audit_path = out_dir / "audit.json"
    assert audit_path.is_file(), completed.stdout + completed.stderr
    audit = json.loads(audit_path.read_text(encoding="utf-8"))

    issues = [
        issue for issue in audit["issues"] if issue["rule_id"] == "META-SEX-001"
    ]
    assert len(issues) == 1
    issue = issues[0]
    assert issue["code"] == "SUBJECT_SEX_CONFLICT"
    assert issue["severity"] == "WARNING"
    assert "1 subject_id value(s) have conflicting sex values" in issue["message"]
    assert "'S01' -> ['female', 'male']" in issue["message"]

    checks = [
        check for check in audit["checks"] if check["rule_id"] == "META-SEX-001"
    ]
    assert len(checks) == 1
    assert checks[0]["outcome"] == "WARNING"
