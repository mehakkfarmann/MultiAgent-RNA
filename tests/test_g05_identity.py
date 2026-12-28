"""G05: trusted identity manifest checks for count-matrix header swaps."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from agent2.cli import run
from scripts.generate_g05_fixtures import generate_g05_fixtures

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data" / "g05_fixtures"
METADATA = FIXTURES / "metadata.tsv"
COUNTS = FIXTURES / "counts.tsv"
MANIFEST = FIXTURES / "manifest.tsv"
CONFIG_PATH = FIXTURES / "config.yaml"
IDENTITY_RULE = "IDENTITY-001"
MISMATCH_CODE = "SAMPLE_IDENTITY_MISMATCH"
INVALID_CODE = "IDENTITY_MANIFEST_INVALID"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tree_hashes(folder: Path) -> dict[str, str]:
    return {
        path.relative_to(folder).as_posix(): _sha256(path)
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def _run(
    tmp_path: Path,
    *,
    metadata: Path = METADATA,
    counts: Path = COUNTS,
    manifest: Path | None = MANIFEST,
    out_name: str = "out",
) -> tuple[int, dict, Path]:
    out = tmp_path / out_name
    code = run(
        metadata,
        counts,
        out,
        config_path=CONFIG_PATH,
        identity_manifest=manifest,
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    return code, audit, out


def _tasks(audit: dict) -> dict[str, dict]:
    return {task["task"]: task for task in audit["task_decisions"]}


def _check(audit: dict) -> dict:
    matches = [
        check for check in audit["checks"] if check["rule_id"] == IDENTITY_RULE
    ]
    assert len(matches) == 1, matches
    return matches[0]


def _findings(audit: dict, code: str) -> list[dict]:
    return [finding for finding in audit["findings"] if finding["code"] == code]


def _replace_tsv_cell(
    source: Path,
    target: Path,
    *,
    row_index: int,
    column_index: int,
    value: str,
) -> Path:
    lines = source.read_text(encoding="utf-8").splitlines()
    cells = lines[row_index].split("\t")
    cells[column_index] = value
    lines[row_index] = "\t".join(cells)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def test_clean_manifest_match_verifies_identity_and_passes(tmp_path):
    code, audit, out = _run(tmp_path)

    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    check = _check(audit)
    assert check["outcome"] == "PASS"
    assert not _findings(audit, MISMATCH_CODE)
    assert not _findings(audit, INVALID_CODE)
    tasks = _tasks(audit)
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert any(
        "DESIGN-MODEL-003" in item["rule_ids"]
        for item in tasks["differential_expression"][
            "unassessed_mandatory_prerequisites"
        ]
    )
    assert not (out / "metadata_clean.tsv").exists()


def test_identity_manifest_path_and_sha256_are_recorded_in_audit(tmp_path):
    code, audit, _ = _run(tmp_path)

    assert code == 1
    assert audit["inputs"]["identity_manifest"] == {
        "path": str(MANIFEST),
        "sha256": _sha256(MANIFEST),
    }


def test_identity_manifest_sha256_is_included_in_finding_revision(tmp_path):
    swapped = FIXTURES / "variants" / "swapped_headers.tsv"
    code, audit, _ = _run(tmp_path, counts=swapped, out_name="base")

    assert code == 1
    base_findings = _findings(audit, MISMATCH_CODE)
    assert base_findings
    base_revision = base_findings[0]["revision"]
    assert all(finding["revision"] == base_revision for finding in base_findings)
    assert audit["finding_revision"] == base_revision

    same_bytes = tmp_path / "manifest_copy.tsv"
    same_bytes.write_bytes(MANIFEST.read_bytes())
    code, audit, _ = _run(
        tmp_path,
        counts=swapped,
        manifest=same_bytes,
        out_name="copy",
    )
    assert code == 1
    copied_findings = _findings(audit, MISMATCH_CODE)
    assert copied_findings
    assert copied_findings[0]["revision"] == base_revision

    changed = _replace_tsv_cell(
        MANIFEST,
        tmp_path / "manifest_changed.tsv",
        row_index=1,
        column_index=2,
        value="68",
    )
    code, audit, _ = _run(
        tmp_path,
        counts=swapped,
        manifest=changed,
        out_name="changed",
    )
    assert code == 1
    assert audit["inputs"]["identity_manifest"] == {
        "path": str(changed),
        "sha256": _sha256(changed),
    }
    changed_findings = _findings(audit, MISMATCH_CODE)
    assert changed_findings
    assert changed_findings[0]["revision"] != base_revision
    assert audit["finding_revision"] == changed_findings[0]["revision"]


def test_exact_numeric_equality_ignores_trailing_zero_without_rounding(
    tmp_path,
):
    counts = _replace_tsv_cell(
        COUNTS,
        tmp_path / "counts_120.tsv",
        row_index=1,
        column_index=1,
        value="120",
    )
    manifest = _replace_tsv_cell(
        MANIFEST,
        tmp_path / "manifest_120_0.tsv",
        row_index=1,
        column_index=1,
        value="120.0",
    )

    code, audit, _ = _run(tmp_path, counts=counts, manifest=manifest)

    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert _check(audit)["outcome"] == "PASS"
    assert not _findings(audit, MISMATCH_CODE)


def test_numeric_120_and_120_1_still_mismatch(tmp_path):
    counts = _replace_tsv_cell(
        COUNTS,
        tmp_path / "counts_120.tsv",
        row_index=1,
        column_index=1,
        value="120",
    )
    manifest = _replace_tsv_cell(
        MANIFEST,
        tmp_path / "manifest_120_1.tsv",
        row_index=1,
        column_index=1,
        value="120.1",
    )

    code, audit, _ = _run(tmp_path, counts=counts, manifest=manifest)

    assert code == 1
    findings = _findings(audit, MISMATCH_CODE)
    assert len(findings) == 1
    assert findings[0]["evidence"]["affected"] == "S01"
    assert "observed '120'" in findings[0]["evidence"]["observed"]
    assert "expected '120.1'" in findings[0]["evidence"]["observed"]


def test_swapped_headers_are_two_critical_errors_and_are_not_repaired(tmp_path):
    swapped = FIXTURES / "variants" / "swapped_headers.tsv"
    before = {
        "metadata": _sha256(METADATA),
        "counts": _sha256(swapped),
        "manifest": _sha256(MANIFEST),
    }

    code, audit, out = _run(tmp_path, counts=swapped)

    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert _check(audit)["outcome"] == "BLOCK"
    assert not (out / "metadata_clean.tsv").exists()
    tasks = _tasks(audit)
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert tasks["differential_expression"]["decision"] == "HOLD"

    findings = _findings(audit, MISMATCH_CODE)
    assert len(findings) == 2
    assert {finding["evidence"]["affected"] for finding in findings} == {
        "S01",
        "S03",
    }
    for finding in findings:
        assert finding["rule_id"] == IDENTITY_RULE
        assert finding["severity"] == "Critical error"
        assert finding["status"] == "CONFIRMED"
        assert finding["tasks"] == ["differential_expression"]
        assert finding["decision"] == "HOLD"
        assert "fingerprint" in finding["problem"].lower()
        assert finding["evidence"]["observed"] != finding["evidence"]["expected"]
        assert "Do not rename or reorder" in finding["corrective_action"]
    assert not _findings(audit, INVALID_CODE)

    assert _sha256(METADATA) == before["metadata"]
    assert _sha256(swapped) == before["counts"]
    assert _sha256(MANIFEST) == before["manifest"]


def test_missing_manifest_is_not_performed_unverified_and_holds_analysis_only(
    tmp_path,
):
    code, audit, out = _run(tmp_path, manifest=None)

    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    check = _check(audit)
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "UNVERIFIED"
    assert "manifest" in check["reason"].lower()
    assert "unverified" in check["reason"].lower()
    assert not _findings(audit, MISMATCH_CODE)
    assert not _findings(audit, INVALID_CODE)

    tasks = _tasks(audit)
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert (
        tasks["differential_expression"]["validation_status"]
        == "UNASSESSED_PREREQUISITE"
    )
    unassessed = tasks["differential_expression"][
        "unassessed_mandatory_prerequisites"
    ]
    assert any(IDENTITY_RULE in item["rule_ids"] for item in unassessed)
    assert not (out / "metadata_clean.tsv").exists()


def test_reordered_gene_rows_match_manifest_in_both_files(tmp_path):
    reordered = FIXTURES / "variants" / "reordered_genes.tsv"
    code, audit, _ = _run(
        tmp_path, counts=reordered, out_name="matrix_reordered"
    )
    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert not _findings(audit, MISMATCH_CODE)

    lines = MANIFEST.read_text(encoding="utf-8").splitlines()
    reversed_manifest = tmp_path / "reversed_manifest.tsv"
    reversed_manifest.write_text(
        "\n".join([lines[0]] + list(reversed(lines[1:]))) + "\n",
        encoding="utf-8",
    )
    code, audit, _ = _run(
        tmp_path,
        manifest=reversed_manifest,
        out_name="manifest_reordered",
    )
    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert not _findings(audit, MISMATCH_CODE)


def test_intact_columns_moved_with_metadata_rows_match_manifest(tmp_path):
    moved_counts = FIXTURES / "variants" / "columns_moved.tsv"
    moved_metadata = FIXTURES / "variants" / "moved_metadata.tsv"
    code, audit, _ = _run(
        tmp_path,
        metadata=moved_metadata,
        counts=moved_counts,
    )

    assert code == 1
    assert audit["verdict"] == "FAIL"
    check = _check(audit)
    assert check["outcome"] == "PASS"
    assert not _findings(audit, MISMATCH_CODE)


def test_manifest_is_built_from_per_sample_source_files():
    manifest_lines = MANIFEST.read_text(encoding="utf-8").splitlines()
    header = manifest_lines[0].split("\t")
    assert header[0] == "gene_id"
    sample_ids = header[1:]
    assert sample_ids == [f"S0{i}" for i in range(1, 9)]
    for column_index, sample_id in enumerate(sample_ids, start=1):
        source_lines = (
            FIXTURES / "source_samples" / f"{sample_id}.tsv"
        ).read_text(encoding="utf-8").splitlines()
        source_values = [
            line.split("\t")[1] for line in source_lines[1:]
        ]
        manifest_values = [
            line.split("\t")[column_index] for line in manifest_lines[1:]
        ]
        assert manifest_values == source_values


def test_generator_reproduces_fixture_tree_exactly(tmp_path):
    generated = generate_g05_fixtures(tmp_path / "generated")

    assert _tree_hashes(generated) == _tree_hashes(FIXTURES)


@pytest.mark.parametrize(
    "manifest_name",
    [
        "malformed_missing_gene_id.tsv",
        "malformed_short_row.tsv",
        "duplicate_sample_header.tsv",
        "duplicate_gene_row.tsv",
        "missing_sample.tsv",
        "missing_gene.tsv",
        "extra_sample.tsv",
        "blank_value.tsv",
    ],
)
def test_malformed_duplicate_or_incomplete_manifest_holds_analysis(
    tmp_path, manifest_name
):
    manifest = FIXTURES / "manifests" / manifest_name
    code, audit, out = _run(tmp_path, manifest=manifest)

    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert audit["release_decision"]["decision"] == "HOLD"
    findings = _findings(audit, INVALID_CODE)
    assert findings
    assert all(
        finding["severity"] == "Critical error" for finding in findings
    )
    assert not _findings(audit, MISMATCH_CODE)
    tasks = _tasks(audit)
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert not (out / "metadata_clean.tsv").exists()


def test_unreadable_manifest_path_holds_without_validator_error(tmp_path):
    missing = tmp_path / "does_not_exist.tsv"
    code, audit, _ = _run(tmp_path, manifest=missing)

    assert code == 1
    assert audit["verdict"] == "FAIL"
    assert _findings(audit, INVALID_CODE)
    assert not [issue for issue in audit["issues"] if issue["code"] == "CHECK_ERROR"]


def test_cli_identity_manifest_option_clean_and_swapped(tmp_path):
    base_command = [
        sys.executable,
        "-m",
        "agent2",
        "--metadata",
        str(METADATA),
        "--counts",
        str(COUNTS),
        "--config",
        str(CONFIG_PATH),
        "--identity-manifest",
        str(MANIFEST),
    ]
    clean_out = tmp_path / "cli_clean"
    clean = subprocess.run(
        base_command + ["--out", str(clean_out)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert clean.returncode == 1, clean.stdout + clean.stderr
    clean_audit = json.loads(
        (clean_out / "audit.json").read_text(encoding="utf-8")
    )
    assert clean_audit["verdict"] == "FAIL"
    assert clean_audit["release_decision"]["held_tasks"] == [
        "differential_expression"
    ]

    swapped_out = tmp_path / "cli_swapped"
    swapped = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent2",
            "--metadata",
            str(METADATA),
            "--counts",
            str(FIXTURES / "variants" / "swapped_headers.tsv"),
            "--config",
            str(CONFIG_PATH),
            "--identity-manifest",
            str(MANIFEST),
            "--out",
            str(swapped_out),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert swapped.returncode == 1, swapped.stdout + swapped.stderr
    swapped_audit = json.loads(
        (swapped_out / "audit.json").read_text(encoding="utf-8")
    )
    assert {
        issue["affected"]
        for issue in swapped_audit["issues"]
        if issue["code"] == MISMATCH_CODE
    } == {"S01", "S03"}
