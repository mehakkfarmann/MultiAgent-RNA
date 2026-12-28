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


def test_clean_example_is_approved(tmp_path):
    manifest = write_identity_manifest_from_tsv(
        ROOT / "data" / "example_clean" / "counts.tsv",
        tmp_path / "identity_manifest.tsv",
    )
    code = run(
        ROOT / "data" / "example_clean" / "metadata.tsv",
        ROOT / "data" / "example_clean" / "counts.tsv",
        tmp_path,
        config=CONFIG,
        identity_manifest=manifest,
    )
    # deseq2 without design_formula holds differential_expression only and
    # withholds metadata_clean.tsv under the existing release gate.
    assert code == 1
    assert not (tmp_path / "metadata_clean.tsv").exists()
    assert (tmp_path / "data_dictionary.md").exists()
    report = (tmp_path / "audit_report.md").read_text(encoding="utf-8")
    assert "- Verdict: **FAIL**" in report
    assert "DESIGN-MODEL-003" in report
    assert "design_formula" in report


def test_bad_example_is_blocked(tmp_path, capsys):
    code = run(
        ROOT / "data" / "example_bad" / "metadata.tsv",
        ROOT / "data" / "example_bad" / "counts.tsv",
        tmp_path,
        config=CONFIG,
    )
    assert code == 1
    assert not (tmp_path / "metadata_clean.tsv").exists()
    assert (tmp_path / "data_dictionary.md").exists()
    assert "Dictionary:" in capsys.readouterr().out
    report = (tmp_path / "audit_report.md").read_text(encoding="utf-8")
    for issue_code in (
        "DUPLICATE_SAMPLE_ID",
        "BATCH_CONFOUNDING",
        "NON_INTEGER_COUNTS",
        "SAMPLE_MISSING_IN_MATRIX",
        "SAMPLE_MISSING_IN_METADATA",
        "META-INPUT-001",
        "STRANDEDNESS_UNKNOWN",
    ):
        assert issue_code in report


def test_error_run_removes_stale_dictionary(tmp_path):
    manifest = write_identity_manifest_from_tsv(
        ROOT / "data" / "example_clean" / "counts.tsv",
        tmp_path / "identity_manifest.tsv",
    )
    assert (
        run(
            ROOT / "data" / "example_clean" / "metadata.tsv",
            ROOT / "data" / "example_clean" / "counts.tsv",
            tmp_path,
            config=CONFIG,
            identity_manifest=manifest,
        )
        == 1
    )
    assert (tmp_path / "data_dictionary.md").exists()

    empty_metadata = tmp_path / "empty.tsv"
    empty_metadata.write_text("", encoding="utf-8")
    assert (
        run(
            empty_metadata,
            ROOT / "data" / "example_clean" / "counts.tsv",
            tmp_path,
            config=CONFIG,
        )
        == 2
    )
    assert not (tmp_path / "data_dictionary.md").exists()
