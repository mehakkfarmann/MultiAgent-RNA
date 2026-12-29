"""Step 2 rule tests: mandatory config and the four new rule families."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from agent2.cli import run
from agent2.config import AuditConfig
from tests._identity_fixture import write_identity_manifest

BASELINE = {"A2-013", "A2-019", "DATA-INPUT-001", "DESIGN-REP-003"}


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
    return code, audit, out


def rule_ids(audit: dict) -> set[str]:
    return {issue["rule_id"] for issue in audit["issues"]}


def issues_for(audit: dict, rule_id: str) -> list[dict]:
    return [issue for issue in audit["issues"] if issue["rule_id"] == rule_id]


# ------------------------------------------------------- META-INPUT-001
def test_meta_input_001_is_conditional_on_fastq(tmp_path):
    md = base_metadata().drop(columns=["genome"])
    counts = counts_for(base_metadata())

    review_config = AuditConfig(
        analysis_type="deseq2",
        input_data_type="raw_counts",
        design_variables=("condition", "batch"),
        pairing_variable="subject_id",
        design_type="paired",
    )
    code, audit, _ = run_case(md, counts, tmp_path, review_config, "review")
    # deseq2 without design_formula holds differential_expression.
    assert code == 1
    assert rule_ids(audit) == BASELINE | {"META-INPUT-001"}
    issue = issues_for(audit, "META-INPUT-001")[0]
    assert issue["severity"] == "REVIEW"
    assert issue["legacy_severity"] == "info"
    assert issue["status"] == "MISSING"

    fastq_config = AuditConfig(
        analysis_type="deseq2",
        input_data_type="fastq",
        design_variables=("condition", "batch"),
        pairing_variable="subject_id",
        design_type="paired",
    )
    code, audit, _ = run_case(md, counts, tmp_path, fastq_config, "fastq")
    assert code == 1
    assert rule_ids(audit) == {
        "META-INPUT-001",
        "A2-013",
        "A2-019",
        "DESIGN-REP-003",
    }
    issue = issues_for(audit, "META-INPUT-001")[0]
    assert issue["severity"] == "BLOCK"
    assert issue["legacy_severity"] == "blocking"


# ------------------------------------------------------------ META-NA-001
@pytest.mark.parametrize(
    "scenario,config,expected_severity,expected_statuses",
    [
        (
            "design_variable",
            AuditConfig(
                "deseq2", "raw_counts", ("condition", "batch"), "subject_id",
                design_type="paired",
            ),
            "BLOCK",
            {"MISSING"},
        ),
        (
            "pairing_variable",
            AuditConfig(
                "deseq2", "raw_counts", ("condition",), "subject_id",
                design_type="paired",
            ),
            "BLOCK",
            {"MISSING"},
        ),
        (
            "non_critical_concentrated",
            AuditConfig(
                "deseq2", "raw_counts", ("condition",), "subject_id",
                design_type="paired",
            ),
            "REVIEW",
            {"MISSING", "POTENTIAL"},
        ),
    ],
)
def test_meta_na_001_uses_field_role(
    tmp_path, scenario, config, expected_severity, expected_statuses
):
    md = base_metadata()
    if scenario == "design_variable":
        md["batch"] = "NA"
    elif scenario == "pairing_variable":
        md.loc[0, "subject_id"] = "NA"
    else:
        md.loc[md["condition"] == "control", "tissue"] = "NA"

    counts = counts_for(base_metadata())
    code, audit, _ = run_case(md, counts, tmp_path, config)
    # deseq2 without design_formula exits 1 even when the META-NA-001 finding
    # itself is only REVIEW; expected_severity/status assertions below verify
    # the field-role distinction.
    assert code == 1
    expected_rules = BASELINE | {"META-NA-001"}
    if scenario == "pairing_variable":
        # The remaining subject now has only its treated sample.
        expected_rules = expected_rules | {"DESIGN-PAIR-001"}
    if scenario == "design_variable":
        # One all-placeholder batch cannot be compared with condition.
        expected_rules = expected_rules - {"A2-013"}
    assert rule_ids(audit) == expected_rules
    issues = issues_for(audit, "META-NA-001")
    assert {issue["severity"] for issue in issues} == {expected_severity}
    assert {issue["status"] for issue in issues} == expected_statuses


def test_meta_na_001_blocks_sample_id_placeholder(tmp_path):
    md = base_metadata()
    md.loc[0, "sample_id"] = "NA"
    config = AuditConfig(
        "deseq2", "raw_counts", ("condition", "batch"), "subject_id",
        design_type="paired",
    )
    code, audit, _ = run_case(md, counts_for(base_metadata()), tmp_path, config)

    assert code == 1
    assert rule_ids(audit) == BASELINE | {"META-NA-001", "A2-016"}
    issue = issues_for(audit, "META-NA-001")[0]
    assert issue["severity"] == "BLOCK"
    assert issue["affected"] == "sample_id"


def test_meta_na_001_blocks_blank_pairing_variable(tmp_path):
    md = base_metadata()
    md.loc[0, "subject_id"] = ""
    config = AuditConfig(
        "deseq2", "raw_counts", ("condition",), "subject_id",
        design_type="paired",
    )
    code, audit, _ = run_case(md, counts_for(base_metadata()), tmp_path, config)

    assert code == 1
    # RECOMMENDED_EMPTY is suppressed because META-NA-001 already owns
    # subject_id; A2-008 must not duplicate that column.
    assert rule_ids(audit) == BASELINE | {
        "META-NA-001",
        "DESIGN-PAIR-001",
    }
    issue = issues_for(audit, "META-NA-001")[0]
    assert issue["severity"] == "BLOCK"
    assert issue["affected"] == "subject_id"


# --------------------------------------------------------- DATA-INPUT-001
@pytest.mark.parametrize(
    "input_type,analysis_type,decimal,expected_code,expected_rule,expected_rule_set,expected_severity,expected_status",
    [
        (
            "raw_counts",
            "deseq2",
            True,
            1,
            "DATA-INT-001",
            BASELINE - {"DATA-INPUT-001"} | {"DATA-INT-001"},
            "BLOCK",
            "CONFIRMED",
        ),
        (
            "cpm",
            "deseq2",
            True,
            1,
            "DATA-INPUT-001",
            BASELINE | {"PROCESSING-001"},
            "BLOCK",
            "CONFLICTING",
        ),
        (
            "tpm",
            "limma_processed",
            True,
            1,
            "DATA-INPUT-001",
            BASELINE | {"PROCESSING-001"},
            "REVIEW",
            "POTENTIAL",
        ),
        (
            "estimated_counts",
            "deseq2",
            True,
            1,
            "DATA-INPUT-001",
            BASELINE,
            "REVIEW",
            "POTENTIAL",
        ),
        (
            "raw_counts",
            "limma_processed",
            False,
            1,
            "DATA-INPUT-001",
            BASELINE | {"PROCESSING-001"},
            "BLOCK",
            "CONFLICTING",
        ),
        (
            "raw_counts",
            "deseq2",
            False,
            1,
            "DATA-INPUT-001",
            BASELINE,
            "REVIEW",
            "UNVERIFIED",
        ),
    ],
)
def test_data_input_001_compares_declared_and_observed(
    tmp_path,
    input_type,
    analysis_type,
    decimal,
    expected_code,
    expected_rule,
    expected_rule_set,
    expected_severity,
    expected_status,
):
    md = base_metadata()
    counts = counts_for(md)
    if decimal:
        counts.loc[0, "D1_control"] = "120.5"

    config = AuditConfig(
        analysis_type,
        input_type,
        ("condition", "batch"),
        "subject_id",
        processing_description=(
            "TPM from salmon, log2(TPM+1)" if input_type == "tpm" else None
        ),
        design_type="paired",
    )
    code, audit, _ = run_case(md, counts, tmp_path, config)
    assert code == expected_code
    tasks = {task["task"]: task for task in audit["task_decisions"]}
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert rule_ids(audit) == expected_rule_set
    issue = issues_for(audit, expected_rule)[0]
    assert issue["severity"] == expected_severity
    assert issue["status"] == expected_status


# ---------------------------------------------------------------- A2-018
def test_duplicate_gene_ids_block(tmp_path):
    md = base_metadata()
    counts = counts_for(md)
    counts.loc[1, "gene_id"] = counts.loc[0, "gene_id"]
    config = AuditConfig(
        analysis_type="deseq2",
        input_data_type="raw_counts",
        design_variables=("condition", "batch"),
        pairing_variable="subject_id",
        design_type="paired",
    )

    code, audit, out = run_case(md, counts, tmp_path, config)

    assert code == 1
    issue = issues_for(audit, "A2-018")[0]
    assert issue["code"] == "DUPLICATE_GENE_ID"
    assert issue["severity"] == "BLOCK"
    check = next(
        c for c in audit["checks"] if c["rule_id"] == "A2-018"
    )
    assert check["outcome"] == "BLOCK"
    assert not (out / "metadata_clean.tsv").exists()


# -------------------------------------------- DESIGN-REP-001/002/003
def _custom_metadata(units_by_condition: dict[str, list[tuple[str, str, int]]]):
    """Build rows from (subject, biological_replicate_id, tech_rep) tuples."""
    rows = []
    for condition, units in units_by_condition.items():
        for subject, replicate_id, batch_index in units:
            rows.append(
                {
                    "sample_id": f"{replicate_id}_{condition}",
                    "condition": condition,
                    "biological_replicate_id": replicate_id,
                    "subject_id": subject,
                    "organism": "human",
                    "genome": "GRCh38",
                    "library_layout": "paired",
                    "strandedness": "reverse",
                    "batch": "b1" if batch_index % 2 == 0 else "b2",
                    "tissue": "lung",
                    "sex": "female",
                }
            )
    return pd.DataFrame(rows)


def test_design_rep_001_blocks_one_independent_unit(tmp_path):
    md = _custom_metadata(
        {
            "control": [("D1", "D1", 0), ("D2", "D2", 1), ("D3", "D3", 0)],
            "treated": [("T1", "T1a", 0), ("T1", "T1b", 1), ("T1", "T1c", 0)],
        }
    )
    config = AuditConfig(
        "deseq2", "raw_counts", ("condition", "batch"), "subject_id",
        design_type="paired",
    )
    code, audit, _ = run_case(md, counts_for(md), tmp_path, config)

    assert code == 1
    assert rule_ids(audit) == BASELINE - {"DESIGN-REP-003"} | {
        "DESIGN-REP-001",
        "DESIGN-REP-004",
        "DESIGN-PAIR-001",
    }
    issue = issues_for(audit, "DESIGN-REP-001")[0]
    assert issue["severity"] == "BLOCK"
    assert issue["status"] == "CONFIRMED"
    pair = [
        issue
        for issue in issues_for(audit, "DESIGN-PAIR-001")
        if issue["severity"] == "BLOCK"
    ]
    assert pair and pair[0]["observed"] == "0 complete pair(s)"


def test_design_rep_002_warns_two_independent_units(tmp_path):
    md = _custom_metadata(
        {
            "control": [
                ("D1", "D1a", 0),
                ("D1", "D1b", 0),
                ("D2", "D2a", 1),
                ("D2", "D2b", 1),
            ],
            "treated": [
                ("D1", "D1c", 0),
                ("D1", "D1d", 0),
                ("D2", "D2c", 1),
                ("D2", "D2d", 1),
            ],
        }
    )
    config = AuditConfig(
        "deseq2", "raw_counts", ("condition", "batch"), "subject_id",
        design_type="paired",
    )
    code, audit, _ = run_case(md, counts_for(md), tmp_path, config)

    assert code == 1
    assert rule_ids(audit) == BASELINE - {"DESIGN-REP-003"} | {
        "DESIGN-REP-002",
        "DESIGN-REP-004",
        "DESIGN-PAIR-001",
    }
    issues = issues_for(audit, "DESIGN-REP-002")
    assert len(issues) == 2
    assert {issue["severity"] for issue in issues} == {"WARNING"}
    assert {issue["status"] for issue in issues} == {"POTENTIAL"}
    pair = issues_for(audit, "DESIGN-PAIR-001")
    assert len(pair) == 1
    assert pair[0]["severity"] == "WARNING"
    assert pair[0]["observed"] == "2 complete pairs"


def test_design_rep_003_passes_three_or_more_units(tmp_path):
    md = base_metadata()
    config = AuditConfig(
        "deseq2", "raw_counts", ("condition", "batch"), "subject_id",
        design_type="paired",
    )
    code, audit, _ = run_case(md, counts_for(md), tmp_path, config)

    assert code == 1
    assert rule_ids(audit) == BASELINE
    issues = issues_for(audit, "DESIGN-REP-003")
    assert len(issues) == 2
    assert {issue["severity"] for issue in issues} == {"PASS"}
    assert {issue["legacy_severity"] for issue in issues} == {"info"}


def test_design_rep_falls_back_to_biological_replicate_id(tmp_path):
    md = base_metadata()
    md["biological_replicate_id"] = md["condition"].map(
        {"control": "R1", "treated": "R1"}
    )
    for condition in ("control", "treated"):
        mask = md["condition"] == condition
        md.loc[mask, "biological_replicate_id"] = ["R1", "R2", "R1", "R2"]

    config = AuditConfig(
        "deseq2", "raw_counts", ("condition", "batch"), None,
        design_type="unpaired",
    )
    code, audit, _ = run_case(md, counts_for(md), tmp_path, config)

    assert code == 1
    assert rule_ids(audit) == BASELINE - {"DESIGN-REP-003"} | {
        "DESIGN-REP-002"
    }
    assert len(issues_for(audit, "DESIGN-REP-002")) == 2
