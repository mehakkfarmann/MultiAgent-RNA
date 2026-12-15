"""CLI test for A2-013 when batch is blank in every row."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_BASE = PROJECT_ROOT / "data" / "eval_base" / "synthetic"


def test_blank_batch_is_not_performed(tmp_path: Path) -> None:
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
    md["batch"] = ""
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

    checks = [check for check in audit["checks"] if check["rule_id"] == "A2-013"]
    assert len(checks) == 1
    check = checks[0]
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "NOT_APPLICABLE"
    assert check["reason"] == "batch is blank in every row"

    not_performed = [
        entry
        for entry in audit["not_performed"]
        if entry["rule_id"] == "A2-013"
    ]
    assert len(not_performed) == 1
    assert not_performed[0]["reason"] == "batch is blank in every row"
    assert [
        issue for issue in audit["issues"] if issue["rule_id"] == "A2-013"
    ] == []
