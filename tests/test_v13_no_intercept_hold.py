"""V13: hold a no-intercept formula when a contrast is declared.

`~ 0 + condition` and `~ -1 + condition` build design matrices with no
"(Intercept)" column, so the declared denominator has no reference-level
coefficient and the declared contrast cannot be evaluated as specified.
The validator holds differential_expression with the blocking code
CONTRAST_NO_INTERCEPT_UNSUPPORTED instead of recording DESIGN-CONTRAST-001
as PASS, tells the user to write the formula without 0 or -1, and never
changes the formula. An intercept formula (`~ condition`) with the same
contrast still passes DESIGN-CONTRAST-001.
"""

from __future__ import annotations

import functools
import json
import os
import shutil
from pathlib import Path

import pytest

from agent2 import r_bridge
from agent2.cli import run
from agent2.config import AuditConfig
from agent2.decisions import SEVERITY_MAPPING_TABLE
from agent2.rules import CODE_TO_RULE
from tests._identity_fixture import write_identity_manifest_from_tsv

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data" / "v13_step3a_contrast_fixtures"
RULE = "DESIGN-CONTRAST-001"
CODE = "CONTRAST_NO_INTERCEPT_UNSUPPORTED"
REMAINING_RULE = "DESIGN-MODEL-003"
MODEL_RULE = "DESIGN-MODEL-004"

# Sibling contrast codes that must NOT fire alongside the new hold.
SIBLING_CONTRAST_CODES = (
    "CONTRAST_MISSING",
    "CONTRAST_COLUMN_UNKNOWN",
    "CONTRAST_COLUMN_NOT_IN_FORMULA",
    "CONTRAST_NUMERIC_UNSUPPORTED",
    "CONTRAST_INTERACTION_UNSUPPORTED",
    "CONTRAST_NUMERATOR_EQUALS_DENOMINATOR",
    "CONTRAST_LEVEL_UNKNOWN",
)

CONTRAST = {"column": "condition", "numerator": "drug", "denominator": "vehicle"}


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
    formula: str = "~ condition",
    contrast: dict[str, str] | None = None,
    analysis_type: str = "deseq2",
    input_data_type: str = "raw_counts",
    design_variables: tuple[str, ...] = ("condition",),
    rscript_path: str | None = str(REAL_R),
) -> AuditConfig:
    return AuditConfig(
        analysis_type=analysis_type,
        input_data_type=input_data_type,
        design_variables=design_variables,
        pairing_variable=None,
        design_type="unpaired",
        design_formula=formula,
        rscript_path=rscript_path,
        column_types={},
        contrast=contrast,
    )


@functools.lru_cache(maxsize=1)
def _discovery() -> r_bridge.RDiscovery:
    discovery = r_bridge.discover_rscript(str(REAL_R))
    assert discovery.available
    assert discovery.deseq2_available, (
        "The no-intercept hold tests need an R installation with DESeq2 "
        "available; set RSCRIPT to the Rscript.exe of that installation"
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


# ------------------------------------------------- fault present: the hold ---


@pytest.mark.parametrize("formula", ["~ 0 + condition", "~ -1 + condition"])
def test_no_intercept_formula_holds_declared_contrast(
    tmp_path, monkeypatch, formula
):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path,
        "two_groups",
        config=_config(formula=formula, contrast=CONTRAST),
    )
    assert code == 1

    fired = _issues(audit, CODE)
    assert len(fired) == 1, fired
    issue = fired[0]
    assert issue["rule_id"] == RULE
    assert issue["severity"] == "BLOCK"
    assert issue["spec_severity"] == "Critical error"
    assert issue["legacy_severity"] == "blocking"
    # Evidence: the observed coefficient names and the formula.
    assert "conditionvehicle" in issue["observed"]
    assert "conditiondrug" in issue["observed"]
    assert "no '(Intercept)' column" in issue["observed"]
    assert formula in issue["observed"]
    # The user is told to write the formula without 0 or -1, and that the
    # validator never changes the formula.
    assert "without 0 or -1" in issue["message"]
    assert "never changes the formula" in issue["message"]
    assert "(Intercept)" in issue["message"]
    assert "without 0 or -1" in issue["suggestion"]

    check = _check(audit)
    # DESIGN-CONTRAST-001 must never record PASS in this case.
    assert check["outcome"] == "BLOCK"
    assert check["outcome"] != "PASS"
    assert check["issue_codes"] == [CODE]

    # The matrix itself was built at full rank; only the contrast rule holds.
    assert _check(audit, MODEL_RULE)["outcome"] == "PASS"
    matrix = _matrix(audit)
    assert "(Intercept)" not in matrix["coefficient_names"]

    for sibling in SIBLING_CONTRAST_CODES:
        assert _issues(audit, sibling) == [], sibling

    remaining = _check(audit, REMAINING_RULE)
    assert remaining["outcome"] == "NOT_PERFORMED"

    _held_analysis_only(audit, out)
    report = (out / "audit_report.md").read_text(encoding="utf-8")
    assert CODE in report
    assert "without 0 or -1" in report


# ------------------------------------------------ clean data: still passes ---


def test_intercept_formula_with_contrast_still_passes(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, out = _run_case(
        tmp_path,
        "two_groups",
        config=_config(formula="~ condition", contrast=CONTRAST),
    )
    # differential_expression stays held: contrast estimability (Step 3b)
    # is not implemented, so the run still exits 1.
    assert code == 1

    assert _issues(audit, CODE) == []
    check = _check(audit)
    assert check["outcome"] == "PASS"
    assert check["status"] == "CONFIRMED"
    assert "reference level" in check["observed"]

    matrix = _matrix(audit)
    assert "(Intercept)" in matrix["coefficient_names"]
    assert matrix["reference_levels"]["condition"] == "vehicle"

    for sibling in SIBLING_CONTRAST_CODES:
        assert _issues(audit, sibling) == [], sibling
    _held_analysis_only(audit, out)


# ------------------------------------------------------------ registration ---


def test_no_intercept_code_is_registered_and_mapped():
    assert CODE_TO_RULE[CODE] == RULE
    rows = [row for row in SEVERITY_MAPPING_TABLE if row["code"] == CODE]
    assert len(rows) == 1
    row = rows[0]
    assert row["legacy_severity"] == "blocking"
    assert row["spec_severity"] == "Critical error"
    assert row["reason"].startswith("Spec 11")
    assert len(row["reason"]) > 30