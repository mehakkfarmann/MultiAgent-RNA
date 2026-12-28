"""V13 Step 1a: Rscript discovery, versions, and safe R formula restriction.

These tests cover the approved Step 1a scope only: finding and verifying
Rscript, recording R and DESeq2 versions, rejecting unsafe formulas in R
before evaluation, and holding differential_expression when R/helper fails.
Rank, contrasts and LRT are intentionally not implemented in this step.
"""

from __future__ import annotations

import functools
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from agent2 import r_bridge
from agent2.cli import main, run
from agent2.config import AuditConfig, resolve_config
from agent2.loaders import load_metadata
from tests._identity_fixture import write_identity_manifest_from_tsv

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data" / "v13_step1a_fixtures"
METADATA = FIXTURES / "metadata.tsv"
COUNTS = FIXTURES / "counts.tsv"
RULE = "DESIGN-MODEL-002"
REMAINING_RULE = "DESIGN-MODEL-003"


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


def _config(
    *,
    formula: str = "~ condition",
    rscript_path: str | None = str(REAL_R),
    analysis_type: str = "deseq2",
) -> AuditConfig:
    return AuditConfig(
        analysis_type=analysis_type,
        input_data_type="raw_counts",
        design_variables=("condition", "batch"),
        pairing_variable="subject_id",
        design_type="paired",
        design_formula=formula,
        rscript_path=rscript_path,
    )


