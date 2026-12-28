"""Regression tests for spec section 11 task decisions and release gates."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from agent2.cli import run
from agent2.config import AuditConfig
from tests._identity_fixture import write_identity_manifest
from agent2.decisions import (
    CRITICAL,
    DEFAULT_DECISION_BY_SEVERITY,
    INFORMATIONAL,
    MAJOR,
    MINOR,
    SEVERITY_MAPPING_TABLE,
    SPEC_SEVERITIES,
    TASK_DECISIONS,
    TASK_DECISION_LABELS,
    WARNING,
    build_decision_model,
    decide_task_decision,
    task_specs,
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


def run_case(md: pd.DataFrame, counts: pd.DataFrame, tmp_path: Path, name="out"):
    folder = tmp_path / f"{name}_in"
    metadata_path, counts_path = write(md, counts, folder)
    manifest = write_identity_manifest(counts, folder / "identity_manifest.tsv")
    out = tmp_path / name
    code = run(
        metadata_path,
        counts_path,
        out,
        config=CONFIG,
        identity_manifest=manifest,
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    report = (out / "audit_report.md").read_text(encoding="utf-8")
    return code, audit, report, out


def task_by_id(audit: dict) -> dict[str, dict]:
    return {task["task"]: task for task in audit["task_decisions"]}


def issues_for(audit: dict, code: str) -> list[dict]:
    return [issue for issue in audit["issues"] if issue["code"] == code]


def findings_for(audit: dict, code: str) -> list[dict]:
    return [finding for finding in audit["findings"] if finding["code"] == code]


def test_spec_severity_vocabulary_is_exact_five_levels():
    assert SPEC_SEVERITIES == (
        "Critical error",
        "Major error",
        "Warning",
        "Minor issue",
        "Informational message",
    )
    assert TASK_DECISIONS == ("HOLD", "PROCEED_WITH_LIMITATION", "PROCEED")
    assert TASK_DECISION_LABELS == {
        "HOLD": "Hold",
        "PROCEED_WITH_LIMITATION": "Proceed with limitation",
        "PROCEED": "Proceed",
    }
    assert DEFAULT_DECISION_BY_SEVERITY == {
        "Critical error": "HOLD",
        "Major error": "HOLD",
        "Warning": "PROCEED_WITH_LIMITATION",
        "Minor issue": "PROCEED",
        "Informational message": "PROCEED",
    }
    assert SEVERITY_MAPPING_TABLE
    for row in SEVERITY_MAPPING_TABLE:
        assert row["spec_severity"] in SPEC_SEVERITIES
        assert row["legacy_severity"] in {"blocking", "warning", "info"}
        assert row["reason"].startswith("Spec 11")
        assert len(row["reason"]) > 30


def test_documented_severity_mapping_matches_code_table():
    document = (
        Path(__file__).resolve().parents[1]
        / "docs"
        / "qa"
        / "SEVERITY_MAPPING.md"
    ).read_text(encoding="utf-8")
    for row in SEVERITY_MAPPING_TABLE:
        prefix = (
            f"| `{row['code']}` | `{row['legacy_severity']}` | "
            f"{row['spec_severity']} | "
        )
        assert prefix in document, row


def test_clean_data_proceeds_with_only_informational_messages(tmp_path):
    md = base_metadata()
    code, audit, report, out = run_case(md, counts_for(md), tmp_path)

    # deseq2 without design_formula holds differential_expression only; the
    # metadata export task still proceeds because all findings are informational.
    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["validation_status"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["held_tasks"] == ["differential_expression"]
    assert audit["release_decision"]["proceed_tasks"] == ["metadata_export"]
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert audit["release_decision"]["cli_exit_code"] == 1
    assert task_by_id(audit)["metadata_export"]["decision"] == "PROCEED"
    assert task_by_id(audit)["differential_expression"]["decision"] == "HOLD"
    assert (
        task_by_id(audit)["differential_expression"]["validation_status"]
        == "UNASSESSED_PREREQUISITE"
    )
    assert audit["issues"]
    assert {
        issue["spec_severity"] for issue in audit["issues"]
    } == {INFORMATIONAL}
    assert all(issue["severity_reason"] for issue in audit["issues"])
    assert all(issue["affected_tasks"] for issue in audit["issues"])
    assert not (out / "metadata_clean.tsv").exists()
    assert "## Release Decision" in report
    assert "- Validation status: **FAIL**" in report
    assert "- Release decision: **Hold** (`HOLD`)" in report
    assert "### Task Decisions" in report
    assert "- Acknowledgements: NONE_RECORDED" in report
    assert "- Release approval: **NOT_APPROVED**" in report


def test_decision_order_and_no_findings_are_proceed():
    assert decide_task_decision([], []) == "PROCEED"
    assert decide_task_decision([{"severity": INFORMATIONAL}], []) == "PROCEED"
    assert decide_task_decision([{"severity": MINOR}], []) == "PROCEED"
    assert (
        decide_task_decision([{"severity": WARNING}], [])
        == "PROCEED_WITH_LIMITATION"
    )
    assert decide_task_decision([{"severity": MAJOR}], []) == "HOLD"
    assert decide_task_decision([{"severity": CRITICAL}], []) == "HOLD"
    assert (
        decide_task_decision(
            [{"severity": WARNING}, {"severity": CRITICAL}], []
        )
        == "HOLD"
    )
    assert (
        decide_task_decision(
            [{"severity": INFORMATIONAL}],
            [{"rule_ids": ["A2-013"], "reason": "not assessed"}],
        )
        == "HOLD"
    )


def _checks_from_tasks(config: AuditConfig) -> dict[str, dict]:
    checks: dict[str, dict] = {}
    for task in task_specs(config):
        for group in task["mandatory_groups"]:
            for rule_id in group:
                checks[rule_id] = {
                    "rule_id": rule_id,
                    "outcome": "PASS",
                    "reason": "",
                    "observed": "assessed",
                }
    return checks


@pytest.mark.parametrize("mode", ["not_performed", "missing", "error"])
def test_unassessed_mandatory_prerequisite_holds_task_without_findings(mode):
    checks_by_rule = _checks_from_tasks(CONFIG)
    if mode == "not_performed":
        checks_by_rule["A2-013"] = {
            "rule_id": "A2-013",
            "outcome": "NOT_PERFORMED",
            "reason": "batch is blank in every row",
            "observed": "",
        }
    elif mode == "missing":
        checks_by_rule.pop("A2-013")
    else:
        checks_by_rule["A2-013"] = {
            "rule_id": "A2-013",
            "outcome": "ERROR",
            "reason": "synthetic check error",
            "observed": "",
        }
    model = build_decision_model(
        [], list(checks_by_rule.values()), CONFIG, "revision-test"
    )
    tasks = {task["task"]: task for task in model["task_decisions"]}

    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert (
        tasks["differential_expression"]["validation_status"]
        == "UNASSESSED_PREREQUISITE"
    )
    assert tasks["differential_expression"]["unassessed_mandatory_prerequisites"]
    assert model["release_decision"]["decision"] == "HOLD"
    assert model["release_decision"]["metadata_clean_export_allowed"] is False
    expected_exit = 2 if mode == "error" else 1
    assert model["release_decision"]["cli_exit_code"] == expected_exit


def test_critical_error_holds_both_tasks_blocks_export_and_removes_stale_file(
    tmp_path, capsys
):
    md = base_metadata().drop(columns=["organism"])
    counts = counts_for(base_metadata())
    metadata_path, counts_path = write(md, counts, tmp_path / "in")
    out = tmp_path / "out"
    out.mkdir()
    stale = out / "metadata_clean.tsv"
    stale.write_text("stale approved-looking export", encoding="utf-8")

    assert run(metadata_path, counts_path, out, config=CONFIG) == 1
    stdout = capsys.readouterr().out
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    report = (out / "audit_report.md").read_text(encoding="utf-8")

    assert stdout.startswith("FAIL: 1 blocking issue(s).")
    assert audit["verdict"] == "FAIL"
    assert audit["validation_status"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["held_tasks"] == [
        "metadata_export",
        "differential_expression",
    ]
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert audit["release_decision"]["cli_exit_code"] == 1
    tasks = task_by_id(audit)
    assert tasks["metadata_export"]["decision"] == "HOLD"
    assert tasks["differential_expression"]["decision"] == "HOLD"
    critical = issues_for(audit, "MISSING_COLUMNS")
    assert critical and critical[0]["spec_severity"] == CRITICAL
    assert findings_for(audit, "MISSING_COLUMNS")[0]["severity"] == CRITICAL
    assert not (out / "metadata_clean.tsv").exists()
    assert "- Validation status: **FAIL**" in report
    assert "Critical error" in report
    assert "- Release decision: **Hold** (`HOLD`)" in report


def test_major_error_holds_affected_task_only_and_keeps_unrelated_task(tmp_path):
    md = base_metadata()
    counts = counts_for(md).drop(columns=["D4_treated"])
    code, audit, report, out = run_case(md, counts, tmp_path)

    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["held_tasks"] == ["differential_expression"]
    assert audit["release_decision"]["proceed_tasks"] == ["metadata_export"]
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    tasks = task_by_id(audit)
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert tasks["differential_expression"]["decision"] == "HOLD"

    finding = findings_for(audit, "SAMPLE_MISSING_IN_MATRIX")[0]
    assert finding["severity"] == MAJOR
    assert finding["tasks"] == ["differential_expression"]
    assert finding["task"] == "differential_expression"
    assert finding["decision"] == "HOLD"
    assert finding["revision"] == audit["finding_revision"]
    assert finding["closure_state"] == "OPEN"
    assert finding["evidence_location"]
    assert finding["problem"]
    assert finding["cause"] == "Cause unverified."
    assert finding["consequence"]
    assert finding["corrective_action"]
    assert finding["human_to_proceed"] == "Yes"
    assert finding["human_to_resolve"] == "Yes"
    assert finding["owner"]
    assert finding["question"]
    assert finding["action"]
    assert finding["downstream_decision"] == finding["task_decisions"]
    assert [d["task"] for d in finding["task_decisions"]] == [
        "differential_expression"
    ]
    assert not (out / "metadata_clean.tsv").exists()
    assert "- Task `metadata_export` — **Proceed** (`PROCEED`)" in report
    assert (
        "- Task `differential_expression` — **Hold** (`HOLD`)" in report
    )


def test_major_error_metadata_finding_holds_both_tasks_and_prevents_export(
    tmp_path,
):
    md = base_metadata()
    duplicated = pd.concat([md, md.iloc[[0]]], ignore_index=True)
    code, audit, _report, out = run_case(
        duplicated, counts_for(md), tmp_path
    )

    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert set(audit["release_decision"]["held_tasks"]) == {
        "metadata_export",
        "differential_expression",
    }
    finding = findings_for(audit, "DUPLICATE_SAMPLE_ID")[0]
    assert finding["severity"] == MAJOR
    assert set(finding["tasks"]) == {
        "metadata_export",
        "differential_expression",
    }
    assert {d["decision"] for d in finding["task_decisions"]} == {"HOLD"}
    assert not (out / "metadata_clean.tsv").exists()


def test_analysis_warning_yields_limitation_not_hold(tmp_path):
    md = base_metadata()
    md["batch"] = ["b1", "b1", "b1", "b1", "b2", "b2", "b3", "b2"]
    code, audit, report, out = run_case(md, counts_for(md), tmp_path)

    # The missing formula holds differential_expression; the Warning remains
    # recorded as a Proceed-with-limitation reason on that held task.
    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert audit["release_decision"]["cli_exit_code"] == 1
    assert audit["release_decision"]["held_tasks"] == ["differential_expression"]
    assert audit["release_decision"]["limitation_tasks"] == []
    tasks = task_by_id(audit)
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert (
        "1 Warning finding(s) require Proceed with limitation."
        in tasks["differential_expression"]["reasons"]
    )
    finding = findings_for(audit, "BATCH_CONFOUNDING")[0]
    assert finding["severity"] == WARNING
    assert finding["human_to_proceed"] == "No"
    assert finding["human_to_resolve"] == "Yes"
    assert finding["owner"]
    assert finding["question"]
    assert not (out / "metadata_clean.tsv").exists()
    assert "- Release decision: **Hold** (`HOLD`)" in report


def test_metadata_warning_allows_limitation_for_both_tasks_and_export(tmp_path):
    md = base_metadata()
    md["tissue"] = ""
    code, audit, _report, out = run_case(md, counts_for(md), tmp_path)

    # Metadata Warning limits metadata_export, but missing design_formula still
    # holds differential_expression and the release gate withholds the export.
    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert audit["release_decision"]["held_tasks"] == ["differential_expression"]
    assert audit["release_decision"]["limitation_tasks"] == ["metadata_export"]
    tasks = task_by_id(audit)
    assert tasks["metadata_export"]["decision"] == "PROCEED_WITH_LIMITATION"
    assert tasks["differential_expression"]["decision"] == "HOLD"
    finding = findings_for(audit, "META-NA-001")[0]
    assert finding["severity"] == WARNING
    assert set(finding["tasks"]) == {
        "metadata_export",
        "differential_expression",
    }
    assert {d["task"]: d["decision"] for d in finding["task_decisions"]} == {
        "metadata_export": "PROCEED_WITH_LIMITATION",
        "differential_expression": "HOLD",
    }
    assert not (out / "metadata_clean.tsv").exists()


def test_minor_issue_does_not_become_critical_blocker(tmp_path):
    md = base_metadata()
    md.loc[0, "tissue"] = "lung "
    code, audit, _report, out = run_case(md, counts_for(md), tmp_path)

    # The Minor issue does not hold metadata_export; only the missing-formula
    # differential_expression prerequisite holds the release.
    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["held_tasks"] == ["differential_expression"]
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert task_by_id(audit)["metadata_export"]["decision"] == "PROCEED"
    assert task_by_id(audit)["differential_expression"]["decision"] == "HOLD"
    issue = issues_for(audit, "WHITESPACE")[0]
    assert issue["severity"] == "WARNING"
    assert issue["spec_severity"] == MINOR
    finding = findings_for(audit, "WHITESPACE")[0]
    assert finding["severity"] == MINOR
    assert finding["human_to_proceed"] == "No"
    assert finding["human_to_resolve"] == "No"
    assert finding["question"] == ""
    assert finding["action"]
    assert not (out / "metadata_clean.tsv").exists()


def test_no_acknowledgement_or_agent_override_path_exists(tmp_path):
    md = base_metadata().drop(columns=["organism"])
    code, audit, report, out = run_case(md, counts_for(base_metadata()), tmp_path)

    assert code == 1
    assert audit["acknowledgements"]["status"] == "NONE_RECORDED"
    assert audit["acknowledgements"]["recorded"] == []
    assert audit["acknowledgements"]["can_override_validation"] is False
    assert audit["release_approval"]["approved"] is False
    assert audit["release_approval"]["status"] == "NOT_APPROVED"
    assert audit["release_approval"]["eligible_for_review"] is False
    assert audit["release_decision"]["decision"] == "HOLD"
    assert not (out / "metadata_clean.tsv").exists()
    assert "acknowledgement cannot override validation" in report
    assert "Release approval: **NOT_APPROVED**" in report


FAULTS = {
    "missing_required_column": (
        lambda md, c: (md.drop(columns=["organism"]), c),
        "MISSING_COLUMNS",
        CRITICAL,
    ),
    "duplicate_sample_id": (
        lambda md, c: (pd.concat([md, md.iloc[[0]]], ignore_index=True), c),
        "DUPLICATE_SAMPLE_ID",
        MAJOR,
    ),
    "perfect_batch_confounding": (
        lambda md, c: (
            md.assign(
                batch=["b1", "b2", "b1", "b2", "b1", "b2", "b1", "b2"]
            ),
            c,
        ),
        "BATCH_CONFOUNDING",
        CRITICAL,
    ),
    "sample_missing_in_matrix": (
        lambda md, c: (md, c.drop(columns=["D4_treated"])),
        "SAMPLE_MISSING_IN_MATRIX",
        MAJOR,
    ),
    "non_integer_raw_counts": (
        lambda md, c: (
            md,
            c.assign(**{md["sample_id"].iloc[0]: [
                "10.5", "20", "30", "40", "50"
            ]}),
        ),
        "NON_INTEGER_COUNTS",
        CRITICAL,
    ),
    "negative_raw_counts": (
        lambda md, c: (
            md,
            c.assign(**{md["sample_id"].iloc[0]: [
                "-5", "20", "30", "40", "50"
            ]}),
        ),
        "NEGATIVE_COUNTS",
        CRITICAL,
    ),
    "zero_library_size": (
        lambda md, c: (
            md,
            c.assign(**{md["sample_id"].iloc[0]: ["0", "0", "0", "0", "0"]}),
        ),
        "LIBRARY_SIZE",
        CRITICAL,
    ),
    "invalid_layout_value": (
        lambda md, c: (md.assign(library_layout="triple"), c),
        "INVALID_ROW",
        CRITICAL,
    ),
}


@pytest.mark.parametrize("fault", sorted(FAULTS))
def test_old_false_pass_behavior_cannot_return(tmp_path, fault):
    md = base_metadata()
    counts = counts_for(md)
    mutate, code_expected, severity_expected = FAULTS[fault]
    bad_md, bad_counts = mutate(md, counts)

    code, audit, _report, out = run_case(bad_md, bad_counts, tmp_path)

    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["validation_status"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert audit["release_decision"]["cli_exit_code"] == 1
    assert not (out / "metadata_clean.tsv").exists()
    matching = findings_for(audit, code_expected)
    assert matching, (fault, [i["code"] for i in audit["issues"]])
    assert matching[0]["severity"] == severity_expected
    assert matching[0]["task_decisions"]
    assert all(
        item["decision"] == "HOLD" for item in matching[0]["task_decisions"]
    )
    for task in audit["task_decisions"]:
        if task["task"] in matching[0]["tasks"]:
            assert task["decision"] == "HOLD"
        else:
            assert task["decision"] != "HOLD"


def test_audit_decisions_are_deterministic_except_generated_at(tmp_path):
    md = base_metadata()
    counts = counts_for(md)
    metadata_path, counts_path = write(md, counts, tmp_path / "input")
    manifest = write_identity_manifest(
        counts, tmp_path / "input" / "identity_manifest.tsv"
    )
    out1 = tmp_path / "first"
    out2 = tmp_path / "second"
    assert (
        run(
            metadata_path,
            counts_path,
            out1,
            config=CONFIG,
            identity_manifest=manifest,
        )
        == 1
    )
    assert (
        run(
            metadata_path,
            counts_path,
            out2,
            config=CONFIG,
            identity_manifest=manifest,
        )
        == 1
    )
    audit1 = json.loads((out1 / "audit.json").read_text(encoding="utf-8"))
    audit2 = json.loads((out2 / "audit.json").read_text(encoding="utf-8"))
    report1 = (out1 / "audit_report.md").read_text(encoding="utf-8")
    report2 = (out2 / "audit_report.md").read_text(encoding="utf-8")

    assert {k: v for k, v in audit1.items() if k != "generated_at"} == {
        k: v for k, v in audit2.items() if k != "generated_at"
    }
    strip = lambda text: "\n".join(
        line
        for line in text.splitlines()
        if not line.startswith("- Generated:")
        and not line.startswith("- Validation date:")
    )
    assert strip(report1) == strip(report2)
