"""V13 Step 4a: optional reduced_formula in YAML and CLI (validation only).

Covers the YAML ``reduced_formula`` key and the ``--reduced-formula`` CLI
flag, the safe R AST validation of the reduced formula with the same subset
as the design formula, the REDUCED_FORMULA_REJECTED hold on
differential_expression for an invalid or unsafe reduced formula, the
ConfigError holds for a reduced formula without a design formula or an
empty one, and the audit recording (config and design-matrix record).
Nesting, rank and nested-LRT checks remain not implemented; DESIGN-MODEL-003
stays NOT_PERFORMED.
"""

from __future__ import annotations

import functools
import json
import os
import shutil
from pathlib import Path

import pytest

from agent2 import r_bridge
from agent2.cli import main, run
from agent2.config import AuditConfig, ConfigError, resolve_config, validate_config
from agent2.decisions import SEVERITY_MAPPING_TABLE, classify_issue
from agent2.rules import CODE_TO_RULE, RULES
from tests._identity_fixture import write_identity_manifest_from_tsv

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data" / "v13_step3a_contrast_fixtures"
MODEL_RULE = "DESIGN-MODEL-002"
CONTRAST_RULE = "DESIGN-CONTRAST-001"
REMAINING_RULE = "DESIGN-MODEL-003"
CODE = "REDUCED_FORMULA_REJECTED"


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
    reduced: str | None = None,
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
        reduced_formula=reduced,
        rscript_path=rscript_path,
        column_types=column_types or {},
        contrast=contrast,
    )


@functools.lru_cache(maxsize=1)
def _discovery() -> r_bridge.RDiscovery:
    discovery = r_bridge.discover_rscript(str(REAL_R))
    assert discovery.available
    assert discovery.deseq2_available, (
        "V13 Step 4a tests need an R installation with DESeq2 available; "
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
    config_path: Path | None = None,
    out_name: str = "out",
) -> tuple[int, dict, Path]:
    md_path, counts_path = _case(case)
    manifest = write_identity_manifest_from_tsv(
        counts_path, tmp_path / f"{out_name}_identity_manifest.tsv"
    )
    out = tmp_path / out_name
    kwargs: dict = {"identity_manifest": manifest}
    if config is not None:
        kwargs["config"] = config
    if config_path is not None:
        kwargs["config_path"] = config_path
    code = run(md_path, counts_path, out, **kwargs)
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    return code, audit, out


def _run_cli(
    tmp_path: Path,
    case: str,
    extra_args: list[str],
    *,
    monkeypatch=None,
    formula: str = "~ condition + batch",
    design_variables: tuple[str, ...] = ("condition", "batch"),
    with_design_formula: bool = True,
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
        "--rscript-path",
        str(REAL_R),
        "--identity-manifest",
        str(manifest),
        "--contrast",
        "condition=drug/vehicle",
    ]
    if with_design_formula:
        argv += ["--design-formula", formula]
    for variable in design_variables:
        argv += ["--design-variable", variable]
    argv += extra_args
    code = main(argv)
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    return code, audit, out


def _write_yaml_config(
    tmp_path: Path,
    *,
    reduced_block: str,
    design_formula: str = "~ condition + batch",
    design_variables: tuple[str, ...] = ("condition", "batch"),
) -> Path:
    yaml_path = tmp_path / "config.yaml"
    variables = "".join(f"  - {name}\n" for name in design_variables)
    yaml_path.write_text(
        "analysis_type: deseq2\n"
        "input_data_type: raw_counts\n"
        "design_variables:\n"
        f"{variables}"
        "design_type: unpaired\n"
        f"design_formula: \"{design_formula}\"\n"
        f"{reduced_block}"
        f"rscript_path: \"{str(REAL_R).replace(chr(92), '/')}\"\n",
        encoding="utf-8",
        newline="\n",
    )
    return yaml_path


def _check(audit: dict, rule_id: str) -> dict:
    matches = [check for check in audit["checks"] if check["rule_id"] == rule_id]
    assert len(matches) == 1, matches
    return matches[0]


def _issues(audit: dict, code: str) -> list[dict]:
    return [issue for issue in audit["issues"] if issue["code"] == code]


def _tasks(audit: dict) -> dict[str, dict]:
    return {task["task"]: task for task in audit["task_decisions"]}


def _held_analysis_only(audit: dict, out: Path) -> None:
    tasks = _tasks(audit)
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert not (out / "metadata_clean.tsv").exists()


