"""The deterministic checks for Agent 2 v0.1.

Each check reads a DataFrame and writes issues into an AuditResult.
No network, no LLM, no hidden state: same input -> same verdict.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import ValidationError

from .config import AuditConfig
from .rules import (
    CODE_TO_RULE,
    INFORMATIONAL_PASS_CODES,
    LEGACY_TO_SEVERITY,
    RULES,
    STATUS_LABELS,
    Rule,
)
from .schema import (
    ANNOTATION_COLUMNS,
    BLOCKING_WHITESPACE_FIELDS,
    LEVEL_COLUMNS,
    PLACEHOLDER_VALUES,
    RECOMMENDED_FIELDS,
    REQUIRED_FIELDS,
    SUPPORTED_ORGANISMS,
    SampleRecord,
)

_SEVERITY_ORDER = {"PASS": 0, "REVIEW": 1, "WARNING": 2, "BLOCK": 3}

# These fields are required for FASTQ input and provenance-only otherwise.
CONDITIONAL_PROVENANCE_FIELDS = (
    "genome",
    "library_layout",
    "strandedness",
)

PROCESSED_INPUT_TYPES = (
    "cpm",
    "fpkm",
    "tpm",
    "log2_expression",
    "vst_rlog",
)

COUNT_LIKE_INPUT_TYPES = ("raw_counts", "estimated_counts")

# DATA-GENEID-001: "most" means a strict majority (task wording); 0.5 is the
# majority boundary, so a ratio below 0.5 means most IDs are not Ensembl-style.
ENSEMBL_STYLE_MIN_RATIO = 0.5

# Human ENSG and mouse ENSMUSG gene IDs: 11 digits, optional ".N" version.
_ENSEMBL_GENE_ID = re.compile(r"^ENS(?:G|MUSG)\d{11}(?:\.\d+)?$")

# Aligner/quantifier summary row names that are not gene features. Exact names
# are the task-supplied list (featureCounts/HTSeq/STAR-style matrices).
SUMMARY_ROW_NAMES = frozenset(
    {
        "N_unmapped",
        "N_multimapping",
        "N_noFeature",
        "N_ambiguous",
        "__no_feature",
        "__ambiguous",
        "__too_low_aQual",
        "__not_aligned",
        "__alignment_not_unique",
    }
)
# Human report shows at most five offending items, plus a count (task wording;
# AGENTS.md rule 4).
SUMMARY_ROW_PREVIEW_LIMIT = 5


def is_processed_input(config: AuditConfig) -> bool:
    """Processed workflows need processing documentation and a MAD check."""
    return (
        config.analysis_type == "limma_processed"
        or config.input_data_type in PROCESSED_INPUT_TYPES
    )

_AFFECTED_PATTERNS = (
    re.compile(r"column '([^']+)'", re.IGNORECASE),
    re.compile(r"sample_id '([^']+)'"),
    re.compile(r"Sample '([^']+)'"),
    re.compile(r"Count-matrix column '([^']+)'"),
    re.compile(r"Condition '([^']+)'"),
    re.compile(r"'([^']+)' invalid"),
)


def _is_missing_value(value: object) -> bool:
    text = str(value).strip()
    return text == "" or text.casefold() in PLACEHOLDER_VALUES


def _status_for(code: str, severity: str, message: str, suggestion: str = "") -> str:
    """Map a v0.1 finding onto the spec's uncertainty vocabulary."""
    if code == "INVALID_ROW":
        if "must not be blank" in message or "Current value: ''" in suggestion:
            return "MISSING"
        return "CONFIRMED"
    if code in {
        "MISSING_COLUMNS",
        "RECOMMENDED_MISSING",
        "RECOMMENDED_EMPTY",
        "GENE_COLUMN",
        "MATRIX_EMPTY",
        "META-INPUT-001",
        "META-NA-001",
        "DESIGN-REP-001",
        "PROCESSING-001",
        "MISSING_EXPRESSION",
    }:
        return (
            "MISSING"
            if code.startswith("META-")
            or code in {"PROCESSING-001", "MISSING_EXPRESSION"}
            else "CONFIRMED"
        )
    if code == "STRANDEDNESS_UNKNOWN":
        return "UNKNOWN"
    if code in {
        "TRANSPOSED_MATRIX",
        "NEAR_DUPLICATE_LEVELS",
        "DESIGN-REP-002",
        "DATA-DIST-001",
        "DESIGN-PAIR-002",
    }:
        return "POTENTIAL"
    if code == "DESIGN-PAIR-001":
        return "POTENTIAL" if severity == "warning" else "CONFIRMED"
    if code == "CHECK_ERROR":
        return "UNVERIFIED"
    if code == "DATA-INPUT-001":
        return "CONFLICTING"
    if severity == "warning" and code in {"GROUP_SIZE", "BATCH_CONFOUNDING"}:
        return "POTENTIAL"
    return "CONFIRMED"


def _affected_for(rule: Rule, message: str) -> str:
    """Best-effort target extraction without changing any check logic."""
    for pattern in _AFFECTED_PATTERNS:
        match = pattern.search(message)
        if match:
            return match.group(1)
    return rule.affected


@dataclass
class Issue:
    """One finding, rich enough to render and to audit later."""

    severity: str  # BLOCK | WARNING | REVIEW | PASS
    code: str
    message: str
    suggestion: str = ""
    rule_id: str = ""
    status: str = "CONFIRMED"
    affected: str = ""
    observed: str = ""
    expected: str = ""
    legacy_severity: str = "blocking"  # blocking | warning | info
    title: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "code": self.code,
            "title": self.title,
            "severity": self.severity,
            "legacy_severity": self.legacy_severity,
            "status": self.status,
            "affected": self.affected,
            "observed": self.observed,
            "expected": self.expected,
            "message": self.message,
            "suggestion": self.suggestion,
        }


@dataclass
class CheckResult:
    """The outcome of one check, whether it passed, failed or could not run."""

    rule_id: str
    title: str
    outcome: str  # BLOCK | WARNING | REVIEW | PASS | NOT_PERFORMED | ERROR
    status: str
    affected: str
    observed: str
    expected: str
    suggestion: str = ""
    issue_codes: list[str] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "title": self.title,
            "outcome": self.outcome,
            "severity": None if self.outcome == "NOT_PERFORMED" else self.outcome,
            "status": self.status,
            "affected": self.affected,
            "observed": self.observed,
            "expected": self.expected,
            "suggestion": self.suggestion,
            "issue_codes": list(self.issue_codes),
            "reason": self.reason,
        }


