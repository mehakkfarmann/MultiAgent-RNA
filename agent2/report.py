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
from .decisions import SPEC_SEVERITIES, build_decision_model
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


def _finding_revision(
    metadata_sha: str | None,
    counts_sha: str | None,
    config: AuditConfig | None,
    identity_manifest_sha: str | None,
) -> str:
    """Deterministic revision ID for findings (no timestamps or randomness)."""
    payload = {
        "metadata_sha256": metadata_sha,
        "counts_sha256": counts_sha,
        "identity_manifest_sha256": identity_manifest_sha,
        "ruleset_version": RULESET_VERSION,
        "config": config.to_dict() if config is not None else None,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()[:12]


def build_audit(
    result: AuditResult,
    metadata_path: Path | str,
    counts_path: Path | str,
    dataset: dict[str, int] | None = None,
    config: AuditConfig | None = None,
    verdict: str | None = None,
    identity_manifest: Path | str | None = None,
    r_environment: dict[str, Any] | None = None,
    design_matrix: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the canonical audit record from deterministic results."""
    raw_issues = [issue.to_dict() for issue in result.issues]
    checks = [check.to_dict() for check in result.checks]
    metadata = Path(metadata_path)
    counts = Path(counts_path)
    manifest = Path(identity_manifest) if identity_manifest is not None else None
    metadata_sha = sha256_file(metadata)
    counts_sha = sha256_file(counts)
    manifest_sha = sha256_file(manifest) if manifest is not None else None
    decision_model = build_decision_model(
        raw_issues,
        checks,
        config,
        _finding_revision(metadata_sha, counts_sha, config, manifest_sha),
    )
    issues = decision_model["enriched_issues"]
    not_performed = [
        check for check in checks if check["outcome"] == "NOT_PERFORMED"
    ]
    errors = [check for check in checks if check["outcome"] == "ERROR"]
    blocking = sum(1 for issue in result.issues if issue.severity == "BLOCK")
    release_decision = decision_model["release_decision"]
    if verdict is None:
        if errors:
            verdict = "ERROR"
        elif blocking or release_decision["decision"] == "HOLD":
            verdict = "FAIL"
        else:
            verdict = "PASS"
    release_decision["validation_status"] = verdict
    if verdict == "ERROR":
        release_decision["cli_exit_code"] = 2
        release_decision["metadata_clean_export_allowed"] = False
    decision_model["validation_status"] = verdict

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
        "spec_severity_counts": {
            severity: sum(
                1 for issue in issues if issue.get("spec_severity") == severity
            )
            for severity in SPEC_SEVERITIES
        },
    }

    return {
        "audit_version": "1.0",
        "ruleset_version": RULESET_VERSION,
        "tool_version": __version__,
        "generated_at": datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "verdict": verdict,
        "validation_status": verdict,
        "config": config.to_dict() if config is not None else None,
        "inputs": {
            "metadata": {
                "path": str(metadata),
                "sha256": metadata_sha,
            },
            "counts": {
                "path": str(counts),
                "sha256": counts_sha,
            },
            "identity_manifest": {
                "path": str(manifest) if manifest is not None else None,
                "sha256": manifest_sha,
            },
        },
        "environment": _environment(),
        "r_environment": r_environment,
        "design_matrix": design_matrix,
        "dataset": dataset or {},
        "summary": summary,
        "rules": rule_dicts(),
        "issues": issues,
        "checks": checks,
        "not_performed": not_performed,
        "finding_revision": decision_model["findings"][0]["revision"]
        if decision_model["findings"]
        else _finding_revision(metadata_sha, counts_sha, config, manifest_sha),
        "spec_severity_vocabulary": decision_model["spec_severity_vocabulary"],
        "task_decision_vocabulary": decision_model["task_decision_vocabulary"],
        "task_decision_labels": decision_model["task_decision_labels"],
        "default_decision_by_severity": decision_model[
            "default_decision_by_severity"
        ],
        "legacy_verdict_note": decision_model["legacy_verdict_note"],
        "findings": decision_model["findings"],
        "task_decisions": decision_model["task_decisions"],
        "release_decision": release_decision,
        "acknowledgements": decision_model["acknowledgements"],
        "release_approval": decision_model["release_approval"],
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
    if issue.get("spec_severity"):
        evidence += f" | *Spec severity:* {issue['spec_severity']}"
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
        column_types = config.get("column_types") or {}
        column_type_text = (
            ", ".join(
                f"{name}={kind}"
                for name, kind in sorted(column_types.items())
            )
            if isinstance(column_types, dict)
            else "invalid"
        ) or "none declared"
        contrast = config.get("contrast")
        if isinstance(contrast, dict):
            contrast_text = (
                f"column='{contrast.get('column', '')}', numerator (test "
                f"group)='{contrast.get('numerator', '')}', denominator "
                f"(reference group)='{contrast.get('denominator', '')}'"
            )
        elif contrast:
            contrast_text = str(contrast)
        else:
            contrast_text = "none declared"
        lines += [
            f"- Analysis type: {config['analysis_type']}",
            f"- Input data type: {config['input_data_type']}",
            f"- Design type: {config.get('design_type', 'unknown')}",
            f"- Design variables: {', '.join(config['design_variables']) or 'none'}",
            f"- Pairing variable: {config['pairing_variable'] or 'none'}",
            f"- Design formula: {config.get('design_formula') or 'none'}",
            f"- Column types: {column_type_text}",
            f"- Contrast: {contrast_text}",
            f"- Rscript path: {config.get('rscript_path') or 'auto-discover'}",
            f"- Processing description: {description}",
            (
                f"- Outlier threshold: {outlier_mad:g} MADs "
                "(proposed default: 3.0). Override with `outlier_mad`."
            ),
            "",
        ]
    else:
        lines += ["- Configuration was not available for this run.", ""]
    r_environment = audit.get("r_environment")
    if r_environment is not None:
        lines += [
            "## R Environment",
            "",
            f"- Status: {r_environment.get('status', 'unknown')}",
            f"- Rscript path: {r_environment.get('rscript_path') or 'none'}",
            f"- R version: {r_environment.get('r_version') or 'unknown'}",
            (
                "- DESeq2 version: "
                + (r_environment.get("deseq2_version") or "not available")
            ),
            "",
        ]
    design_matrix = audit.get("design_matrix")
    if design_matrix is not None:
        sample_order = design_matrix.get("sample_order") or []
        coefficients = design_matrix.get("coefficient_names") or []
        shown_samples = ", ".join(sample_order[:5])
        if len(sample_order) > 5:
            shown_samples += f", ... and {len(sample_order) - 5} more"
        shown_coefficients = ", ".join(coefficients[:5])
        if len(coefficients) > 5:
            shown_coefficients += (
                f", ... and {len(coefficients) - 5} more"
            )
        factor_levels = design_matrix.get("factor_levels") or {}
        reference_levels = design_matrix.get("reference_levels") or {}
        matrix_contrast = design_matrix.get("contrast")
        if isinstance(matrix_contrast, dict):
            matrix_contrast_text = (
                f"column='{matrix_contrast.get('column', '')}', numerator "
                f"(test group)='{matrix_contrast.get('numerator', '')}', "
                f"denominator (reference group)='"
                f"{matrix_contrast.get('denominator', '')}'"
            )
        elif matrix_contrast:
            matrix_contrast_text = str(matrix_contrast)
        else:
            matrix_contrast_text = "none"
        lines += [
            "## Design Matrix",
            "",
            f"- Formula: {design_matrix.get('design_formula')}",
            f"- Test type: {design_matrix.get('test_type')}",
            (
                f"- Engine: {design_matrix.get('engine')} | "
                f"Version: {design_matrix.get('engine_version') or 'unknown'} | "
                f"Platform: {design_matrix.get('r_platform') or 'unknown'}"
            ),
            (
                f"- Dimensions: n={design_matrix.get('n')}, "
                f"p={design_matrix.get('p')}, "
                f"rank={design_matrix.get('rank')}, "
                f"residual_df={design_matrix.get('residual_df')}"
            ),
            f"- Sample order: {shown_samples or 'none'}",
            f"- Coefficient names: {shown_coefficients or 'none'}",
            (
                "- Factor levels: "
                + (
                    ", ".join(
                        f"{name}={'|'.join(levels)}"
                        for name, levels in factor_levels.items()
                    )
                    or "none"
                )
            ),
            (
                "- Reference levels: "
                + (
                    ", ".join(
                        f"{name}={level}"
                        for name, level in reference_levels.items()
                    )
                    or "none"
                )
            ),
            (
                f"- Contrast coding: {design_matrix.get('contrast_coding') or 'unknown'} | "
                f"Contrast: {matrix_contrast_text} | "
                f"Adjustment family: {design_matrix.get('adjustment_family') or 'none'}"
            ),
            (
                "- Offsets: "
                + (
                    ", ".join(
                        str(item) for item in design_matrix.get("offsets") or []
                    )
                    or "none"
                )
            ),
            (
                f"- Rank tolerance: {design_matrix.get('rank_tolerance')} | "
                f"QR method: {design_matrix.get('qr_method') or 'unknown'}"
            ),
            f"- Scaling: {design_matrix.get('scaling') or 'unknown'}",
            f"- Units: {design_matrix.get('units') or 'unknown'}",
            (
                "- Unstable rank review flag: "
                + ("yes" if design_matrix.get("unstable_rank") else "no")
            ),
            "",
        ]
    lines += [
        "## Dataset Overview",
        "",
        f"- Metadata rows: {dataset.get('metadata_rows', 'unknown')}",
        f"- Metadata fields: {dataset.get('metadata_fields', 'unknown')}",
        f"- Matrix samples: {_dataset_value(dataset.get('matrix_samples'))}",
        f"- Genes: {_dataset_value(dataset.get('genes'))}",
        "",
    ]

    release = audit.get("release_decision")
    task_decisions = audit.get("task_decisions")
    if release is not None and task_decisions is not None:
        approval = audit.get("release_approval", {})
        acknowledgements = audit.get("acknowledgements", {})
        recorded_ack = acknowledgements.get("recorded", [])
        lines += [
            "## Release Decision",
            "",
            f"- Validation status: **{audit.get('validation_status', audit['verdict'])}**",
            (
                f"- Release decision: **{release['display_decision']}** "
                f"(`{release['decision']}`)"
            ),
            (
                "- Release approval: "
                f"**{approval.get('status', 'UNKNOWN')}** "
                f"(approved={approval.get('approved', False)}, "
                f"eligible for review={approval.get('eligible_for_review', False)})"
            ),
            (
                "- Acknowledgements: "
                f"{acknowledgements.get('status', 'UNKNOWN')} "
                f"({len(recorded_ack)} recorded; "
                "acknowledgement cannot override validation)"
            ),
            (
                "- metadata_clean.tsv permitted: "
                + ("yes" if release.get("metadata_clean_export_allowed") else "no")
            ),
            "",
        ]
        for reason in release.get("reasons", []):
            lines.append(f"- Release reason: {reason}")
        lines.append("")
        lines += ["### Task Decisions", ""]
        decision_rank = {
            "HOLD": 0,
            "PROCEED_WITH_LIMITATION": 1,
            "PROCEED": 2,
        }
        ordered_tasks = sorted(
            task_decisions,
            key=lambda task: (
                decision_rank.get(task.get("decision"), 9),
                task.get("task", ""),
            ),
        )
        findings_by_id = {
            finding["finding_id"]: finding
            for finding in audit.get("findings", [])
        }
        for task in ordered_tasks:
            lines.append(
                f"- Task `{task['task']}` — **{task['display_decision']}** "
                f"(`{task['decision']}`)"
            )
            lines.append(f"  - Scope: {task['scope']}")
            lines.append(
                f"  - Assessment: {task.get('validation_status', 'UNKNOWN')}"
            )
            for reason in task.get("reasons", [])[:5]:
                lines.append(f"  - Reason: {reason}")
            task_findings = [
                findings_by_id[finding_id]
                for finding_id in task.get("finding_ids", [])
                if finding_id in findings_by_id
            ]
            for finding in task_findings[:5]:
                lines.append(
                    f"  - Finding {finding['finding_id']}: {finding['code']} "
                    f"({finding['severity']}, status {finding['status']}) — "
                    f"affected: {finding['evidence_location']}"
                )
            if len(task_findings) > 5:
                lines.append(
                    f"  - ... and {len(task_findings) - 5} more finding(s); "
                    "full list in audit.json."
                )
        lines.append("")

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
