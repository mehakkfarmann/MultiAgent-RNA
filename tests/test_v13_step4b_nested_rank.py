"""V13 Step 4b: reduced design matrix rank and nested-model comparison.

Covers the R-built reduced design matrix (same rows, order, types and
reference levels as the full one), the recorded rank of full, rank of
reduced, the nested yes/no criterion
rank(cbind(X_full, X_reduced)) == rank(X_full) and the rank difference,
all under the same qr(LAPACK = FALSE, tol = 1e-7) method. Also covers the
helper-failure and timeout paths: DESIGN-MODEL-003 stays NOT_PERFORMED
with a failure reason and differential_expression is held, and the Step
4a validation-error path (the reduced formula is never sent to the build
when the AST restriction rejected it). No Hold rules are added here (Step
4c) and no DESeq2 fitting happens; DESIGN-MODEL-003 stays NOT_PERFORMED.
"""

from __future__ import annotations

import dataclasses
import functools
import json
import os
import shutil
from pathlib import Path

import pandas as pd
import pytest

from agent2 import r_bridge
from agent2.cli import main
from tests._identity_fixture import write_identity_manifest_from_tsv

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data" / "v13_step3a_contrast_fixtures"
MODEL_RULE = "DESIGN-MODEL-002"
MATRIX_RULE = "DESIGN-MODEL-004"
CONTRAST_RULE = "DESIGN-CONTRAST-001"
REMAINING_RULE = "DESIGN-MODEL-003"
REJECTED_CODE = "REDUCED_FORMULA_REJECTED"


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


@functools.lru_cache(maxsize=1)
def _discovery() -> r_bridge.RDiscovery:
    discovery = r_bridge.discover_rscript(str(REAL_R))
    assert discovery.available
    assert discovery.deseq2_available, (
        "V13 Step 4b tests need an R installation with DESeq2 available; "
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


def _run_cli(
    tmp_path: Path,
    case: str,
    extra_args: list[str],
    *,
    monkeypatch=None,
    formula: str = "~ condition + batch",
    design_variables: tuple[str, ...] = ("condition", "batch"),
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
    argv += ["--design-formula", formula]
    for variable in design_variables:
        argv += ["--design-variable", variable]
    argv += extra_args
    code = main(argv)
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    return code, audit, out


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


# ------------------------------------------------------------ nested case ---


def test_nested_reduced_formula_records_rank_comparison(tmp_path, monkeypatch):
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        ["--reduced-formula", "~ batch"],
        monkeypatch=monkeypatch,
    )
    # DESIGN-MODEL-003 stays NOT_PERFORMED, so the analysis task is held.
    assert code == 1

    matrix = audit["design_matrix"]
    assert matrix["reduced_formula"] == "~ batch"
    assert matrix["rank"] == 3
    assert matrix["reduced_status"] == "ok"
    assert matrix["reduced_p"] == 2
    assert matrix["reduced_rank"] == 2
    assert matrix["nested"] is True
    assert matrix["rank_difference"] == 1
    assert matrix["reduced_coefficient_names"] == ["(Intercept)", "batchbatch2"]
    assert matrix["reduced_error_code"] is None
    assert matrix["reduced_message"] is None
    assert "rank(cbind(X_full, X_reduced)) == rank(X_full)" in (
        matrix["nested_criterion"]
    )

    # The full-matrix checks are unaffected by the reduced computation.
    assert _check(audit, MODEL_RULE)["outcome"] == "PASS"
    assert _check(audit, MATRIX_RULE)["outcome"] == "PASS"
    assert _check(audit, CONTRAST_RULE)["outcome"] == "PASS"

    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"
    reason = remaining["reason"]
    assert "rank_full=3" in reason
    assert "rank_reduced=2" in reason
    assert "nested=yes" in reason
    assert "rank_difference=1" in reason
    assert "nested lrt" in reason.lower()

    _held_analysis_only(audit, out)


# --------------------------------------------------------- not nested case ---


def test_not_nested_reduced_formula_records_rank_comparison(
    tmp_path, monkeypatch
):
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        ["--reduced-formula", "~ condition * batch"],
        monkeypatch=monkeypatch,
    )
    assert code == 1

    matrix = audit["design_matrix"]
    assert matrix["reduced_status"] == "ok"
    assert matrix["reduced_p"] == 4
    assert matrix["reduced_rank"] == 4
    # The reduced model spans columns the full model does not: not nested.
    assert matrix["nested"] is False
    # rank_difference may be negative; it is a recorded value, not an error.
    assert matrix["rank_difference"] == -1

    assert _check(audit, MATRIX_RULE)["outcome"] == "PASS"

    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"
    reason = remaining["reason"]
    assert "rank_full=3" in reason
    assert "rank_reduced=4" in reason
    assert "nested=no" in reason
    assert "rank_difference=-1" in reason
    assert "nested lrt" in reason.lower()

    # No new Hold rule is added in Step 4b: the hold comes only from the
    # unassessed DESIGN-MODEL-003 prerequisite, and no new issue codes fire.
    assert _issues(audit, "REDUCED_DESIGN_FAILED") == []
    _held_analysis_only(audit, out)