@dataclass
class AuditResult:
    issues: list[Issue] = field(default_factory=list)
    checks: list[CheckResult] = field(default_factory=list)

    def add(
        self,
        severity: str,
        code: str,
        message: str,
        suggestion: str = "",
        *,
        status: str | None = None,
        affected: str | None = None,
        observed: str | None = None,
        expected: str | None = None,
    ) -> None:
        rule = RULES[CODE_TO_RULE[code]]
        canonical = LEGACY_TO_SEVERITY[severity]
        if code in INFORMATIONAL_PASS_CODES:
            canonical = "PASS"
        resolved_status = status or _status_for(code, severity, message, suggestion)
        if resolved_status not in STATUS_LABELS:
            raise ValueError(f"Unknown status label: {resolved_status}")
        self.issues.append(
            Issue(
                severity=canonical,
                code=code,
                message=message,
                suggestion=suggestion,
                rule_id=rule.rule_id,
                status=resolved_status,
                affected=affected or _affected_for(rule, message),
                observed=observed or message,
                expected=expected or rule.expected,
                legacy_severity=severity,
                title=rule.title,
            )
        )

    def record_check(
        self,
        rule_id: str,
        first_issue: int,
        *,
        affected: str | None = None,
        observed: str | None = None,
    ) -> None:
        """Record one executed check as PASS or with its highest finding."""
        rule = RULES[rule_id]
        added = self.issues[first_issue:]
        if (
            not added
            and self.checks
            and self.checks[-1].rule_id == rule_id
            and self.checks[-1].outcome == "NOT_PERFORMED"
        ):
            return
        findings = [issue for issue in added if issue.severity != "PASS"]
        if findings:
            outcome = max(findings, key=lambda issue: _SEVERITY_ORDER[issue.severity])
            severity = outcome.severity
            statuses = {issue.status for issue in findings}
            status = next(iter(statuses)) if len(statuses) == 1 else "CONFIRMED"
            note = (
                f"{len(added)} finding(s): "
                + ", ".join(issue.code for issue in added)
            )
            resolved_affected = affected or outcome.affected
            suggestion = outcome.suggestion
        else:
            severity = "PASS"
            status = "CONFIRMED"
            note = (
                f"Informational note(s): {', '.join(issue.code for issue in added)}."
                if added
                else (observed or "No issue detected by this check.")
            )
            resolved_affected = affected or rule.affected
            suggestion = ""

        self.checks.append(
            CheckResult(
                rule_id=rule_id,
                title=rule.title,
                outcome=severity,
                status=status,
                affected=resolved_affected,
                observed=note,
                expected=rule.expected,
                suggestion=suggestion,
                issue_codes=[issue.code for issue in added],
            )
        )

    def not_performed(
        self,
        rule_id: str,
        reason: str,
        *,
        affected: str | None = None,
        status: str = "NOT_APPLICABLE",
    ) -> None:
        rule = RULES[rule_id]
        if status not in STATUS_LABELS:
            raise ValueError(f"Unknown check status label: {status}")
        self.checks.append(
            CheckResult(
                rule_id=rule_id,
                title=rule.title,
                outcome="NOT_PERFORMED",
                status=status,
                affected=affected or rule.affected,
                observed=reason,
                expected=rule.expected,
                reason=reason,
            )
        )

    def check_error(
        self,
        rule_id: str,
        reason: str,
        *,
        affected: str | None = None,
        add_issue: bool = True,
    ) -> None:
        """Record a check that raised instead of producing a verdict."""
        rule = RULES[rule_id]
        resolved_affected = affected or rule.affected
        self.checks.append(
            CheckResult(
                rule_id=rule_id,
                title=rule.title,
                outcome="ERROR",
                status="UNVERIFIED",
                affected=resolved_affected,
                observed=reason,
                expected=rule.expected,
                suggestion=(
                    "Fix the validator error and run the audit again; other "
                    "findings from this run are still reported."
                ),
                reason=reason,
            )
        )
        if add_issue:
            self.add(
                "blocking",
                "CHECK_ERROR",
                f"{rule_id} could not complete: {reason}",
                "Fix the validator error and run the audit again.",
                affected=resolved_affected,
                observed=reason,
                expected=rule.expected,
            )

    @property
    def errors(self) -> list[CheckResult]:
        return [check for check in self.checks if check.outcome == "ERROR"]

    @property
    def blocking(self) -> list[Issue]:
        return [i for i in self.issues if i.legacy_severity == "blocking"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.legacy_severity == "warning"]

    @property
    def info(self) -> list[Issue]:
        return [i for i in self.issues if i.legacy_severity == "info"]

    @property
    def reviews(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "REVIEW"]

    @property
    def approved(self) -> bool:
        return not self.blocking and not self.errors


# ---------------------------------------------------------------- structure


def check_raw_header_duplicates(header: list[str], label: str, result: AuditResult) -> None:
    """Duplicate headers are renamed by pandas, so inspect the raw line."""
    counts = Counter(header)
    for name, n in counts.items():
        if n > 1:
            result.add(
                "blocking",
                "DUPLICATE_COLUMNS",
                f"{label} has duplicate column '{name}' ({n} times).",
                "Rename columns so each appears exactly once.",
            )


