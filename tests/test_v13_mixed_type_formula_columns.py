"""Undeclared formula columns mixing numeric and non-numeric values.

A mix such as 1,1,2,2,x must not be silently treated as text groups when the
column has no declared type. The existing COLUMN_TYPE_UNDECLARED hold is used
and its evidence names the column, non-numeric values (max 5) and sample IDs.
"""

from __future__ import annotations

import functools
import json
import os
import shutil
from pathlib import Path

import pandas as pd

from agent2 import r_bridge
from agent2.cli import run
from agent2.config import AuditConfig
from tests._identity_fixture import write_identity_manifest_from_tsv

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data" / "v13_mixed_type_fixtures"
RULE = "DESIGN-MODEL-004"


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
    formula: str,
    column_types: dict[str, str] | None = None,
) -> AuditConfig:
    return AuditConfig(
        analysis_type="deseq2",
        input_data_type="raw_counts",
        design_variables=("condition", "batch"),
        pairing_variable="subject_id",
        design_type="paired",
        design_formula=formula,
        rscript_path=str(REAL_R),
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
    formula: str,
    column_types: dict[str, str] | None = None,
    out_name: str = "out",
) -> tuple[int, dict, str, Path]:
    metadata, counts = _case(case)
    manifest = write_identity_manifest_from_tsv(
        counts, tmp_path / f"{out_name}_identity_manifest.tsv"
    )
    out = tmp_path / out_name
    code = run(
        metadata,
        counts,
        out,
        config=_config(formula=formula, column_types=column_types),
        identity_manifest=manifest,
    )
    audit = json.loads((out / "audit.json").read_text(encoding="utf-8"))
    report = (out / "audit_report.md").read_text(encoding="utf-8")
    return code, audit, report, out


def _issues(audit: dict, code: str) -> list[dict]:
    return [issue for issue in audit["issues"] if issue["code"] == code]


def _check(audit: dict, rule_id: str = RULE) -> dict:
    matches = [check for check in audit["checks"] if check["rule_id"] == rule_id]
    assert len(matches) == 1, matches
    return matches[0]


def _tasks(audit: dict) -> dict[str, dict]:
    return {task["task"]: task for task in audit["task_decisions"]}


def _matrix(audit: dict) -> dict:
    matrix = audit.get("design_matrix")
    assert isinstance(matrix, dict), matrix
    return matrix


def test_mixed_undeclared_column_holds_differential_expression_with_evidence(
    tmp_path, monkeypatch
):
    _use_cached_discovery(monkeypatch)
    metadata, counts = _case("mixed_dose")
    metadata_before = metadata.read_bytes()
    counts_before = counts.read_bytes()

    code, audit, report, out = _run_case(
        tmp_path, "mixed_dose", formula="~ dose"
    )

    assert code == 1
    assert metadata.read_bytes() == metadata_before
    assert counts.read_bytes() == counts_before
    assert not (out / "metadata_clean.tsv").exists()

    issues = _issues(audit, "COLUMN_TYPE_UNDECLARED")
    assert len(issues) == 1
    issue = issues[0]
    assert issue["rule_id"] == RULE
    assert issue["severity"] == "BLOCK"
    assert issue["legacy_severity"] == "blocking"
    assert issue["spec_severity"] == "Critical error"
    assert issue["status"] == "CONFIRMED"
    assert issue["affected"] == "analysis configuration"
    assert issue["affected_tasks"] == ["differential_expression"]
    assert "mixed" in issue["severity_reason"].lower()

    message = issue["message"]
    assert "dose" in message
    assert "mixes numeric and non-numeric values" in message
    assert "6 non-numeric of 10 value(s)" in message
    assert "not declared in column_types" in message
    assert "not silently treated as text groups" in message
    for sample_id, value in (
        ("D5", "x"),
        ("D6", "y"),
        ("D7", "z"),
        ("D8", "w"),
        ("D9", "v"),
    ):
        assert f"sample_id '{sample_id}'" in message
        assert f"non-numeric value '{value}'" in message
    assert "sample_id 'D10'" not in message
    assert "non-numeric value 'u'" not in message
    assert "and 1 more" in message
    assert issue["observed"] == message

    suggestion = issue["suggestion"]
    assert "fix" in suggestion.lower()
    assert "declare" in suggestion.lower()
    assert "column_types" in suggestion
    assert "--column-type COLUMN=TYPE" in suggestion

    assert audit["design_matrix"] is None
    assert _check(audit)["outcome"] == "BLOCK"
    tasks = _tasks(audit)
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert audit["release_decision"]["decision"] == "HOLD"
    assert audit["release_decision"]["metadata_clean_export_allowed"] is False

    assert "COLUMN_TYPE_UNDECLARED" in report
    assert "mixes numeric and non-numeric values" in report
    for sample_id, value in (
        ("D5", "x"),
        ("D6", "y"),
        ("D7", "z"),
        ("D8", "w"),
        ("D9", "v"),
    ):
        assert f"sample_id '{sample_id}'" in report
        assert f"non-numeric value '{value}'" in report
    assert "sample_id 'D10'" not in report
    assert "non-numeric value 'u'" not in report
    assert "and 1 more" in report


