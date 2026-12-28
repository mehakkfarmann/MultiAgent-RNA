"""T30: an analysis type without a verified adapter must not get PROCEED."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent2.cli import run
from agent2.config import AuditConfig
from agent2.decisions import build_decision_model, task_specs
from tests._identity_fixture import write_identity_manifest_from_tsv

ROOT = Path(__file__).resolve().parents[1]
METADATA = ROOT / "data" / "example_clean" / "metadata.tsv"
COUNTS = ROOT / "data" / "example_clean" / "counts.tsv"


def _config(analysis_type: str) -> AuditConfig:
    return AuditConfig(
        analysis_type=analysis_type,
        input_data_type="raw_counts",
        design_variables=("condition", "batch"),
        pairing_variable="subject_id",
        design_type="paired",
    )


def _tasks(audit: dict) -> dict[str, dict]:
    return {task["task"]: task for task in audit["task_decisions"]}


@pytest.mark.parametrize("analysis_type", ["edger", "limma_voom"])
def test_unsupported_analysis_type_is_not_assessed_and_held(
    tmp_path, analysis_type
):
    out = tmp_path / analysis_type
    code = run(METADATA, COUNTS, out, config=_config(analysis_type))
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    tasks = _tasks(audit)

    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert (
        tasks["differential_expression"]["validation_status"]
        == "UNASSESSED_PREREQUISITE"
    )
    unassessed = tasks["differential_expression"][
        "unassessed_mandatory_prerequisites"
    ]
    assert any("DESIGN-MODEL-001" in item["rule_ids"] for item in unassessed)
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    adapter_checks = [
        check
        for check in audit["checks"]
        if check["rule_id"] == "DESIGN-MODEL-001"
    ]
    assert len(adapter_checks) == 1
    assert adapter_checks[0]["outcome"] == "NOT_PERFORMED"
    assert "verified adapter" in adapter_checks[0]["reason"].lower()
    assert not (out / "metadata_clean.tsv").exists()


def test_supported_analysis_type_clean_control_proceeds(tmp_path):
    out = tmp_path / "deseq2"
    manifest = write_identity_manifest_from_tsv(
        COUNTS, tmp_path / "identity_manifest.tsv"
    )
    code = run(
        METADATA,
        COUNTS,
        out,
        config=_config("deseq2"),
        identity_manifest=manifest,
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    tasks = _tasks(audit)

    # The adapter is supported (DESIGN-MODEL-001 PASS), but deseq2 without
    # design_formula holds differential_expression via DESIGN-MODEL-003.
    assert code == 1
    assert audit["release_decision"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert any(
        "DESIGN-MODEL-003" in item["rule_ids"]
        for item in tasks["differential_expression"][
            "unassessed_mandatory_prerequisites"
        ]
    )
    adapter_checks = [
        check
        for check in audit["checks"]
        if check["rule_id"] == "DESIGN-MODEL-001"
    ]
    assert adapter_checks and adapter_checks[0]["outcome"] == "PASS"
    assert not (out / "metadata_clean.tsv").exists()


def test_suppressed_model_check_holds_fit_and_preserves_export():
    config = _config("deseq2")
    checks = []
    for task in task_specs(config):
        for group in task["mandatory_groups"]:
            for rule_id in group:
                if rule_id == "DESIGN-MODEL-001":
                    continue
                checks.append(
                    {
                        "rule_id": rule_id,
                        "outcome": "PASS",
                        "reason": "",
                        "observed": "assessed",
                    }
                )

    model = build_decision_model([], checks, config, "revision-t30")
    tasks = {task["task"]: task for task in model["task_decisions"]}

    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert (
        tasks["differential_expression"]["validation_status"]
        == "UNASSESSED_PREREQUISITE"
    )
    assert model["release_decision"]["decision"] == "HOLD"
    assert model["release_decision"]["metadata_clean_export_allowed"] is False
