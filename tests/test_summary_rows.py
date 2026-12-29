"""Summary rows in a count matrix gene_id must hold differential expression."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from agent2.checks import AuditResult, check_summary_rows
from agent2.cli import run
from agent2.config import AuditConfig
from agent2.decisions import MAJOR, build_decision_model, task_specs
from tests._identity_fixture import write_identity_manifest

SUMMARY_ROWS = (
    "N_unmapped",
    "N_multimapping",
    "N_noFeature",
    "N_ambiguous",
    "__no_feature",
    "__ambiguous",
    "__too_low_aQual",
    "__not_aligned",
    "__alignment_not_unique",
)
CONFIG = AuditConfig(
    analysis_type="deseq2",
    input_data_type="raw_counts",
    design_variables=("condition", "batch"),
    pairing_variable="subject_id",
    design_type="paired",
)


def base_metadata() -> pd.DataFrame:
    rows = []
    for i, donor in enumerate(["D1", "D2", "D3", "D4"]):
        for condition in ("control", "treated"):
            rows.append(
                {
                    "sample_id": f"{donor}_{condition}",
                    "condition": condition,
                    "biological_replicate_id": donor,
                    "subject_id": donor,
                    "organism": "human",
                    "genome": "GRCh38",
                    "library_layout": "paired",
                    "strandedness": "reverse",
                    "batch": "b1" if i < 2 else "b2",
                    "tissue": "lung",
                    "sex": "female" if i % 2 == 0 else "male",
                }
            )
    return pd.DataFrame(rows)


def counts_for(md: pd.DataFrame, gene_ids: list[str]) -> pd.DataFrame:
    data = {"gene_id": list(gene_ids)}
    for k, sample_id in enumerate(md["sample_id"]):
        data[sample_id] = [str(100 + 10 * k + gene) for gene in range(len(gene_ids))]
    return pd.DataFrame(data)


def write(md: pd.DataFrame, counts: pd.DataFrame, folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    metadata_path = folder / "metadata.tsv"
    counts_path = folder / "counts.tsv"
    md.to_csv(metadata_path, sep="\t", index=False)
    counts.to_csv(counts_path, sep="\t", index=False)
    return metadata_path, counts_path


def run_case(md, counts, tmp_path):
    metadata_path, counts_path = write(md, counts, tmp_path / "in")
    manifest = write_identity_manifest(
        counts, tmp_path / "in" / "identity_manifest.tsv"
    )
    out = tmp_path / "out"
    code = run(
        metadata_path,
        counts_path,
        out,
        config=CONFIG,
        identity_manifest=manifest,
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    report = (out / "audit_report.md").read_text(encoding="utf-8")
    return code, audit, report, counts_path


def issues_for_code(audit: dict, code: str) -> list[dict]:
    return [issue for issue in audit["issues"] if issue["code"] == code]


def task_by_id(audit: dict) -> dict[str, dict]:
    return {task["task"]: task for task in audit["task_decisions"]}


@pytest.mark.parametrize("summary_name", SUMMARY_ROWS)
def test_each_summary_row_is_held_as_its_own_finding(tmp_path, summary_name):
    md = base_metadata()
    gene_ids = [
        "ENSG000000001.1",
        "ENSG000000002.1",
        "ENSG000000003.1",
        summary_name,
    ]
    counts = counts_for(md, gene_ids)
    code, audit, report, counts_path = run_case(md, counts, tmp_path)

    assert code == 1
    issues = issues_for_code(audit, "SUMMARY_ROW")
    assert len(issues) == 1
    issue = issues[0]
    assert issue["rule_id"] == "DATA-SUMMARY-001"
    assert issue["severity"] == "BLOCK"
    assert issue["legacy_severity"] == "blocking"
    assert issue["spec_severity"] == MAJOR
    assert issue["status"] == "CONFIRMED"
    assert issue["affected"] == "gene_id"
    assert issue["affected_tasks"] == ["differential_expression"]
    assert summary_name in issue["message"]
    assert summary_name in issue["observed"]
    assert "remove" in issue["message"].lower()
    assert "remove" in issue["suggestion"].lower()
    assert "never removes or changes rows automatically" in issue["suggestion"]
    assert summary_name in report

    findings = [f for f in audit["findings"] if f["code"] == "SUMMARY_ROW"]
    assert len(findings) == 1
    finding = findings[0]
    assert finding["rule_id"] == "DATA-SUMMARY-001"
    assert finding["severity"] == MAJOR
    assert finding["tasks"] == ["differential_expression"]

    tasks = task_by_id(audit)
    assert finding["finding_id"] in tasks["differential_expression"]["finding_ids"]
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert any(
        "Major error finding(s) require Hold" in reason
        for reason in tasks["differential_expression"]["reasons"]
    )

    # The matrix is read only: the offending row remains in the supplied file.
    assert summary_name in counts_path.read_text(encoding="utf-8")
    assert audit["dataset"]["genes"] == len(gene_ids)


def test_normal_gene_ids_do_not_trigger_summary_row_finding(tmp_path):
    md = base_metadata()
    gene_ids = [
        "ENSG000000001.1",
        "ENSG000000002.1",
        "ENSG000000003.1",
        "TP53",
        "N_unmapped_normal",
    ]
    code, audit, _, _ = run_case(md, counts_for(md, gene_ids), tmp_path)

    assert code == 1
    assert issues_for_code(audit, "SUMMARY_ROW") == []
    assert [f for f in audit["findings"] if f["code"] == "SUMMARY_ROW"] == []
    check = next(
        check
        for check in audit["checks"]
        if check["rule_id"] == "DATA-SUMMARY-001"
    )
    assert check["outcome"] == "PASS"
    assert task_by_id(audit)["metadata_export"]["decision"] == "PROCEED"


def test_summary_row_preview_shows_at_most_five_and_preserves_file(tmp_path):
    md = base_metadata()
    counts = counts_for(md, list(SUMMARY_ROWS) + ["ENSG000000001.1"])
    metadata_path, counts_path = write(md, counts, tmp_path / "in")
    manifest = write_identity_manifest(
        counts, tmp_path / "in" / "identity_manifest.tsv"
    )
    before = counts_path.read_bytes()
    out = tmp_path / "out"
    code = run(
        metadata_path,
        counts_path,
        out,
        config=CONFIG,
        identity_manifest=manifest,
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    report = (out / "audit_report.md").read_text(encoding="utf-8")

    assert code == 1
    assert counts_path.read_bytes() == before
    issue = issues_for_code(audit, "SUMMARY_ROW")[0]
    assert "9 summary row(s)" in issue["message"]
    for shown in SUMMARY_ROWS[:5]:
        assert shown in issue["message"]
        assert shown in issue["observed"]
        assert shown in report
    for hidden in SUMMARY_ROWS[5:]:
        assert hidden not in issue["message"]
        assert hidden not in issue["observed"]
        assert hidden not in report
    assert "4 more" in issue["message"]
    assert audit["dataset"]["genes"] == len(SUMMARY_ROWS) + 1


def test_summary_row_finding_holds_expression_when_prerequisites_assessed():
    md = base_metadata()
    counts = counts_for(
        md,
        [
            "ENSG000000001.1",
            "ENSG000000002.1",
            "ENSG000000003.1",
            "__no_feature",
        ],
    )
    result = AuditResult()
    check_summary_rows(counts, result)
    issue = result.issues[0].to_dict()

    prereq_rules = dict.fromkeys(
        rule_id
        for task in task_specs(CONFIG)
        for group in task["mandatory_groups"]
        for rule_id in group
    )
    checks = [
        {"rule_id": rule_id, "outcome": "PASS", "status": "CONFIRMED"}
        for rule_id in prereq_rules
    ]
    model = build_decision_model([issue], checks, CONFIG, "revision-test")
    tasks = {task["task"]: task for task in model["task_decisions"]}

    assert tasks["differential_expression"]["validation_status"] == "ASSESSED"
    assert (
        tasks["differential_expression"]["unassessed_mandatory_prerequisites"]
        == []
    )
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    finding = next(f for f in model["findings"] if f["code"] == "SUMMARY_ROW")
    assert finding["tasks"] == ["differential_expression"]
    assert finding["severity"] == MAJOR
