"""V13 Step 3a: explicit contrast (column, test group, reference group).

Covers the YAML/CLI contrast declaration, the missing-contrast hold that
shows factor columns and levels and asks the user, holds for a wrong
column, an unknown group, a column outside the formula, the same group
twice, a numeric column and an interaction column, and the valid case
where the denominator becomes the design-matrix reference level and the
contrast is recorded in the audit. DESeq2 runs, contrast estimability
and nested LRT deliberately remain not implemented.
"""

from __future__ import annotations

import functools
import json
import os
import shutil
from pathlib import Path

import pytest

from agent2 import r_bridge
from agent2.cli import _format_factor_columns, _parse_cli_contrast, main, run
from agent2.config import AuditConfig, resolve_config
from agent2.decisions import task_specs
from agent2.rules import CODE_TO_RULE, RULES
from tests._identity_fixture import write_identity_manifest_from_tsv

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data" / "v13_step3a_contrast_fixtures"
RULE = "DESIGN-CONTRAST-001"
REMAINING_RULE = "DESIGN-MODEL-003"

CONTRAST_CODES = (
    "CONTRAST_MISSING",
    "CONTRAST_COLUMN_UNKNOWN",
    "CONTRAST_COLUMN_NOT_IN_FORMULA",
    "CONTRAST_NUMERIC_UNSUPPORTED",
    "CONTRAST_INTERACTION_UNSUPPORTED",
    "CONTRAST_NUMERATOR_EQUALS_DENOMINATOR",
    "CONTRAST_LEVEL_UNKNOWN",
)


def _real_rscript() -> Path:
    """Locate the working Rscript on this machine without using PATH alone."""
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
    formula: str | None = "~ condition + batch",
    column_types: dict[str, str] | None = None,
    contrast: dict[str, str] | None = None,
    analysis_type: str = "deseq2",
    input_data_type: str = "raw_counts",
    design_variables: tuple[str, ...] = ("condition", "batch"),
    pairing_variable: str | None = None,
    design_type: str = "unpaired",
    rscript_path: str | None = str(REAL_R),
) -> AuditConfig:
    return AuditConfig(
        analysis_type=analysis_type,
        input_data_type=input_data_type,
        design_variables=design_variables,
        pairing_variable=pairing_variable,
        design_type=design_type,
        design_formula=formula,
        rscript_path=rscript_path,
        column_types=column_types or {},
        contrast=contrast,
    )


