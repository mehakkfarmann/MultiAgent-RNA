"""Build the audit artifact and render every human-readable output from it.

`audit.json` is the single source of truth. The Markdown report is rendered
from that dictionary, so the two can never disagree.
"""

from __future__ import annotations

import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import pydantic

from . import __version__
from .checks import AuditResult
from .config import AuditConfig
from .rules import RULESET_VERSION, rule_dicts
from .schema import ALLOWED_VALUES, RECOMMENDED_FIELDS, REQUIRED_FIELDS

SEVERITY_TITLES = {
    "BLOCK": "Blocking — must fix before analysis",
    "WARNING": "Warnings — review",
    "REVIEW": "Review",
    "PASS": "Info",
}


def sha256_file(path: Path) -> str | None:
    """Return the SHA-256 of a file, or None when it cannot be read."""
    digest = hashlib.sha256()
    try:
        with Path(path).open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def _environment() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "pandas": pd.__version__,
        "pydantic": pydantic.__version__,
    }


def build_audit(
    result: AuditResult,
    metadata_path: Path | str,
    counts_path: Path | str,
    dataset: dict[str, int] | None = None,
    config: AuditConfig | None = None,
    verdict: str | None = None,
) -> dict[str, Any]:
    """Build the canonical audit record from deterministic results."""
    issues = [issue.to_dict() for issue in result.issues]
    checks = [check.to_dict() for check in result.checks]
    not_performed = [
        check for check in checks if check["outcome"] == "NOT_PERFORMED"
    ]
    errors = [check for check in checks if check["outcome"] == "ERROR"]
    blocking = sum(1 for issue in result.issues if issue.severity == "BLOCK")
    if verdict is None:
        verdict = "ERROR" if errors else ("FAIL" if blocking else "PASS")

    summary = {
        "checks_total": len(checks),
        "checks_performed": len(checks) - len(not_performed),
        "checks_passed": sum(1 for check in checks if check["outcome"] == "PASS"),
        "issues_total": len(issues),
        "blocking": blocking,
        "warnings": sum(1 for issue in result.issues if issue.severity == "WARNING"),
        "reviews": len(result.reviews),
        "info": sum(1 for issue in result.issues if issue.severity == "PASS"),
        "not_performed": len(not_performed),
        "errors": len(errors),
    }

    metadata = Path(metadata_path)
    counts = Path(counts_path)
    return {
        "audit_version": "1.0",
        "ruleset_version": RULESET_VERSION,
        "tool_version": __version__,
        "generated_at": datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "verdict": verdict,
        "config": config.to_dict() if config is not None else None,
        "inputs": {
            "metadata": {
                "path": str(metadata),
                "sha256": sha256_file(metadata),
            },
            "counts": {
                "path": str(counts),
                "sha256": sha256_file(counts),
            },
        },
        "environment": _environment(),
        "dataset": dataset or {},
        "summary": summary,
        "rules": rule_dicts(),
        "issues": issues,
        "checks": checks,
        "not_performed": not_performed,
    }


