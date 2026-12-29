"""V13 Step 2: design matrix construction and rank in R.

Covers ``model.matrix`` plus non-LAPACK QR rank/residual df, explicit column
type declarations, sample alignment, holds, and the §8.2 audit record.
Contrast estimability and nested LRT deliberately remain not implemented.
"""

from __future__ import annotations

import functools
import json
import os
import shutil
from pathlib import Path

import pandas as pd
import pytest

from agent2 import r_bridge
from agent2.cli import main, run
from agent2.config import AuditConfig, resolve_config
from agent2.decisions import task_specs
from agent2.loaders import load_metadata
from agent2.rules import CODE_TO_RULE, RULES
from tests._identity_fixture import write_identity_manifest_from_tsv

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data" / "v13_step2_fixtures"
RULE = "DESIGN-MODEL-004"
REMAINING_RULE = "DESIGN-MODEL-003"


def _real_rscript() -> Path:
    candidates: list[Path] = []
    env_path = os.environ.get("RSCRIPT")
    if env_path:
        candidates.append(Path(env_path))
    which = shutil.which("Rscript")
    if which:
        candidates.append(Path(which))
    for pattern in (
        "OneDrive*/all_setup/R-*/bin/Rscript.exe",
        "all_setup/R-*/bin/Rscript.exe",
    ):
        candidates.extend(sorted(Path.home().glob(pattern)))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RuntimeError(
        "No working Rscript fixture found; set RSCRIPT to the installed Rscript.exe"
    )


REAL_R = _real_rscript()


def _case(name: str) -> tuple[Path, Path]:
    case = FIXTURES / name
    return case / "metadata.tsv", case / "counts.tsv"


def _config(
    *,
    formula: str | None = "~ condition",
    column_types: dict[str, str] | None = None,
    analysis_type: str = "deseq2",
    input_data_type: str = "raw_counts",
    design_variables: tuple[str, ...] = ("condition", "batch"),
    pairing_variable: str | None = "subject_id",
    design_type: str = "paired",
    processing_description: str | None = None,
    rscript_path: str | None = str(REAL_R),
) -> AuditConfig:
    return AuditConfig(
        analysis_type=analysis_type,
        input_data_type=input_data_type,
        design_variables=design_variables,
        pairing_variable=pairing_variable,
        design_type=design_type,
        processing_description=processing_description,
        design_formula=formula,
        rscript_path=rscript_path,
        column_types=column_types or {},
    )


@functools.lru_cache(maxsize=1)
def _discovery() -> r_bridge.RDiscovery:
    discovery = r_bridge.discover_rscript(str(REAL_R))
    assert discovery.available
    return discovery


def _use_cached_discovery(monkeypatch) -> None:
    """Reuse one verified discovery per test process (probe loads DESeq2)."""
    discovery = _discovery()
    monkeypatch.setattr(
        r_bridge,
        "discover_rscript",
        lambda configured_path=None: discovery,
    )