@functools.lru_cache(maxsize=1)
def _discovery() -> r_bridge.RDiscovery:
    discovery = r_bridge.discover_rscript(str(REAL_R))
    assert discovery.available
    assert discovery.deseq2_available, (
        "V13 Step 3a tests need an R installation with DESeq2 available; "
        "set RSCRIPT to the Rscript.exe of that installation"
    )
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
    config: AuditConfig | None = None,
    out_name: str = "out",
) -> tuple[int, dict, Path]:
    md_path, counts_path = _case(case)
    manifest = write_identity_manifest_from_tsv(
        counts_path, tmp_path / f"{out_name}_identity_manifest.tsv"
    )
    out = tmp_path / out_name
    resolved = config or _config()
    code = run(
        md_path,
        counts_path,
        out,
        config=resolved,
        identity_manifest=manifest,
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    return code, audit, out


def _run_cli(
    tmp_path: Path,
    case: str,
    contrast_args: list[str],
    *,
    monkeypatch=None,
    formula: str = "~ condition + batch",
    design_variables: tuple[str, ...] = ("condition", "batch"),
    extra_args: list[str] | None = None,
    out_name: str = "out",
) -> tuple[int, dict, Path]:
    if monkeypatch is not None:
        _use_cached_discovery(monkeypatch)
    md_path, counts_path = _case(case)
    manifest = write_identity_manifest_from_tsv(
        counts_path, tmp_path / f"{out_name}_identity_manifest.tsv"
    )
    out = tmp_path / out_name
    argv: list[str] = [
        "--metadata",
        str(md_path),
        "--counts",
        str(counts_path),
        "--out",
        str(out),
        "--analysis-type",
        "deseq2",
        "--input-data-type",
        "raw_counts",
        "--design-type",
        "unpaired",
        "--design-formula",
        formula,
        "--rscript-path",
        str(REAL_R),
        "--identity-manifest",
        str(manifest),
        *contrast_args,
    ]
    for variable in design_variables:
        argv += ["--design-variable", variable]
    argv += extra_args or []
    code = main(argv)
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    return code, audit, out


def _check(audit: dict, rule_id: str = RULE) -> dict:
    matches = [check for check in audit["checks"] if check["rule_id"] == rule_id]
    assert len(matches) == 1, matches
    return matches[0]


def _issues(audit: dict, code: str) -> list[dict]:
    return [issue for issue in audit["issues"] if issue["code"] == code]


def _tasks(audit: dict) -> dict[str, dict]:
    return {task["task"]: task for task in audit["task_decisions"]}


def _matrix(audit: dict) -> dict:
    matrix = audit.get("design_matrix")
    assert isinstance(matrix, dict), matrix
    return matrix


def _held_analysis_only(audit: dict, out: Path) -> None:
    tasks = _tasks(audit)
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert not (out / "metadata_clean.tsv").exists()


def _write_yaml_config(tmp_path: Path, *, contrast_block: str) -> Path:
    yaml_path = tmp_path / "config.yaml"
    yaml_path.write_text(
        "analysis_type: deseq2\n"
        "input_data_type: raw_counts\n"
        "design_variables:\n"
        "  - condition\n"
        "design_type: unpaired\n"
        "design_formula: \"~ condition\"\n"
        f"rscript_path: \"{str(REAL_R).replace(chr(92), '/')}\"\n"
        f"{contrast_block}",
        encoding="utf-8",
        newline="\n",
    )
    return yaml_path


# -------------------------------------------------------------- registry ---


def test_contrast_rule_and_codes_are_registered_and_mapped():
    assert RULE in RULES
    assert RULES[RULE].default_severity == "BLOCK"
    assert RULES[RULE].check == "check_contrast"
    for code in CONTRAST_CODES:
        assert CODE_TO_RULE[code] == RULE


def test_task_specs_make_contrast_mandatory_only_for_deseq2_with_formula():
    with_formula = _config(formula="~ condition + batch")
    groups = [
        tuple(group)
        for task in task_specs(with_formula)
        if task["task"] == "differential_expression"
        for group in task["mandatory_groups"]
    ]
    assert (RULE,) in groups

    without_formula = _config(formula=None)
    groups = [
        tuple(group)
        for task in task_specs(without_formula)
        if task["task"] == "differential_expression"
        for group in task["mandatory_groups"]
    ]
    assert (RULE,) not in groups
    assert ("DESIGN-MODEL-003",) in groups

    limma = _config(
        formula=None,
        analysis_type="limma_processed",
        input_data_type="log2_expression",
    )
    limma_groups = [
        tuple(group)
        for task in task_specs(limma)
        if task["task"] == "differential_expression"
        for group in task["mandatory_groups"]
    ]
    assert (RULE,) not in limma_groups

    edger = _config(formula="~ condition + batch", analysis_type="edger")
    edger_groups = [
        tuple(group)
        for task in task_specs(edger)
        if task["task"] == "differential_expression"
        for group in task["mandatory_groups"]
    ]
    assert (RULE,) not in edger_groups


# ------------------------------------------------------- config parsing ---


def test_yaml_contrast_mapping_and_flat_keys_are_loaded_and_recorded(
    tmp_path,
):
    yaml_path = _write_yaml_config(
        tmp_path,
        contrast_block=(
            "contrast:\n"
            "  column: condition\n"
            "  numerator: drug\n"
            "  denominator: vehicle\n"
        ),
    )
    resolved = resolve_config(config_path=yaml_path)
    assert resolved.contrast == {
        "column": "condition",
        "numerator": "drug",
        "denominator": "vehicle",
    }
    assert resolved.to_dict()["contrast"] == {
        "column": "condition",
        "numerator": "drug",
        "denominator": "vehicle",
    }

    flat_path = tmp_path / "config_flat.yaml"
    flat_path.write_text(
        "analysis_type: deseq2\n"
        "input_data_type: raw_counts\n"
        "design_variables:\n"
        "  - condition\n"
        "design_type: unpaired\n"
        "design_formula: \"~ condition\"\n"
        f"rscript_path: \"{str(REAL_R).replace(chr(92), '/')}\"\n"
        "contrast_column: condition\n"
        "contrast_numerator: drug\n"
        "contrast_denominator: vehicle\n",
        encoding="utf-8",
        newline="\n",
    )
    flat = resolve_config(config_path=flat_path)
    assert flat.contrast == {
        "column": "condition",
        "numerator": "drug",
        "denominator": "vehicle",
    }


def test_config_without_contrast_keeps_the_earlier_audit_shape(tmp_path):
    yaml_path = _write_yaml_config(tmp_path, contrast_block="")
    resolved = resolve_config(config_path=yaml_path)
    assert resolved.contrast is None
    assert "contrast" not in resolved.to_dict()


def test_cli_contrast_forms_parse_to_one_mapping():
    assert _parse_cli_contrast("condition=drug/vehicle", None, None, None) == {
        "column": "condition",
        "numerator": "drug",
        "denominator": "vehicle",
    }
    assert _parse_cli_contrast(
        None, "condition", "drug", "vehicle"
    ) == {
        "column": "condition",
        "numerator": "drug",
        "denominator": "vehicle",
    }
    assert _parse_cli_contrast(None, None, None, None) is None


@pytest.mark.parametrize(
    "contrast,column,numerator,denominator,fragment",
    [
        (
            "bogus",
            None,
            None,
            None,
            "exactly one '=' and one '/'",
        ),
        (
            "condition=drug",
            None,
            None,
            None,
            "exactly one '=' and one '/'",
        ),
        (
            "condition/drug",
            None,
            None,
            None,
            "exactly one '=' and one '/'",
        ),
        (
            "condition=drug/vehicle",
            "condition",
            None,
            None,
            "not both",
        ),
        (
            None,
            "condition",
            None,
            None,
            "must all be provided together",
        ),
        (
            None,
            "condition",
            "drug",
            None,
            "must all be provided together",
        ),
        (
            "=drug/vehicle",
            None,
            None,
            None,
            "must all be non-empty",
        ),
    ],
)
def test_cli_contrast_parse_errors_exit_2_with_clear_message(
    tmp_path,
    contrast,
    column,
    numerator,
    denominator,
    fragment,
):
    metadata, counts = _case("two_groups")
    out = tmp_path / "out"
    out.mkdir(parents=True)
    stale_clean = out / "metadata_clean.tsv"
    stale_clean.write_text("stale\n", encoding="utf-8", newline="")
    stale_dict = out / "data_dictionary.md"
    stale_dict.write_text("stale\n", encoding="utf-8", newline="")
    argv = [
        "--metadata",
        str(metadata),
        "--counts",
        str(counts),
        "--out",
        str(out),
    ]
    if contrast is not None:
        argv += ["--contrast", contrast]
    if column is not None:
        argv += ["--contrast-column", column]
    if numerator is not None:
        argv += ["--contrast-numerator", numerator]
    if denominator is not None:
        argv += ["--contrast-denominator", denominator]
    code = main(argv)
    assert code == 2
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    messages = [issue["message"] for issue in audit["issues"]]
    assert any(fragment in message for message in messages), messages
    # A failed configuration must not leave files that look like approval.
    assert not stale_clean.exists()
    assert not stale_dict.exists()


@pytest.mark.parametrize(
    "contrast_block,fragment",
    [
        (
            "contrast: \"condition=drug/vehicle\"\n",
            "must be a mapping",
        ),
        (
            "contrast:\n"
            "  column: condition\n"
            "  numerator: drug\n"
            "  denominator: vehicle\n"
            "  extra: x\n",
            "unknown key",
        ),
        (
            "contrast:\n"
            "  column: condition\n"
            "  numerator: drug\n",
            "missing required key(s)",
        ),
        (
            "contrast:\n"
            "  column: condition\n"
            "  numerator: \"\"\n"
            "  denominator: vehicle\n",
            "non-empty string",
        ),
        (
            "contrast:\n"
            "  column: \" condition\"\n"
            "  numerator: drug\n"
            "  denominator: vehicle\n",
            "leading or trailing whitespace",
        ),
        (
            "contrast:\n"
            "  column: condition\n"
            "  numerator: 3\n"
            "  denominator: vehicle\n",
            "non-empty string",
        ),
    ],
)
def test_invalid_yaml_contrast_exits_2_with_clear_message(
    tmp_path,
    contrast_block,
    fragment,
):
    metadata, counts = _case("two_groups")
    yaml_path = _write_yaml_config(tmp_path, contrast_block=contrast_block)
    out = tmp_path / "out"
    code = run(metadata, counts, out, config_path=yaml_path)
    assert code == 2
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    messages = [issue["message"] for issue in audit["issues"]]
    assert any(fragment in message for message in messages), messages


def test_cli_contrast_overrides_yaml_contrast(tmp_path):
    yaml_path = _write_yaml_config(
        tmp_path,
        contrast_block=(
            "contrast:\n"
            "  column: condition\n"
            "  numerator: drug\n"
            "  denominator: vehicle\n"
        ),
    )
    resolved = resolve_config(
        config_path=yaml_path,
        contrast={"column": "condition", "numerator": "drug", "denominator": "low"},
    )
    assert resolved.contrast == {
        "column": "condition",
        "numerator": "drug",
        "denominator": "low",
    }


# ------------------------------------------------------- missing contrast --


def test_missing_contrast_holds_expression_shows_factors_and_asks(
    tmp_path, monkeypatch
):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(tmp_path, "two_groups", config=_config())
    assert code == 1

    missing = _issues(audit, "CONTRAST_MISSING")
    assert len(missing) == 1
    issue = missing[0]
    assert issue["rule_id"] == RULE
    assert issue["severity"] == "BLOCK"
    assert issue["spec_severity"] == "Critical error"
    assert issue["status"] == "MISSING"
    # The finding shows the factor columns and observed levels and asks.
    assert "condition=[drug, vehicle]" in issue["message"]
    assert "batch=[batch1, batch2]" in issue["message"]
    assert "Ask the investigator" in issue["message"]
    assert "does not guess" in issue["message"]
    assert "--contrast" in issue["suggestion"]
    assert "condition=[drug, vehicle]" in issue["observed"]

    check = _check(audit)
    assert check["outcome"] == "BLOCK"
    assert check["status"] == "MISSING"
    assert check["issue_codes"] == ["CONTRAST_MISSING"]

    # No other contrast code fired; the matrix was still built without one.
    for other in CONTRAST_CODES:
        if other != "CONTRAST_MISSING":
            assert _issues(audit, other) == [], other
    assert _check(audit, "DESIGN-MODEL-004")["outcome"] == "PASS"
    assert _matrix(audit)["reference_levels"]["condition"] == "drug"

    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"
    assert "Step 3a" in remaining["reason"]
    assert "estimability" in remaining["reason"].lower()
    assert "LRT" in remaining["reason"]

    _held_analysis_only(audit, out)
    report = (out / "audit_report.md").read_text(encoding="utf-8")
    assert "Contrast: none declared" in report


# ------------------------------------------------------ invalid contrasts --


@pytest.mark.parametrize(
    "case,contrast,formula,column_types,design_variables,expected_code,fragments",
    [
        (
            "two_groups",
            {"column": "notacolumn", "numerator": "drug", "denominator": "vehicle"},
            "~ condition + batch",
            {},
            ("condition", "batch"),
            "CONTRAST_COLUMN_UNKNOWN",
            ["notacolumn", "not a metadata column"],
        ),
        (
            "two_groups",
            {"column": "sex", "numerator": "female", "denominator": "male"},
            "~ condition + batch",
            {},
            ("condition", "batch"),
            "CONTRAST_COLUMN_NOT_IN_FORMULA",
            ["sex", "not present in design_formula"],
        ),
        (
            "two_groups",
            {"column": "condition", "numerator": "drug", "denominator": "drug"},
            "~ condition + batch",
            {},
            ("condition", "batch"),
            "CONTRAST_NUMERATOR_EQUALS_DENOMINATOR",
            ["both 'drug'", "distinct"],
        ),
        (
            "two_groups",
            {"column": "condition", "numerator": "drug", "denominator": "control"},
            "~ condition + batch",
            {},
            ("condition", "batch"),
            "CONTRAST_LEVEL_UNKNOWN",
            ["control", "not observed", "drug, vehicle"],
        ),
        (
            "numeric_dose",
            {"column": "dose", "numerator": "3", "denominator": "1"},
            "~ dose",
            {},
            ("dose",),
            "CONTRAST_NUMERIC_UNSUPPORTED",
            ["numeric", "remain on hold"],
        ),
        (
            "numeric_dose",
            {"column": "dose", "numerator": "3", "denominator": "1"},
            "~ dose",
            {"dose": "numeric"},
            ("dose",),
            "CONTRAST_NUMERIC_UNSUPPORTED",
            ["declaration: numeric"],
        ),
        (
            "two_groups",
            {"column": "condition", "numerator": "drug", "denominator": "vehicle"},
            "~ condition * batch",
            {},
            ("condition", "batch"),
            "CONTRAST_INTERACTION_UNSUPPORTED",
            ["interaction", "remain on hold"],
        ),
    ],
)
def test_invalid_contrast_holds_with_a_clear_message(
    tmp_path,
    monkeypatch,
    case,
    contrast,
    formula,
    column_types,
    design_variables,
    expected_code,
    fragments,
):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path,
        case,
        config=_config(
            formula=formula,
            column_types=column_types,
            contrast=contrast,
            design_variables=design_variables,
        ),
    )
    assert code == 1
    fired = _issues(audit, expected_code)
    assert len(fired) == 1, fired
    issue = fired[0]
    assert issue["rule_id"] == RULE
    assert issue["severity"] == "BLOCK"
    assert issue["spec_severity"] == "Critical error"
    for fragment in fragments:
        assert fragment in issue["message"], (expected_code, issue["message"])
    check = _check(audit)
    assert check["outcome"] == "BLOCK"
    assert check["issue_codes"] == [expected_code]
    _held_analysis_only(audit, out)


