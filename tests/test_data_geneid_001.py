"""Tests for DATA-GENEID-001: Ensembl gene ID version suffixes."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

from agent2.checks import AuditResult, check_gene_id_versions

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_BASE = PROJECT_ROOT / "data" / "eval_base" / "synthetic"


def _counts(*gene_ids: str) -> pd.DataFrame:
    return pd.DataFrame({"gene_id": list(gene_ids), "S1": [1] * len(gene_ids)})


def _issues(result: AuditResult) -> list:
    return [issue for issue in result.issues if issue.rule_id == "DATA-GENEID-001"]


def _checks(result: AuditResult) -> list:
    return [check for check in result.checks if check.rule_id == "DATA-GENEID-001"]


def test_mixed_versions_warns_with_counts_and_examples() -> None:
    result = AuditResult()
    counts = _counts(
        "ENSG00000000001.5",
        "ENSG00000000002.5",
        "ENSG00000000003",
        "ENSG00000000004",
    )

    assert check_gene_id_versions(counts, result) is True

    issues = _issues(result)
    assert len(issues) == 1
    issue = issues[0]
    assert issue.code == "GENE_ID_VERSION"
    assert issue.severity == "WARNING"
    assert "2 versioned and 2 unversioned" in issue.message
    assert "ENSG00000000001.5" in issue.message
    assert "ENSG00000000002.5" in issue.message


def test_all_versioned_is_review() -> None:
    result = AuditResult()
    counts = _counts(
        "ENSG00000000001.5",
        "ENSG00000000002.14",
        "ENSMUSG00000000003.1",
    )

    assert check_gene_id_versions(counts, result) is True

    issues = _issues(result)
    assert len(issues) == 1
    issue = issues[0]
    assert issue.code == "GENE_ID_VERSION"
    assert issue.severity == "REVIEW"
    assert issue.legacy_severity == "info"
    assert issue.status == "UNVERIFIED"
    assert "3 versioned and 0 unversioned" in issue.message
    assert "match the annotation used later, or be stripped consistently" in (
        issue.message
    )


def test_no_versioned_ids_has_no_finding() -> None:
    result = AuditResult()
    counts = _counts(
        "ENSG00000000001",
        "ENSG00000000002",
        "ENSMUSG00000000003",
    )

    assert check_gene_id_versions(counts, result) is True
    assert result.issues == []
    assert result.checks == []


def test_gene_symbols_are_not_performed_never_pass() -> None:
    result = AuditResult()
    counts = _counts("TP53", "BRCA1", "EGFR", "MYC")

    assert check_gene_id_versions(counts, result) is False
    assert result.issues == []
    checks = _checks(result)
    assert len(checks) == 1
    check = checks[0]
    assert check.outcome == "NOT_PERFORMED"
    assert check.status == "NOT_APPLICABLE"
    assert "most gene_id values are not Ensembl-style" in check.reason
    assert "0 of 4 are Ensembl-style" in check.reason


def test_all_blank_ids_are_not_performed() -> None:
    result = AuditResult()
    counts = _counts("", "   ")

    assert check_gene_id_versions(counts, result) is False
    assert result.issues == []
    checks = _checks(result)
    assert len(checks) == 1
    assert checks[0].outcome == "NOT_PERFORMED"
    assert checks[0].reason == "Skipped because every gene_id value is blank."


def test_cli_reports_all_versioned_gene_ids(tmp_path: Path) -> None:
    input_dir = tmp_path / "synthetic"
    input_dir.mkdir()
    for name in ("metadata.tsv", "counts.tsv", "config.yaml"):
        shutil.copy2(SYNTHETIC_BASE / name, input_dir / name)

    counts_path = input_dir / "counts.tsv"
    counts = pd.read_csv(
        counts_path,
        sep="\t",
        dtype=str,
        keep_default_na=False,
        encoding="utf-8",
    )
    original_ids = counts["gene_id"].tolist()
    counts["gene_id"] = counts["gene_id"].astype(str) + ".5"
    counts.to_csv(
        counts_path,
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
            str(input_dir / "metadata.tsv"),
            "--counts",
            str(counts_path),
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
        issue for issue in audit["issues"] if issue["rule_id"] == "DATA-GENEID-001"
    ]
    assert len(issues) == 1
    issue = issues[0]
    assert issue["code"] == "GENE_ID_VERSION"
    assert issue["severity"] == "REVIEW"
    assert issue["status"] == "UNVERIFIED"
    assert f"{len(counts)} versioned and 0 unversioned" in issue["message"]
    for gene_id in original_ids[:5]:
        assert f"{gene_id}.5" in issue["message"]

    checks = [
        check for check in audit["checks"] if check["rule_id"] == "DATA-GENEID-001"
    ]
    assert len(checks) == 1
    assert checks[0]["outcome"] == "REVIEW"