# ---------------------------------------------------------- same model ---


def test_same_model_reduced_formula_records_zero_rank_difference(
    tmp_path, monkeypatch
):
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        ["--reduced-formula", "~ condition + batch"],
        monkeypatch=monkeypatch,
    )
    assert code == 1

    matrix = audit["design_matrix"]
    assert matrix["reduced_status"] == "ok"
    assert matrix["reduced_p"] == 3
    assert matrix["reduced_rank"] == 3
    assert matrix["nested"] is True
    assert matrix["rank_difference"] == 0
    assert matrix["reduced_coefficient_names"] == list(
        matrix["coefficient_names"]
    )

    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"
    reason = remaining["reason"]
    assert "rank_full=3" in reason
    assert "rank_reduced=3" in reason
    assert "nested=yes" in reason
    assert "rank_difference=0" in reason

    _held_analysis_only(audit, out)


# -------------------------------------------------- helper failure path ---


def test_helper_reduced_failure_records_not_performed_and_holds(
    tmp_path, monkeypatch
):
    _use_cached_discovery(monkeypatch)
    original = r_bridge.build_design_matrix

    def failing_reduced(*args, **kwargs):
        result = original(*args, **kwargs)
        assert result.status == "ok"
        return dataclasses.replace(
            result,
            reduced_status="failed",
            reduced_error_code="REDUCED_DESIGN_FAILED",
            reduced_message="simulated reduced design matrix failure",
            reduced_p=None,
            reduced_rank=None,
            nested=None,
            rank_difference=None,
            reduced_coefficient_names=(),
        )

    monkeypatch.setattr(r_bridge, "build_design_matrix", failing_reduced)
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        ["--reduced-formula", "~ batch"],
    )
    assert code == 1

    matrix = audit["design_matrix"]
    assert matrix["reduced_status"] == "failed"
    assert matrix["reduced_p"] is None
    assert matrix["reduced_rank"] is None
    assert matrix["nested"] is None
    assert matrix["rank_difference"] is None
    assert matrix["reduced_error_code"] == "REDUCED_DESIGN_FAILED"
    assert "simulated reduced design matrix failure" in matrix["reduced_message"]

    # The full-matrix result is unaffected by the reduced-side failure.
    assert _check(audit, MODEL_RULE)["outcome"] == "PASS"
    assert _check(audit, MATRIX_RULE)["outcome"] == "PASS"

    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"
    reason = remaining["reason"]
    assert "REDUCED_DESIGN_FAILED" in reason
    assert "simulated reduced design matrix failure" in reason
    assert "nested lrt" in reason.lower()
    assert "differential_expression" in reason

    # No new issue code fires: the hold comes from the unassessed
    # DESIGN-MODEL-003 prerequisite only (hold rules are Step 4c).
    assert _issues(audit, "REDUCED_DESIGN_FAILED") == []
    _held_analysis_only(audit, out)