# --------------------------------------------------------- valid contrasts --


def test_valid_contrast_uses_denominator_as_reference_and_records_audit(
    tmp_path, monkeypatch
):
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        ["--contrast", "condition=drug/vehicle"],
        monkeypatch=monkeypatch,
    )
    # differential_expression stays held: estimability and LRT are not run.
    assert code == 1

    check = _check(audit)
    assert check["outcome"] == "PASS"
    assert check["status"] == "CONFIRMED"
    assert "reference level" in check["observed"]
    for other in CONTRAST_CODES:
        assert _issues(audit, other) == [], other

    matrix = _matrix(audit)
    assert matrix["contrast"] == {
        "column": "condition",
        "numerator": "drug",
        "denominator": "vehicle",
    }
    # The denominator is the reference level; the alphabetical default
    # ('drug') is replaced without changing any data value.
    assert matrix["reference_levels"]["condition"] == "vehicle"
    assert matrix["factor_levels"]["condition"] == ["vehicle", "drug"]
    assert matrix["reference_levels"]["batch"] == "batch1"
    # No DESeq2 run and no estimability check happened.
    assert matrix["test_type"] == "fixed_design_rank_qr"
    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"
    assert "contrast estimability" in remaining["reason"].lower()
    assert "LRT" in remaining["reason"]

    assert audit["config"]["contrast"] == {
        "column": "condition",
        "numerator": "drug",
        "denominator": "vehicle",
    }
    _held_analysis_only(audit, out)
    report = (out / "audit_report.md").read_text(encoding="utf-8")
    assert "denominator (reference group)='vehicle'" in report