# -------------------------------------------------------------- registry ---


def test_reduced_formula_code_is_registered_and_mapped():
    assert CODE_TO_RULE[CODE] == MODEL_RULE
    assert MODEL_RULE in RULES
    rows = [
        row
        for row in SEVERITY_MAPPING_TABLE
        if row["code"] == CODE
    ]
    assert len(rows) == 1
    assert rows[0]["legacy_severity"] == "blocking"
    assert rows[0]["spec_severity"] == "Critical error"
    severity, reason = classify_issue(
        {"code": CODE, "severity": "BLOCK"}
    )
    assert severity == "Critical error"
    assert reason.startswith("Spec 11")


# --------------------------------------------------------- valid formula ---


def test_good_reduced_formula_via_cli_passes_and_is_recorded(
    tmp_path, monkeypatch
):
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        ["--reduced-formula", "~ batch"],
        monkeypatch=monkeypatch,
    )
    # Step 4 checks are not implemented: the analysis task stays held and
    # DESIGN-MODEL-003 stays NOT_PERFORMED even with a valid reduced formula.
    assert code == 1

    check = _check(audit, MODEL_RULE)
    assert check["outcome"] == "PASS"
    assert "~ batch" in check["observed"]
    assert "nesting" in check["observed"].lower()
    assert "LRT" in check["observed"]
    assert _issues(audit, CODE) == []

    # The declared reduced formula is recorded unchanged in the audit.
    assert audit["config"]["reduced_formula"] == "~ batch"
    assert audit["config"]["design_formula"] == "~ condition + batch"
    matrix = audit["design_matrix"]
    assert matrix["reduced_formula"] == "~ batch"
    assert matrix["design_formula"] == "~ condition + batch"

    # The contrast check is unaffected by the reduced formula.
    assert _check(audit, CONTRAST_RULE)["outcome"] == "PASS"

    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"
    assert "nested lrt" in remaining["reason"].lower()

    _held_analysis_only(audit, out)


def test_good_reduced_formula_via_yaml_config(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    yaml_path = _write_yaml_config(
        tmp_path, reduced_block="reduced_formula: \"~ batch\"\n"
    )
    resolved = resolve_config(config_path=yaml_path)
    assert resolved.reduced_formula == "~ batch"
    assert resolved.to_dict()["reduced_formula"] == "~ batch"

    code, audit, out = _run_case(
        tmp_path,
        "two_groups",
        config_path=yaml_path,
    )
    assert code == 1
    assert _check(audit, MODEL_RULE)["outcome"] == "PASS"
    assert _issues(audit, CODE) == []
    assert audit["config"]["reduced_formula"] == "~ batch"
    assert audit["design_matrix"]["reduced_formula"] == "~ batch"
    _held_analysis_only(audit, out)


def test_cli_reduced_formula_overrides_yaml(tmp_path):
    yaml_path = _write_yaml_config(
        tmp_path, reduced_block="reduced_formula: \"~ batch\"\n"
    )
    resolved = resolve_config(config_path=yaml_path, reduced_formula="~ sex")
    assert resolved.reduced_formula == "~ sex"


def test_undeclared_reduced_formula_keeps_the_earlier_audit_shape(
    tmp_path, monkeypatch
):
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        [],
        monkeypatch=monkeypatch,
    )
    assert code == 1
    assert "reduced_formula" not in audit["config"]
    assert audit["design_matrix"]["reduced_formula"] is None
    assert _check(audit, MODEL_RULE)["outcome"] == "PASS"
    _held_analysis_only(audit, out)


# ---------------------------------------------------------- invalid ones ---