# ------------------------------------------------------- timeout path ---


def test_helper_timeout_records_not_performed_and_holds(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)

    def timeout_result(*args, **kwargs):
        return r_bridge.DesignMatrixResult(
            status="error",
            error_code="R_HELPER_FAILURE",
            message="R helper timed out after 60.0 seconds",
        )

    monkeypatch.setattr(r_bridge, "build_design_matrix", timeout_result)
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        ["--reduced-formula", "~ batch"],
    )
    assert code == 1

    # With no matrix at all, MODEL-004 is NOT_PERFORMED (existing behavior).
    matrix_check = _check(audit, MATRIX_RULE)
    assert matrix_check["outcome"] == "NOT_PERFORMED"
    assert "timed out" in matrix_check["reason"]

    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"
    reason = remaining["reason"]
    assert "R_HELPER_FAILURE" in reason
    assert "timed out" in reason
    assert "NOT_PERFORMED" in reason
    assert "nested lrt" in reason.lower()
    assert "differential_expression" in reason

    _held_analysis_only(audit, out)


# ------------------------------------- Step 4a validation error path ---


def test_step4a_validation_error_path_never_sends_reduced_formula(
    tmp_path, monkeypatch
):
    _use_cached_discovery(monkeypatch)
    original = r_bridge.build_design_matrix
    seen: dict = {}

    def recording_build(*args, **kwargs):
        seen["reduced_formula"] = kwargs.get("reduced_formula")
        return original(*args, **kwargs)

    monkeypatch.setattr(r_bridge, "build_design_matrix", recording_build)
    code, audit, out = _run_cli(
        tmp_path,
        "two_groups",
        ["--reduced-formula", "~ log(condition)"],
    )
    assert code == 1

    fired = _issues(audit, REJECTED_CODE)
    assert len(fired) == 1, fired
    assert fired[0]["rule_id"] == MODEL_RULE

    # The build call received no reduced formula: the AST rejection in Step
    # 4a means the reduced formula is never forwarded, guessed or changed.
    assert "reduced_formula" in seen
    assert seen["reduced_formula"] is None

    matrix = audit["design_matrix"]
    assert matrix["reduced_formula"] == "~ log(condition)"
    # No reduced computation was attempted, so no Step 4b keys are recorded.
    assert "reduced_status" not in matrix
    assert "nested" not in matrix
    assert "rank_difference" not in matrix

    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"
    assert "nested lrt" in remaining["reason"].lower()

    _held_analysis_only(audit, out)


# ------------------------------------------------- direct bridge call ---


def test_r_bridge_build_design_matrix_returns_reduced_fields():
    discovery = _discovery()
    md_path, _counts_path = _case("two_groups")
    metadata = pd.read_csv(
        md_path, sep="\t", dtype=str, keep_default_na=False, encoding="utf-8"
    )
    result = r_bridge.build_design_matrix(
        "~ condition + batch",
        metadata,
        discovery,
        contrast={"column": "condition", "numerator": "drug", "denominator": "vehicle"},
        reduced_formula="~ batch",
    )
    assert result.status == "ok"
    assert result.rank == 3
    assert result.reduced_status == "ok"
    assert result.reduced_p == 2
    assert result.reduced_rank == 2
    assert result.nested is True
    assert result.rank_difference == 1
    assert result.reduced_coefficient_names == ("(Intercept)", "batchbatch2")
    assert result.reduced_error_code == ""
    assert result.reduced_message == ""

    without_reduced = r_bridge.build_design_matrix(
        "~ condition + batch",
        metadata,
        discovery,
        contrast={"column": "condition", "numerator": "drug", "denominator": "vehicle"},
    )
    assert without_reduced.status == "ok"
    assert without_reduced.reduced_status == "not_requested"
    assert without_reduced.reduced_p is None
    assert without_reduced.nested is None
    assert without_reduced.rank_difference is None