def check_required_columns(
    md: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> list[str]:
    """Check unconditional and analysis-declared columns."""
    required = [
        c for c in REQUIRED_FIELDS if c not in CONDITIONAL_PROVENANCE_FIELDS
    ]
    for name in config.design_variables:
        if name not in required:
            required.append(name)
    if config.design_type == "paired" and config.pairing_variable:
        if config.pairing_variable not in required:
            required.append(config.pairing_variable)

    missing = [c for c in required if c not in md.columns]
    if missing:
        result.add(
            "blocking",
            "MISSING_COLUMNS",
            "Required column(s) missing: " + ", ".join(missing) + ".",
            "Add these columns to the metadata table, or remove them from "
            "design_variables/pairing_variable.",
        )
    return missing


def check_input_provenance(
    md: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> None:
    """META-INPUT-001: conditional requirement for provenance fields."""
    missing: list[str] = []
    for field in CONDITIONAL_PROVENANCE_FIELDS:
        if field not in md.columns:
            missing.append(field)
            continue
        values = md[field].astype(str).str.strip()
        if values.map(_is_missing_value).any():
            missing.append(field)
    if not missing:
        return

    shown = ", ".join(missing)
    if config.input_data_type == "fastq":
        result.add(
            "blocking",
            "META-INPUT-001",
            (
                f"Missing value(s) for {shown}; these fields are required for "
                "FASTQ input."
            ),
            "Supply genome, library_layout and strandedness before FASTQ processing.",
            status="MISSING",
            affected="provenance fields",
            observed=f"Missing: {shown}",
            expected="genome, library_layout and strandedness are supplied for FASTQ input",
        )
        return

    result.add(
        "info",
        "META-INPUT-001",
        (
            f"Missing value(s) for {shown}; input_data_type is "
            f"'{config.input_data_type}', so these fields are provenance-only "
            "for this analysis."
        ),
        (
            "Record these values if available. They are not required for a "
            "count-matrix differential-expression run."
        ),
        status="MISSING",
        affected="provenance fields",
        observed=f"Missing: {shown}",
        expected="provenance fields are present or confirmed not applicable",
    )


def check_rows(
    md: pd.DataFrame, result: AuditResult, skip_fields: frozenset[str] = frozenset()
) -> None:
    """Validate every row against the pydantic contract, aggregated by cause."""
    counts: Counter[tuple[str, str]] = Counter()
    first_line: dict[tuple[str, str], int] = {}
    example_value: dict[tuple[str, str], str] = {}

    for idx, row in md.iterrows():
        try:
            SampleRecord(**row.to_dict())
        except ValidationError as exc:
            for err in exc.errors():
                loc = ".".join(str(part) for part in err["loc"]) or "row"
                if loc in skip_fields:
                    continue
                value = row.get(loc, "")
                # META-INPUT-001 and META-NA-001 own missing/placeholder
                # provenance values; keep INVALID_ROW for non-missing bad values.
                if loc in CONDITIONAL_PROVENANCE_FIELDS and _is_missing_value(value):
                    continue
                key = (loc, err["msg"])
                counts[key] += 1
                first_line.setdefault(key, int(idx) + 2)  # header is line 1
                example_value.setdefault(key, value)

    for (loc, msg), n in counts.items():
        value = example_value[(loc, msg)]
        result.add(
            "blocking",
            "INVALID_ROW",
            f"'{loc}' invalid in {n} row(s), first at line {first_line[(loc, msg)]}: {msg}.",
            f"Current value: {value!r}. {_field_hint(loc)}",
        )


def _field_hint(field_name: str) -> str:
    hints = {
        "library_layout": "Allowed values: single, paired.",
        "strandedness": "Allowed values: forward, reverse, unstranded, unknown.",
        "sample_id": "Sample IDs must be unique and match the count-matrix columns exactly.",
        "condition": "Condition groups define the comparison; blanks and typos split groups.",
        "biological_replicate_id": "Identifies the independent biological unit.",
        "organism": "Use a standard name such as human or mouse.",
        "genome": "Genome or annotation build, for example GRCh38 or GRCm39.",
    }
    return hints.get(
        field_name, "Unknown values must be confirmed with the user, never invented."
    )


def check_duplicate_sample_ids(md: pd.DataFrame, result: AuditResult) -> None:
    if "sample_id" not in md.columns:
        return
    ids = md["sample_id"].astype(str)
    counts = ids.value_counts()
    for sample_id, n in counts[counts > 1].items():
        result.add(
            "blocking",
            "DUPLICATE_SAMPLE_ID",
            f"sample_id '{sample_id}' appears {n} times.",
            "Each sample must appear exactly once.",
        )


def check_whitespace(md: pd.DataFrame, result: AuditResult) -> None:
    for column in md.columns:
        series = md[column].astype(str)
        bad = series != series.str.strip()
        n = int(bad.sum())
        if n:
            severity = "blocking" if column in BLOCKING_WHITESPACE_FIELDS else "warning"
            result.add(
                severity,
                "WHITESPACE",
                f"Column '{column}' has {n} value(s) with leading/trailing whitespace.",
                "Remove the extra spaces; sample IDs must match the count matrix exactly.",
            )


def check_placeholders(
    md: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> None:
    """META-NA-001: placeholders are judged by field role."""
    critical = {"sample_id", *config.design_variables}
    if config.pairing_variable:
        critical.add(config.pairing_variable)

    condition = (
        md["condition"].astype(str).str.strip()
        if "condition" in md.columns
        else None
    )

    for column in md.columns:
        raw_values = md[column].astype(str).str.strip()
        values = raw_values.str.casefold()
        hits = values.isin(PLACEHOLDER_VALUES) | (raw_values == "")
        if not hits.any():
            continue

        n_hits = int(hits.sum())
        examples = sorted(
            {"<blank>" if value == "" else value for value in raw_values[hits]}
        )[:3]
        severity = "blocking" if column in critical else "info"
        result.add(
            severity,
            "META-NA-001",
            (
                f"Column '{column}' contains missing/placeholder value(s) "
                f"{examples} in {n_hits} row(s)."
            ),
            (
                "Replace the placeholder or blank with the real value. "
                "Never infer a missing value."
            ),
            status="MISSING",
            affected=column,
            observed=f"{n_hits} missing/placeholder value(s): {examples}",
            expected="a real value, never a blank or NA/none/null",
        )

        if condition is None:
            continue
        hit_condition = condition[hits]
        valid = hit_condition[
            (hit_condition.str.strip() != "")
            & ~hit_condition.str.casefold().isin(PLACEHOLDER_VALUES)
        ]
        groups = sorted(set(valid))
        if len(groups) == 1 and len(valid) >= 2:
            result.add(
                "info",
                "META-NA-001",
                (
                    f"Missing/placeholder values in column '{column}' are "
                    f"concentrated in condition '{groups[0]}' ({len(valid)} row(s))."
                ),
                (
                    "Investigate whether missingness is condition-specific "
                    "before comparing groups."
                ),
                status="POTENTIAL",
                affected=column,
                observed=(
                    f"{len(valid)} of {n_hits} missing/placeholder row(s) belong "
                    f"to condition '{groups[0]}'."
                ),
                expected="missingness is not concentrated in one condition group",
            )


def check_near_duplicate_levels(md: pd.DataFrame, result: AuditResult) -> None:
    """Catch 'Control' vs 'control', which R reads as two separate groups."""
    for column in LEVEL_COLUMNS:
        if column not in md.columns:
            continue
        raw = md[column].astype(str).str.strip()
        values = [v for v in pd.unique(raw) if v]
        if not values:
            continue
        groups: dict[str, list[str]] = {}
        for value in values:
            key = " ".join(value.split()).casefold()
            groups.setdefault(key, []).append(value)
        for variants in groups.values():
            if len(variants) > 1:
                shown = sorted(variants)
                result.add(
                    "blocking",
                    "NEAR_DUPLICATE_LEVELS",
                    f"Column '{column}' has near-duplicate levels {shown}.",
                    "These differ only by case or spacing; R treats them as separate groups. Use one exact spelling.",
                )


# ------------------------------------------------------------------- fields


def check_recommended(md: pd.DataFrame, result: AuditResult) -> None:
    # META-NA-001 already owns missing values per column. Do not report the
    # same column twice when the recommended-field check runs afterwards.
    reported_by_placeholder_rule = {
        issue.affected
        for issue in result.issues
        if issue.code == "META-NA-001"
    }
    for column in RECOMMENDED_FIELDS:
        if column not in md.columns:
            result.add(
                "warning",
                "RECOMMENDED_MISSING",
                f"Recommended column '{column}' is missing.",
                "Add it if the information exists. Batch and subject/donor affect the design.",
            )
            continue
        values = md[column].astype(str)
        empty = int((values.str.strip() == "").sum())
        if empty and column not in reported_by_placeholder_rule:
            result.add(
                "warning",
                "RECOMMENDED_EMPTY",
                f"Recommended column '{column}' is empty for {empty} sample(s).",
                "Fill it in if known; leaving it blank is safer than guessing.",
            )


def check_organism(md: pd.DataFrame, result: AuditResult) -> None:
    if "organism" not in md.columns:
        return
    values = {v.strip().lower() for v in md["organism"].astype(str) if v.strip()}
    unsupported = sorted(values - SUPPORTED_ORGANISMS)
    if unsupported:
        result.add(
            "warning",
            "ORGANISM_SUPPORT",
            f"Organism(s) outside v0.1 support: {unsupported}.",
            "v0.1 supports human and mouse; other organisms need annotation setup.",
        )


def check_strandedness(md: pd.DataFrame, result: AuditResult) -> None:
    if "strandedness" not in md.columns:
        return
    values = md["strandedness"].astype(str).str.strip()
    n_unknown = int((values == "unknown").sum())
    if n_unknown:
        result.add(
            "warning",
            "STRANDEDNESS_UNKNOWN",
            f"Strandedness is 'unknown' for {n_unknown} sample(s).",
            "Acceptable for count-matrix input; resolve it before FASTQ alignment.",
        )
    n_blank = int((values == "").sum())
    if n_blank:
        result.add(
            "warning",
            "STRANDEDNESS_UNKNOWN",
            f"Strandedness is blank for {n_blank} sample(s).",
            "Acceptable for count-matrix input; resolve it before FASTQ alignment.",
        )


def check_subject_sex_consistency(
    md: pd.DataFrame, result: AuditResult
) -> bool:
    """META-SEX-001: one subject must have one sex value across its rows.

    Only subject_id and sex are read. Blanks and placeholders (including
    "unknown") are ignored. Returns True when the check ran; when it cannot
    run it records NOT_PERFORMED itself and returns False.
    """
    if "subject_id" not in md.columns:
        result.not_performed(
            "META-SEX-001",
            "Skipped because the subject_id column is missing.",
            affected="subject_id",
        )
        return False
    if "sex" not in md.columns:
        result.not_performed(
            "META-SEX-001",
            "Skipped because the sex column is missing.",
            affected="sex",
        )
        return False

    subjects = md["subject_id"].astype(str).str.strip()
    sexes = md["sex"].astype(str).str.strip()
    subject_valid = (
        (subjects != "")
        & ~subjects.str.casefold().isin(PLACEHOLDER_VALUES)
        & (subjects.str.casefold() != "unknown")
    )
    sex_valid = (
        (sexes != "")
        & ~sexes.str.casefold().isin(PLACEHOLDER_VALUES)
        & (sexes.str.casefold() != "unknown")
    )

    if not sex_valid.any():
        result.not_performed(
            "META-SEX-001",
            "Skipped because no usable sex value was found.",
            affected="sex",
        )
        return False

    valid = subject_valid & sex_valid
    if not valid.any():
        result.not_performed(
            "META-SEX-001",
            (
                "Skipped because no row has both a usable subject_id and a "
                "usable sex value."
            ),
            affected="subject_id",
        )
        return False

    table = pd.DataFrame(
        {
            "subject_id": subjects[valid],
            "sex": sexes[valid],
            "sex_key": sexes[valid].str.casefold(),
        }
    )
    group_sizes = table.groupby("subject_id", sort=True).size()
    if not (group_sizes > 1).any():
        result.not_performed(
            "META-SEX-001",
            (
                "Skipped because no subject_id has more than one usable "
                "sex row."
            ),
            affected="subject_id",
        )
        return False

    conflicts: dict[str, list[str]] = {}
    for subject, rows in table.groupby("subject_id", sort=True):
        distinct: dict[str, str] = {}
        for value, key in zip(rows["sex"], rows["sex_key"]):
            distinct.setdefault(key, value)
        if len(distinct) > 1:
            conflicts[subject] = [distinct[key] for key in sorted(distinct)]

    if conflicts:
        examples = "; ".join(
            f"'{subject}' -> {values}"
            for subject, values in list(conflicts.items())[:5]
        )
        result.add(
            "warning",
            "SUBJECT_SEX_CONFLICT",
            (
                f"{len(conflicts)} subject_id value(s) have conflicting sex "
                f"values; first 5: {examples}."
            ),
            (
                "Confirm the correct sex for the affected subject(s) with "
                "the data provider; do not edit values automatically."
            ),
            affected="subject_id",
        )
    return True


# ------------------------------------------------------------------- design


def check_condition(md: pd.DataFrame, result: AuditResult) -> None:
    if "condition" not in md.columns:
        return
    cond = md["condition"].astype(str).str.strip()
    levels = [v for v in pd.unique(cond) if v]
    if len(levels) < 2:
        result.add(
            "blocking",
            "CONDITION_LEVELS",
            f"Condition has {len(levels)} non-empty level(s): {levels}.",
            "At least two condition levels are needed for a comparison.",
        )
        return
    if len(levels) > 2:
        result.add(
            "info",
            "CONDITION_LEVELS",
            f"Condition has {len(levels)} levels: {levels}.",
            "Define the contrasts and the reference level in the question card.",
        )
    sizes = cond[cond.isin(levels)].value_counts()
    smallest = int(sizes.min())
    if smallest < 2:
        result.add(
            "blocking",
            "GROUP_SIZE",
            f"Smallest condition group has {smallest} sample(s).",
            "At least 2 biological replicates per group are required.",
        )
    elif smallest < 3:
        result.add(
            "warning",
            "GROUP_SIZE",
            f"Smallest condition group has {smallest} samples; power is low.",
            "3 or more biological replicates per group is recommended.",
        )


def check_replicates(md: pd.DataFrame, result: AuditResult) -> None:
    if "biological_replicate_id" not in md.columns or "condition" not in md.columns:
        return
    rep = md["biological_replicate_id"].astype(str).str.strip()
    cond = md["condition"].astype(str).str.strip()
    for level in pd.unique(cond):
        if not level:
            continue
        distinct = rep[(cond == level) & (rep != "")].nunique()
        if distinct < 2:
            result.add(
                "blocking",
                "REPLICATES",
                f"Condition '{level}' has {distinct} distinct biological_replicate_id value(s).",
                "Biological replicates must be independent; technical replicates do not substitute for them.",
            )


def _valid_values(series: pd.Series) -> pd.Series:
    """Drop blank and placeholder text; META-NA-001 owns those findings."""
    values = series.astype(str).str.strip()
    return values[
        (values != "") & ~values.str.casefold().isin(PLACEHOLDER_VALUES)
    ]


def _condition_levels(cond: pd.Series) -> list[str]:
    return sorted({value for value in cond.astype(str).str.strip() if value})


def _paired_completeness(
    md: pd.DataFrame, unit_column: str
) -> tuple[set[str], set[str], list[str]]:
    """Return (complete, incomplete, condition levels) for paired subjects."""
    if "condition" not in md.columns or unit_column not in md.columns:
        return set(), set(), []
    cond = md["condition"].astype(str).str.strip()
    units = md[unit_column].astype(str).str.strip()
    levels = _condition_levels(cond)
    if len(levels) < 2:
        return set(), set(), levels
    keep = (cond != "") & (units != "") & ~units.str.casefold().isin(
        PLACEHOLDER_VALUES
    )
    if not keep.any():
        return set(), set(), levels
    subject_levels = (
        pd.DataFrame({"subject": units[keep], "condition": cond[keep]})
        .drop_duplicates()
        .groupby("subject")["condition"]
        .agg(set)
    )
    required = set(levels)
    complete = {
        subject
        for subject, observed in subject_levels.items()
        if required <= observed
    }
    all_subjects = set(subject_levels.index)
    return complete, all_subjects - complete, levels


def check_design_replicates(
    md: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> int:
    """DESIGN-REP-001/002/003: independent units per condition group."""
    if "condition" not in md.columns:
        return 0
    unit_column = config.pairing_variable or "biological_replicate_id"
    if unit_column not in md.columns:
        return 0

    cond = md["condition"].astype(str).str.strip()
    units = md[unit_column].astype(str).str.strip()
    complete_pairs: set[str] | None = None
    if config.design_type == "paired":
        complete_pairs, _, levels = _paired_completeness(md, unit_column)
        if len(levels) < 2:
            return 0
    evaluated = 0
    for level in pd.unique(cond):
        if not level:
            continue
        evaluated += 1
        if complete_pairs is not None:
            n_units = len(complete_pairs)
            source = (
                f"complete pairs in '{unit_column}'"
            )
        else:
            in_group = cond == level
            values = _valid_values(units[in_group])
            n_units = int(values.nunique())
            source = (
                f"subjects in '{unit_column}'"
                if config.pairing_variable
                else "biological replicates"
            )
        if n_units <= 1:
            result.add(
                "blocking",
                "DESIGN-REP-001",
                (
                    f"Condition '{level}' has {n_units} independent unit(s) "
                    f"based on {source}."
                ),
                (
                    "At least 2 independent units are required for a comparison; "
                    "3 or more are recommended. Technical replicates do not count."
                ),
                status="CONFIRMED",
                affected=level,
                observed=f"{n_units} independent unit(s) in condition '{level}'",
                expected="at least 3 independent units per condition group",
            )
        elif n_units == 2:
            result.add(
                "warning",
                "DESIGN-REP-002",
                (
                    f"Condition '{level}' has 2 independent units based on "
                    f"{source}; power is low."
                ),
                "Add another independent unit if the experiment allows it.",
                status="POTENTIAL",
                affected=level,
                observed=f"2 independent units in condition '{level}'",
                expected="at least 3 independent units per condition group",
            )
        else:
            result.add(
                "info",
                "DESIGN-REP-003",
                (
                    f"Condition '{level}' has {n_units} independent units "
                    f"based on {source}."
                ),
                "",
                status="CONFIRMED",
                affected=level,
                observed=f"{n_units} independent units in condition '{level}'",
                expected="at least 3 independent units per condition group",
            )
    return evaluated


def check_design_subject_reuse(
    md: pd.DataFrame, result: AuditResult
) -> int:
    """DESIGN-REP-004: one subject may appear only once within a condition.

    Reuse is counted from subject_id and condition values only; sample names
    are never parsed. Returns the number of conditions evaluated. A return of
    0 means the check could not run and a NOT_PERFORMED result was recorded.
    """
    if "subject_id" not in md.columns:
        result.not_performed(
            "DESIGN-REP-004",
            "Skipped because the subject_id column is missing.",
            affected="subject_id",
        )
        return 0
    if "condition" not in md.columns:
        result.not_performed(
            "DESIGN-REP-004",
            "Skipped because the condition column is missing.",
            affected="subject_id",
        )
        return 0

    subjects = md["subject_id"].astype(str).str.strip()
    conditions = md["condition"].astype(str).str.strip()
    subject_valid = (subjects != "") & ~subjects.str.casefold().isin(
        PLACEHOLDER_VALUES
    )
    condition_valid = (conditions != "") & ~conditions.str.casefold().isin(
        PLACEHOLDER_VALUES
    )
    if not subject_valid.any():
        result.not_performed(
            "DESIGN-REP-004",
            "Skipped because subject_id is missing or blank in every metadata row.",
            affected="subject_id",
        )
        return 0
    if not condition_valid.any():
        result.not_performed(
            "DESIGN-REP-004",
            "Skipped because no non-empty condition value was found.",
            affected="subject_id",
        )
        return 0
    valid = subject_valid & condition_valid
    if not valid.any():
        result.not_performed(
            "DESIGN-REP-004",
            (
                "Skipped because no row has both a usable subject_id and a "
                "usable condition."
            ),
            affected="subject_id",
        )
        return 0

    table = pd.DataFrame(
        {"condition": conditions[valid], "subject_id": subjects[valid]}
    )
    per_group = table.groupby(["condition", "subject_id"], sort=True).size()
    repeated = per_group[per_group > 1]

    sample_counts = table.groupby("condition", sort=True).size()
    subject_counts = (
        table.groupby("condition", sort=True)["subject_id"].nunique()
    )
    per_condition = "; ".join(
        f"'{condition}' {int(sample_counts[condition])} sample(s) / "
        f"{int(subject_counts[condition])} unique subject(s)"
        for condition in sample_counts.index
    )

    if repeated.empty:
        return len(sample_counts)

    groups = [
        f"condition '{condition}' / subject '{subject}' ({int(n)} rows)"
        for (condition, subject), n in repeated.items()
    ]
    message = (
        f"{len(repeated)} subject-condition group(s) contain the same "
        "subject_id in more than one sample row: "
        + "; ".join(groups[:5])
    )
    if len(groups) > 5:
        message += f"; and {len(groups) - 5} more"
    message += f". Per condition: {per_condition}."

    result.add(
        "warning",
        "DESIGN-REP-004",
        message,
        (
            "Confirm whether these rows are technical replicates or a "
            "metadata error. Reused subjects within one condition are not "
            "independent biological units; do not remove rows automatically."
        ),
        status="CONFIRMED",
        affected="subject_id",
        observed=(
            f"{len(repeated)} affected subject-condition group(s); "
            f"per condition: {per_condition}"
        ),
        expected="each subject_id appears in at most one sample row per condition",
    )
    return len(sample_counts)


def check_pairing_declaration(
    md: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> None:
    """DESIGN-PAIR-002: pairing_variable only makes sense for paired designs."""
    if config.design_type == "unpaired" and config.pairing_variable:
        result.add(
            "info",
            "DESIGN-PAIR-002",
            (
                f"design_type is 'unpaired', but pairing_variable "
                f"'{config.pairing_variable}' is set."
            ),
            (
                "Set design_type to 'paired' if the subject column defines "
                "paired samples, or remove pairing_variable. The validator did "
                "not change the design."
            ),
            status="POTENTIAL",
            affected="analysis configuration",
            observed=(
                f"design_type=unpaired with pairing_variable="
                f"{config.pairing_variable}"
            ),
            expected="pairing_variable is set only for a paired design",
        )


def check_design_pairs(
    md: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> int:
    """DESIGN-PAIR-001: complete pairs across the contrast condition levels.

    Complete means the subject has every observed condition level. No subject
    is removed and the design is never converted to unpaired.
    """
    if config.design_type != "paired" or not config.pairing_variable:
        return 0
    if "condition" not in md.columns or config.pairing_variable not in md.columns:
        return 0
    complete, incomplete, levels = _paired_completeness(
        md, config.pairing_variable
    )
    if len(levels) < 2:
        return 0

    n_complete = len(complete)
    if incomplete:
        examples = sorted(incomplete)[:5]
        result.add(
            "info",
            "DESIGN-PAIR-001",
            (
                f"{len(incomplete)} paired subject(s) are incomplete across "
                f"condition levels {levels}; examples (sorted): {examples}."
            ),
            (
                "Do not remove subjects or convert the design to unpaired. "
                "Confirm whether the missing sample exists or whether the "
                "metadata is wrong."
            ),
            status="CONFIRMED",
            affected=config.pairing_variable,
            observed=(
                f"{len(incomplete)} incomplete subject(s): {examples}"
            ),
            expected="every paired subject has all contrast condition levels",
        )

    if n_complete <= 1:
        result.add(
            "blocking",
            "DESIGN-PAIR-001",
            (
                f"Only {n_complete} complete pair(s) found for design_type "
                f"'paired' across condition levels {levels}."
            ),
            (
                "At least 2 complete pairs are required; 3 or more are "
                "recommended. Do not remove subjects or convert to unpaired."
            ),
            status="CONFIRMED",
            affected=config.pairing_variable,
            observed=f"{n_complete} complete pair(s)",
            expected="at least 2 complete pairs, preferably 3 or more",
        )
    elif n_complete == 2:
        result.add(
            "warning",
            "DESIGN-PAIR-001",
            (
                "2 complete pairs found for design_type 'paired'; power is low."
            ),
            "Add more complete pairs if the experiment allows it.",
            status="POTENTIAL",
            affected=config.pairing_variable,
            observed="2 complete pairs",
            expected="at least 3 complete pairs is recommended",
        )
    return len(levels)



def check_batch(md: pd.DataFrame, result: AuditResult) -> None:
    if "batch" not in md.columns or "condition" not in md.columns:
        return
    batch = md["batch"].astype(str).str.strip()
    if (batch == "").all():
        result.not_performed(
            "A2-013",
            "batch is blank in every row",
            affected="batch",
        )
        return
    cond = md["condition"].astype(str).str.strip()
    mask = (batch != "") & (cond != "")
    if not mask.any():
        return
    table = pd.crosstab(batch[mask], cond[mask])
    if table.shape[0] < 2:
        return
    single_condition_batches = [
        name for name in table.index if int((table.loc[name] > 0).sum()) == 1
    ]
    if len(single_condition_batches) == table.shape[0]:
        result.add(
            "blocking",
            "BATCH_CONFOUNDING",
            "Condition is perfectly confounded with batch: every batch contains only one condition.",
            "No statistical model can separate batch from condition. Re-design the experiment or remove the affected comparison.",
        )
    elif single_condition_batches:
        result.add(
            "warning",
            "BATCH_CONFOUNDING",
            f"Batch(es) {single_condition_batches} contain only one condition.",
            "Include batch in the design if estimable; run the rank check before analysis.",
        )
    else:
        result.add(
            "info",
            "BATCH_DESIGN",
            "Condition is crossed with batch: both conditions appear in every batch.",
            "A model such as ~ batch + condition is estimable; confirm with the rank check.",
        )


# ------------------------------------------------------------------- counts


def matrix_sample_ids(counts: pd.DataFrame) -> list[str]:
    """Sample columns only: known annotations are not samples."""
    return [
        column
        for column in counts.columns
        if column != "gene_id"
        and str(column).strip().lower() not in ANNOTATION_COLUMNS
    ]


def check_gene_column(counts: pd.DataFrame, result: AuditResult) -> None:
    if "gene_id" not in counts.columns:
        result.add(
            "blocking",
            "GENE_COLUMN",
            "Count matrix must have a 'gene_id' column.",
            "Export genes as rows with a 'gene_id' header.",
        )


TRANSPOSED_OVERLAP_THRESHOLD = 0.5


def check_transposed_matrix(
    md: pd.DataFrame, counts: pd.DataFrame, result: AuditResult
) -> bool:
    """Detect a count matrix with samples as rows and genes as columns.

    A real genes-by-samples matrix has a gene_id column. When that column is
    absent, a first column made mostly of metadata sample IDs means the table
    was transposed. Returns True when the issue was emitted.
    """
    if "gene_id" in counts.columns:
        return False
    if "sample_id" not in md.columns or len(counts.columns) == 0:
        return False

    first_column = counts.iloc[:, 0].astype(str).str.strip()
    first_column = first_column[first_column != ""]
    if first_column.empty:
        return False

    metadata_ids = set(md["sample_id"].astype(str).str.strip())
    values = set(first_column)
    matched = values & metadata_ids
    ratio = len(matched) / len(values)
    if len(matched) >= 2 and ratio >= TRANSPOSED_OVERLAP_THRESHOLD:
        result.add(
            "blocking",
            "TRANSPOSED_MATRIX",
            (
                "Count matrix has no 'gene_id' column, and its first column "
                f"matches {len(matched)} of {len(values)} metadata sample IDs. "
                "It looks transposed (samples as rows)."
            ),
            "Transpose the matrix so genes are rows and samples are columns, "
            "then add a 'gene_id' column.",
        )
        return True
    return False


def check_id_matching(md: pd.DataFrame, counts: pd.DataFrame, result: AuditResult) -> None:
    if "sample_id" not in md.columns:
        return
    # Without gene_id the table is not a genes-by-samples matrix yet; the
    # transposed/GENE_COLUMN issue explains why. Do not cascade ID errors.
    if "gene_id" not in counts.columns:
        return
    md_ids = set(md["sample_id"].astype(str))
    matrix_ids = set(matrix_sample_ids(counts))

    _report_mismatches(
        sorted(md_ids - matrix_ids),
        "SAMPLE_MISSING_IN_MATRIX",
        "metadata IDs missing from the matrix",
        "Sample '{sample_id}' is in the metadata but not in the count-matrix columns.",
        "Check spelling, case, and whitespace against the matrix header.",
        matrix_ids,
        result,
    )
    _report_mismatches(
        sorted(matrix_ids - md_ids),
        "SAMPLE_MISSING_IN_METADATA",
        "matrix columns missing from metadata",
        "Count-matrix column '{sample_id}' has no matching metadata row.",
        "Add this sample to the metadata or remove the column.",
        md_ids,
        result,
    )


def _report_mismatches(
    ids: list[str],
    code: str,
    summary: str,
    message: str,
    suggestion: str,
    other_ids: set[str],
    result: AuditResult,
) -> None:
    """Individual issues up to five; beyond that, one aggregated issue."""
    if not ids:
        return
    if len(ids) > 5:
        examples = ", ".join(f"'{sample_id}'" for sample_id in ids[:5])
        result.add(
            "blocking",
            code,
            f"{len(ids)} IDs affected ({summary}); examples (sorted): {examples}.",
            suggestion,
        )
        return
    for sample_id in ids:
        hint = _id_hint(sample_id, other_ids)
        result.add(
            "blocking",
            code,
            message.format(sample_id=sample_id),
            hint or suggestion,
        )


def _id_hint(sample_id: str, other_ids: set[str]) -> str:
    for other in other_ids:
        if other.strip().lower() == sample_id.strip().lower():
            if other.strip() == sample_id.strip():
                return (
                    f"Whitespace difference: '{sample_id}' vs '{other}'. "
                    "Remove extra spaces everywhere."
                )
            return (
                f"Case-only difference: '{sample_id}' vs '{other}'. "
                "Use one exact spelling everywhere."
            )
    return ""


# --------------------------------------------------------- sample identity
IDENTITY_DIFF_PREVIEW = 5


def _identity_invalid(result: AuditResult, message: str, observed: str) -> None:
    result.add(
        "blocking",
        "IDENTITY_MANIFEST_INVALID",
        message,
        (
            "Supply a complete, unambiguous trusted identity manifest created "
            "from per-sample source values, then rerun the validator."
        ),
        affected="identity manifest",
        observed=observed,
    )


def _identity_value_key(value: str | None) -> list[Any]:
    """Exact value key: equal finite decimals match without rounding."""
    if value is None:
        return ["missing"]
    text = str(value)
    try:
        number = Decimal(text)
    except (InvalidOperation, ValueError):
        return ["text", text]
    if not number.is_finite():
        return ["text", text]
    sign, digits, exponent = number.as_tuple()
    digit_list = list(digits)
    while len(digit_list) > 1 and digit_list[-1] == 0:
        digit_list.pop()
        exponent += 1
    if not any(digit_list):
        return ["number", 0, "0", 0]
    return [
        "number",
        int(sign),
        "".join(str(digit) for digit in digit_list),
        int(exponent),
    ]


def _identity_fingerprint(gene_values: dict[str, str]) -> str:
    """Stable fingerprint of one sample's gene->value pairs, row-order free."""
    payload = [
        [gene_id, _identity_value_key(gene_values[gene_id])]
        for gene_id in sorted(gene_values)
    ]
    encoded = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _read_identity_manifest(
    manifest_path: Path, result: AuditResult
) -> tuple[list[str], list[list[str]]] | None:
    """Read and structurally validate the raw manifest TSV."""
    try:
        with Path(manifest_path).open(
            "r", encoding="utf-8-sig", newline=""
        ) as handle:
            rows = list(csv.reader(handle, delimiter="\t"))
    except (OSError, UnicodeError, csv.Error) as exc:
        reason = f"{type(exc).__name__}: {exc}"
        _identity_invalid(
            result,
            (
                f"Identity manifest '{manifest_path}' could not be read: "
                f"{reason}."
            ),
            reason,
        )
        return None

    if not rows:
        _identity_invalid(
            result,
            f"Identity manifest '{manifest_path}' is empty.",
            "empty manifest file",
        )
        return None

    header = rows[0]
    problems: list[str] = []
    if not header or header[0] != "gene_id":
        problems.append("header must start with 'gene_id'")
    if len(header) < 2:
        problems.append("header must include at least one sample column")
    blank_headers = [
        str(index + 1) for index, name in enumerate(header) if name.strip() == ""
    ]
    if blank_headers:
        problems.append(
            "blank header cell(s) at position(s) "
            + ", ".join(blank_headers[:IDENTITY_DIFF_PREVIEW])
        )
    duplicate_headers = sorted(
        name
        for name, count in Counter(header).items()
        if count > 1
    )
    if duplicate_headers:
        shown = ", ".join(repr(name) for name in duplicate_headers[:IDENTITY_DIFF_PREVIEW])
        problems.append(f"duplicate header(s): {shown}")
    if len(rows) < 2:
        problems.append("no gene rows")
    if len(header) >= 2 and len(rows) >= 2:
        for line_number, row in enumerate(rows[1:], start=2):
            if len(row) != len(header):
                problems.append(
                    f"row {line_number} has {len(row)} field(s), expected "
                    f"{len(header)}"
                )
                if len(problems) >= IDENTITY_DIFF_PREVIEW:
                    break
    if problems:
        summary = "; ".join(problems[:IDENTITY_DIFF_PREVIEW])
        _identity_invalid(
            result,
            f"Identity manifest '{manifest_path}' is malformed: {summary}.",
            summary,
        )
        return None

    data_rows = rows[1:]
    gene_ids = [row[0] for row in data_rows]
    blank_genes = [
        str(index + 2)
        for index, gene_id in enumerate(gene_ids)
        if gene_id.strip() == ""
    ]
    duplicate_genes = sorted(
        gene_id
        for gene_id, count in Counter(gene_ids).items()
        if count > 1
    )
    blank_cells: list[str] = []
    for row_index, row in enumerate(data_rows, start=2):
        for column_index in range(1, len(row)):
            if row[column_index].strip() == "":
                blank_cells.append(
                    f"row {row_index}, column '{header[column_index]}'"
                )
                if len(blank_cells) >= IDENTITY_DIFF_PREVIEW:
                    break
        if len(blank_cells) >= IDENTITY_DIFF_PREVIEW:
            break

    if blank_genes:
        problems.append(
            "blank gene_id at row(s) " + ", ".join(blank_genes[:IDENTITY_DIFF_PREVIEW])
        )
    if duplicate_genes:
        shown = ", ".join(
            repr(gene_id) for gene_id in duplicate_genes[:IDENTITY_DIFF_PREVIEW]
        )
        problems.append(f"duplicate gene_id row(s): {shown}")
    if blank_cells:
        problems.append(
            "blank value(s) at " + "; ".join(blank_cells[:IDENTITY_DIFF_PREVIEW])
        )
    if problems:
        summary = "; ".join(problems[:IDENTITY_DIFF_PREVIEW])
        _identity_invalid(
            result,
            f"Identity manifest '{manifest_path}' has invalid entries: {summary}.",
            summary,
        )
        return None
    return header, data_rows


def check_identity_manifest(
    counts: pd.DataFrame, manifest_path: Path, result: AuditResult
) -> None:
    """Compare trusted per-sample fingerprints by sample_id and gene_id."""
    if "gene_id" not in counts.columns:
        result.not_performed(
            "IDENTITY-001",
            (
                "Identity comparison skipped because the count matrix has no "
                "gene_id column."
            ),
            affected="count matrix",
        )
        return

    gene_ids = [str(value) for value in counts["gene_id"].tolist()]
    if not gene_ids or any(gene_id.strip() == "" for gene_id in gene_ids):
        result.not_performed(
            "IDENTITY-001",
            "Identity comparison skipped because the count matrix has blank gene_id values.",
            affected="count matrix",
        )
        return
    if len(set(gene_ids)) != len(gene_ids):
        result.not_performed(
            "IDENTITY-001",
            (
                "Identity comparison skipped because the count matrix has "
                "duplicate gene_id values."
            ),
            affected="count matrix",
        )
        return

    sample_ids = matrix_sample_ids(counts)
    if not sample_ids:
        result.not_performed(
            "IDENTITY-001",
            "Identity comparison skipped because the count matrix has no sample columns.",
            affected="count matrix",
        )
        return

    parsed = _read_identity_manifest(manifest_path, result)
    if parsed is None:
        return
    header, data_rows = parsed
    manifest_samples = header[1:]

    missing_samples = sorted(set(sample_ids) - set(manifest_samples))
    extra_samples = sorted(set(manifest_samples) - set(sample_ids))
    manifest_genes = [row[0] for row in data_rows]
    missing_genes = sorted(set(gene_ids) - set(manifest_genes))
    extra_genes = sorted(set(manifest_genes) - set(gene_ids))
    coverage_problems: list[str] = []
    if missing_samples:
        coverage_problems.append(
            "missing manifest sample column(s): "
            + ", ".join(missing_samples[:IDENTITY_DIFF_PREVIEW])
        )
    if extra_samples:
        coverage_problems.append(
            "manifest sample column(s) not in matrix: "
            + ", ".join(extra_samples[:IDENTITY_DIFF_PREVIEW])
        )
    if missing_genes:
        coverage_problems.append(
            "missing manifest gene row(s): "
            + ", ".join(missing_genes[:IDENTITY_DIFF_PREVIEW])
        )
    if extra_genes:
        coverage_problems.append(
            "manifest gene row(s) not in matrix: "
            + ", ".join(extra_genes[:IDENTITY_DIFF_PREVIEW])
        )
    if coverage_problems:
        summary = "; ".join(coverage_problems)
        _identity_invalid(
            result,
            (
                f"Identity manifest '{manifest_path}' does not cover the count "
                f"matrix exactly: {summary}."
            ),
            summary,
        )
        return

    manifest_values = {sample_id: {} for sample_id in manifest_samples}
    for row in data_rows:
        gene_id = row[0]
        for column_index, sample_id in enumerate(manifest_samples, start=1):
            manifest_values[sample_id][gene_id] = row[column_index]

    observed_values = {sample_id: {} for sample_id in sample_ids}
    for _, row in counts.iterrows():
        gene_id = str(row["gene_id"])
        for sample_id in sample_ids:
            observed_values[sample_id][gene_id] = str(row[sample_id])

    for sample_id in sorted(sample_ids):
        observed = observed_values[sample_id]
        expected = manifest_values[sample_id]
        observed_fp = _identity_fingerprint(observed)
        expected_fp = _identity_fingerprint(expected)
        if observed_fp == expected_fp:
            continue
        differing = [
            gene_id
            for gene_id in sorted(set(observed) | set(expected))
            if _identity_value_key(observed.get(gene_id))
            != _identity_value_key(expected.get(gene_id))
        ]
        shown = differing[:IDENTITY_DIFF_PREVIEW]
        preview = "; ".join(
            (
                f"gene '{gene_id}': observed '{observed.get(gene_id, '')}', "
                f"expected '{expected.get(gene_id, '')}'"
            )
            for gene_id in shown
        )
        more = (
            f"; and {len(differing) - len(shown)} more"
            if len(differing) > len(shown)
            else ""
        )
        message = (
            f"Sample '{sample_id}' identity fingerprint mismatch in count-matrix "
            f"column '{sample_id}': observed {observed_fp}, expected "
            f"{expected_fp} from the trusted manifest. "
            f"{len(differing)} gene value(s) differ (first "
            f"{len(shown)}: {preview}{more})."
        )
        result.add(
            "blocking",
            "SAMPLE_IDENTITY_MISMATCH",
            message,
            (
                "Do not rename or reorder columns to match the manifest. "
                "Restore the original sample header/value pairing from the "
                "trusted source record, confirm the delivery, and rerun the validator."
            ),
            affected=sample_id,
            observed=(
                f"fingerprint {observed_fp}; {len(differing)} differing gene "
                f"value(s): {preview}{more}"
            ),
            expected=f"fingerprint {expected_fp}",
        )


def _numeric_matrix(counts: pd.DataFrame) -> pd.DataFrame | None:
    """Return a fully numeric, finite sample matrix, or None if unusable."""
    sample_columns = matrix_sample_ids(counts)
    if not sample_columns:
        return None
    numeric = counts[sample_columns].apply(
        lambda series: pd.to_numeric(
            series.astype(str).str.strip(), errors="coerce"
        )
    )
    if numeric.isna().any().any():
        return None
    finite = numeric.map(math.isfinite)
    if not finite.all().all():
        return None
    return numeric


def check_counts_values(
    counts: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> None:
    """A2-017: numeric and finite values, regardless of declared type."""
    if "gene_id" not in counts.columns:
        return
    sample_columns = matrix_sample_ids(counts)
    if not sample_columns:
        result.add(
            "blocking",
            "MATRIX_EMPTY",
            "Count matrix has no sample columns.",
            "Check the file and its header.",
        )
        return

    non_numeric: list[str] = []
    non_finite: list[str] = []
    processed = is_processed_input(config)

    for column in sample_columns:
        series = counts[column].astype(str).str.strip()
        numeric = pd.to_numeric(series, errors="coerce")
        placeholder = (series == "") | series.str.casefold().isin(
            PLACEHOLDER_VALUES
        )
        # A literal NaN is a non-finite expression value, not an accepted
        # missing-value placeholder for processed input.
        nan_literal = series.str.casefold().eq("nan")
        if processed:
            invalid = numeric.isna() & ~placeholder
            if invalid.any():
                non_numeric.append(column)
                continue
            finite = numeric[~numeric.isna()].map(math.isfinite)
            if nan_literal.any() or not finite.all():
                non_finite.append(column)
        else:
            if numeric.isna().any():
                non_numeric.append(column)
                continue
            if not numeric.map(math.isfinite).all():
                non_finite.append(column)

    if non_numeric:
        result.add(
            "blocking",
            "NON_NUMERIC_COUNTS",
            f"Non-numeric values in column(s): {non_numeric}.",
            "Count-matrix values must be numbers.",
        )
    if non_finite:
        result.add(
            "blocking",
            "NON_FINITE_COUNTS",
            f"Infinite values in column(s): {non_finite}.",
            "Replace Inf/-Inf with the real measured value or a documented missing-value policy.",
        )


def check_integer_counts(
    counts: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> bool:
    """DATA-INT-001: raw counts must be integer-valued."""
    if config.input_data_type != "raw_counts":
        return False
    numeric = _numeric_matrix(counts)
    if numeric is None:
        return False
    non_integer = [
        column
        for column in numeric.columns
        if not (numeric[column] % 1 == 0).all()
    ]
    if non_integer:
        result.add(
            "blocking",
            "NON_INTEGER_COUNTS",
            f"Non-integer values in column(s): {non_integer}.",
            "Raw counts must be integer-valued; declare processed input instead if the matrix is normalized.",
            status="CONFIRMED",
            affected="count matrix",
            observed=f"non-integer values in {non_integer}",
            expected="integer-valued raw_counts",
        )
    return True


def check_raw_counts(
    counts: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> bool:
    """DATA-RAW-001: raw/estimated counts must be non-negative."""
    if config.input_data_type not in COUNT_LIKE_INPUT_TYPES:
        return False
    numeric = _numeric_matrix(counts)
    if numeric is None:
        return False
    negative = [
        column for column in numeric.columns if (numeric[column] < 0).any()
    ]
    if negative:
        result.add(
            "blocking",
            "NEGATIVE_COUNTS",
            f"Negative counts in column(s): {negative}.",
            "Count-like input cannot be negative. Negative values are allowed only for processed/log input.",
            status="CONFIRMED",
            affected="count matrix",
            observed=f"negative values in {negative}",
            expected="non-negative raw_counts or estimated_counts",
        )
    return True


def check_library_sizes(
    counts: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> bool:
    """DATA-LIBSIZE-001: every count-like sample has a positive total."""
    if config.input_data_type not in COUNT_LIKE_INPUT_TYPES:
        return False
    numeric = _numeric_matrix(counts)
    if numeric is None:
        return False
    totals = numeric.sum(axis=0)
    empty = [column for column in numeric.columns if totals[column] <= 0]
    if empty:
        result.add(
            "blocking",
            "LIBRARY_SIZE",
            f"Sample(s) with non-positive library size: {empty}.",
            "Check whether these samples failed sequencing or were zero-filled; do not substitute values.",
            status="CONFIRMED",
            affected="count matrix",
            observed=f"non-positive library size in {empty}",
            expected="positive total count for every sample",
        )
    return True


def check_size_factors(
    counts: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> bool:
    """DATA-SIZEFACTOR-001: median-of-ratios needs all-positive genes."""
    if config.input_data_type not in COUNT_LIKE_INPUT_TYPES:
        return False
    numeric = _numeric_matrix(counts)
    if numeric is None:
        return False
    if not (numeric > 0).all(axis=1).any():
        result.add(
            "warning",
            "SIZE_FACTOR_ESTIMABILITY",
            (
                "No gene has positive counts in every sample; median-of-ratios "
                "size factors cannot be estimated."
            ),
            "Review the count matrix. This is a structural limitation, not proof that the experiment is invalid.",
            status="POTENTIAL",
            affected="count matrix",
            observed="no all-positive gene across samples",
            expected="at least one gene with positive counts in every sample",
        )
    return True


def check_missing_expression(
    counts: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> bool:
    """DATA-MISS-001: missing expression cells are REVIEW for processed input."""
    if not is_processed_input(config):
        return False
    sample_columns = matrix_sample_ids(counts)
    if not sample_columns:
        return False
    total = 0
    examples: list[str] = []
    for column in sample_columns:
        series = counts[column].astype(str).str.strip()
        missing = (series == "") | series.str.casefold().isin(PLACEHOLDER_VALUES)
        # Literal NaN is reported by A2-017 as a non-finite value.
        missing = missing & ~series.str.casefold().eq("nan")
        n = int(missing.sum())
        if n:
            total += n
            examples.append(f"{column}: {n}")
    if total:
        result.add(
            "info",
            "MISSING_EXPRESSION",
            (
                f"{total} missing expression cell(s) across "
                f"{len(examples)} sample column(s): {examples[:5]}."
            ),
            (
                "Confirm these values are expected for the processed matrix. "
                "Do not fill them silently; the analysis must define a "
                "missing-value policy."
            ),
            status="MISSING",
            affected="count matrix",
            observed=f"{total} missing cell(s): {examples[:5]}",
            expected="missing expression values are explained or absent",
        )
    return True


def check_processed_distribution(
    counts: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> bool:
    """DATA-DIST-001: per-sample medians vs the median of sample medians."""
    numeric = _numeric_matrix(counts)
    if numeric is None:
        return False
    medians = numeric.median(axis=0)
    center = medians.median()
    mad = (medians - center).abs().median()
    if mad > 0:
        outliers = medians[
            ((medians - center).abs() / mad) > config.outlier_mad
        ]
    else:
        outliers = medians[medians != center]
    outliers = sorted(str(column) for column in outliers.index)
    if outliers:
        examples = outliers[:5]
        result.add(
            "info",
            "DATA-DIST-001",
            (
                f"{len(outliers)} sample median(s) are more than "
                f"{config.outlier_mad:g} MADs from the median of sample "
                f"medians: {examples}."
            ),
            (
                "Inspect these samples. Do not remove them automatically; "
                "confirm the processing and sample identity first."
            ),
            status="POTENTIAL",
            affected="count matrix",
            observed=f"{len(outliers)} outlier sample(s): {examples}",
            expected=(
                f"sample medians within {config.outlier_mad:g} MADs of the "
                "median of sample medians"
            ),
        )
    return True


def check_processing_description(
    result: AuditResult, config: AuditConfig
) -> bool:
    """PROCESSING-001: processed input must document its processing."""
    if not is_processed_input(config):
        return False
    text = (config.processing_description or "").strip()
    if not text:
        result.add(
            "blocking",
            "PROCESSING-001",
            (
                f"Processed input is declared ({config.analysis_type} / "
                f"{config.input_data_type}), but processing_description is missing."
            ),
            (
                "Describe the normalization and transformation (for example "
                "log2(TPM+1), VST, or limma-voom input) before analysis."
            ),
            status="MISSING",
            affected="analysis configuration",
            observed="processing_description is absent",
            expected="free-text processing description for processed input",
        )
        return True
    result.add(
        "info",
        "PROCESSING-001",
        f"Processing description provided: {text}",
        (
            "Confirm this description matches the matrix scale and "
            "transformation. Processed input is never auto-approved."
        ),
        status="UNVERIFIED",
        affected="analysis configuration",
        observed=text,
        expected="the description matches the observed processed values",
    )
    return True



def check_data_input(
    counts: pd.DataFrame, result: AuditResult, config: AuditConfig
) -> bool:
    """DATA-INPUT-001: declared input type versus observed values.

    Returns True when the comparison could be made, False when the matrix has
    no usable numeric sample columns for a comparison.
    """
    if config.input_data_type == "fastq":
        return False
    if "gene_id" not in counts.columns:
        return False
    sample_columns = matrix_sample_ids(counts)
    if not sample_columns:
        return False

    numeric = counts[sample_columns].apply(
        lambda series: pd.to_numeric(series, errors="coerce")
    )
    if numeric.isna().any().any():
        return False

    all_integer = bool((numeric % 1 == 0).all().all())
    input_type = config.input_data_type
    analysis = config.analysis_type

    if analysis == "limma_processed" and input_type in COUNT_LIKE_INPUT_TYPES:
        result.add(
            "blocking",
            "DATA-INPUT-001",
            (
                f"analysis_type is limma_processed, but input_data_type is "
                f"{input_type}; limma_processed expects processed expression."
            ),
            (
                "Use limma_voom for raw/estimated counts or declare the "
                "processed data type actually supplied."
            ),
            status="CONFLICTING",
            affected="count matrix",
            observed=f"{input_type} declared with limma_processed",
            expected="processed expression for limma_processed",
        )
        return True

    if input_type == "raw_counts":
        # The integer contract is owned by DATA-INT-001. Here we only record
        # the epistemic caveat that integers do not prove raw counts.
        if all_integer:
            result.add(
                "info",
                "DATA-INPUT-001",
                (
                    "All observed values are integers, but integer values do "
                    "not prove raw counts. Confirm the matrix is unnormalized."
                ),
                (
                    "Check that counts were not normalized, rounded, or "
                    "transformed before DE analysis."
                ),
                status="UNVERIFIED",
                affected="count matrix",
                observed="integer-valued matrix; normalization cannot be confirmed",
                expected="raw unnormalized integer counts",
            )
        return True

    if input_type == "estimated_counts" and analysis == "deseq2":
        result.add(
            "info",
            "DATA-INPUT-001",
            (
                "input_data_type is estimated_counts with DESeq2; estimated "
                "counts need a tximport-style import."
            ),
            (
                "Use tximport or an equivalent import that passes estimated "
                "counts with their offset information; do not treat them as "
                "plain raw counts."
            ),
            status="POTENTIAL",
            affected="count matrix",
            observed="estimated_counts declared for DESeq2",
            expected="tximport-style import for estimated_counts",
        )
        return True

    if input_type in PROCESSED_INPUT_TYPES:
        if analysis in {"deseq2", "edger", "limma_voom"}:
            result.add(
                "blocking",
                "DATA-INPUT-001",
                (
                    f"input_data_type is {input_type}, which is incompatible "
                    f"with {analysis} without a defined transformation."
                ),
                (
                    f"{analysis} expects counts; supply raw/estimated counts "
                    "or use limma_processed for processed expression values."
                ),
                status="CONFLICTING",
                affected="count matrix",
                observed=f"{input_type} declared with {analysis}",
                expected=f"{input_type} is not used as count input for {analysis}",
            )
        elif analysis == "limma_processed":
            result.add(
                "info",
                "DATA-INPUT-001",
                (
                    f"input_data_type is {input_type} with limma_processed; "
                    "confirm the pre-processing and scale before modeling."
                ),
                (
                    "Document the normalization/transformation and verify the "
                    "design matrix is appropriate for processed values."
                ),
                status="POTENTIAL",
                affected="count matrix",
                observed=f"{input_type} declared with limma_processed",
                expected="processed input used with a documented limma workflow",
            )
    return True


def check_gene_id_versions(counts: pd.DataFrame, result: AuditResult) -> bool:
    """DATA-GENEID-001: inspect only gene_id version suffixes.

    Returns True when Ensembl-style IDs were the majority and the version
    state was evaluated. If most IDs are not Ensembl-style, the check records
    NOT_PERFORMED itself and returns False so the CLI cannot record PASS.
    """
    if "gene_id" not in counts.columns:
        return False

    ids = [
        value
        for value in counts["gene_id"].astype(str).str.strip().tolist()
        if value
    ]
    if not ids:
        result.not_performed(
            "DATA-GENEID-001",
            "Skipped because every gene_id value is blank.",
            affected="gene_id",
        )
        return False

    ensembl_ids = [value for value in ids if _ENSEMBL_GENE_ID.match(value)]
    if len(ensembl_ids) / len(ids) < ENSEMBL_STYLE_MIN_RATIO:
        examples = ids[:5]
        result.not_performed(
            "DATA-GENEID-001",
            (
                "Skipped because most gene_id values are not Ensembl-style "
                f"({len(ensembl_ids)} of {len(ids)} are Ensembl-style; "
                f"first 5: {examples})."
            ),
            affected="gene_id",
        )
        return False

    versioned = [value for value in ensembl_ids if "." in value]
    unversioned = [value for value in ensembl_ids if "." not in value]
    n_versioned = len(versioned)
    n_unversioned = len(unversioned)
    examples = (versioned or ensembl_ids)[:5]

    if n_versioned and n_unversioned:
        result.add(
            "warning",
            "GENE_ID_VERSION",
            (
                f"Gene ID version suffixes are mixed: {n_versioned} versioned "
                f"and {n_unversioned} unversioned Ensembl-style gene_id "
                f"value(s); first 5: {examples}."
            ),
            (
                "Use one convention for every gene ID: strip the version "
                "suffixes from all IDs or supply them consistently."
            ),
            affected="gene_id",
        )
    elif n_versioned:
        result.add(
            "info",
            "GENE_ID_VERSION",
            (
                f"{n_versioned} versioned and {n_unversioned} unversioned "
                f"Ensembl-style gene_id value(s); first 5: {examples}. "
                "Version suffixes must match the annotation used later, or "
                "be stripped consistently."
            ),
            (
                "Confirm the version suffix matches the annotation used later, "
                "or strip the suffix from every ID consistently."
            ),
            status="UNVERIFIED",
            affected="gene_id",
        )
    return True


def check_duplicate_genes(counts: pd.DataFrame, result: AuditResult) -> None:
    if "gene_id" not in counts.columns:
        return
    ids = counts["gene_id"].astype(str).str.strip()
    duplicate_ids = ids[ids.duplicated()].unique()
    if len(duplicate_ids):
        preview = list(duplicate_ids[:3])
        result.add(
            "blocking",
            "DUPLICATE_GENE_ID",
            f"{len(duplicate_ids)} duplicate gene_id value(s), e.g. {preview}.",
            "Deduplicate or aggregate before differential expression.",
        )


def check_summary_rows(counts: pd.DataFrame, result: AuditResult) -> None:
    """DATA-SUMMARY-001: summary rows in gene_id are not gene features."""
    if "gene_id" not in counts.columns:
        return
    ids = counts["gene_id"].astype(str).str.strip()
    offending = list(
        dict.fromkeys(
            value for value in ids.tolist() if value in SUMMARY_ROW_NAMES
        )
    )
    if not offending:
        return
    shown = offending[:SUMMARY_ROW_PREVIEW_LIMIT]
    preview = ", ".join(shown)
    if len(offending) > SUMMARY_ROW_PREVIEW_LIMIT:
        preview += (
            f"; ... and {len(offending) - SUMMARY_ROW_PREVIEW_LIMIT} more"
        )
    result.add(
        "blocking",
        "SUMMARY_ROW",
        (
            f"{len(offending)} summary row(s) found in gene_id: {preview}. "
            "These are not gene features; remove them from the count matrix "
            "before differential expression."
        ),
        (
            "Remove the summary row(s) from gene_id in the count matrix and "
            "rerun; the validator never removes or changes rows automatically."
        ),
        affected="gene_id",
        observed=f"summary row name(s) in gene_id: {preview}",
        expected="only gene feature identifiers in gene_id",
    )


def add_summary(
    md: pd.DataFrame,
    counts: pd.DataFrame,
    result: AuditResult,
    *,
    layout_unrecognized: bool = False,
) -> None:
    if layout_unrecognized:
        result.add(
            "info",
            "SUMMARY",
            f"Metadata rows: {len(md)}; matrix layout unrecognized.",
            "",
        )
        return
    sample_columns = matrix_sample_ids(counts) if "gene_id" in counts.columns else []
    result.add(
        "info",
        "SUMMARY",
        f"Metadata rows: {len(md)}; matrix samples: {len(sample_columns)}; genes: {len(counts)}.",
        "",
    )