def test_mixed_undeclared_column_bridge_reports_no_matrix(tmp_path):
    metadata, counts = _case("mixed_dose")
    md = pd.read_csv(metadata, sep="\t", dtype=str, keep_default_na=False)
    sample_ids = list(pd.read_csv(counts, sep="\t", nrows=0).columns[1:])
    result = r_bridge.build_design_matrix(
        "~ dose",
        md,
        _discovery(),
        sample_ids=sample_ids,
    )
    assert result.status == "rejected"
    assert result.error_code == "COLUMN_TYPE_UNDECLARED"
    assert result.symbols == ("dose",)
    assert result.n is None
    assert result.p is None
    assert result.rank is None
    assert result.residual_df is None
    assert "dose" in result.message
    assert "non-numeric value 'x'" in result.message
    assert "sample_id 'D5'" in result.message
    assert "and 1 more" in result.message


def test_all_text_undeclared_formula_column_keeps_default_factor_behavior(
    tmp_path, monkeypatch
):
    _use_cached_discovery(monkeypatch)
    code, audit, _, out = _run_case(
        tmp_path, "text_group", formula="~ group"
    )

    assert code == 1
    assert _issues(audit, "COLUMN_TYPE_UNDECLARED") == []
    matrix = _matrix(audit)
    assert (
        matrix["n"],
        matrix["p"],
        matrix["rank"],
        matrix["residual_df"],
    ) == (6, 3, 3, 3)
    assert matrix["symbol_types"] == {"group": "factor"}
    assert matrix["symbol_declarations"] == {"group": "default_text_factor"}
    assert matrix["factor_levels"] == {"group": ["A", "B", "C"]}
    assert matrix["reference_levels"] == {"group": "A"}
    assert _check(audit)["outcome"] == "PASS"
    assert not (out / "metadata_clean.tsv").exists()


def test_declared_factor_mixed_column_is_allowed_as_factor(tmp_path, monkeypatch):
    _use_cached_discovery(monkeypatch)
    code, audit, _, out = _run_case(
        tmp_path,
        "mixed_dose",
        formula="~ dose",
        column_types={"dose": "factor"},
    )

    assert code == 1
    assert _issues(audit, "COLUMN_TYPE_UNDECLARED") == []
    matrix = _matrix(audit)
    assert (
        matrix["n"],
        matrix["p"],
        matrix["rank"],
        matrix["residual_df"],
    ) == (10, 8, 8, 2)
    assert matrix["symbol_types"] == {"dose": "factor"}
    assert matrix["symbol_declarations"] == {"dose": "declared_factor"}
    assert matrix["factor_levels"] == {
        "dose": ["1", "2", "u", "v", "w", "x", "y", "z"]
    }
    assert matrix["reference_levels"] == {"dose": "1"}
    assert _check(audit)["outcome"] == "PASS"
    assert _tasks(audit)["metadata_export"]["decision"] == "PROCEED"
    assert not (out / "metadata_clean.tsv").exists()


def test_declared_numeric_mixed_column_with_x_is_still_rejected(
    tmp_path, monkeypatch
):
    _use_cached_discovery(monkeypatch)
    code, audit, report, out = _run_case(
        tmp_path,
        "mixed_dose",
        formula="~ dose",
        column_types={"dose": "numeric"},
    )

    assert code == 1
    assert _issues(audit, "COLUMN_TYPE_UNDECLARED") == []
    issues = _issues(audit, "DESIGN_NUMERIC_INVALID")
    assert len(issues) == 1
    issue = issues[0]
    assert issue["rule_id"] == RULE
    assert issue["severity"] == "BLOCK"
    assert issue["spec_severity"] == "Critical error"
    assert "Declared numeric column 'dose' has 6 invalid" in issue["message"]
    assert "sample_id 'D5'" in issue["message"]
    assert "value 'x'" in issue["message"]
    assert "sample_id 'D10'" not in issue["message"]
    assert "value 'u'" not in issue["message"]
    assert "and 1 more" in issue["message"]
    assert "fix" in issue["suggestion"].lower()
    assert audit["design_matrix"] is None
    assert _check(audit)["outcome"] == "BLOCK"
    tasks = _tasks(audit)
    assert tasks["differential_expression"]["decision"] == "HOLD"
    assert tasks["metadata_export"]["decision"] == "PROCEED"
    assert "DESIGN_NUMERIC_INVALID" in report
    assert not (out / "metadata_clean.tsv").exists()


def test_mixed_column_not_used_in_formula_does_not_block_matrix(
    tmp_path, monkeypatch
):
    _use_cached_discovery(monkeypatch)
    code, audit, _, out = _run_case(
        tmp_path, "mixed_dose", formula="~ condition"
    )

    assert code == 1
    assert _issues(audit, "COLUMN_TYPE_UNDECLARED") == []
    matrix = _matrix(audit)
    assert (
        matrix["n"],
        matrix["p"],
        matrix["rank"],
        matrix["residual_df"],
    ) == (10, 2, 2, 8)
    assert matrix["symbol_types"] == {"condition": "factor"}
    assert matrix["symbol_declarations"] == {"condition": "default_text_factor"}
    assert _check(audit)["outcome"] == "PASS"
    assert not (out / "metadata_clean.tsv").exists()