def write_audit(audit: dict[str, Any], out_dir: Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "audit.json"
    path.write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return path


def _short_hash(value: str | None) -> str:
    if not value:
        return "unavailable"
    return value


def _dataset_value(value: object) -> object:
    return "unknown" if value is None else value


def _render_issue(issue: dict[str, Any]) -> list[str]:
    lines = [f"- **{issue['code']}** — {issue['message']}"]
    evidence = f"  - *Status:* {issue['status']} | *Affected:* {issue['affected']}"
    lines.append(evidence)
    if issue.get("expected"):
        lines.append(f"  - *Expected:* {issue['expected']}")
    if issue.get("suggestion"):
        lines.append(f"  - *Suggestion:* {issue['suggestion']}")
    return lines


def render_markdown(audit: dict[str, Any]) -> str:
    """Render the report using only the audit dictionary."""
    summary = audit["summary"]
    inputs = audit["inputs"]
    environment = audit["environment"]
    dataset = audit.get("dataset", {})
    issues = audit.get("issues", [])
    checks = audit.get("checks", [])
    config = audit.get("config")

    lines = [
        "# Metadata Audit Report",
        "",
        f"- Metadata: `{inputs['metadata']['path']}`",
        f"- Metadata SHA-256: `{_short_hash(inputs['metadata']['sha256'])}`",
        f"- Count matrix: `{inputs['counts']['path']}`",
        f"- Count matrix SHA-256: `{_short_hash(inputs['counts']['sha256'])}`",
        f"- Verdict: **{audit['verdict']}**",
        (
            f"- Blocking: {summary['blocking']} | "
            f"Warnings: {summary['warnings']} | "
            f"Review: {summary['reviews']} | Info: {summary['info']}"
        ),
        (
            f"- Checks: {summary['checks_performed']} performed, "
            f"{summary['checks_passed']} passed, "
            f"{summary['not_performed']} not performed, "
            f"{summary.get('errors', 0)} errors"
        ),
        f"- Ruleset: {audit['ruleset_version']} | Tool: {audit['tool_version']}",
        f"- Generated: {audit['generated_at']}",
        "",
        "## Analysis Configuration",
        "",
    ]
    if config:
        description = config.get("processing_description") or "none"
        outlier_mad = config.get("outlier_mad", 3.0)
        lines += [
            f"- Analysis type: {config['analysis_type']}",
            f"- Input data type: {config['input_data_type']}",
            f"- Design type: {config.get('design_type', 'unknown')}",
            f"- Design variables: {', '.join(config['design_variables']) or 'none'}",
            f"- Pairing variable: {config['pairing_variable'] or 'none'}",
            f"- Processing description: {description}",
            (
                f"- Outlier threshold: {outlier_mad:g} MADs "
                "(proposed default: 3.0). Override with `outlier_mad`."
            ),
            "",
        ]
    else:
        lines += ["- Configuration was not available for this run.", ""]
    lines += [
        "## Dataset Overview",
        "",
        f"- Metadata rows: {dataset.get('metadata_rows', 'unknown')}",
        f"- Metadata fields: {dataset.get('metadata_fields', 'unknown')}",
        f"- Matrix samples: {_dataset_value(dataset.get('matrix_samples'))}",
        f"- Genes: {_dataset_value(dataset.get('genes'))}",
        "",
    ]

    for severity in ("BLOCK", "WARNING", "REVIEW", "PASS"):
        items = [i for i in issues if i.get("severity") == severity]
        if not items:
            continue
        lines += [f"## {SEVERITY_TITLES[severity]}", ""]
        for issue in items:
            lines += _render_issue(issue)
        lines.append("")

    errors = [check for check in checks if check["outcome"] == "ERROR"]
    if errors:
        lines += ["## Errors", ""]
        for check in errors:
            lines.append(
                f"- `{check['rule_id']}` — {check['title']} — {check['reason']}"
            )
        lines.append("")

    passed = [check for check in checks if check["outcome"] == "PASS"]
    lines += ["## Passed checks", ""]
    if passed:
        for check in passed:
            lines.append(f"- `{check['rule_id']}` — {check['title']} — {check['observed']}")
    else:
        lines.append("No checks passed.")
    lines.append("")

    not_performed = [c for c in checks if c["outcome"] == "NOT_PERFORMED"]
    lines += ["## Not performed", ""]
    if not_performed:
        for check in not_performed:
            lines.append(f"- `{check['rule_id']}` — {check['title']} — {check['reason']}")
    else:
        lines.append("All registered checks were performed.")
    lines.append("")

    lines += [
        "## Validation Provenance",
        "",
        f"- Validation date: {audit['generated_at']}",
        f"- Rule-set version: {audit['ruleset_version']}",
        f"- Tool version: {audit['tool_version']}",
        (
            f"- Environment: Python {environment['python']} | "
            f"pandas {environment['pandas']} | "
            f"pydantic {environment['pydantic']}"
        ),
        f"- Metadata SHA-256: `{_short_hash(inputs['metadata']['sha256'])}`",
        f"- Count matrix SHA-256: `{_short_hash(inputs['counts']['sha256'])}`",
        (
            "- Checks not performed: "
            + (
                ", ".join(check["rule_id"] for check in not_performed)
                or "none"
            )
        ),
        "",
        "---",
        "",
        "This verdict was produced by deterministic checks. No LLM was involved in validating the data.",
        "",
    ]
    return "\n".join(lines)


def write_report(audit: dict[str, Any], out_dir: Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "audit_report.md"
    path.write_text(render_markdown(audit), encoding="utf-8")
    return path


def write_data_dictionary(out_dir: Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Metadata Data Dictionary (v0.1)",
        "",
        "| Column | Level | Allowed values |",
        "|---|---|---|",
    ]
    for name in REQUIRED_FIELDS:
        allowed = ", ".join(sorted(ALLOWED_VALUES.get(name, []))) or "free text"
        lines.append(f"| `{name}` | required | {allowed} |")
    for name in RECOMMENDED_FIELDS:
        allowed = ", ".join(sorted(ALLOWED_VALUES.get(name, []))) or "free text"
        lines.append(f"| `{name}` | recommended | {allowed} |")
    lines += [
        "",
        "Extra columns are allowed and preserved. Unknown values must be confirmed by the user; they are never invented.",
        "",
    ]
    path = out / "data_dictionary.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
