"""Step 2.1 regression tests: report sections, verdicts and summary text."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from agent2.cli import run
from agent2.config import AuditConfig
from tests._identity_fixture import write_identity_manifest

CONFIG = AuditConfig(
    analysis_type="deseq2",
    input_data_type="raw_counts",
    design_variables=("condition", "batch"),
    pairing_variable="subject_id",
    design_type="paired",
)
PROCESSED_CONFIG = AuditConfig(
    analysis_type="limma_processed",
    input_data_type="log2_expression",
    design_variables=("condition", "batch"),
    pairing_variable="subject_id",
    design_type="paired",
    processing_description="log2(TPM+1) from salmon quant",
)
LAYOUT_DEPENDENT_CHECKS = (
    "A2-014",
    "A2-016",
    "A2-017",
    "A2-018",
    "DATA-INPUT-001",
    "DATA-INT-001",
    "DATA-RAW-001",
    "DATA-LIBSIZE-001",
    "DATA-SIZEFACTOR-001",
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


def counts_for(md: pd.DataFrame) -> pd.DataFrame:
    data = {"gene_id": [f"ENSG0000000{i}.1" for i in range(5)]}
    for k, sample_id in enumerate(md["sample_id"]):
        data[sample_id] = [str(100 + 10 * k + gene) for gene in range(5)]
    return pd.DataFrame(data)


def processed_counts_for(md: pd.DataFrame) -> pd.DataFrame:
    data = {"gene_id": [f"ENSG0000000{i}.1" for i in range(6)]}
    for k, sample_id in enumerate(md["sample_id"]):
        data[sample_id] = [
            str(-2.0 if gene == 0 else 4.0 + 0.2 * gene + 0.01 * k)
            for gene in range(6)
        ]
    return pd.DataFrame(data)


def write(md: pd.DataFrame, counts: pd.DataFrame, folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    metadata_path = folder / "metadata.tsv"
    counts_path = folder / "counts.tsv"
    md.to_csv(metadata_path, sep="\t", index=False)
    counts.to_csv(counts_path, sep="\t", index=False)
    return metadata_path, counts_path


def run_case(md: pd.DataFrame, counts: pd.DataFrame, tmp_path: Path):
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
    return code, audit, report


def codes_by_heading(report: str) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {
        "blocking": set(),
        "warning": set(),
        "review": set(),
        "info": set(),
    }
    section = None
    for line in report.splitlines():
        if line.startswith("## Blocking"):
            section = "blocking"
        elif line.startswith("## Warnings"):
            section = "warning"
        elif line.startswith("## Review"):
            section = "review"
        elif line.startswith("## Info"):
            section = "info"
        elif line.startswith("- **") and section:
            out[section].add(re.match(r"- \*\*([A-Za-z0-9_-]+)\*\*", line).group(1))
    return out


def test_review_findings_render_between_warnings_and_info(tmp_path):
    md = base_metadata()
    md["tissue"] = ""  # non-design field -> META-NA-001 REVIEW
    md.loc[0, "strandedness"] = "unknown"  # ensure a Warnings heading exists
    code, audit, report = run_case(md, counts_for(md), tmp_path)

    assert code == 1
    headings = codes_by_heading(report)
    assert headings["review"] == {"META-NA-001", "DATA-INPUT-001"}
    assert "META-NA-001" not in headings["info"]
    assert "DATA-INPUT-001" not in headings["info"]
    assert report.index("## Warnings") < report.index("## Review") < report.index("## Info")
    assert audit["summary"]["warnings"] == 1
    assert audit["summary"]["reviews"] == 2
    assert audit["summary"]["info"] == 4


def test_recommended_empty_is_not_duplicated_for_meta_na_columns(tmp_path):
    md = base_metadata()
    md["tissue"] = ""
    code, audit, _ = run_case(md, counts_for(md), tmp_path)

    assert code == 1
    codes = [issue["code"] for issue in audit["issues"]]
    assert "META-NA-001" in codes
    assert "RECOMMENDED_EMPTY" not in codes
    assert audit["summary"]["warnings"] == 0
    flagged = {
        issue["affected"]
        for issue in audit["issues"]
        if issue["code"] == "META-NA-001"
    }
    assert "tissue" in flagged


def test_cli_and_artifacts_use_pass_and_fail(tmp_path, capsys):
    md = base_metadata()
    # deseq2 without design_formula can no longer exit 0, so the PASS branch
    # uses clean processed limma_processed input (which has no formula gate).
    counts = processed_counts_for(md)

    metadata_path, counts_path = write(md, counts, tmp_path / "pass")
    manifest = write_identity_manifest(
        counts, tmp_path / "pass" / "identity_manifest.tsv"
    )
    assert (
        run(
            metadata_path,
            counts_path,
            tmp_path / "pass_out",
            config=PROCESSED_CONFIG,
            identity_manifest=manifest,
        )
        == 1
    )
    stdout = capsys.readouterr().out
    assert stdout.startswith("FAIL: release decision Hold")
    pass_audit = json.loads(
        (tmp_path / "pass_out" / "audit.json").read_text(encoding="utf-8")
    )
    pass_report = (tmp_path / "pass_out" / "audit_report.md").read_text(
        encoding="utf-8"
    )
    pass_tasks = {task["task"]: task for task in pass_audit["task_decisions"]}
    assert pass_tasks["differential_expression"]["decision"] == "HOLD"
    assert pass_tasks["metadata_export"]["decision"] == "PROCEED"
    assert pass_audit["verdict"] == "FAIL"
    assert "- Verdict: **FAIL**" in pass_report

    bad_md = pd.concat([md, md.iloc[[0]]], ignore_index=True)
    metadata_path, counts_path = write(bad_md, counts, tmp_path / "fail")
    assert (
        run(
            metadata_path,
            counts_path,
            tmp_path / "fail_out",
            config=PROCESSED_CONFIG,
            identity_manifest=manifest,
        )
        == 1
    )
    stdout = capsys.readouterr().out
    assert stdout.startswith("FAIL: 1 blocking issue(s).")
    fail_audit = json.loads(
        (tmp_path / "fail_out" / "audit.json").read_text(encoding="utf-8")
    )
    fail_report = (tmp_path / "fail_out" / "audit_report.md").read_text(
        encoding="utf-8"
    )
    assert fail_audit["verdict"] == "FAIL"
    assert "- Verdict: **FAIL**" in fail_report


def test_transposed_matrix_skips_layout_dependent_checks_and_summary(tmp_path):
    md = base_metadata()
    counts = counts_for(md)
    transposed = counts.set_index("gene_id").T.reset_index()
    code, audit, report = run_case(md, transposed, tmp_path)

    assert code == 1
    blocking = [issue for issue in audit["issues"] if issue["severity"] == "BLOCK"]
    assert {issue["code"] for issue in blocking} == {"TRANSPOSED_MATRIX"}
    assert {issue["rule_id"] for issue in blocking} == {"A2-015"}

    outcomes = {
        rule_id: [
            check["outcome"]
            for check in audit["checks"]
            if check["rule_id"] == rule_id
        ]
        for rule_id in LAYOUT_DEPENDENT_CHECKS
    }
    for rule_id, rule_outcomes in outcomes.items():
        assert rule_outcomes == ["NOT_PERFORMED"], (rule_id, rule_outcomes)
    assert set(LAYOUT_DEPENDENT_CHECKS) <= {
        check["rule_id"] for check in audit["not_performed"]
    }
    assert not any(
        check["outcome"] == "PASS"
        for check in audit["checks"]
        if check["rule_id"] in LAYOUT_DEPENDENT_CHECKS
    )

    summary = next(
        issue for issue in audit["issues"] if issue["code"] == "SUMMARY"
    )
    assert "matrix layout unrecognized" in summary["message"]
    assert "genes" not in summary["message"].lower()
    assert audit["dataset"]["genes"] is None
    assert "matrix layout unrecognized" in report
    assert "Genes: unknown" in report


def test_missing_gene_id_also_marks_matrix_layout_unrecognized(tmp_path):
    md = base_metadata()
    counts = counts_for(md).rename(columns={"gene_id": "gene"})
    code, audit, report = run_case(md, counts, tmp_path)

    assert code == 1
    blocking = [issue for issue in audit["issues"] if issue["severity"] == "BLOCK"]
    assert {issue["code"] for issue in blocking} == {"GENE_COLUMN"}

    summary = next(
        issue for issue in audit["issues"] if issue["code"] == "SUMMARY"
    )
    assert "matrix layout unrecognized" in summary["message"]
    assert "genes" not in summary["message"].lower()
    assert audit["dataset"]["genes"] is None
    assert "Genes: unknown" in report