def test_three_groups_reference_level_is_not_alphabetical_first(
    tmp_path, monkeypatch
):
    code, audit, out = _run_cli(
        tmp_path,
        "three_groups",
        ["--contrast", "condition=low/vehicle"],
        monkeypatch=monkeypatch,
        formula="~ condition",
        design_variables=("condition",),
    )
    assert code == 1

    assert _check(audit)["outcome"] == "PASS"
    matrix = _matrix(audit)
    # Alphabetical order would make 'high' the reference; the declared
    # denominator 'vehicle' must become the reference level instead.
    assert matrix["reference_levels"]["condition"] == "vehicle"
    assert matrix["factor_levels"]["condition"] == ["vehicle", "high", "low"]
    # The third group stays in the model as its own coefficient.
    assert matrix["coefficient_names"] == [
        "(Intercept)",
        "conditionhigh",
        "conditionlow",
    ]
    assert (matrix["n"], matrix["p"], matrix["rank"], matrix["residual_df"]) == (
        6,
        3,
        3,
        3,
    )
    assert _check(audit, "DESIGN-MODEL-004")["outcome"] == "PASS"
    assert matrix["contrast"] == {
        "column": "condition",
        "numerator": "low",
        "denominator": "vehicle",
    }
    _held_analysis_only(audit, out)


