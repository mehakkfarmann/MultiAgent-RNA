"""Per-check exception isolation: earlier findings survive and ERROR is explicit."""

from __future__ import annotations

import json
from pathlib import Path

from agent2.cli import run
from agent2.config import AuditConfig

ROOT = Path(__file__).resolve().parents[1]
CONFIG = AuditConfig(
    analysis_type="deseq2",
    input_data_type="raw_counts",
    design_variables=("condition", "batch"),
    pairing_variable="subject_id",
    design_type="paired",
)


def _run_bad(tmp_path: Path) -> tuple[int, dict, Path]:
    out = tmp_path / "out"
    code = run(
        ROOT / "data" / "example_bad" / "metadata.tsv",
        ROOT / "data" / "example_bad" / "counts.tsv",
        out,
        config=CONFIG,
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    return code, audit, out


def _check(audit: dict, rule_id: str) -> dict:
    return next(
        check for check in audit["checks"] if check["rule_id"] == rule_id
    )


def _check_errors(audit: dict) -> list[dict]:
    return [issue for issue in audit["issues"] if issue["code"] == "CHECK_ERROR"]


def test_failing_run_rule_keeps_earlier_findings(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("synthetic A2-017 failure")

    monkeypatch.setattr("agent2.cli.check_counts_values", boom)
    code, audit, out = _run_bad(tmp_path)

    assert code == 2
    assert audit["verdict"] == "ERROR"
    codes = {issue["code"] for issue in audit["issues"]}
    assert "DUPLICATE_SAMPLE_ID" in codes

    failed = _check(audit, "A2-017")
    assert failed["outcome"] == "ERROR"
    assert "synthetic A2-017 failure" in failed["reason"]

    later = _check(audit, "A2-018")
    assert later["outcome"] != "ERROR"
    assert _check(audit, "A2-020")["outcome"] == "ERROR"

    errors = _check_errors(audit)
    assert len(errors) == 1
    assert "A2-017" in errors[0]["message"]

    report = (out / "audit_report.md").read_text(encoding="utf-8")
    assert "## Errors" in report
    assert "A2-017" in report
    assert not (out / "metadata_clean.tsv").exists()
    assert not (out / "data_dictionary.md").exists()


def test_failing_direct_check_keeps_earlier_findings(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise ValueError("synthetic DATA-INPUT-001 failure")

    monkeypatch.setattr("agent2.cli.check_data_input", boom)
    code, audit, out = _run_bad(tmp_path)

    assert code == 2
    assert audit["verdict"] == "ERROR"
    codes = {issue["code"] for issue in audit["issues"]}
    assert "DUPLICATE_SAMPLE_ID" in codes

    failed = _check(audit, "DATA-INPUT-001")
    assert failed["outcome"] == "ERROR"
    assert "synthetic DATA-INPUT-001 failure" in failed["reason"]

    assert _check(audit, "A2-017")["outcome"] != "ERROR"
    assert _check(audit, "A2-018")["outcome"] != "ERROR"
    assert _check(audit, "A2-020")["outcome"] == "ERROR"

    errors = _check_errors(audit)
    assert len(errors) == 1
    assert "DATA-INPUT-001" in errors[0]["message"]

    report = (out / "audit_report.md").read_text(encoding="utf-8")
    assert "## Errors" in report
    assert "DATA-INPUT-001" in report
    assert not (out / "metadata_clean.tsv").exists()
    assert not (out / "data_dictionary.md").exists()
