"""Contract tests for the Step 1 audit artifact (audit.json)."""

import hashlib
import json
from pathlib import Path

from agent2.cli import run
from agent2.config import AuditConfig
from tests._identity_fixture import write_identity_manifest_from_tsv

ROOT = Path(__file__).resolve().parents[1]
CONFIG = AuditConfig(
    analysis_type="deseq2",
    input_data_type="raw_counts",
    design_variables=("condition", "batch"),
    pairing_variable="subject_id",
    design_type="paired",
)
SEVERITIES = {"BLOCK", "WARNING", "REVIEW", "PASS"}
CHECK_OUTCOMES = SEVERITIES | {"NOT_PERFORMED", "ERROR"}
STATUSES = {
    "CONFIRMED",
    "POTENTIAL",
    "MISSING",
    "UNKNOWN",
    "AMBIGUOUS",
    "CONFLICTING",
    "UNVERIFIED",
    "NOT_APPLICABLE",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(out: Path) -> dict:
    return json.loads((out / "audit.json").read_text(encoding="utf-8"))


def test_clean_run_writes_canonical_audit_json(tmp_path):
    metadata = ROOT / "data" / "example_clean" / "metadata.tsv"
    counts = ROOT / "data" / "example_clean" / "counts.tsv"
    manifest = write_identity_manifest_from_tsv(
        counts, tmp_path / "identity_manifest.tsv"
    )
    assert (
        run(
            metadata,
            counts,
            tmp_path,
            config=CONFIG,
            identity_manifest=manifest,
        )
        == 1
    )

    audit = _load(tmp_path)
    assert audit["verdict"] == "FAIL"
    assert audit["release_decision"]["held_tasks"] == ["differential_expression"]
    assert audit["ruleset_version"] == "1.3.0"
    assert audit["config"]["analysis_type"] == "deseq2"
    assert audit["config"]["input_data_type"] == "raw_counts"
    assert audit["config"]["design_variables"] == ["condition", "batch"]
    assert audit["config"]["design_type"] == "paired"
    assert audit["config"]["pairing_variable"] == "subject_id"
    assert audit["config"]["processing_description"] is None
    assert audit["config"]["outlier_mad"] == 3.0
    assert set(audit["environment"]) == {"python", "pandas", "pydantic"}
    assert audit["inputs"]["metadata"]["sha256"] == _sha256(metadata)
    assert audit["inputs"]["counts"]["sha256"] == _sha256(counts)

    registry = {rule["rule_id"] for rule in audit["rules"]}
    for issue in audit["issues"]:
        assert issue["rule_id"] in registry
        assert issue["severity"] in SEVERITIES
        assert issue["status"] in STATUSES
        for field in (
            "affected",
            "observed",
            "expected",
            "suggestion",
            "code",
            "title",
        ):
            assert field in issue

    for check in audit["checks"]:
        assert check["rule_id"] in registry
        assert check["outcome"] in CHECK_OUTCOMES
        assert check["status"] in STATUSES

    passed = [check for check in audit["checks"] if check["outcome"] == "PASS"]
    assert passed
    not_performed = {check["rule_id"] for check in audit["not_performed"]}
    assert not_performed == {
        "A2-021",
        "A2-022",
        "DATA-TMM-001",
        "DATA-DIST-001",
        "DATA-MISS-001",
        "PROCESSING-001",
        "DESIGN-MODEL-003",
    }
    assert audit["summary"]["checks_passed"] == len(passed)
    assert audit["summary"]["not_performed"] == 7
    assert audit["summary"]["info"] == 4
    # DATA-GENEID-001 adds a REVIEW for the versioned example_clean gene IDs.
    assert audit["summary"]["reviews"] == 2


def test_blocked_run_keeps_exit_code_and_issue_codes(tmp_path):
    metadata = ROOT / "data" / "example_bad" / "metadata.tsv"
    counts = ROOT / "data" / "example_bad" / "counts.tsv"
    assert run(metadata, counts, tmp_path, config=CONFIG) == 1

    audit = _load(tmp_path)
    assert audit["verdict"] == "FAIL"
    blocking = {
        issue["code"] for issue in audit["issues"] if issue["severity"] == "BLOCK"
    }
    assert "DUPLICATE_SAMPLE_ID" in blocking
    assert "BATCH_CONFOUNDING" in blocking
    assert "NON_INTEGER_COUNTS" in blocking
    assert audit["summary"]["blocking"] == len(blocking)

    report = (tmp_path / "audit_report.md").read_text(encoding="utf-8")
    assert "## Blocking" in report
    for code in blocking:
        assert code in report


def test_error_run_also_writes_audit_json(tmp_path):
    metadata = tmp_path / "empty.tsv"
    metadata.write_text("", encoding="utf-8")
    counts = ROOT / "data" / "example_clean" / "counts.tsv"
    assert run(metadata, counts, tmp_path / "out", config=CONFIG) == 2

    audit = _load(tmp_path / "out")
    assert audit["verdict"] == "ERROR"
    assert any(issue["code"] == "CHECK_ERROR" for issue in audit["issues"])
    assert (tmp_path / "out" / "audit_report.md").exists()
