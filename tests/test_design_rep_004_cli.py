"""CLI tests for DESIGN-REP-004: subject reuse within one condition."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_BASE = PROJECT_ROOT / "data" / "eval_base" / "synthetic"


def prepare_synthetic(tmp_path: Path) -> Path:
    """Copy the clean synthetic base into tmp_path; never edit data/."""
    target = tmp_path / "synthetic"
    target.mkdir()
    for name in ("metadata.tsv", "counts.tsv", "config.yaml"):
        shutil.copy2(SYNTHETIC_BASE / name, target / name)
    return target


def run_cli(input_dir: Path, out_dir: Path) -> dict:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent2",
            "--metadata",
            str(input_dir / "metadata.tsv"),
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
    return json.loads(audit_path.read_text(encoding="utf-8"))


def issues_for(audit: dict, rule_id: str) -> list[dict]:
    return [issue for issue in audit["issues"] if issue["rule_id"] == rule_id]


def checks_for(audit: dict, rule_id: str) -> list[dict]:
    return [check for check in audit["checks"] if check["rule_id"] == rule_id]


def test_cli_reports_one_repeated_subject(tmp_path: Path) -> None:
    input_dir = prepare_synthetic(tmp_path)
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
    md.loc[selected, "condition"] = "control"
    md.to_csv(
        metadata_path,
        sep="\t",
        index=False,
        encoding="utf-8",
        lineterminator="\n",
    )

    audit = run_cli(input_dir, tmp_path / "out")

    issues = issues_for(audit, "DESIGN-REP-004")
    assert len(issues) == 1
    issue = issues[0]
    assert issue["code"] == "DESIGN-REP-004"
    assert issue["severity"] == "WARNING"
    assert "1 subject-condition group(s)" in issue["message"]
    assert "condition 'control' / subject 'S01' (2 rows)" in issue["message"]
    checks = checks_for(audit, "DESIGN-REP-004")
    assert len(checks) == 1
    assert checks[0]["outcome"] == "WARNING"


def test_cli_clean_synthetic_has_no_design_rep_004_issue(tmp_path: Path) -> None:
    input_dir = prepare_synthetic(tmp_path)

    audit = run_cli(input_dir, tmp_path / "out")

    assert issues_for(audit, "DESIGN-REP-004") == []
    checks = checks_for(audit, "DESIGN-REP-004")
    assert len(checks) == 1
    assert checks[0]["outcome"] == "PASS"
