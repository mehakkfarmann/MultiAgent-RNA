"""Step 3A tests: design type, pairing completeness and processed input."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from agent2.cli import run
from agent2.config import AuditConfig
from tests._identity_fixture import write_identity_manifest

BASELINE = {"A2-013", "A2-019", "DATA-INPUT-001", "DESIGN-REP-003"}
PROCESSED_SKIPS = (
    "DATA-INT-001",
    "DATA-RAW-001",
    "DATA-LIBSIZE-001",
    "DATA-SIZEFACTOR-001",
    "DATA-TMM-001",
)


def base_metadata(donors=("D1", "D2", "D3", "D4")) -> pd.DataFrame:
    rows = []
    for i, donor in enumerate(donors):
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


def raw_counts_for(md: pd.DataFrame) -> pd.DataFrame:
    data = {"gene_id": [f"ENSG0000000{i}.1" for i in range(5)]}
    for k, sample_id in enumerate(md["sample_id"]):
        data[sample_id] = [str(100 + 10 * k + gene) for gene in range(5)]
    return pd.DataFrame(data)


def processed_counts_for(md: pd.DataFrame, *, spike_sample: str | None = None):
    data = {"gene_id": [f"ENSG0000000{i}.1" for i in range(6)]}
    for k, sample_id in enumerate(md["sample_id"]):
        if sample_id == spike_sample:
            values = [50.0 + gene for gene in range(6)]
        else:
            values = [
                -2.0 if gene == 0 else 4.0 + 0.2 * gene + 0.01 * k
                for gene in range(6)
            ]
        data[sample_id] = [str(value) for value in values]
    return pd.DataFrame(data)


def write(md: pd.DataFrame, counts: pd.DataFrame, folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    metadata_path = folder / "metadata.tsv"
    counts_path = folder / "counts.tsv"
    md.to_csv(metadata_path, sep="\t", index=False)
    counts.to_csv(counts_path, sep="\t", index=False)
    return metadata_path, counts_path


def run_case(md, counts, tmp_path, config, name="out"):
    metadata_path, counts_path = write(md, counts, tmp_path / "in")
    manifest = write_identity_manifest(
        counts, tmp_path / "in" / "identity_manifest.tsv"
    )
    out = tmp_path / name
    code = run(
        metadata_path,
        counts_path,
        out,
        config=config,
        identity_manifest=manifest,
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    report = (out / "audit_report.md").read_text(encoding="utf-8")
    return code, audit, report, out


def rule_ids(audit: dict) -> set[str]:
    return {issue["rule_id"] for issue in audit["issues"]}


def issues_for(audit: dict, rule_id: str) -> list[dict]:
    return [issue for issue in audit["issues"] if issue["rule_id"] == rule_id]


def checks_for(audit: dict, rule_id: str) -> list[dict]:
    return [check for check in audit["checks"] if check["rule_id"] == rule_id]


def paired_config(**overrides) -> AuditConfig:
    values = dict(
        analysis_type="deseq2",
        input_data_type="raw_counts",
        design_variables=("condition", "batch"),
        pairing_variable="subject_id",
        design_type="paired",
    )
    values.update(overrides)
    return AuditConfig(**values)


def processed_config(**overrides) -> AuditConfig:
    values = dict(
        analysis_type="limma_processed",
        input_data_type="log2_expression",
        design_variables=("condition", "batch"),
        pairing_variable="subject_id",
        design_type="paired",
        processing_description="log2(TPM+1) from salmon quant",
    )
    values.update(overrides)
    return AuditConfig(**values)


# ------------------------------------------------------------ config contract
def test_design_type_is_mandatory(tmp_path):
    md = base_metadata()
    metadata_path, counts_path = write(
        md, raw_counts_for(md), tmp_path / "in"
    )
    out = tmp_path / "out"
    code = run(
        metadata_path,
        counts_path,
        out,
        analysis_type="deseq2",
        input_data_type="raw_counts",
        design_variables=["condition", "batch"],
    )

    assert code == 2
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    assert audit["verdict"] == "ERROR"
    error = [issue for issue in audit["issues"] if issue["code"] == "CHECK_ERROR"]
    assert error and "design_type" in error[0]["message"]
    assert "--design-type" in error[0]["message"]


def test_paired_without_pairing_variable_exits_2(tmp_path):
    md = base_metadata()
    metadata_path, counts_path = write(
        md, raw_counts_for(md), tmp_path / "in"
    )
    out = tmp_path / "out"
    code = run(
        metadata_path,
        counts_path,
        out,
        analysis_type="deseq2",
        input_data_type="raw_counts",
        design_variables=["condition", "batch"],
        design_type="paired",
    )

    assert code == 2
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    error = [issue for issue in audit["issues"] if issue["code"] == "CHECK_ERROR"]
    assert error and "pairing_variable is missing" in error[0]["message"]


# --------------------------------------------------------- DESIGN-PAIR-002
def test_unpaired_with_pairing_variable_reviews(tmp_path):
    md = base_metadata()
    config = paired_config(design_type="unpaired")
    code, audit, _, _ = run_case(md, raw_counts_for(md), tmp_path, config)

    assert code == 1
    assert rule_ids(audit) == BASELINE | {"DESIGN-PAIR-002"}
    issue = issues_for(audit, "DESIGN-PAIR-002")[0]
    assert issue["severity"] == "REVIEW"
    assert issue["status"] == "POTENTIAL"
    assert "unpaired" in issue["message"]
    pair_check = checks_for(audit, "DESIGN-PAIR-001")[0]
    assert pair_check["outcome"] == "NOT_PERFORMED"
    assert pair_check["status"] == "NOT_APPLICABLE"


# --------------------------------------------------------- DESIGN-PAIR-001
def test_design_pair_001_zero_complete_pairs_blocks(tmp_path):
    md = pd.DataFrame(
        [
            {
                "sample_id": f"{subject}_{condition}",
                "condition": condition,
                "biological_replicate_id": subject,
                "subject_id": subject,
                "organism": "human",
                "genome": "GRCh38",
                "library_layout": "paired",
                "strandedness": "reverse",
                "batch": "b1" if i % 2 == 0 else "b2",
                "tissue": "lung",
                "sex": "female",
            }
            for i, (subject, condition) in enumerate(
                [
                    ("D1", "control"),
                    ("D2", "control"),
                    ("D3", "control"),
                    ("T1", "treated"),
                    ("T2", "treated"),
                    ("T3", "treated"),
                ]
            )
        ]
    )
    code, audit, _, _ = run_case(
        md, raw_counts_for(md), tmp_path, paired_config()
    )

    assert code == 1
    assert rule_ids(audit) == BASELINE - {"DESIGN-REP-003"} | {
        "DESIGN-REP-001",
        "DESIGN-PAIR-001",
    }
    pair_issues = issues_for(audit, "DESIGN-PAIR-001")
    block = [issue for issue in pair_issues if issue["severity"] == "BLOCK"]
    review = [issue for issue in pair_issues if issue["severity"] == "REVIEW"]
    assert len(block) == 1 and block[0]["observed"] == "0 complete pair(s)"
    assert len(review) == 1
    assert "6 paired subject(s) are incomplete" in review[0]["message"]
    # The examples are sorted and capped at five.
    assert "['D1', 'D2', 'D3', 'T1', 'T2']" in review[0]["message"]
    assert "T3" not in review[0]["message"]
    assert checks_for(audit, "DESIGN-PAIR-001")[0]["outcome"] == "BLOCK"


def test_design_pair_001_one_complete_pair_blocks(tmp_path):
    md = base_metadata(("D1", "D2", "D3"))
    md = md[
        (md["subject_id"] != "D2")
        | (md["condition"] != "treated")
    ]
    md = md[
        (md["subject_id"] != "D3")
        | (md["condition"] != "control")
    ]
    md = md.reset_index(drop=True)
    code, audit, _, _ = run_case(
        md, raw_counts_for(md), tmp_path, paired_config()
    )

    assert code == 1
    assert "DESIGN-PAIR-001" in rule_ids(audit)
    pair_issues = issues_for(audit, "DESIGN-PAIR-001")
    block = [issue for issue in pair_issues if issue["severity"] == "BLOCK"]
    review = [issue for issue in pair_issues if issue["severity"] == "REVIEW"]
    assert block and block[0]["observed"] == "1 complete pair(s)"
    assert review and "2 paired subject(s) are incomplete" in review[0]["message"]
    assert checks_for(audit, "DESIGN-PAIR-001")[0]["outcome"] == "BLOCK"


def test_design_pair_001_two_complete_pairs_warns(tmp_path):
    md = base_metadata(("D1", "D2", "D3"))
    md = md[
        (md["subject_id"] != "D3")
        | (md["condition"] != "treated")
    ].reset_index(drop=True)
    code, audit, _, _ = run_case(
        md, raw_counts_for(md), tmp_path, paired_config()
    )

    assert code == 1
    assert rule_ids(audit) == BASELINE - {"DESIGN-REP-003"} | {
        "A2-011",
        "DESIGN-REP-002",
        "DESIGN-PAIR-001",
    }
    pair = issues_for(audit, "DESIGN-PAIR-001")
    warning = [issue for issue in pair if issue["severity"] == "WARNING"]
    review = [issue for issue in pair if issue["severity"] == "REVIEW"]
    assert warning and warning[0]["observed"] == "2 complete pairs"
    assert review and "D3" in review[0]["message"]
    assert checks_for(audit, "DESIGN-PAIR-001")[0]["outcome"] == "WARNING"


def test_design_pair_001_three_complete_pairs_passes(tmp_path):
    md = base_metadata(("D1", "D2", "D3"))
    code, audit, _, _ = run_case(
        md, raw_counts_for(md), tmp_path, paired_config()
    )

    assert code == 1
    assert rule_ids(audit) == BASELINE
    assert not issues_for(audit, "DESIGN-PAIR-001")
    assert checks_for(audit, "DESIGN-PAIR-001")[0]["outcome"] == "PASS"


def test_paired_design_rep_counts_only_complete_pairs(tmp_path):
    md = base_metadata(("D1", "D2", "D3", "D4"))
    md = md[
        (md["subject_id"] != "D4")
        | (md["condition"] != "treated")
    ].reset_index(drop=True)
    code, audit, _, out = run_case(
        md, raw_counts_for(md), tmp_path, paired_config()
    )

    assert code == 1
    assert rule_ids(audit) == BASELINE | {"DESIGN-PAIR-001"}
    review = [
        issue
        for issue in issues_for(audit, "DESIGN-PAIR-001")
        if issue["severity"] == "REVIEW"
    ]
    assert review and "D4" in review[0]["message"]
    rep = issues_for(audit, "DESIGN-REP-003")
    assert rep and all("3 independent units" in issue["message"] for issue in rep)
    # Missing design_formula holds differential_expression and withholds the
    # export, but every input row (including incomplete D4) remains reported.
    assert not (out / "metadata_clean.tsv").exists()
    assert audit["dataset"]["metadata_rows"] == len(md) == 7
    assert "Do not remove subjects" in review[0]["suggestion"]


def test_three_complete_pairs_review_two_incomplete_subjects(tmp_path):
    # Current contract: 3+ complete pairs do not add a pair-count finding;
    # incomplete subjects stay REVIEW and remain in the clean metadata.
    md = base_metadata(("D1", "D2", "D3", "D4", "D5"))
    md = md[
        ~(
            md["subject_id"].isin(["D4", "D5"])
            & (md["condition"] == "treated")
        )
    ].reset_index(drop=True)

    code, audit, _, out = run_case(
        md, raw_counts_for(md), tmp_path, paired_config()
    )

    assert code == 1
    assert rule_ids(audit) == BASELINE | {"DESIGN-PAIR-001"}
    review = [
        issue
        for issue in issues_for(audit, "DESIGN-PAIR-001")
        if issue["severity"] == "REVIEW"
    ]
    assert len(review) == 1
    assert "2 paired subject(s) are incomplete" in review[0]["message"]
    assert "D4" in review[0]["message"]
    assert "D5" in review[0]["message"]
    assert checks_for(audit, "DESIGN-PAIR-001")[0]["outcome"] == "REVIEW"

    assert not (out / "metadata_clean.tsv").exists()
    assert audit["dataset"]["metadata_rows"] == len(md) == 8
    assert "Do not remove subjects" in review[0]["suggestion"]


# ---------------------------------------------------------- PROCESSING-001
def test_processed_description_is_mandatory(tmp_path):
    md = base_metadata()
    config = processed_config(processing_description=None)
    code, audit, _, _ = run_case(
        md, processed_counts_for(md), tmp_path, config
    )

    assert code == 1
    assert rule_ids(audit) == BASELINE | {"PROCESSING-001"}
    issue = issues_for(audit, "PROCESSING-001")[0]
    assert issue["severity"] == "BLOCK"
    assert issue["status"] == "MISSING"
    assert "processing_description is missing" in issue["message"]


def test_processed_description_present_reviews_and_is_echoed(tmp_path):
    md = base_metadata()
    text = "log2(TPM+1) from salmon quant; batch corrected with ComBat"
    config = processed_config(processing_description=text)
    code, audit, report, _ = run_case(
        md, processed_counts_for(md), tmp_path, config
    )

    assert code == 1
    tasks = {task["task"]: task for task in audit["task_decisions"]}
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert rule_ids(audit) == BASELINE | {"PROCESSING-001"}
    issue = issues_for(audit, "PROCESSING-001")[0]
    assert issue["severity"] == "REVIEW"
    assert issue["status"] == "UNVERIFIED"
    assert text in issue["message"]
    assert text in report
    assert audit["config"]["processing_description"] == text


# ------------------------------------------------------------ processed skip
def test_limma_processed_marks_five_checks_not_applicable(tmp_path):
    md = base_metadata()
    code, audit, _, _ = run_case(
        md, processed_counts_for(md), tmp_path, processed_config()
    )

    assert code == 1
    tasks = {task["task"]: task for task in audit["task_decisions"]}
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert rule_ids(audit) == BASELINE | {"PROCESSING-001"}
    for rule_id in PROCESSED_SKIPS:
        checks = checks_for(audit, rule_id)
        assert len(checks) == 1, (rule_id, checks)
        assert checks[0]["outcome"] == "NOT_PERFORMED"
        assert checks[0]["status"] == "NOT_APPLICABLE"
        assert "processed" in checks[0]["reason"].lower()
    assert checks_for(audit, "A2-017")[0]["outcome"] == "PASS"
    assert "NEGATIVE_COUNTS" not in {
        issue["code"] for issue in audit["issues"]
    }


def test_negative_values_are_valid_for_processed_input(tmp_path):
    md = base_metadata()
    counts = processed_counts_for(md)
    assert (counts["D1_control"].astype(float) < 0).any()
    code, audit, _, _ = run_case(md, counts, tmp_path, processed_config())

    assert code == 1
    tasks = {task["task"]: task for task in audit["task_decisions"]}
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["verdict"] == "FAIL"
    assert "NEGATIVE_COUNTS" not in {
        issue["code"] for issue in audit["issues"]
    }


# ------------------------------------------------------------- DATA-MISS-001
def test_missing_expression_reviews_processed_input(tmp_path):
    md = base_metadata()
    counts = processed_counts_for(md)
    counts.loc[0, "D1_control"] = "NA"
    code, audit, _, _ = run_case(md, counts, tmp_path, processed_config())

    assert code == 1
    tasks = {task["task"]: task for task in audit["task_decisions"]}
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert rule_ids(audit) == BASELINE - {"DATA-INPUT-001"} | {
        "PROCESSING-001",
        "DATA-MISS-001",
    }
    issue = issues_for(audit, "DATA-MISS-001")[0]
    assert issue["severity"] == "REVIEW"
    assert issue["status"] == "MISSING"
    assert "1 missing expression cell(s)" in issue["message"]
    assert checks_for(audit, "DATA-MISS-001")[0]["outcome"] == "REVIEW"


# ------------------------------------------------------------- DATA-DIST-001
def test_processed_distribution_flags_mad_outlier(tmp_path):
    md = base_metadata()
    counts = processed_counts_for(md, spike_sample="D3_treated")
    code, audit, _, out = run_case(md, counts, tmp_path, processed_config())

    assert code == 1
    tasks = {task["task"]: task for task in audit["task_decisions"]}
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert rule_ids(audit) == BASELINE | {
        "PROCESSING-001",
        "DATA-DIST-001",
    }
    issue = issues_for(audit, "DATA-DIST-001")[0]
    assert issue["severity"] == "REVIEW"
    assert issue["status"] == "POTENTIAL"
    assert "D3_treated" in issue["message"]
    assert "3 MADs" in issue["message"]
    assert "Do not remove" in issue["suggestion"]
    assert audit["dataset"]["matrix_samples"] == 8
    # open issue: clean metadata is blocked on a DE-only hold
    assert not (out / "metadata_clean.tsv").exists()


def test_outlier_mad_default_is_three_and_labelled(tmp_path):
    md = base_metadata()
    code, audit, report, _ = run_case(
        md, processed_counts_for(md), tmp_path, processed_config()
    )

    assert code == 1
    tasks = {task["task"]: task for task in audit["task_decisions"]}
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["config"]["outlier_mad"] == 3.0
    assert "proposed default: 3.0" in report
    assert "DATA-DIST-001" not in rule_ids(audit)


def test_outlier_mad_override_changes_report_label(tmp_path):
    md = base_metadata()
    code, audit, report, _ = run_case(
        md,
        processed_counts_for(md),
        tmp_path,
        processed_config(outlier_mad=1.0),
    )

    assert code == 1
    tasks = {task["task"]: task for task in audit["task_decisions"]}
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["config"]["outlier_mad"] == 1.0
    assert "1 MADs (proposed default: 3.0)" in report


# --------------------------------------------------------- numeric / finite
def test_processed_nan_and_inf_are_blocking(tmp_path):
    md = base_metadata()
    counts = processed_counts_for(md)
    counts.loc[0, "D1_control"] = "NaN"
    counts.loc[1, "D1_treated"] = "inf"
    code, audit, _, _ = run_case(md, counts, tmp_path, processed_config())

    assert code == 1
    blocking = {
        issue["code"]
        for issue in audit["issues"]
        if issue["severity"] == "BLOCK"
    }
    # A literal NaN is a non-finite expression value, so it is owned by
    # NON_FINITE_COUNTS rather than NON_NUMERIC_COUNTS.
    assert blocking == {"NON_FINITE_COUNTS"}
    assert {
        issue["rule_id"]
        for issue in audit["issues"]
        if issue["severity"] == "BLOCK"
    } == {"A2-017"}
    assert rule_ids(audit) == BASELINE - {"DATA-INPUT-001"} | {
        "A2-017",
        "PROCESSING-001",
    }


# ---------------------------------------------- count-like profile per rule
def test_data_int_001_exact_rule_set(tmp_path):
    md = base_metadata()
    counts = raw_counts_for(md)
    counts.loc[0, "D1_control"] = "120.5"
    code, audit, _, _ = run_case(md, counts, tmp_path, paired_config())

    assert code == 1
    assert rule_ids(audit) == BASELINE - {"DATA-INPUT-001"} | {"DATA-INT-001"}
    issue = issues_for(audit, "DATA-INT-001")[0]
    assert issue["code"] == "NON_INTEGER_COUNTS"
    assert issue["severity"] == "BLOCK"
    assert checks_for(audit, "DATA-INPUT-001")[0]["outcome"] == "PASS"


def test_data_raw_001_exact_rule_set(tmp_path):
    md = base_metadata()
    counts = raw_counts_for(md)
    counts.loc[0, "D1_control"] = "-5"
    code, audit, _, _ = run_case(md, counts, tmp_path, paired_config())

    assert code == 1
    assert rule_ids(audit) == BASELINE | {"DATA-RAW-001"}
    issue = issues_for(audit, "DATA-RAW-001")[0]
    assert issue["code"] == "NEGATIVE_COUNTS"
    assert issue["severity"] == "BLOCK"


def test_data_libsize_001_exact_rule_set(tmp_path):
    md = base_metadata()
    counts = raw_counts_for(md)
    counts["D1_control"] = "0"
    code, audit, _, _ = run_case(md, counts, tmp_path, paired_config())

    assert code == 1
    assert rule_ids(audit) == BASELINE | {
        "DATA-LIBSIZE-001",
        "DATA-SIZEFACTOR-001",
    }
    issue = issues_for(audit, "DATA-LIBSIZE-001")[0]
    assert issue["code"] == "LIBRARY_SIZE"
    assert issue["severity"] == "BLOCK"


def test_data_sizefactor_001_exact_rule_set(tmp_path):
    md = base_metadata()
    counts = raw_counts_for(md)
    for gene_index, sample_id in enumerate(counts.columns[1:6]):
        counts.loc[gene_index, sample_id] = "0"
    code, audit, _, _ = run_case(md, counts, tmp_path, paired_config())

    assert code == 1
    assert rule_ids(audit) == BASELINE | {"DATA-SIZEFACTOR-001"}
    issue = issues_for(audit, "DATA-SIZEFACTOR-001")[0]
    assert issue["code"] == "SIZE_FACTOR_ESTIMABILITY"
    assert issue["severity"] == "WARNING"
    assert issue["status"] == "POTENTIAL"


def test_data_tmm_001_is_explicitly_not_performed(tmp_path):
    md = base_metadata()
    code, audit, _, _ = run_case(
        md, raw_counts_for(md), tmp_path, paired_config()
    )

    assert code == 1
    assert rule_ids(audit) == BASELINE
    check = checks_for(audit, "DATA-TMM-001")[0]
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "NOT_APPLICABLE"
    assert "delegated" in check["reason"].lower()
