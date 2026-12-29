"""Tests for the mandatory Step 2 analysis configuration."""

from __future__ import annotations

import json
from pathlib import Path

from agent2.cli import run
from agent2.config import AuditConfig
from tests._identity_fixture import write_identity_manifest_from_tsv

ROOT = Path(__file__).resolve().parents[1]
METADATA = ROOT / "data" / "example_clean" / "metadata.tsv"
COUNTS = ROOT / "data" / "example_clean" / "counts.tsv"


def _audit(out: Path) -> dict:
    return json.loads((out / "audit.json").read_text(encoding="utf-8"))


def test_missing_mandatory_config_exits_2(tmp_path):
    out = tmp_path / "out"
    assert run(METADATA, COUNTS, out) == 2
    assert not (out / "metadata_clean.tsv").exists()
    audit = _audit(out)
    assert audit["verdict"] == "ERROR"
    error = [issue for issue in audit["issues"] if issue["code"] == "CHECK_ERROR"]
    assert error
    assert "Missing mandatory configuration" in error[0]["message"]


def test_yaml_config_is_loaded_and_recorded(tmp_path):
    out = tmp_path / "out"
    manifest = write_identity_manifest_from_tsv(
        COUNTS, tmp_path / "identity_manifest.tsv"
    )
    assert (
        run(
            METADATA,
            COUNTS,
            out,
            config_path=ROOT / "data" / "example_config.yaml",
            identity_manifest=manifest,
        )
        == 1
    )
    audit = _audit(out)
    assert audit["config"] == {
        "analysis_type": "deseq2",
        "input_data_type": "raw_counts",
        "design_variables": ["condition", "batch"],
        "design_type": "paired",
        "pairing_variable": "subject_id",
        "processing_description": None,
        "outlier_mad": 3.0,
        "design_formula": None,
        "column_types": {},
        "rscript_path": None,
    }


def test_cli_style_options_are_accepted(tmp_path):
    out = tmp_path / "out"
    manifest = write_identity_manifest_from_tsv(
        COUNTS, tmp_path / "identity_manifest.tsv"
    )
    assert (
        run(
            METADATA,
            COUNTS,
            out,
            analysis_type="deseq2",
            input_data_type="raw_counts",
            design_variables=["condition"],
            pairing_variable="subject_id",
            design_type="paired",
            identity_manifest=manifest,
        )
        == 1
    )
    audit = _audit(out)
    assert audit["config"]["design_variables"] == ["condition"]
    assert audit["config"]["pairing_variable"] == "subject_id"


def test_invalid_analysis_type_exits_2(tmp_path):
    out = tmp_path / "out"
    assert (
        run(
            METADATA,
            COUNTS,
            out,
            config=AuditConfig(
                analysis_type="not_a_tool",
                input_data_type="raw_counts",
                design_variables=("condition",),
                design_type="unpaired",
            ),
        )
        == 2
    )
    audit = _audit(out)
    assert audit["verdict"] == "ERROR"
    assert any(
        "analysis_type must be one of" in issue["message"]
        for issue in audit["issues"]
    )


def test_missing_declared_design_column_blocks(tmp_path):
    out = tmp_path / "out"
    assert (
        run(
            METADATA,
            COUNTS,
            out,
            config=AuditConfig(
                analysis_type="deseq2",
                input_data_type="raw_counts",
                design_variables=("condition", "treatment"),
                pairing_variable="subject_id",
                design_type="paired",
            ),
        )
        == 1
    )
    audit = _audit(out)
    assert audit["verdict"] == "FAIL"
    issue = [i for i in audit["issues"] if i["code"] == "MISSING_COLUMNS"]
    assert issue and "treatment" in issue[0]["message"]
    assert not (out / "metadata_clean.tsv").exists()


def test_missing_pairing_column_blocks_instead_of_not_performed(tmp_path):
    out = tmp_path / "out"
    assert (
        run(
            METADATA,
            COUNTS,
            out,
            config=AuditConfig(
                analysis_type="deseq2",
                input_data_type="raw_counts",
                design_variables=("condition", "batch"),
                pairing_variable="donor",
                design_type="paired",
            ),
        )
        == 1
    )
    audit = _audit(out)
    issue = [i for i in audit["issues"] if i["code"] == "MISSING_COLUMNS"]
    assert issue and "donor" in issue[0]["message"]
    pair_check = [
        c for c in audit["checks"] if c["rule_id"] == "DESIGN-PAIR-001"
    ][0]
    assert pair_check["outcome"] == "NOT_PERFORMED"


def test_output_path_that_is_a_file_exits_2_without_traceback(tmp_path, capsys):
    out = tmp_path / "out"
    out.write_text("not a directory", encoding="utf-8")

    assert (
        run(
            METADATA,
            COUNTS,
            out,
            config=AuditConfig(
                analysis_type="deseq2",
                input_data_type="raw_counts",
                design_variables=("condition", "batch"),
                pairing_variable="subject_id",
                design_type="paired",
            ),
        )
        == 2
    )

    captured = capsys.readouterr()
    assert "Cannot prepare output directory" in captured.out
    assert "Traceback" not in captured.err


def test_error_report_write_failure_is_reported_cleanly(
    tmp_path, monkeypatch, capsys
):
    def boom(*args, **kwargs):
        raise OSError("synthetic write failure")

    monkeypatch.setattr("agent2.cli._write_outputs", boom)
    out = tmp_path / "out"

    assert run(METADATA, COUNTS, out) == 2

    captured = capsys.readouterr()
    assert "Missing mandatory configuration" in captured.out
    assert "Could not write audit/report" in captured.out
    assert "synthetic write failure" in captured.out
    assert "Traceback" not in captured.err
    assert not (out / "audit.json").exists()
