"""CLI test for A2-010 when strandedness is blank in every row."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_BASE = PROJECT_ROOT / "data" / "eval_base" / "synthetic"


def test_blank_strandedness_warns(tmp_path: Path) -> None:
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
    md["strandedness"] = [
        "" if index % 2 == 0 else "   " for index in range(len(md))
    ]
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
        issue for issue in audit["issues"] if issue["rule_id"] == "A2-010"
    ]
    assert len(issues) == 1
    issue = issues[0]
    assert issue["code"] == "STRANDEDNESS_UNKNOWN"
    assert issue["severity"] == "WARNING"
    assert issue["status"] == "UNKNOWN"
    assert issue["message"] == (
        f"Strandedness is blank for {len(md)} sample(s)."
    )

    checks = [check for check in audit["checks"] if check["rule_id"] == "A2-010"]
    assert len(checks) == 1
    assert checks[0]["outcome"] == "WARNING"