def test_valid_contrast_via_yaml_config(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    metadata, counts = _case("two_groups")
    yaml_path = _write_yaml_config(
        tmp_path,
        contrast_block=(
            "contrast:\n"
            "  column: condition\n"
            "  numerator: drug\n"
            "  denominator: vehicle\n"
        ),
    )
    manifest = write_identity_manifest_from_tsv(
        counts, tmp_path / "identity_manifest.tsv"
    )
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
            "--identity-manifest",
            str(manifest),
        ]
    )
    assert code == 1
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    assert _check(audit)["outcome"] == "PASS"
    matrix = _matrix(audit)
    assert matrix["reference_levels"]["condition"] == "vehicle"
    assert matrix["factor_levels"]["condition"] == ["vehicle", "drug"]
    assert audit["config"]["contrast"] == {
        "column": "condition",
        "numerator": "drug",
        "denominator": "vehicle",
    }
    _held_analysis_only(audit, out)


def test_valid_contrast_via_split_cli_flags(tmp_path, monkeypatch):
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        [
            "--contrast-column",
            "condition",
            "--contrast-numerator",
            "drug",
            "--contrast-denominator",
            "vehicle",
        ],
        monkeypatch=monkeypatch,
    )
    assert code == 1
    assert _check(audit)["outcome"] == "PASS"
    matrix = _matrix(audit)
    assert matrix["reference_levels"]["condition"] == "vehicle"
    assert matrix["factor_levels"]["condition"] == ["vehicle", "drug"]
    _held_analysis_only(audit, out)