def _run_case(
    tmp_path: Path,
    case: str,
    *,
    formula: str | None = "~ condition",
    column_types: dict[str, str] | None = None,
    config: AuditConfig | None = None,
    out_name: str = "out",
    metadata: Path | None = None,
    counts: Path | None = None,
) -> tuple[int, dict, Path]:
    md_path, counts_path = _case(case)
    metadata = metadata or md_path
    counts = counts or counts_path
    manifest = write_identity_manifest_from_tsv(
        counts, tmp_path / f"{out_name}_identity_manifest.tsv"
    )
    out = tmp_path / out_name
    resolved = config or _config(
        formula=formula, column_types=column_types
    )
    code = run(
        metadata,
        counts,
        out,
        config=resolved,
        identity_manifest=manifest,
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    return code, audit, out


def _check(audit: dict, rule_id: str = RULE) -> dict:
    matches = [check for check in audit["checks"] if check["rule_id"] == rule_id]
    assert len(matches) == 1, matches
    return matches[0]


def _checks(audit: dict, rule_id: str = RULE) -> list[dict]:
    return [check for check in audit["checks"] if check["rule_id"] == rule_id]


def _issues(audit: dict, code: str) -> list[dict]:
    return [issue for issue in audit["issues"] if issue["code"] == code]


def _tasks(audit: dict) -> dict[str, dict]:
    return {task["task"]: task for task in audit["task_decisions"]}


def _matrix(audit: dict) -> dict:
    matrix = audit.get("design_matrix")
    assert isinstance(matrix, dict), matrix
    return matrix


# -------------------------------------------------------------- registry ---


def test_design_model_004_and_codes_are_registered_and_mapped():
    assert RULE in RULES
    for code in (
        "COLUMN_TYPE_UNDECLARED",
        "COLUMN_TYPE_UNKNOWN_COLUMN",
        "DESIGN_NUMERIC_INVALID",
        "DESIGN_SAMPLE_MISMATCH",
        "DESIGN_MATRIX_FAILED",
        "DESIGN_MATRIX_RANK_DEFICIENT",
        "DESIGN_MATRIX_NO_RESIDUAL_DF",
        "DESIGN_MATRIX_RANK_UNSTABLE",
    ):
        assert CODE_TO_RULE[code] == RULE


def test_task_specs_make_step2_mandatory_for_formula_and_limma_processed():
    with_formula = _config(formula="~ condition")
    groups = [
        item
        for task in task_specs(with_formula)
        if task["task"] == "differential_expression"
        for group in task["mandatory_groups"]
        for item in [tuple(group)]
    ]
    assert ("DESIGN-MODEL-004",) in groups
    assert ("DESIGN-MODEL-003",) in groups

    limma_no_formula = _config(
        formula=None,
        analysis_type="limma_processed",
        input_data_type="log2_expression",
        processing_description="log2(TPM+1)",
    )
    limma_groups = [
        tuple(group)
        for task in task_specs(limma_no_formula)
        if task["task"] == "differential_expression"
        for group in task["mandatory_groups"]
    ]
    assert ("DESIGN-MODEL-003",) in limma_groups
    assert ("DESIGN-MODEL-004",) not in limma_groups


# ---------------------------------------------------------------- config ---


def test_column_types_config_roundtrip_yaml_and_cli(tmp_path):
    yaml_path = tmp_path / "config.yaml"
    yaml_path.write_text(
        "analysis_type: deseq2\n"
        "input_data_type: raw_counts\n"
        "design_variables:\n"
        "  - condition\n"
        "  - batch\n"
        "design_type: paired\n"
        "pairing_variable: subject_id\n"
        "design_formula: \"~ dose\"\n"
        "column_types:\n"
        "  dose: factor\n"
        f"rscript_path: \"{str(REAL_R).replace(chr(92), '/')}\"\n",
        encoding="utf-8",
        newline="\n",
    )
    resolved = resolve_config(config_path=yaml_path)
    assert resolved.column_types == {"dose": "factor"}
    assert resolved.to_dict()["column_types"] == {"dose": "factor"}

    metadata, counts = _case("numeric_dose")
    manifest = write_identity_manifest_from_tsv(counts, tmp_path / "manifest.tsv")
    out = tmp_path / "out"
    code = main(
        [
            "--metadata",
            str(metadata),
            "--counts",
            str(counts),
            "--out",
            str(out),
            "--config",
            str(yaml_path),
            "--column-type",
            "dose=factor",
            "--column-type",
            "batch=factor",
            "--identity-manifest",
            str(manifest),
        ]
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    # YAML values are overridden as a whole by CLI declarations; either way
    # dose remains declared factor and no undeclared-type finding appears.
    assert code == 1
    assert audit["config"]["column_types"] == {
        "batch": "factor",
        "dose": "factor",
    }
    assert _issues(audit, "COLUMN_TYPE_UNDECLARED") == []


@pytest.mark.parametrize(
    "column_types",
    [
        {"dose": "integer"},
        ["dose=factor"],
    ],
)
def test_invalid_column_types_config_fails_cleanly(tmp_path, column_types):
    metadata, counts = _case("numeric_dose")
    out = tmp_path / "out"
    config = _config(formula="~ dose")
    object.__setattr__(config, "column_types", column_types)
    code = run(metadata, counts, out, config=config)
    assert code == 2
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    assert any(
        "column_types" in issue["message"] for issue in audit["issues"]
    )


# --------------------------------------------------- matrix and rank cases --


@pytest.mark.parametrize(
    "case,formula,column_types,expected,expected_outcome",
    [
        ("rank_1v3", "~ condition", {}, (4, 2, 2, 2), "PASS"),
        ("confounded_2v2", "~ batch + condition", {}, (4, 3, 2, 2), "BLOCK"),
        ("groups_batch", "~ batch + group", {}, (6, 4, 3, 3), "BLOCK"),
        ("crossed_additive", "~ batch + condition", {}, (4, 3, 3, 1), "PASS"),
        ("crossed_interaction", "~ batch * condition", {}, (4, 4, 4, 0), "BLOCK"),
        (
            "subjects_2x2",
            "~ group + subject_id + condition",
            {},
            (8, 6, 5, 3),
            "BLOCK",
        ),
        (
            "subjects_2x2",
            "~ subject_id + condition",
            {},
            (8, 5, 5, 3),
            "PASS",
        ),
        (
            "subjects_2x2",
            "~ group + group:ind + group:condition",
            {"ind": "factor"},
            (8, 6, 6, 2),
            "PASS",
        ),
        (
            "subjects_2x2",
            "~ group + group:ind + group:condition",
            {"ind": "numeric"},
            (8, 6, 6, 2),
            "PASS",
        ),
    ],
)
def test_design_matrix_dimensions_and_rank_match_r(
    tmp_path,
    monkeypatch,
    case,
    formula,
    column_types,
    expected,
    expected_outcome,
):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path, case, formula=formula, column_types=column_types
    )
    matrix = _matrix(audit)
    assert (
        matrix["n"],
        matrix["p"],
        matrix["rank"],
        matrix["residual_df"],
    ) == expected
    assert _check(audit)["outcome"] == expected_outcome
    assert code == 1
    assert not (out / "metadata_clean.tsv").exists()


# ------------------------------------------------ numeric-looking columns ---


def test_undeclared_numeric_looking_column_is_held_and_asks(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(tmp_path, "numeric_dose", formula="~ dose")
    issue = _issues(audit, "COLUMN_TYPE_UNDECLARED")
    assert code == 1
    assert issue
    assert issue[0]["rule_id"] == RULE
    assert issue[0]["severity"] == "BLOCK"
    assert "dose" in issue[0]["message"]
    assert "D1" in issue[0]["message"]
    assert "declare" in issue[0]["suggestion"].lower()
    assert audit["design_matrix"] is None
    assert _check(audit)["outcome"] == "BLOCK"
    assert _issues(audit, "DESIGN_MATRIX_RANK_DEFICIENT") == []
    assert _tasks(audit)["differential_expression"]["decision"] == "HOLD"
    assert _tasks(audit)["metadata_export"]["decision"] == "PROCEED"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert not (out / "metadata_clean.tsv").exists()


def test_declared_factor_numeric_looking_column_is_factor(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path,
        "numeric_dose",
        formula="~ dose",
        column_types={"dose": "factor"},
    )
    matrix = _matrix(audit)
    assert code == 1
    assert (matrix["n"], matrix["p"], matrix["rank"], matrix["residual_df"]) == (
        6,
        3,
        3,
        3,
    )
    assert matrix["coefficient_names"] == ["(Intercept)", "dose2", "dose3"]
    assert matrix["factor_levels"] == {"dose": ["1", "2", "3"]}
    assert matrix["reference_levels"] == {"dose": "1"}
    assert matrix["symbol_types"] == {"dose": "factor"}
    assert matrix["symbol_declarations"] == {"dose": "declared_factor"}
    assert _check(audit)["outcome"] == "PASS"
    assert not (out / "metadata_clean.tsv").exists()


def test_declared_numeric_numeric_looking_column_is_numeric(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path,
        "numeric_dose",
        formula="~ dose",
        column_types={"dose": "numeric"},
    )
    matrix = _matrix(audit)
    assert code == 1
    assert (matrix["n"], matrix["p"], matrix["rank"], matrix["residual_df"]) == (
        6,
        2,
        2,
        4,
    )
    assert matrix["coefficient_names"] == ["(Intercept)", "dose"]
    assert matrix["factor_levels"] == {}
    assert matrix["reference_levels"] == {}
    assert matrix["symbol_types"] == {"dose": "numeric"}
    assert matrix["symbol_declarations"] == {"dose": "declared_numeric"}
    assert _check(audit)["outcome"] == "PASS"


def test_declared_numeric_with_non_numeric_value_is_rejected(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path,
        "numeric_invalid",
        formula="~ dose",
        column_types={"dose": "numeric"},
    )
    issue = _issues(audit, "DESIGN_NUMERIC_INVALID")
    assert code == 1
    assert issue
    assert issue[0]["rule_id"] == RULE
    assert issue[0]["severity"] == "BLOCK"
    assert "dose" in issue[0]["message"]
    assert "bad1" in issue[0]["message"]
    assert "6" in issue[0]["message"]
    assert "D1" in issue[0]["message"]
    assert audit["design_matrix"] is None
    assert _check(audit)["outcome"] == "BLOCK"
    assert _tasks(audit)["differential_expression"]["decision"] == "HOLD"
    assert _tasks(audit)["metadata_export"]["decision"] == "PROCEED"
    assert not (out / "metadata_clean.tsv").exists()


def test_declared_numeric_with_nonfinite_value_is_rejected(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path,
        "numeric_nonfinite",
        formula="~ dose",
        column_types={"dose": "numeric"},
    )
    issue = _issues(audit, "DESIGN_NUMERIC_INVALID")
    assert code == 1
    assert issue
    assert "dose" in issue[0]["message"]
    assert "1e999" in issue[0]["message"]
    assert audit["design_matrix"] is None
    assert _check(audit)["outcome"] == "BLOCK"
    assert not (out / "metadata_clean.tsv").exists()


def test_unknown_declared_column_type_is_rejected(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path,
        "numeric_dose",
        formula="~ condition",
        column_types={"not_a_column": "factor"},
    )
    issue = _issues(audit, "COLUMN_TYPE_UNKNOWN_COLUMN")
    assert code == 1
    assert issue
    assert "not_a_column" in issue[0]["message"]
    assert audit["design_matrix"] is None
    assert _check(audit)["outcome"] == "BLOCK"
    assert not (out / "metadata_clean.tsv").exists()


# ------------------------------------------- missing / nonfinite rejection ---


@pytest.mark.parametrize(
    "replace_value,expected_code",
    [
        ("missing", "FORMULA_MISSING_VALUE"),
        ("NA", "FORMULA_MISSING_VALUE"),
        ("Inf", "FORMULA_NONFINITE_VALUE"),
        ("-Inf", "FORMULA_NONFINITE_VALUE"),
    ],
)
def test_missing_and_nonfinite_values_rejected_before_matrix(
    replace_value, expected_code
):
    metadata, counts = _case("numeric_dose")
    md = load_metadata(metadata)
    md.loc[1, "dose"] = replace_value
    sample_ids = list(pd.read_csv(counts, sep="\t", nrows=0).columns[1:])
    result = r_bridge.build_design_matrix(
        "~ dose",
        md,
        _discovery(),
        column_types={"dose": "numeric"},
        sample_ids=sample_ids,
    )
    assert result.status == "rejected"
    assert result.error_code == expected_code
    assert result.n is None
    assert result.p is None
    assert result.rank is None
    assert result.residual_df is None
    assert "dose" in result.message
    assert "D2" in result.message


# --------------------------------------------------------- sample alignment --


def test_model_rows_follow_count_matrix_sample_order(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, _ = _run_case(tmp_path, "sample_order", formula="~ condition")
    matrix = _matrix(audit)
    assert code == 1
    assert matrix["sample_order"] == ["S3", "S4", "S1", "S2"]
    assert (matrix["n"], matrix["p"], matrix["rank"], matrix["residual_df"]) == (
        4,
        2,
        2,
        2,
    )
    assert _check(audit)["outcome"] == "PASS"


def test_metadata_extra_row_is_not_silently_dropped(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path, "sample_extra_metadata", formula="~ condition"
    )
    issue = _issues(audit, "DESIGN_SAMPLE_MISMATCH")
    assert code == 1
    assert issue
    assert issue[0]["rule_id"] == RULE
    assert "S5" in issue[0]["message"]
    assert "not dropped" in issue[0]["message"].lower() or "no rows" in issue[0]["message"].lower()
    assert audit["design_matrix"] is None
    assert _check(audit)["outcome"] == "BLOCK"
    assert _tasks(audit)["differential_expression"]["decision"] == "HOLD"
    assert _tasks(audit)["metadata_export"]["decision"] == "PROCEED"
    assert not (out / "metadata_clean.tsv").exists()


def test_metadata_missing_sample_is_rejected(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path, "sample_missing_metadata", formula="~ condition"
    )
    issue = _issues(audit, "DESIGN_SAMPLE_MISMATCH")
    assert code == 1
    assert issue
    assert "S4" in issue[0]["message"]
    assert audit["design_matrix"] is None
    assert _check(audit)["outcome"] == "BLOCK"
    assert not (out / "metadata_clean.tsv").exists()


# ------------------------------------------------- rank / residual failures --


def test_rank_deficient_design_is_critical_and_holds_only_analysis(
    tmp_path, monkeypatch
):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path, "confounded_2v2", formula="~ batch + condition"
    )
    issue = _issues(audit, "DESIGN_MATRIX_RANK_DEFICIENT")
    assert code == 1
    assert issue
    assert issue[0]["rule_id"] == RULE
    assert issue[0]["severity"] == "BLOCK"
    assert issue[0]["spec_severity"] == "Critical error"
    assert issue[0]["affected_tasks"] == ["differential_expression"]
    assert "rank 2" in issue[0]["message"] or "rank=2" in issue[0]["message"]
    assert "p=3" in issue[0]["message"] or "3 columns" in issue[0]["message"]
    assert "batch" in issue[0]["message"]
    assert issue[0]["suggestion"]
    assert "drop" in issue[0]["suggestion"].lower()
    matrix = _matrix(audit)
    assert (matrix["n"], matrix["p"], matrix["rank"], matrix["residual_df"]) == (
        4,
        3,
        2,
        2,
    )
    tasks = _tasks(audit)
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert not (out / "metadata_clean.tsv").exists()


def test_zero_residual_df_is_critical_and_holds_only_analysis(
    tmp_path, monkeypatch
):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path, "crossed_interaction", formula="~ batch * condition"
    )
    issue = _issues(audit, "DESIGN_MATRIX_NO_RESIDUAL_DF")
    assert code == 1
    assert issue
    assert issue[0]["rule_id"] == RULE
    assert issue[0]["severity"] == "BLOCK"
    assert issue[0]["spec_severity"] == "Critical error"
    assert issue[0]["affected_tasks"] == ["differential_expression"]
    assert "n=4" in issue[0]["message"]
    assert "rank=4" in issue[0]["message"]
    assert "residual" in issue[0]["message"].lower()
    assert _issues(audit, "DESIGN_MATRIX_RANK_DEFICIENT") == []
    matrix = _matrix(audit)
    assert (matrix["n"], matrix["p"], matrix["rank"], matrix["residual_df"]) == (
        4,
        4,
        4,
        0,
    )
    tasks = _tasks(audit)
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert not (out / "metadata_clean.tsv").exists()


# ------------------------------------------ unstable rank decision review --


def test_near_boundary_rank_is_flagged_for_review(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path,
        "unstable_rank",
        formula="~ batch + dose",
        column_types={"dose": "numeric"},
    )
    issue = _issues(audit, "DESIGN_MATRIX_RANK_UNSTABLE")
    matrix = _matrix(audit)
    assert code == 1
    assert issue
    assert issue[0]["rule_id"] == RULE
    assert issue[0]["severity"] == "REVIEW"
    assert issue[0]["status"] == "POTENTIAL"
    assert issue[0]["spec_severity"] == "Warning"
    assert "1e-7" in issue[0]["message"] or "tolerance" in issue[0]["message"].lower()
    assert matrix["unstable_rank"] is True
    assert (matrix["n"], matrix["p"], matrix["rank"], matrix["residual_df"]) == (
        4,
        3,
        3,
        1,
    )
    assert _check(audit)["outcome"] == "REVIEW"
    assert _tasks(audit)["differential_expression"]["decision"] == "HOLD"
    assert _tasks(audit)["metadata_export"]["decision"] == "PROCEED"
    assert not (out / "metadata_clean.tsv").exists()


def test_stable_matrix_is_not_flagged_for_review(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, _ = _run_case(
        tmp_path, "crossed_additive", formula="~ batch + condition"
    )
    matrix = _matrix(audit)
    assert code == 1
    assert matrix["unstable_rank"] is False
    assert _issues(audit, "DESIGN_MATRIX_RANK_UNSTABLE") == []
    assert _check(audit)["outcome"] == "PASS"


# ------------------------------------------------ section 8.2 audit record --


def test_design_matrix_record_contains_section_8_2_fields(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    formula = "~ group + group:ind + group:condition"
    code, audit, report_out = _run_case(
        tmp_path,
        "subjects_2x2",
        formula=formula,
        column_types={"ind": "factor"},
    )
    matrix = _matrix(audit)
    assert code == 1
    assert matrix["design_formula"] == formula
    assert matrix["reduced_formula"] is None
    assert matrix["engine"] == "R"
    assert "R version" in (matrix["engine_version"] or "")
    assert matrix["r_platform"] == audit["r_environment"]["r_platform"]
    assert matrix["test_type"] == "fixed_design_rank_qr"
    assert matrix["sample_order"] == [
        "S1_control",
        "S1_treated",
        "S2_control",
        "S2_treated",
        "S3_control",
        "S3_treated",
        "S4_control",
        "S4_treated",
    ]
    assert (matrix["n"], matrix["p"], matrix["rank"], matrix["residual_df"]) == (
        8,
        6,
        6,
        2,
    )
    assert matrix["coefficient_names"] == [
        "(Intercept)",
        "groupG2",
        "groupG1:ind2",
        "groupG2:ind2",
        "groupG1:conditiontreated",
        "groupG2:conditiontreated",
    ]
    assert matrix["factor_levels"] == {
        "group": ["G1", "G2"],
        "ind": ["1", "2"],
        "condition": ["control", "treated"],
    }
    assert matrix["reference_levels"] == {
        "group": "G1",
        "ind": "1",
        "condition": "control",
    }
    assert matrix["symbol_types"] == {
        "group": "factor",
        "ind": "factor",
        "condition": "factor",
    }
    assert matrix["symbol_declarations"] == {
        "group": "default_text_factor",
        "ind": "declared_factor",
        "condition": "default_text_factor",
    }
    assert matrix["contrast_coding"] == "contr.treatment"
    assert matrix["contrast"] is None
    assert matrix["adjustment_family"] is None
    assert matrix["offsets"] == []
    assert "none" in matrix["scaling"].lower()
    assert "no centering" in matrix["scaling"].lower()
    assert "unit" in matrix["units"].lower()
    assert matrix["rank_tolerance"] == 1e-7
    assert "LAPACK=FALSE" in matrix["qr_method"]
    assert "1e-7" in matrix["qr_method"]
    assert matrix["unstable_rank"] is False
    report = (report_out / "audit_report.md").read_text(encoding="utf-8")
    assert "Design Matrix" in report
    assert formula in report
    assert "ind=factor" in report


# ---------------------------------------------------- limma_processed gate ---


def test_limma_processed_without_formula_is_held_and_asks(tmp_path, monkeypatch):
    def fail_discovery(*args, **kwargs):
        raise AssertionError("R discovery must not run without design_formula")

    monkeypatch.setattr(r_bridge, "discover_rscript", fail_discovery)
    config = _config(
        formula=None,
        analysis_type="limma_processed",
        input_data_type="log2_expression",
        processing_description="log2(TPM+1)",
        rscript_path=None,
    )
    code, audit, out = _run_case(
        tmp_path,
        "processed_limma",
        config=config,
        out_name="limma_no_formula",
    )
    remaining = _check(audit, REMAINING_RULE)
    tasks = _tasks(audit)
    assert code == 1
    assert audit["r_environment"] is None
    assert _checks(audit, "DESIGN-MODEL-002") == []
    assert _checks(audit, RULE) == []
    assert remaining["outcome"] == "NOT_PERFORMED"
    assert remaining["status"] == "UNVERIFIED"
    assert "design_formula" in remaining["reason"]
    assert "supply" in remaining["reason"].lower()
    assert "not cleared" in remaining["reason"].lower()
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["differential_expression"]["validation_status"] == (
        "UNASSESSED_PREREQUISITE"
    )
    assert any(
        REMAINING_RULE in item["rule_ids"]
        for item in tasks["differential_expression"][
            "unassessed_mandatory_prerequisites"
        ]
    )
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert not (out / "metadata_clean.tsv").exists()


def test_limma_processed_with_formula_builds_matrix(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    config = _config(
        formula="~ condition",
        analysis_type="limma_processed",
        input_data_type="log2_expression",
        processing_description="log2(TPM+1)",
    )
    code, audit, _ = _run_case(
        tmp_path,
        "processed_limma",
        config=config,
        out_name="limma_with_formula",
    )
    matrix = _matrix(audit)
    assert code == 1
    assert (matrix["n"], matrix["p"], matrix["rank"], matrix["residual_df"]) == (
        4,
        2,
        2,
        2,
    )
    assert _check(audit)["outcome"] == "PASS"
    assert _check(audit, REMAINING_RULE)["outcome"] == "NOT_PERFORMED"


# ------------------------------------- V13 still partial / other holds -----


def test_step2_pass_does_not_clear_v13_or_hold_metadata_export(
    tmp_path, monkeypatch
):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path, "crossed_additive", formula="~ batch + condition"
    )
    tasks = _tasks(audit)
    assert code == 1
    assert _check(audit)["outcome"] == "PASS"
    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"
    assert remaining["status"] == "UNVERIFIED"
    assert "V13" in remaining["reason"]
    assert "not cleared" in remaining["reason"].lower()
    assert "contrast" in remaining["reason"].lower()
    assert "LRT" in remaining["reason"]
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["differential_expression"]["validation_status"] == (
        "UNASSESSED_PREREQUISITE"
    )
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert not (out / "metadata_clean.tsv").exists()
    gap_table = (ROOT / "docs" / "qa" / "GAP_TABLE.md").read_text(
        encoding="utf-8"
    )
    row = next(
        line for line in gap_table.splitlines() if line.startswith("| V13 |")
    )
    assert row.rstrip().endswith("| PARTIAL |")


def test_step2_helper_failure_or_timeout_is_not_performed_and_holds(
    tmp_path, monkeypatch
):
    _use_cached_discovery(monkeypatch)

    def fail_matrix(*args, **kwargs):
        return r_bridge.DesignMatrixResult(
            status="error",
            error_code="R_HELPER_FAILURE",
            message="R helper timed out after 60.0 seconds",
        )

    monkeypatch.setattr(r_bridge, "build_design_matrix", fail_matrix)
    code, audit, out = _run_case(
        tmp_path, "subjects_2x2", formula="~ subject_id + condition"
    )
    check = _check(audit)
    tasks = _tasks(audit)
    assert code == 1
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "UNVERIFIED"
    assert "timed out" in check["reason"].lower()
    assert audit["design_matrix"] is None
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert not (out / "metadata_clean.tsv").exists()


def test_step2_missing_rscript_is_not_performed(tmp_path, monkeypatch):
    empty_path = tmp_path / "empty_path"
    empty_path.mkdir()
    monkeypatch.delenv("RSCRIPT", raising=False)
    monkeypatch.setenv("PATH", str(empty_path))
    code, audit, out = _run_case(
        tmp_path,
        "rank_1v3",
        formula="~ condition",
        config=_config(formula="~ condition", rscript_path=None),
    )
    check = _check(audit)
    assert code == 1
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "UNVERIFIED"
    assert "Rscript" in check["reason"] or "unavailable" in check["reason"].lower()
    assert audit["design_matrix"] is None
    assert _tasks(audit)["differential_expression"]["decision"] == "HOLD"
    assert not (out / "metadata_clean.tsv").exists()