def _run_case(
    tmp_path: Path,
    *,
    formula: str = "~ condition",
    rscript_path: str | None = str(REAL_R),
    analysis_type: str = "deseq2",
    metadata: Path = METADATA,
    counts: Path = COUNTS,
    out_name: str = "out",
    config: AuditConfig | None = None,
) -> tuple[int, dict, Path]:
    manifest = write_identity_manifest_from_tsv(
        counts, tmp_path / f"{out_name}_identity_manifest.tsv"
    )
    out = tmp_path / out_name
    resolved_config = config or _config(
        formula=formula,
        rscript_path=rscript_path,
        analysis_type=analysis_type,
    )
    code = run(
        metadata,
        counts,
        out,
        config=resolved_config,
        identity_manifest=manifest,
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    return code, audit, out


def _checks(audit: dict, rule_id: str) -> list[dict]:
    return [check for check in audit["checks"] if check["rule_id"] == rule_id]


def _check(audit: dict, rule_id: str) -> dict:
    matches = _checks(audit, rule_id)
    assert len(matches) == 1, matches
    return matches[0]


def _tasks(audit: dict) -> dict[str, dict]:
    return {task["task"]: task for task in audit["task_decisions"]}


def _issues(audit: dict, code: str) -> list[dict]:
    return [issue for issue in audit["issues"] if issue["code"] == code]


def _write_wrapper(path: Path, real_r: Path, body: str = '"{r}" %*') -> Path:
    """Create a Windows .cmd wrapper; tests on this repo run on Windows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    content = "@echo off\r\n" + body.replace("{r}", str(real_r)) + "\r\n"
    path.write_text(content, encoding="utf-8", newline="")
    return path


# --------------------------------------------------------------- config ----


def test_config_roundtrip_records_design_formula_and_rscript_path(tmp_path):
    config = _config(formula="~ batch + condition", rscript_path=str(REAL_R))
    assert config.to_dict()["design_formula"] == "~ batch + condition"
    assert config.to_dict()["rscript_path"] == str(REAL_R)

    yaml_path = tmp_path / "config.yaml"
    yaml_path.write_text(
        "analysis_type: deseq2\n"
        "input_data_type: raw_counts\n"
        "design_variables:\n"
        "  - condition\n"
        "  - batch\n"
        "design_type: paired\n"
        "pairing_variable: subject_id\n"
        "design_formula: \"~ batch + condition\"\n"
        f"rscript_path: \"{str(REAL_R).replace(chr(92), '/')}\"\n",
        encoding="utf-8",
        newline="\n",
    )
    resolved = resolve_config(config_path=yaml_path)
    assert resolved.design_formula == "~ batch + condition"
    assert resolved.rscript_path == str(REAL_R)

    manifest = write_identity_manifest_from_tsv(
        COUNTS, tmp_path / "manifest.tsv"
    )
    out = tmp_path / "out"
    assert (
        run(
            METADATA,
            COUNTS,
            out,
            config_path=yaml_path,
            identity_manifest=manifest,
        )
        == 1
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    assert audit["config"]["design_formula"] == "~ batch + condition"
    assert audit["config"]["rscript_path"] == str(REAL_R)


def test_cli_options_accept_design_formula_and_rscript_path(tmp_path, capsys):
    manifest = write_identity_manifest_from_tsv(
        COUNTS, tmp_path / "manifest.tsv"
    )
    out = tmp_path / "out"
    code = main(
        [
            "--metadata",
            str(METADATA),
            "--counts",
            str(COUNTS),
            "--out",
            str(out),
            "--analysis-type",
            "deseq2",
            "--input-data-type",
            "raw_counts",
            "--design-variable",
            "condition",
            "--design-variable",
            "batch",
            "--design-type",
            "paired",
            "--pairing-variable",
            "subject_id",
            "--design-formula",
            "~ condition",
            "--rscript-path",
            str(REAL_R),
            "--identity-manifest",
            str(manifest),
        ]
    )
    assert code == 1
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    assert audit["config"]["design_formula"] == "~ condition"
    assert audit["config"]["rscript_path"] == str(REAL_R)


def test_invalid_design_formula_config_types_fail_cleanly(tmp_path):
    out = tmp_path / "out"
    code = run(
        METADATA,
        COUNTS,
        out,
        config=AuditConfig(
            analysis_type="deseq2",
            input_data_type="raw_counts",
            design_variables=("condition", "batch"),
            pairing_variable="subject_id",
            design_type="paired",
            design_formula="   ",
        ),
    )
    assert code == 2
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    assert any(
        "design_formula" in issue["message"] for issue in audit["issues"]
    )


# ------------------------------------------------------------- discovery ---


def test_configured_rscript_is_used_and_versions_are_recorded(tmp_path):
    code, audit, out = _run_case(tmp_path)
    env = audit["r_environment"]

    assert env["status"] == "available"
    assert env["rscript_path"] == str(REAL_R)
    assert re.search(r"R version \d+\.\d+\.\d+", env["r_version"] or "")
    assert env["deseq2_available"] is True
    assert re.match(r"^\d+\.\d+", env["deseq2_version"] or "")
    assert env["attempts"]
    assert env["attempts"][0]["source"] == "configured"
    assert env["attempts"][0]["path"] == str(REAL_R)
    assert env["attempts"][0]["ok"] is True
    assert _check(audit, RULE)["outcome"] == "PASS"
    assert code == 1
    assert not (out / "metadata_clean.tsv").exists()


def test_configured_path_wins_over_rscript_environment(tmp_path, monkeypatch):
    # The environment value is deliberately broken; configured path must win.
    monkeypatch.setenv("RSCRIPT", str(tmp_path / "missing-Rscript.exe"))
    code, audit, _ = _run_case(tmp_path)
    env = audit["r_environment"]
    assert env["rscript_path"] == str(REAL_R)
    assert env["status"] == "available"
    assert all(attempt["source"] == "configured" for attempt in env["attempts"])


def test_rscript_environment_variable_is_used_when_no_configured_path(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("RSCRIPT", str(REAL_R))
    monkeypatch.setenv("PATH", str(tmp_path / "empty_path"))
    (tmp_path / "empty_path").mkdir()
    code, audit, _ = _run_case(tmp_path, rscript_path=None)
    env = audit["r_environment"]
    assert code == 1
    assert env["status"] == "available"
    assert env["rscript_path"] == str(REAL_R)
    assert env["attempts"][0]["source"] == "RSCRIPT"
    assert env["attempts"][0]["ok"] is True


def test_path_is_searched_after_configured_and_environment(
    tmp_path, monkeypatch
):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    wrapper = _write_wrapper(bindir / "Rscript.cmd", REAL_R)
    monkeypatch.delenv("RSCRIPT", raising=False)
    original_path = os.environ.get("PATH", "")
    monkeypatch.setenv(
        "PATH", str(bindir) + os.pathsep + original_path
    )
    code, audit, _ = _run_case(tmp_path, rscript_path=None)
    env = audit["r_environment"]
    assert code == 1
    assert env["status"] == "available"
    assert Path(env["rscript_path"]).resolve() == wrapper.resolve()
    assert env["attempts"][0]["source"] == "PATH"
    assert env["attempts"][0]["ok"] is True


def test_broken_configured_path_falls_through_to_environment(tmp_path, monkeypatch):
    broken = _write_wrapper(
        tmp_path / "broken.cmd", REAL_R, body="exit /b 7"
    )
    monkeypatch.setenv("RSCRIPT", str(REAL_R))
    code, audit, _ = _run_case(tmp_path, rscript_path=str(broken))
    env = audit["r_environment"]
    assert code == 1
    assert env["status"] == "available"
    assert env["rscript_path"] == str(REAL_R)
    assert env["attempts"][0]["source"] == "configured"
    assert env["attempts"][0]["ok"] is False
    assert "7" in env["attempts"][0]["error"]
    assert env["attempts"][1]["source"] == "RSCRIPT"
    assert env["attempts"][1]["ok"] is True


def test_candidate_failing_version_check_is_rejected_even_if_helper_runs(
    tmp_path, monkeypatch
):
    # Only --version fails; the helper would work if this gate were skipped.
    wrapper = _write_wrapper(
        tmp_path / "bad_version.cmd",
        REAL_R,
        body=(
            'if /I "%~1"=="--version" exit /b 7\r\n'
            '"{r}" %*\r\n'
        ),
    )
    monkeypatch.setenv("RSCRIPT", str(REAL_R))
    code, audit, out = _run_case(tmp_path, rscript_path=str(wrapper))
    env = audit["r_environment"]
    assert code == 1
    assert env["status"] == "available"
    assert env["rscript_path"] == str(REAL_R)
    assert env["attempts"][0]["source"] == "configured"
    assert env["attempts"][0]["ok"] is False
    assert "7" in env["attempts"][0]["error"]
    assert env["attempts"][1]["source"] == "RSCRIPT"
    assert env["attempts"][1]["ok"] is True
    assert _check(audit, RULE)["outcome"] == "PASS"


def test_existing_executable_that_fails_helper_smoke_is_not_accepted(
    tmp_path, monkeypatch
):
    # Isolate discovery: no RSCRIPT/PATH candidate may rescue the bad path.
    empty_path = tmp_path / "empty_path"
    empty_path.mkdir()
    monkeypatch.delenv("RSCRIPT", raising=False)
    monkeypatch.setenv("PATH", str(empty_path))
    # sys.executable answers --version successfully but cannot run the R helper.
    code, audit, out = _run_case(tmp_path, rscript_path=sys.executable)
    env = audit["r_environment"]
    check = _check(audit, RULE)
    assert code == 1
    assert env["status"] == "unavailable"
    assert env["attempts"][0]["ok"] is False
    assert "helper" in env["attempts"][0]["error"].lower()
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "UNVERIFIED"
    assert "Rscript" in check["reason"]


def test_missing_rscript_is_not_performed_and_holds_only_expression(
    tmp_path, monkeypatch
):
    empty_path = tmp_path / "empty_path"
    empty_path.mkdir()
    monkeypatch.delenv("RSCRIPT", raising=False)
    monkeypatch.setenv("PATH", str(empty_path))
    code, audit, out = _run_case(tmp_path, rscript_path=None)
    check = _check(audit, RULE)
    tasks = _tasks(audit)
    env = audit["r_environment"]

    assert code == 1
    assert env["status"] == "unavailable"
    assert env["attempts"] == []
    assert "No Rscript candidate" in (env["error"] or "")
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "UNVERIFIED"
    assert "Configured path" in check["reason"] or "configured path" in check["reason"]
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False
    assert not (out / "metadata_clean.tsv").exists()
    assert not _issues(audit, "FORMULA_UNSAFE")


def test_helper_failure_is_not_performed_and_holds_only_expression(
    tmp_path, monkeypatch
):
    check_ok = _write_wrapper(
        tmp_path / "helper_fail.cmd",
        REAL_R,
        body=(
            'if /I "%~1"=="--version" (\r\n'
            "  echo Rscript ^(R^) version 4.5.3 ^(2026-03-11^)\r\n"
            "  exit /b 0\r\n"
            ")\r\n"
            "exit /b 9"
        ),
    )
    # Isolate discovery: no RSCRIPT/PATH candidate may rescue the bad helper.
    empty_path = tmp_path / "empty_path"
    empty_path.mkdir()
    monkeypatch.delenv("RSCRIPT", raising=False)
    monkeypatch.setenv("PATH", str(empty_path))
    code, audit, out = _run_case(tmp_path, rscript_path=str(check_ok))
    check = _check(audit, RULE)
    tasks = _tasks(audit)
    assert code == 1
    assert check["outcome"] == "NOT_PERFORMED"
    assert "helper" in check["reason"].lower()
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert not (out / "metadata_clean.tsv").exists()


def test_helper_timeout_is_not_performed_and_holds_only_expression(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(r_bridge, "R_TIMEOUT_SECONDS", 0.0001)
    code, audit, out = _run_case(tmp_path)
    check = _check(audit, RULE)
    tasks = _tasks(audit)
    assert code == 1
    assert audit["r_environment"]["status"] == "unavailable"
    assert check["outcome"] == "NOT_PERFORMED"
    assert "timed out" in check["reason"].lower()
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert not (out / "metadata_clean.tsv").exists()


def test_helper_invocation_timeout_is_recorded_and_not_performed(
    tmp_path, monkeypatch
):
    # --version answers immediately; the helper invocation itself hangs.
    slow_helper = _write_wrapper(
        tmp_path / "slow_helper.cmd",
        REAL_R,
        body=(
            'if /I "%~1"=="--version" (\r\n'
            "  echo Rscript ^(R^) version 4.5.3 ^(2026-03-11^)\r\n"
            "  exit /b 0\r\n"
            ")\r\n"
            f'"{sys.executable}" -c "import time; time.sleep(3)" >nul 2>nul\r\n'
            "exit /b 0"
        ),
    )
    empty_path = tmp_path / "empty_path"
    empty_path.mkdir()
    monkeypatch.delenv("RSCRIPT", raising=False)
    monkeypatch.setenv("PATH", str(empty_path))
    monkeypatch.setattr(r_bridge, "R_TIMEOUT_SECONDS", 0.5)
    code, audit, out = _run_case(tmp_path, rscript_path=str(slow_helper))
    env = audit["r_environment"]
    check = _check(audit, RULE)
    tasks = _tasks(audit)
    assert code == 1
    assert env["status"] == "unavailable"
    assert env["attempts"][0]["source"] == "configured"
    assert env["attempts"][0]["ok"] is False
    assert "helper" in env["attempts"][0]["error"].lower()
    assert "timed out" in env["attempts"][0]["error"].lower()
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "UNVERIFIED"
    assert "timed out" in check["reason"].lower()
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert not (out / "metadata_clean.tsv").exists()


def test_unloadable_deseq2_package_is_recorded_unavailable_and_held(
    tmp_path, monkeypatch
):
    # A fake package has a valid DESCRIPTION so find.package() would find it,
    # but its namespace cannot load, so requireNamespace() must return FALSE.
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

    discovery = r_bridge.discover_rscript(str(REAL_R))
    assert discovery.available
    assert discovery.deseq2_available is False
    assert discovery.deseq2_version is None

    code, audit, out = _run_case(tmp_path, formula="~ condition")
    env = audit["r_environment"]
    check = _check(audit, RULE)
    tasks = _tasks(audit)
    assert code == 1
    assert env["status"] == "available"
    assert env["deseq2_available"] is False
    assert env["deseq2_version"] is None
    assert check["outcome"] == "NOT_PERFORMED"
    assert check["status"] == "UNVERIFIED"
    assert "DESeq2" in check["reason"]
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert not (out / "metadata_clean.tsv").exists()


def test_missing_deseq2_records_unavailable_and_holds_expression(
    tmp_path, monkeypatch
):
    real_discovery = r_bridge.discover_rscript

    def fake_discovery(configured_path=None, **kwargs):
        result = real_discovery(configured_path, **kwargs)
        result.deseq2_available = False
        result.deseq2_version = None
        return result

    monkeypatch.setattr(r_bridge, "discover_rscript", fake_discovery)
    code, audit, out = _run_case(tmp_path)
    check = _check(audit, RULE)
    tasks = _tasks(audit)
    assert code == 1
    assert audit["r_environment"]["deseq2_available"] is False
    assert check["outcome"] == "NOT_PERFORMED"
    assert "DESeq2" in check["reason"]
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert not (out / "metadata_clean.tsv").exists()


# --------------------------------------------------------- formula checks --


@functools.lru_cache(maxsize=1)
def _discovery() -> r_bridge.RDiscovery:
    discovery = r_bridge.discover_rscript(str(REAL_R))
    assert discovery.available
    return discovery


def _validate(formula: str, metadata: pd.DataFrame | None = None):
    md = load_metadata(METADATA) if metadata is None else metadata
    return r_bridge.validate_formula(
        formula,
        md,
        _discovery(),
    )


@pytest.mark.parametrize(
    "formula",
    [
        "~ condition",
        "~ batch + condition",
        "~ batch * condition",
        "~ condition * time_point",
        "~ subject_id + condition",
        "~ group + group:ind + group:condition",
        "~ 0 + condition",
        "~ -1 + condition",
        "~ condition + 1",
        "~ condition:batch",
    ],
)
def test_valid_formulas_are_accepted_by_r_ast_validation(formula):
    result = _validate(formula)
    assert result.status == "ok", result
    assert result.error_code is None


@pytest.mark.parametrize(
    "formula",
    [
        '~ system("echo pwned")',
        '~ source("malicious.R")',
        '~ eval(parse(text = "system(\'echo pwned\')"))',
        "~ condition + I(batch)",
        "~ condition + log(batch)",
        "~ condition + factor(condition)",
        "~ condition + C(batch)",
        "~ condition + offset(batch)",
        "~ condition; system(\"echo pwned\")",
        "~ condition\nsystem(\"echo pwned\")",
        "~ condition; x <- 1",
        "~ condition$batch",
        "~ condition[[batch]]",
        "~ condition[batch]",
        "~ condition @ batch",
        "~ stats::model.matrix",
        "~ stats:::model.matrix",
        "batch ~ condition",
        "~ .",
        '~ "condition"',
        "~ condition + 1.5",
        "~ condition - 1",
        "~ (batch)",
        "~ +condition",
        "~ { condition }",
        "~ if (TRUE) condition",
        "~ function(x) x",
        "~ condition + TRUE",
        "~ condition + NULL",
    ],
)
def test_unsafe_formulas_are_rejected_before_any_evaluation(formula):
    result = _validate(formula)
    assert result.status == "rejected", result
    assert result.error_code == "FORMULA_UNSAFE"
    assert result.message
    assert "R version" not in (result.message or "")


def test_injection_attempt_has_no_side_effect(tmp_path):
    sentinel = tmp_path / "pwned.txt"
    path_text = str(sentinel).replace("\\", "/")
    formula = f'~ system("echo pwned > {path_text}")'
    result = _validate(formula)
    assert result.status == "rejected"
    assert result.error_code == "FORMULA_UNSAFE"
    assert not sentinel.exists()


def test_multiple_expressions_do_not_execute_second_expression(tmp_path):
    sentinel = tmp_path / "pwned2.txt"
    path_text = str(sentinel).replace("\\", "/")
    formula = f'~ condition; system("echo pwned > {path_text}")'
    result = _validate(formula)
    assert result.status == "rejected"
    assert result.error_code == "FORMULA_UNSAFE"
    assert not sentinel.exists()


def test_unknown_formula_column_is_rejected_with_evidence():
    result = _validate("~ treatment")
    assert result.status == "rejected"
    assert result.error_code == "FORMULA_UNKNOWN_COLUMN"
    assert "treatment" in (result.message or "")


def test_missing_or_placeholder_formula_value_is_rejected_with_evidence():
    md = load_metadata(METADATA)
    md.loc[0, "batch"] = ""
    result = _validate("~ batch + condition", md)
    assert result.status == "rejected"
    assert result.error_code == "FORMULA_MISSING_VALUE"
    assert "batch" in (result.message or "")
    assert "G1S1_control" in (result.message or "")

    md2 = load_metadata(METADATA)
    md2.loc[1, "tissue"] = "none"
    result2 = _validate("~ tissue", md2)
    assert result2.status == "rejected"
    assert result2.error_code == "FORMULA_MISSING_VALUE"
    assert "tissue" in (result2.message or "")


def test_nonfinite_formula_value_is_rejected_with_evidence():
    md = load_metadata(METADATA)
    md.loc[0, "dose"] = "Inf"
    result = _validate("~ dose", md)
    assert result.status == "rejected"
    assert result.error_code == "FORMULA_NONFINITE_VALUE"
    assert "dose" in (result.message or "")
    assert "Inf" in (result.message or "")


def test_formula_rejection_holds_expression_and_preserves_metadata_export(
    tmp_path,
):
    sentinel = tmp_path / "pwned.txt"
    path_text = str(sentinel).replace("\\", "/")
    formula = f'~ system("echo pwned > {path_text}")'
    code, audit, out = _run_case(tmp_path, formula=formula)
    issue = _issues(audit, "FORMULA_UNSAFE")
    tasks = _tasks(audit)

    assert code == 1
    assert issue
    assert issue[0]["rule_id"] == RULE
    assert issue[0]["severity"] == "BLOCK"
    assert _check(audit, RULE)["outcome"] == "BLOCK"
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert not (out / "metadata_clean.tsv").exists()
    assert not sentinel.exists()


def test_unknown_formula_column_is_reported_with_its_rule_code(tmp_path):
    code, audit, out = _run_case(tmp_path, formula="~ treatment")
    issue = _issues(audit, "FORMULA_UNKNOWN_COLUMN")
    assert code == 1
    assert issue
    assert issue[0]["rule_id"] == RULE
    assert "treatment" in issue[0]["message"]
    assert _tasks(audit)["differential_expression"]["decision"] == "HOLD"
    assert _tasks(audit)["metadata_export"]["decision"] == "PROCEED"
    assert not (out / "metadata_clean.tsv").exists()


# ------------------------------------------------------ V13 not cleared ---


def test_deseq2_without_design_formula_is_not_performed_held_and_asks(
    tmp_path, monkeypatch
):
    def fail_discovery(*args, **kwargs):
        raise AssertionError("R discovery must not run without design_formula")

    monkeypatch.setattr(r_bridge, "discover_rscript", fail_discovery)
    code, audit, out = _run_case(tmp_path, formula=None, rscript_path=None)
    remaining = _check(audit, REMAINING_RULE)
    tasks = _tasks(audit)

    assert code == 1
    assert audit["config"]["design_formula"] is None
    assert audit["r_environment"] is None
    assert _checks(audit, RULE) == []
    assert remaining["outcome"] == "NOT_PERFORMED"
    assert remaining["status"] == "UNVERIFIED"
    assert "V13" in remaining["reason"]
    assert "not cleared" in remaining["reason"].lower()
    assert "design_formula" in remaining["reason"]
    assert "supply" in remaining["reason"].lower()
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
    report = (out / "audit_report.md").read_text(encoding="utf-8")
    assert "design_formula" in report


def test_passing_step1a_does_not_clear_v13(tmp_path):
    code, audit, out = _run_case(tmp_path)
    passed = _check(audit, RULE)
    remaining = _check(audit, REMAINING_RULE)
    tasks = _tasks(audit)

    assert passed["outcome"] == "PASS"
    assert remaining["outcome"] == "NOT_PERFORMED"
    assert remaining["status"] == "UNVERIFIED"
    assert "V13" in remaining["reason"]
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
    assert code == 1
    assert not (out / "metadata_clean.tsv").exists()

    gap_table = (ROOT / "docs" / "qa" / "GAP_TABLE.md").read_text(
        encoding="utf-8"
    )
    row = next(
        line for line in gap_table.splitlines() if line.startswith("| V13 |")
    )
    assert row.rstrip().endswith("| PARTIAL |")


def test_deseq2_request_with_missing_versions_schema_is_still_rejected(tmp_path):
    # R version and DESeq2 version must be present before a PASS is possible.
    code, audit, out = _run_case(tmp_path, formula="~ batch + condition")
    env = audit["r_environment"]
    assert env["r_version"]
    assert env["deseq2_version"]
    assert _check(audit, RULE)["observed"]
    assert "R version" in _check(audit, RULE)["observed"]
    assert "DESeq2" in _check(audit, RULE)["observed"]
    assert code == 1