def test_numeric_column_declared_factor_accepts_contrast(
    tmp_path, monkeypatch
):
    # dose=1/3: numerator (test group) '1', denominator (reference group)
    # '3'. '3' is not the first level, so the reference must move.
    code, audit, out = _run_cli(
        tmp_path,
        "numeric_dose",
        ["--contrast", "dose=1/3"],
        monkeypatch=monkeypatch,
        formula="~ dose",
        design_variables=("dose",),
        extra_args=["--column-type", "dose=factor"],
    )
    assert code == 1
    assert _check(audit)["outcome"] == "PASS"
    matrix = _matrix(audit)
    assert matrix["reference_levels"]["dose"] == "3"
    assert matrix["factor_levels"]["dose"] == ["3", "1", "2"]
    assert matrix["coefficient_names"] == ["(Intercept)", "dose1", "dose2"]
    assert matrix["symbol_declarations"]["dose"] == "declared_factor"
    assert _issues(audit, "COLUMN_TYPE_UNDECLARED") == []
    _held_analysis_only(audit, out)


# ------------------------------------------- not-performed guardrail paths --


def test_deseq2_unavailable_contrast_is_not_performed_even_when_declared(
    tmp_path, monkeypatch
):
    # A fake package has a valid DESCRIPTION so find.package() would find
    # it, but its namespace cannot load, so requireNamespace() returns FALSE.
    fake_lib = tmp_path / "fake_lib"
    package_dir = fake_lib / "DESeq2"
    package_dir.mkdir(parents=True)
    (package_dir / "DESCRIPTION").write_text(
        "Package: DESeq2\n"
        "Version: 0.0.1\n"
        "Title: Fake unloadable package\n"
        "Description: Fake package whose namespace cannot load.\n"
        "Author: test\n"
        "Maintainer: test <test@example.com>\n"
        "License: MIT\n",
        encoding="utf-8",
    )
    (package_dir / "NAMESPACE").write_text(
        "export(missing_function)\n", encoding="utf-8"
    )
    monkeypatch.setenv("R_LIBS", str(fake_lib))

    code, audit, out = _run_case(
        tmp_path,
        "two_groups",
        config=_config(
            formula="~ condition",
            design_variables=("condition",),
            contrast={
                "column": "condition",
                "numerator": "drug",
                "denominator": "vehicle",
            },
        ),
    )
    assert code == 1
    assert audit["r_environment"]["deseq2_available"] is False
    check = _check(audit)
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "UNVERIFIED"
    assert "DESeq2" in check["reason"]
    assert _check(audit, "DESIGN-MODEL-002")["outcome"] == "NOT_PERFORMED"
    assert _check(audit, "DESIGN-MODEL-004")["outcome"] == "NOT_PERFORMED"
    assert audit["design_matrix"] is None
    assert _issues(audit, "CONTRAST_MISSING") == []
    _held_analysis_only(audit, out)