@pytest.mark.parametrize(
    "reduced,expected_r_code,fragments",
    [
        (
            "~ log(condition)",
            "FORMULA_UNSAFE",
            ["'log'", "function"],
        ),
        (
            "~ notacolumn",
            "FORMULA_UNKNOWN_COLUMN",
            ["notacolumn", "does not match a metadata column"],
        ),
        (
            "condition ~ batch",
            "FORMULA_UNSAFE",
            ["Response/LHS", "right-hand-side-only"],
        ),
        (
            "~ 5",
            "FORMULA_UNSAFE",
            ["Numeric constants other than 0 or 1"],
        ),
    ],
)
def test_bad_reduced_formula_holds_expression_with_a_clear_message(
    tmp_path,
    monkeypatch,
    reduced,
    expected_r_code,
    fragments,
):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        ["--reduced-formula", reduced],
        monkeypatch=monkeypatch,
    )
    assert code == 1

    fired = _issues(audit, CODE)
    assert len(fired) == 1, fired
    issue = fired[0]
    assert issue["rule_id"] == MODEL_RULE
    assert issue["severity"] == "BLOCK"
    assert issue["spec_severity"] == "Critical error"
    # The finding shows the rejected formula and asks the user to supply a
    # safe one; the validator never guesses or changes the formula.
    assert reduced in issue["message"]
    assert "rejected" in issue["message"]
    for fragment in fragments:
        assert fragment in issue["message"], (reduced, issue["message"])
    assert "does not guess" in issue["suggestion"]
    # Evidence: both formulas and the exact R rejection code are recorded.
    assert "design_formula='~ condition + batch'" in issue["observed"]
    assert f"reduced_formula='{reduced}'" in issue["observed"]
    assert f"R rejection code: {expected_r_code}" in issue["observed"]

    check = _check(audit, MODEL_RULE)
    assert check["outcome"] == "BLOCK"
    assert check["issue_codes"] == [CODE]

    # The design formula itself is unchanged and the rest of the audit
    # records the declared reduced formula exactly as supplied.
    assert audit["config"]["reduced_formula"] == reduced
    assert audit["config"]["design_formula"] == "~ condition + batch"
    assert audit["design_matrix"]["reduced_formula"] == reduced

    # The contrast check is unaffected; DESIGN-MODEL-003 stays NOT_PERFORMED.
    assert _check(audit, CONTRAST_RULE)["outcome"] == "PASS"
    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"
    assert "nested lrt" in remaining["reason"].lower()

    _held_analysis_only(audit, out)


# ------------------------------------------- reduced without design/empty ---


def test_validate_config_rejects_reduced_without_design_or_when_empty():
    with pytest.raises(ConfigError, match="requires design_formula"):
        validate_config(_config(formula=None, reduced="~ batch"))
    with pytest.raises(ConfigError, match="non-empty string"):
        validate_config(_config(formula="~ condition + batch", reduced="   "))


def test_reduced_without_design_prepared_config_exits_2(tmp_path):
    code, audit, out = _run_case(
        tmp_path,
        "two_groups",
        config=_config(formula=None, reduced="~ batch"),
    )
    assert code == 2
    messages = [issue["message"] for issue in audit["issues"]]
    assert any("requires design_formula" in m for m in messages), messages
    assert any("will not guess" in m for m in messages), messages
    assert not (out / "metadata_clean.tsv").exists()


def test_reduced_without_design_cli_exits_2(tmp_path):
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        ["--reduced-formula", "~ batch"],
        with_design_formula=False,
    )
    assert code == 2
    messages = [issue["message"] for issue in audit["issues"]]
    assert any("requires design_formula" in m for m in messages), messages
    assert not (out / "metadata_clean.tsv").exists()


def test_empty_yaml_reduced_formula_exits_2(tmp_path):
    yaml_path = _write_yaml_config(tmp_path, reduced_block="reduced_formula: \"   \"\n")
    metadata, counts = _case("two_groups")
    out = tmp_path / "out"
    code = run(metadata, counts, out, config_path=yaml_path)
    assert code == 2
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    messages = [issue["message"] for issue in audit["issues"]]
    assert any("reduced_formula must be a non-empty string" in m for m in messages), (
        messages
    )


def test_prepared_config_with_reduced_option_exits_2(tmp_path):
    prepared = _config(formula="~ condition + batch")
    code, audit, out = _run_case(tmp_path, "two_groups", config=prepared)
    # The same conflict through the run() API: options with a prepared config.
    md_path, counts_path = _case("two_groups")
    manifest = write_identity_manifest_from_tsv(
        counts_path, tmp_path / "conflict_identity_manifest.tsv"
    )
    conflict_out = tmp_path / "conflict_out"
    conflict_code = run(
        md_path,
        counts_path,
        conflict_out,
        config=prepared,
        reduced_formula="~ batch",
        identity_manifest=manifest,
    )
    assert conflict_code == 2
    conflict_audit = json.loads(
        (conflict_out / "audit.json").read_text(encoding="utf-8")
    )
    messages = [issue["message"] for issue in conflict_audit["issues"]]
    assert any(
        "Pass either a prepared AuditConfig or config options" in m
        for m in messages
    ), messages
    assert code == 1  # the prepared config without options still runs
    _held_analysis_only(audit, out)