def test_rejected_formula_contrast_is_not_performed(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path,
        "two_groups",
        config=_config(
            formula="~ condition + log(counts)",
            design_variables=("condition",),
            contrast={
                "column": "condition",
                "numerator": "drug",
                "denominator": "vehicle",
            },
        ),
    )
    assert code == 1
    assert _issues(audit, "FORMULA_UNSAFE")
    check = _check(audit)
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "UNVERIFIED"
    assert "rejected" in check["reason"]
    assert "DESIGN-MODEL-002" in check["reason"]
    assert audit["design_matrix"] is None
    _held_analysis_only(audit, out)


def test_rscript_unavailable_contrast_is_not_performed(tmp_path, monkeypatch):
    def unavailable_discovery(configured_path=None, **kwargs):
        return r_bridge.RDiscovery(
            status="unavailable",
            rscript_path=None,
            error="no verified Rscript candidate found. (test)",
        )

    monkeypatch.setattr(r_bridge, "discover_rscript", unavailable_discovery)
    code, audit, out = _run_case(
        tmp_path,
        "two_groups",
        config=_config(
            contrast={
                "column": "condition",
                "numerator": "drug",
                "denominator": "vehicle",
            },
        ),
    )
    assert code == 1
    check = _check(audit)
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "UNVERIFIED"
    assert "Rscript is unavailable" in check["reason"]
    assert _check(audit, "DESIGN-MODEL-004")["outcome"] == "NOT_PERFORMED"
    assert audit["design_matrix"] is None
    _held_analysis_only(audit, out)


# ------------------------------------------------ report formatting limits --


def test_factor_column_preview_caps_at_five_items_with_count():
    entries = [
        (f"col{index}", [f"level{j}" for j in range(7)]) for index in range(6)
    ]
    shown, full = _format_factor_columns(entries)
    assert "col4=[level0, level1, level2, level3, level4, ... and 2 more]" in shown
    assert "... and 1 more column(s)" in shown
    assert "col5" not in shown
    assert "col5=[level0, level1, level2, level3, level4, level5, level6]" in full