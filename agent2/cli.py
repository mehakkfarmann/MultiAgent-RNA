"""Command-line entry point for the v0.1 validator."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from . import r_bridge
from .checks import (
    AuditResult,
    add_summary,
    check_batch,
    check_condition,
    check_counts_values,
    check_data_input,
    check_design_pairs,
    check_design_replicates,
    check_design_subject_reuse,
    check_duplicate_genes,
    check_duplicate_sample_ids,
    check_gene_column,
    check_gene_id_versions,
    check_id_matching,
    check_identity_manifest,
    check_input_provenance,
    check_integer_counts,
    check_library_sizes,
    check_missing_expression,
    check_near_duplicate_levels,
    check_organism,
    check_pairing_declaration,
    check_placeholders,
    check_processing_description,
    check_processed_distribution,
    check_raw_counts,
    check_raw_header_duplicates,
    check_recommended,
    check_replicates,
    check_required_columns,
    check_rows,
    check_size_factors,
    check_strandedness,
    check_subject_sex_consistency,
    check_summary_rows,
    check_transposed_matrix,
    check_whitespace,
    is_processed_input,
    matrix_sample_ids,
)
from .config import (
    ANALYSIS_TYPES,
    DESIGN_TYPES,
    INPUT_DATA_TYPES,
    AuditConfig,
    ConfigError,
    config_help,
    has_verified_adapter,
    resolve_config,
    validate_config,
)
from .loaders import load_counts, load_metadata, read_header
from .report import (
    build_audit,
    write_audit,
    write_data_dictionary,
    write_report,
)


def _run_rule(
    result: AuditResult,
    rule_id: str,
    check: Callable[..., Any],
    *args: Any,
    performed: bool = True,
    reason: str = "",
    affected: str | None = None,
    observed: str | None = None,
    default: Any = None,
    **kwargs: Any,
) -> Any:
    """Run one existing check and record its result, including PASS."""
    if not performed:
        result.not_performed(rule_id, reason, affected=affected)
        return default
    first_issue = len(result.issues)
    try:
        value = check(*args, result, **kwargs)
    except Exception as exc:
        result.check_error(
            rule_id,
            f"{type(exc).__name__}: {exc}",
            affected=affected,
        )
        return default
    result.record_check(
        rule_id, first_issue, affected=affected, observed=observed
    )
    return value


def _guard_direct(
    result: AuditResult,
    rule_id: str,
    check: Callable[..., Any],
    *args: Any,
    affected: str | None = None,
    **kwargs: Any,
) -> tuple[bool, Any]:
    """Run a check outside _run_rule; record ERROR and keep going."""
    try:
        return True, check(*args, result, **kwargs)
    except Exception as exc:
        result.check_error(
            rule_id,
            f"{type(exc).__name__}: {exc}",
            affected=affected,
        )
        return False, None


def _format_items(prefix: str, items: Iterable[str]) -> str:
    values = list(items)
    shown = values[:5]
    suffix = ""
    if len(values) > 5:
        suffix = f"; ... and {len(values) - 5} more"
    return f"{prefix}: {'; '.join(shown)}{suffix}"


def _preview_list(items: Iterable[str], *, limit: int = 5) -> str:
    values = [str(item) for item in items]
    shown = ", ".join(values[:limit])
    if len(values) > limit:
        shown += f", ... and {len(values) - limit} more"
    return shown


def _numeric_looking(values: Iterable[Any]) -> bool:
    """Mirror R's as.numeric()/is.na() check used by the helper."""
    items = [str(value).strip() for value in values]
    if not items:
        return False
    for text in items:
        if not text or "_" in text:
            return False
        try:
            number = float(text)
        except ValueError:
            return False
        if math.isnan(number):
            return False
    return True


def _factor_columns_for_contrast(
    md: Any,
    symbols: Iterable[str],
    column_types: Mapping[str, str],
) -> list[tuple[str, list[str]]]:
    entries: list[tuple[str, list[str]]] = []
    for name in symbols:
        if name not in md.columns:
            continue
        declaration = (
            column_types.get(name)
            if isinstance(column_types, Mapping)
            else None
        )
        values = [str(value) for value in md[name].tolist()]
        if declaration == "numeric":
            continue
        if declaration is None and _numeric_looking(values):
            continue
        entries.append((name, sorted(set(values))))
    return entries


def _format_factor_columns(
    entries: list[tuple[str, list[str]]],
    *,
    max_columns: int = 5,
    max_levels: int = 5,
) -> tuple[str, str]:
    shown_parts: list[str] = []
    for name, levels in entries[:max_columns]:
        level_text = ", ".join(levels[:max_levels]) if levels else "none"
        if len(levels) > max_levels:
            level_text += f", ... and {len(levels) - max_levels} more"
        shown_parts.append(f"{name}=[{level_text}]")
    shown = "; ".join(shown_parts) if shown_parts else "none"
    if len(entries) > max_columns:
        shown += f"; ... and {len(entries) - max_columns} more column(s)"
    full = "; ".join(
        f"{name}=[{', '.join(levels)}]" for name, levels in entries
    ) or "none"
    return shown, full


def _sample_value_evidence(md: Any, column: str, *, limit: int = 5) -> str:
    values = [str(value) for value in md[column].tolist()]
    if "sample_id" in md.columns:
        sample_ids = [str(value) for value in md["sample_id"].tolist()]
    else:
        sample_ids = [f"row {index + 1}" for index in range(len(values))]
    shown = [
        f"sample_id '{sample_ids[index]}'='{values[index]}'"
        for index in range(min(limit, len(values)))
    ]
    text = "; ".join(shown)
    if len(values) > limit:
        text += f"; ... and {len(values) - limit} more sample(s)"
    return text or "none"


_CONTRAST_SUGGESTIONS = {
    "CONTRAST_COLUMN_UNKNOWN": (
        "Correct contrast.column to a column present in the metadata and "
        "design_formula; the validator never guesses or changes column names."
    ),
    "CONTRAST_COLUMN_NOT_IN_FORMULA": (
        "Add the contrast column to design_formula if it belongs in the model, "
        "or choose a contrast column already present in the formula; the "
        "validator never changes the formula automatically."
    ),
    "CONTRAST_NUMERIC_UNSUPPORTED": (
        "Use a categorical factor column for the contrast; if numeric-looking "
        "values are group codes, declare that column as factor in column_types "
        "and rerun. Numeric contrasts remain on hold in this step."
    ),
    "CONTRAST_INTERACTION_UNSUPPORTED": (
        "Specify a main-effect factor column not involved in a formula "
        "interaction, or defer the interaction contrast to a later step; the "
        "validator does not simplify the formula."
    ),
    "CONTRAST_NUMERATOR_EQUALS_DENOMINATOR": (
        "Set numerator (test group) and denominator (reference group) to two "
        "different observed levels; the validator does not infer direction."
    ),
    "CONTRAST_LEVEL_UNKNOWN": (
        "Choose numerator and denominator from the observed levels of the "
        "contrast column, or correct the metadata values if a group is missing; "
        "the validator does not invent levels."
    ),
    "CONTRAST_NO_INTERCEPT_UNSUPPORTED": (
        "Write the design formula without 0 or -1 so the intercept term is "
        "kept, then rerun; the validator never changes the formula."
    ),
}


def _assess_contrast(
    contrast: Mapping[str, str],
    md: Any,
    formula: str,
    symbols: tuple[str, ...],
    interaction_symbols: tuple[str, ...],
    column_types: Mapping[str, str],
) -> dict[str, Any]:
    """Validate a declared contrast before any R design-matrix construction."""
    column = contrast["column"]
    numerator = contrast["numerator"]
    denominator = contrast["denominator"]
    declared = (
        f"column='{column}', numerator (test group)='{numerator}', "
        f"denominator (reference group)='{denominator}'"
    )
    if column not in md.columns:
        available = [str(name) for name in md.columns]
        message = (
            f"Declared contrast column '{column}' is not a metadata column. "
            f"Available metadata columns ({len(available)}): "
            f"{_preview_list(available)}."
        )
        return {
            "ok": False,
            "code": "CONTRAST_COLUMN_UNKNOWN",
            "message": message,
            "suggestion": _CONTRAST_SUGGESTIONS["CONTRAST_COLUMN_UNKNOWN"],
            "observed": (
                f"{declared}; available metadata columns: "
                f"{', '.join(available) if available else 'none'}"
            ),
            "expected": (
                "contrast column must exist in the metadata and design formula."
            ),
        }
    if column not in symbols:
        message = (
            f"Declared contrast column '{column}' is not present in "
            f"design_formula '{formula}' (formula columns: "
            f"{_preview_list(symbols) or 'none'})."
        )
        return {
            "ok": False,
            "code": "CONTRAST_COLUMN_NOT_IN_FORMULA",
            "message": message,
            "suggestion": _CONTRAST_SUGGESTIONS[
                "CONTRAST_COLUMN_NOT_IN_FORMULA"
            ],
            "observed": (
                f"{declared}; formula '{formula}'; formula columns: "
                f"{', '.join(symbols) if symbols else 'none'}"
            ),
            "expected": "contrast column must be present in design_formula.",
        }
    if column in interaction_symbols:
        message = (
            f"Declared contrast column '{column}' participates in an "
            "interaction ('*' or ':') in design_formula "
            f"'{formula}' (interaction terms involve: "
            f"{_preview_list(interaction_symbols)}). Numeric and interaction "
            "contrasts are unsupported in this step and remain on hold."
        )
        return {
            "ok": False,
            "code": "CONTRAST_INTERACTION_UNSUPPORTED",
            "message": message,
            "suggestion": _CONTRAST_SUGGESTIONS[
                "CONTRAST_INTERACTION_UNSUPPORTED"
            ],
            "observed": (
                f"{declared}; formula '{formula}'; interaction symbols: "
                f"{', '.join(interaction_symbols)}"
            ),
            "expected": (
                "contrast column must be a main-effect factor; interaction "
                "contrasts remain on hold in this step."
            ),
        }
    if numerator == denominator:
        message = (
            f"Declared contrast numerator and denominator are both "
            f"'{numerator}' for column '{column}'; choose two distinct levels."
        )
        return {
            "ok": False,
            "code": "CONTRAST_NUMERATOR_EQUALS_DENOMINATOR",
            "message": message,
            "suggestion": _CONTRAST_SUGGESTIONS[
                "CONTRAST_NUMERATOR_EQUALS_DENOMINATOR"
            ],
            "observed": declared,
            "expected": (
                "numerator (test group) and denominator (reference group) must "
                "name distinct observed levels."
            ),
        }
    declaration = (
        str(column_types[column])
        if isinstance(column_types, Mapping) and column in column_types
        else "undeclared"
    )
    raw_values = [str(value) for value in md[column].tolist()]
    if declaration == "numeric" or (
        declaration == "undeclared" and _numeric_looking(raw_values)
    ):
        evidence = _sample_value_evidence(md, column)
        message = (
            f"Declared contrast column '{column}' is numeric (declaration: "
            f"{declaration}); observed values: {evidence}. Numeric contrasts "
            "are unsupported in this step and remain on hold."
        )
        return {
            "ok": False,
            "code": "CONTRAST_NUMERIC_UNSUPPORTED",
            "message": message,
            "suggestion": _CONTRAST_SUGGESTIONS[
                "CONTRAST_NUMERIC_UNSUPPORTED"
            ],
            "observed": f"{declared}; declaration '{declaration}'; {evidence}",
            "expected": (
                "contrast column must be a categorical factor; numeric "
                "contrasts remain on hold in this step."
            ),
        }
    observed_levels = sorted(set(raw_values))
    missing_levels = [
        level
        for level in (numerator, denominator)
        if level not in observed_levels
    ]
    if missing_levels:
        message = (
            f"Declared contrast for column '{column}' uses numerator "
            f"(test group) '{numerator}' and denominator (reference group) "
            f"'{denominator}', but level(s) {', '.join(missing_levels)} are not "
            f"observed. Observed levels of '{column}': "
            f"{_preview_list(observed_levels) or 'none'}."
        )
        return {
            "ok": False,
            "code": "CONTRAST_LEVEL_UNKNOWN",
            "message": message,
            "suggestion": _CONTRAST_SUGGESTIONS["CONTRAST_LEVEL_UNKNOWN"],
            "observed": (
                f"{declared}; missing level(s): {', '.join(missing_levels)}; "
                f"observed levels (n={len(observed_levels)}): "
                f"{', '.join(observed_levels) if observed_levels else 'none'}"
            ),
            "expected": (
                "numerator (test group) and denominator (reference group) must "
                "be observed levels of the contrast column."
            ),
        }
    return {"ok": True, "code": None, "message": None}


def _write_outputs(
    result: AuditResult,
    out: Path,
    metadata_path: Path,
    counts_path: Path,
    dataset: dict[str, int] | None,
    config: AuditConfig | None,
    verdict: str | None = None,
    identity_manifest: Path | str | None = None,
    r_environment: dict[str, Any] | None = None,
    design_matrix: dict[str, Any] | None = None,
) -> tuple[Path, Path, dict]:
    audit = build_audit(
        result,
        metadata_path,
        counts_path,
        dataset=dataset,
        config=config,
        verdict=verdict,
        identity_manifest=identity_manifest,
        r_environment=r_environment,
        design_matrix=design_matrix,
    )
    audit_path = write_audit(audit, out)
    report_path = write_report(audit, out)
    return audit_path, report_path, audit


def _write_error(
    exc: Exception,
    out: Path,
    metadata_path: Path,
    counts_path: Path,
    config: AuditConfig | None,
    prefix: str,
    identity_manifest: Path | str | None = None,
) -> int:
    result = AuditResult()
    result.add(
        "blocking",
        "CHECK_ERROR",
        f"{prefix}: {type(exc).__name__}: {exc}",
        "Fix the reported problem and run the validator again.",
    )
    result.record_check(
        "A2-020",
        0,
        affected="validator",
        observed="Validation did not complete.",
    )
    result.not_performed(
        "A2-021",
        "Validation stopped before FASTQ inventory could run.",
        affected="FASTQ files",
    )
    result.not_performed(
        "A2-022",
        "Validation stopped before any repository lookup could run.",
        affected="repository records",
    )
    print(f"ERROR: {prefix}: {exc}")
    try:
        audit_path, report_path, _ = _write_outputs(
            result,
            out,
            metadata_path,
            counts_path,
            dataset=None,
            config=config,
            verdict="ERROR",
            identity_manifest=identity_manifest,
        )
    except Exception as write_exc:
        print(
            f"ERROR: Could not write audit/report to '{out}': "
            f"{type(write_exc).__name__}: {write_exc}"
        )
        return 2

    print(f"Report: {report_path}")
    print(f"Audit:  {audit_path}")
    return 2


def run(
    metadata_path: Path,
    counts_path: Path,
    out_dir: Path,
    *,
    config: AuditConfig | None = None,
    config_path: Path | str | None = None,
    analysis_type: str | None = None,
    input_data_type: str | None = None,
    design_variables: Iterable[str] | None = None,
    pairing_variable: str | None = None,
    design_type: str | None = None,
    processing_description: str | None = None,
    outlier_mad: float | None = None,
    design_formula: str | None = None,
    reduced_formula: str | None = None,
    rscript_path: str | None = None,
    column_types: Mapping[str, str] | None = None,
    contrast: Mapping[str, str] | None = None,
    identity_manifest: Path | str | None = None,
) -> int:
    out = Path(out_dir)
    try:
        out.mkdir(parents=True, exist_ok=True)
        for stale_name in ("metadata_clean.tsv", "data_dictionary.md"):
            stale = out / stale_name
            if stale.exists():
                stale.unlink()
    except OSError as exc:
        print(
            f"ERROR: Cannot prepare output directory '{out}' "
            f"or remove stale outputs: {exc}"
        )
        return 2

    try:
        if config is not None:
            if any(
                value is not None
                for value in (
                    config_path,
                    analysis_type,
                    input_data_type,
                    design_variables,
                    pairing_variable,
                    design_type,
                    processing_description,
                    outlier_mad,
                    design_formula,
                    reduced_formula,
                    rscript_path,
                    column_types,
                    contrast,
                )
            ):
                raise ConfigError(
                    "Pass either a prepared AuditConfig or config options, not both."
                )
            resolved = validate_config(config)
        else:
            resolved = resolve_config(
                config_path=Path(config_path) if config_path is not None else None,
                analysis_type=analysis_type,
                input_data_type=input_data_type,
                design_variables=design_variables,
                pairing_variable=pairing_variable,
                design_type=design_type,
                processing_description=processing_description,
                outlier_mad=outlier_mad,
                design_formula=design_formula,
                reduced_formula=reduced_formula,
                rscript_path=rscript_path,
                column_types=column_types,
                contrast=contrast,
            )
    except ConfigError as exc:
        return _write_error(
            exc,
            out,
            Path(metadata_path),
            Path(counts_path),
            None,
            "Invalid analysis configuration",
            identity_manifest=identity_manifest,
        )

    try:
        return _run(
            Path(metadata_path),
            Path(counts_path),
            out,
            resolved,
            identity_manifest=identity_manifest,
        )
    except Exception as exc:
        return _write_error(
            exc,
            out,
            Path(metadata_path),
            Path(counts_path),
            resolved,
            "The validator could not complete",
            identity_manifest=identity_manifest,
        )


def _run(
    metadata_path: Path,
    counts_path: Path,
    out: Path,
    config: AuditConfig,
    *,
    identity_manifest: Path | str | None = None,
) -> int:
    md = load_metadata(metadata_path)
    counts = load_counts(counts_path)

    result = AuditResult()
    r_environment: dict[str, Any] | None = None
    design_matrix_record: dict[str, Any] | None = None

    if has_verified_adapter(config.analysis_type):
        result.record_check(
            "DESIGN-MODEL-001",
            len(result.issues),
            affected="analysis configuration",
            observed=(
                "Verified analysis adapter is available for analysis_type "
                f"'{config.analysis_type}'."
            ),
        )
    else:
        result.not_performed(
            "DESIGN-MODEL-001",
            (
                "Model check is not assessed: no verified adapter is "
                f"implemented for analysis_type '{config.analysis_type}'."
            ),
            affected="analysis configuration",
        )

    if config.design_formula is not None:
        discovery = r_bridge.discover_rscript(config.rscript_path)
        formula_first_issue = len(result.issues)
        formula_state = "ok"
        validation: r_bridge.FormulaValidation | None = None
        # V13 Step 4b: True only when the declared reduced formula passed the
        # Step 4a AST restriction; the reduced formula is forwarded to the
        # design-matrix build only when this flag is set. Never guessed.
        reduced_formula_valid = False
        if not discovery.available:
            formula_state = "unavailable"
            result.not_performed(
                "DESIGN-MODEL-002",
                (
                    "Model check not performed because Rscript is unavailable: "
                    f"{discovery.error or 'no verified Rscript candidate found.'}"
                ),
                affected="analysis configuration",
                status="UNVERIFIED",
            )
        elif (
            config.analysis_type == "deseq2"
            and not discovery.deseq2_available
        ):
            formula_state = "deseq2_unavailable"
            result.not_performed(
                "DESIGN-MODEL-002",
                (
                    "Model check not performed because the DESeq2 package is "
                    "not available in the verified R installation at "
                    f"'{discovery.rscript_path}'."
                ),
                affected="analysis configuration",
                status="UNVERIFIED",
            )
        elif len(md) == 0 or len(md.columns) == 0:
            formula_state = "empty"
            result.not_performed(
                "DESIGN-MODEL-002",
                (
                    "Model check not performed because the metadata table has "
                    "no rows or columns whose formula values could be validated."
                ),
                affected="analysis configuration",
                status="UNVERIFIED",
            )
        else:
            validation = r_bridge.validate_formula(
                config.design_formula,
                md,
                discovery,
            )
            if validation.status == "ok":
                deseq2_note = (
                    f"DESeq2 {discovery.deseq2_version}"
                    if discovery.deseq2_version
                    else "DESeq2 not required for this analysis_type"
                )
                observed = (
                    f"Formula passed R AST restriction before evaluation; "
                    f"{discovery.r_version}; {deseq2_note}."
                )
                if config.reduced_formula is not None:
                    # V13 Step 4a: the declared reduced formula goes through
                    # the same R safe AST restriction as the design formula.
                    # Step 4b builds the reduced design matrix and records
                    # nested/rank results; the Hold rules are Step 4c.
                    reduced_validation = r_bridge.validate_formula(
                        config.reduced_formula,
                        md,
                        discovery,
                    )
                    if reduced_validation.status == "ok":
                        reduced_formula_valid = True
                        observed = (
                            f"{observed} Reduced formula "
                            f"'{config.reduced_formula}' passed the R AST "
                            f"restriction before evaluation; nesting, rank "
                            f"and LRT checks are assessed from the reduced "
                            f"design matrix built in this run."
                        )
                    elif reduced_validation.status == "rejected":
                        result.add(
                            "blocking",
                            "REDUCED_FORMULA_REJECTED",
                            (
                                "Reduced formula "
                                f"'{config.reduced_formula}' was rejected "
                                "before evaluation: "
                                f"{reduced_validation.message}"
                            ),
                            (
                                "Supply a right-hand-side-only reduced formula "
                                "using declared metadata columns, +, *, :, and "
                                "0/1/-1 intercept constants; function calls "
                                "and other expressions are rejected before "
                                "evaluation. The validator does not guess, "
                                "replace or change a formula."
                            ),
                            affected="analysis configuration",
                            observed=(
                                f"design_formula='{config.design_formula}'; "
                                f"reduced_formula='{config.reduced_formula}'; "
                                "R rejection code: "
                                f"{reduced_validation.error_code or 'FORMULA_UNSAFE'}; "
                                f"{reduced_validation.message}"
                            ),
                        )
                    else:
                        # Helper failure for the reduced formula only: the
                        # check cannot PASS; the design formula itself was
                        # validated, so matrix/contrast work continues.
                        result.not_performed(
                            "DESIGN-MODEL-002",
                            (
                                "Model check not performed because the design "
                                "formula passed but the reduced formula could "
                                "not be validated by the R formula helper: "
                                f"{reduced_validation.message}"
                            ),
                            affected="analysis configuration",
                            status="UNVERIFIED",
                        )
                result.record_check(
                    "DESIGN-MODEL-002",
                    formula_first_issue,
                    affected="analysis configuration",
                    observed=observed,
                )
            elif validation.status == "rejected":
                formula_state = "rejected"
                result.add(
                    "blocking",
                    validation.error_code or "FORMULA_UNSAFE",
                    validation.message,
                    (
                        "Supply a right-hand-side-only formula using declared "
                        "metadata columns, +, *, :, and 0/1/-1 intercept "
                        "constants; function calls and other expressions are "
                        "rejected before evaluation."
                    ),
                    affected="analysis configuration",
                    observed=validation.message,
                )
                result.record_check(
                    "DESIGN-MODEL-002",
                    formula_first_issue,
                    affected="analysis configuration",
                    observed=(
                        "Formula rejected in R before evaluation: "
                        f"{validation.message}"
                    ),
                )
            else:
                formula_state = "helper_error"
                discovery.status = "unavailable"
                discovery.error = (
                    f"R formula helper failed: {validation.message}"
                )
                result.not_performed(
                    "DESIGN-MODEL-002",
                    (
                        "Model check not performed because the R formula "
                        f"helper failed: {validation.message}"
                    ),
                    affected="analysis configuration",
                    status="UNVERIFIED",
                )
        r_environment = discovery.to_dict()

        contrast_plan: dict[str, Any] | None = None
        if config.analysis_type == "deseq2":
            if formula_state != "ok" or validation is None:
                contrast_reasons = {
                    "unavailable": (
                        "Contrast check not performed because Rscript is "
                        "unavailable: "
                        f"{discovery.error or 'no verified Rscript candidate found.'}"
                    ),
                    "deseq2_unavailable": (
                        "Contrast check not performed because the DESeq2 "
                        "package is not available in the verified R "
                        f"installation at '{discovery.rscript_path}'."
                    ),
                    "empty": (
                        "Contrast check not performed because the metadata "
                        "table has no rows or columns whose formula values "
                        "could be validated."
                    ),
                    "rejected": (
                        "Contrast check not performed because the design "
                        "formula was rejected by DESIGN-MODEL-002 before "
                        "contrast validation."
                    ),
                    "helper_error": (
                        "Contrast check not performed because the R formula "
                        "helper failed before contrast validation."
                    ),
                }
                contrast_plan = {
                    "status": "not_performed",
                    "reason": contrast_reasons.get(
                        formula_state,
                        "Contrast check not performed because the design "
                        "formula was not validated.",
                    ),
                }
            elif config.contrast is None:
                factor_entries = _factor_columns_for_contrast(
                    md,
                    validation.symbols,
                    config.column_types,
                )
                shown_factors, full_factors = _format_factor_columns(
                    factor_entries
                )
                contrast_plan = {
                    "status": "missing",
                    "message": (
                        "No explicit contrast was supplied. Factor columns and "
                        f"observed levels in design_formula "
                        f"'{config.design_formula}': {shown_factors}. Ask the "
                        "investigator to choose the factor column, numerator "
                        "(test group) and denominator (reference group); the "
                        "validator does not guess direction from alphabetical "
                        "order or names such as control."
                    ),
                    "suggestion": (
                        "Ask the investigator which factor column and which "
                        "two groups are being compared, naming the numerator "
                        "(test group) and denominator (reference group). "
                        "Supply --contrast COLUMN=NUMERATOR/DENOMINATOR or "
                        "YAML contrast: {column, numerator, denominator}; no "
                        "direction is inferred or changed automatically."
                    ),
                    "observed": (
                        f"design_formula='{config.design_formula}'; factor "
                        f"columns and observed levels: {full_factors}"
                    ),
                    "expected": (
                        "an explicit contrast with column, numerator (test "
                        "group) and denominator (reference group) selected "
                        "from the factor columns and observed levels."
                    ),
                }
            else:
                declared_contrast = {
                    key: str(config.contrast.get(key, ""))
                    for key in ("column", "numerator", "denominator")
                }
                contrast_assessment = _assess_contrast(
                    declared_contrast,
                    md,
                    config.design_formula,
                    validation.symbols,
                    validation.interaction_symbols,
                    config.column_types,
                )
                contrast_plan = {
                    "status": (
                        "valid"
                        if contrast_assessment["ok"]
                        else "invalid"
                    ),
                    "declared": declared_contrast,
                    **contrast_assessment,
                }

        matrix_first_issue = len(result.issues)
        matrix_result: r_bridge.DesignMatrixResult | None = None
        matrix_contrast_rejection: tuple[str, str] | None = None
        if formula_state == "unavailable":
            result.not_performed(
                "DESIGN-MODEL-004",
                (
                    "Design matrix check not performed because Rscript is "
                    "unavailable: "
                    f"{discovery.error or 'no verified Rscript candidate found.'}"
                ),
                affected="analysis configuration",
                status="UNVERIFIED",
            )
        elif formula_state == "deseq2_unavailable":
            result.not_performed(
                "DESIGN-MODEL-004",
                (
                    "Design matrix check not performed because the verified R "
                    "environment is incomplete: DESeq2 is not available in the "
                    f"R installation at '{discovery.rscript_path}'."
                ),
                affected="analysis configuration",
                status="UNVERIFIED",
            )
        elif formula_state == "empty":
            result.not_performed(
                "DESIGN-MODEL-004",
                (
                    "Design matrix check not performed because the metadata "
                    "table has no rows or columns."
                ),
                affected="analysis configuration",
                status="UNVERIFIED",
            )
        elif formula_state == "rejected":
            result.not_performed(
                "DESIGN-MODEL-004",
                (
                    "Design matrix check not performed because the design "
                    "formula was rejected by DESIGN-MODEL-002 before evaluation."
                ),
                affected="analysis configuration",
                status="UNVERIFIED",
            )
        elif formula_state == "helper_error":
            result.not_performed(
                "DESIGN-MODEL-004",
                (
                    "Design matrix check not performed because the R formula "
                    "helper failed."
                ),
                affected="analysis configuration",
                status="UNVERIFIED",
            )
        else:
            contrast_to_apply = (
                contrast_plan["declared"]
                if contrast_plan is not None
                and contrast_plan.get("status") == "valid"
                else None
            )
            matrix_result = r_bridge.build_design_matrix(
                config.design_formula,
                md,
                discovery,
                column_types=config.column_types,
                contrast=contrast_to_apply,
                sample_ids=matrix_sample_ids(counts),
                # V13 Step 4b: forward the reduced formula only when the
                # Step 4a AST restriction accepted it; otherwise the request
                # carries no reduced-formula key at all.
                reduced_formula=(
                    config.reduced_formula
                    if reduced_formula_valid
                    else None
                ),
            )
            if matrix_result.status == "ok":
                design_matrix_record = {
                    "design_formula": config.design_formula,
                    # V13 Step 4a: recorded as declared; None when not
                    # declared. No nesting/rank/LRT assessment is made here.
                    "reduced_formula": config.reduced_formula,
                    "engine": "R",
                    "engine_version": (
                        matrix_result.r_version or discovery.r_version
                    ),
                    "r_platform": (
                        matrix_result.r_platform or discovery.r_platform
                    ),
                    "test_type": "fixed_design_rank_qr",
                    "sample_order": list(matrix_result.sample_order),
                    "n": matrix_result.n,
                    "p": matrix_result.p,
                    "rank": matrix_result.rank,
                    "residual_df": matrix_result.residual_df,
                    "coefficient_names": list(
                        matrix_result.coefficient_names
                    ),
                    "factor_levels": {
                        name: list(levels)
                        for name, levels in matrix_result.factor_levels.items()
                    },
                    "reference_levels": dict(
                        matrix_result.reference_levels
                    ),
                    "symbol_types": dict(matrix_result.symbol_types),
                    "symbol_declarations": dict(
                        matrix_result.symbol_declarations
                    ),
                    "contrast_coding": matrix_result.contrast_coding,
                    "contrast": (
                        {
                            key: str(matrix_result.contrast.get(key, ""))
                            for key in (
                                "column",
                                "numerator",
                                "denominator",
                            )
                        }
                        if matrix_result.contrast is not None
                        else None
                    ),
                    "adjustment_family": None,
                    "offsets": [],
                    "rank_tolerance": matrix_result.rank_tolerance,
                    "unstable_rank": matrix_result.unstable_rank,
                    "qr_method": matrix_result.qr_method,
                    "scaling": matrix_result.scaling,
                    "units": matrix_result.units,
                }
                if matrix_result.reduced_status != "not_requested":
                    # V13 Step 4b: reduced design matrix results, recorded
                    # only when a reduced formula was actually sent. On the
                    # failed path the numeric fields are None (audit JSON
                    # null) and reduced_error_code/reduced_message carry the
                    # reason. Hold rules for non-nested models are Step 4c.
                    design_matrix_record.update(
                        {
                            "reduced_status": matrix_result.reduced_status,
                            "reduced_p": matrix_result.reduced_p,
                            "reduced_rank": matrix_result.reduced_rank,
                            "nested": matrix_result.nested,
                            "rank_difference": matrix_result.rank_difference,
                            "reduced_coefficient_names": list(
                                matrix_result.reduced_coefficient_names
                            ),
                            "reduced_error_code": (
                                matrix_result.reduced_error_code or None
                            ),
                            "reduced_message": (
                                matrix_result.reduced_message or None
                            ),
                            "nested_criterion": (
                                "nested means rank(cbind(X_full, X_reduced)) "
                                "== rank(X_full) under qr(X, LAPACK=FALSE, "
                                f"tol={matrix_result.rank_tolerance}); "
                                "rank_difference = rank - rank_reduced"
                            ),
                        }
                    )
                if matrix_result.estimability_status != "not_requested":
                    # V13 Step 3b: contrast estimability results, recorded
                    # only when a contrast was actually sent for assessment.
                    # On the failed path estimable/contrast_rank are None
                    # (audit JSON null) and estimability_error_code/
                    # estimability_message carry the reason; the full-matrix
                    # fields above are unaffected.
                    design_matrix_record.update(
                        {
                            "estimability_status": (
                                matrix_result.estimability_status
                            ),
                            "estimable": matrix_result.estimable,
                            "contrast_rank": matrix_result.contrast_rank,
                            "estimability_coefficient": (
                                matrix_result.estimability_coefficient or None
                            ),
                            "estimability_error_code": (
                                matrix_result.estimability_error_code or None
                            ),
                            "estimability_message": (
                                matrix_result.estimability_message or None
                            ),
                            "estimability_criterion": (
                                "estimable means the contrast vector c lies "
                                "in the row space of X: rank(rbind(X, c)) == "
                                "rank(X) under qr(X, LAPACK=FALSE, "
                                f"tol={matrix_result.rank_tolerance})"
                            ),
                        }
                    )
                n = matrix_result.n
                p = matrix_result.p
                rank = matrix_result.rank
                residual_df = matrix_result.residual_df
                if rank < p:
                    result.add(
                        "blocking",
                        "DESIGN_MATRIX_RANK_DEFICIENT",
                        _format_items(
                            (
                                f"Design matrix is rank deficient: rank={rank} "
                                f"< p={p} columns (n={n}, "
                                f"residual_df={residual_df}); the requested "
                                "model effects are not jointly estimable"
                            ),
                            matrix_result.coefficient_names,
                        )
                        + ".",
                        (
                            "Drop redundant or confounded terms from the "
                            "declared formula after review, or add independent "
                            "observations; the validator never changes the "
                            "formula or data."
                        ),
                        affected="analysis configuration",
                        observed=(
                            f"R model.matrix() and QR rank: n={n}, p={p}, "
                            f"rank={rank}, residual_df={residual_df}."
                        ),
                    )
                if residual_df == 0:
                    result.add(
                        "blocking",
                        "DESIGN_MATRIX_NO_RESIDUAL_DF",
                        (
                            "Design matrix has no residual degrees of freedom: "
                            f"n={n}, rank={rank}, residual_df=0 (p={p}); "
                            "dispersion estimation and standard fixed-design "
                            "inference require positive residual df."
                        ),
                        (
                            "Add independent replicates or simplify the model "
                            "only after review; the validator does not silently "
                            "change the formula or data."
                        ),
                        affected="analysis configuration",
                        observed=f"n - rank = {n} - {rank} = 0.",
                    )
                if matrix_result.unstable_rank:
                    result.add(
                        "info",
                        "DESIGN_MATRIX_RANK_UNSTABLE",
                        (
                            "Rank decision is unstable around tolerance "
                            f"{matrix_result.rank_tolerance:g}: rank={rank} "
                            f"for n={n}, p={p}, residual_df={residual_df} "
                            "changes under a factor-of-10 tolerance probe. "
                            "Review near-boundary column scaling or "
                            "collinearity before relying on rank."
                        ),
                        (
                            "Review column scaling, near-collinearity and the "
                            "recorded rank tolerance; do not change the "
                            "formula automatically."
                        ),
                        status="POTENTIAL",
                        affected="analysis configuration",
                        observed="QR rank changed under the sensitivity probe.",
                    )
                result.record_check(
                    "DESIGN-MODEL-004",
                    matrix_first_issue,
                    affected="analysis configuration",
                    observed=(
                        f"R model.matrix() and QR rank: n={n}, p={p}, "
                        f"rank={rank}, residual_df={residual_df}."
                    ),
                )
                # V13 Step 4c: hold rules for the reduced formula. These run
                # only when the reduced design matrix was actually built
                # (reduced_status "ok"); on the failed path differential_
                # expression is held through the DESIGN-MODEL-003
                # unassessed prerequisite and no DESIGN-MODEL-005 check is
                # recorded. Check order follows spec T26: its bad case
                # (full "~ condition" versus reduced "~ batch") is not
                # nested and has rank difference 0 at the same time, so the
                # not-nested condition is checked first and the same-model
                # condition additionally requires nested to be true. The
                # validator only holds; it never changes, replaces or
                # derives a formula.
                if matrix_result.reduced_status == "ok":
                    reduced_first_issue = len(result.issues)
                    reduced_observed = (
                        f"R model.matrix() and QR rank: full p={p}, "
                        f"rank={rank}; reduced p={matrix_result.reduced_p}, "
                        f"rank={matrix_result.reduced_rank}; "
                        f"nested={matrix_result.nested}; "
                        f"rank_difference={matrix_result.rank_difference}."
                    )
                    if matrix_result.nested is False:
                        result.add(
                            "blocking",
                            "REDUCED_NOT_NESTED",
                            (
                                f"The reduced formula "
                                f"'{config.reduced_formula}' is not nested "
                                f"in the full formula "
                                f"'{config.design_formula}': "
                                f"rank(cbind(X_full, X_reduced)) is below "
                                f"rank(X_full) (full p={p}, rank={rank}; "
                                f"reduced p={matrix_result.reduced_p}, "
                                f"rank={matrix_result.reduced_rank}); the "
                                f"reduced column space is not contained in "
                                f"the full column space, so the nested "
                                f"likelihood-ratio comparison is not valid."
                            ),
                            (
                                "Declare a reduced formula whose column "
                                "space lies inside the full model (for "
                                "example a subset of its terms) and re-run; "
                                "the validator never changes, replaces or "
                                "derives a formula."
                            ),
                            affected="analysis configuration",
                            observed=reduced_observed,
                        )
                    if (
                        matrix_result.nested is True
                        and matrix_result.rank_difference == 0
                    ):
                        result.add(
                            "blocking",
                            "REDUCED_SAME_MODEL",
                            (
                                f"The reduced formula "
                                f"'{config.reduced_formula}' is the same "
                                f"model as the full formula "
                                f"'{config.design_formula}': the "
                                f"full-minus-reduced rank difference is 0 "
                                f"(full p={p}, rank={rank}; reduced "
                                f"p={matrix_result.reduced_p}, "
                                f"rank={matrix_result.reduced_rank}), so no "
                                f"joint null hypothesis remains for the "
                                f"likelihood-ratio test to reject."
                            ),
                            (
                                "Declare a reduced formula that drops at "
                                "least one estimable effect from the full "
                                "model, or drop the reduced formula after "
                                "review; the validator never changes, "
                                "replaces or derives a formula."
                            ),
                            affected="analysis configuration",
                            observed=reduced_observed,
                        )
                    if (
                        matrix_result.reduced_rank is not None
                        and matrix_result.reduced_p is not None
                        and matrix_result.reduced_rank
                        < matrix_result.reduced_p
                    ):
                        result.add(
                            "blocking",
                            "REDUCED_RANK_DEFICIENT",
                            _format_items(
                                (
                                    f"The reduced design matrix for the "
                                    f"reduced formula "
                                    f"'{config.reduced_formula}' is rank "
                                    f"deficient: "
                                    f"rank={matrix_result.reduced_rank} < "
                                    f"p={matrix_result.reduced_p} columns; "
                                    f"the package full-rank requirement for "
                                    f"the reduced fit is not met, so the "
                                    f"likelihood-ratio comparison cannot "
                                    f"be evaluated"
                                ),
                                matrix_result.reduced_coefficient_names,
                            )
                            + ".",
                            (
                                "Drop redundant or confounded terms from "
                                "the reduced formula after review, or add "
                                "independent observations; the validator "
                                "never changes the formula or data."
                            ),
                            affected="analysis configuration",
                            observed=reduced_observed,
                        )
                    if (
                        "(Intercept)"
                        not in matrix_result.reduced_coefficient_names
                    ):
                        reduced_coefficient_text = _preview_list(
                            matrix_result.reduced_coefficient_names
                        )
                        result.add(
                            "blocking",
                            "REDUCED_NO_INTERCEPT_UNSUPPORTED",
                            (
                                f"The reduced formula "
                                f"'{config.reduced_formula}' drops the "
                                f"intercept (0 or -1), so the reduced "
                                f"design matrix has no '(Intercept)' "
                                f"column; observed reduced coefficients: ["
                                f"{reduced_coefficient_text}]. Version 1 "
                                f"does not support a no-intercept reduced "
                                f"model in a nested likelihood-ratio test. "
                                f"Write the reduced formula without 0 or -1 "
                                f"so the intercept is kept; the validator "
                                f"never changes the formula."
                            ),
                            (
                                "Declare a reduced formula that keeps the "
                                "intercept, or hold this comparison; the "
                                "validator never changes, replaces or "
                                "derives a formula."
                            ),
                            affected="analysis configuration",
                            observed=(
                                f"reduced formula "
                                f"'{config.reduced_formula}' produced "
                                f"coefficients [{reduced_coefficient_text}]; "
                                f"no '(Intercept)' column"
                            ),
                        )
                    result.record_check(
                        "DESIGN-MODEL-005",
                        reduced_first_issue,
                        affected="analysis configuration",
                        observed=reduced_observed,
                    )
            elif matrix_result.status == "rejected":
                code = matrix_result.error_code or "DESIGN_MATRIX_FAILED"
                if code.startswith("CONTRAST_"):
                    matrix_contrast_rejection = (code, matrix_result.message)
                    result.not_performed(
                        "DESIGN-MODEL-004",
                        (
                            "Design matrix check not performed because the "
                            "declared contrast was rejected before matrix "
                            f"construction: {matrix_result.message}"
                        ),
                        affected="analysis configuration",
                        status="UNVERIFIED",
                    )
                else:
                    suggestions = {
                        "COLUMN_TYPE_UNDECLARED": (
                            "Fix the value(s) or declare the column as factor "
                            "or numeric in column_types or with --column-type "
                            "COLUMN=TYPE; the validator will not guess or "
                            "change data."
                        ),
                        "COLUMN_TYPE_UNKNOWN_COLUMN": (
                            "Remove or correct unknown column names in "
                            "column_types; every declared column must exist in "
                            "the metadata."
                        ),
                        "DESIGN_NUMERIC_INVALID": (
                            "Fix invalid, missing or non-finite values in the "
                            "declared numeric column before matrix "
                            "construction; no values are invented or changed."
                        ),
                        "DESIGN_SAMPLE_MISMATCH": (
                            "Reconcile metadata sample_id values with the "
                            "count-matrix sample columns; rows are never "
                            "dropped silently."
                        ),
                        "DESIGN_MATRIX_FAILED": (
                            "Review the declared formula and typed columns for "
                            "the error reported by R model.matrix(); the "
                            "formula is never changed automatically."
                        ),
                        "FORMULA_MISSING_VALUE": (
                            "Fix missing or placeholder values in formula "
                            "columns before matrix construction; no values are "
                            "invented or changed."
                        ),
                        "FORMULA_NONFINITE_VALUE": (
                            "Fix non-finite values in formula columns before "
                            "matrix construction; no values are invented or "
                            "changed."
                        ),
                    }
                    result.add(
                        "blocking",
                        code,
                        matrix_result.message,
                        suggestions.get(
                            code,
                            (
                                "Fix the reported design-matrix input problem "
                                "and rerun; no values or formulas are changed "
                                "automatically."
                            ),
                        ),
                        affected="analysis configuration",
                        observed=matrix_result.message,
                    )
                    result.record_check(
                        "DESIGN-MODEL-004",
                        matrix_first_issue,
                        affected="analysis configuration",
                        observed=(
                            "Design matrix rejected before construction: "
                            f"{matrix_result.message}"
                        ),
                    )
            else:
                result.not_performed(
                    "DESIGN-MODEL-004",
                    (
                        "Design matrix check not performed because the R "
                        f"helper failed: {matrix_result.message}"
                    ),
                    affected="analysis configuration",
                    status="UNVERIFIED",
                )

        if contrast_plan is not None:
            contrast_first_issue = len(result.issues)
            # V13 Step 3b: True only when DESIGN-CONTRAST-001 accepted the
            # declared contrast (001 remains the sole authority on
            # acceptance); it gates the DESIGN-CONTRAST-002 recorder below.
            contrast_accepted = False
            contrast_status = contrast_plan.get("status")
            if contrast_status == "not_performed":
                result.not_performed(
                    "DESIGN-CONTRAST-001",
                    str(contrast_plan["reason"]),
                    affected="analysis configuration",
                    status="UNVERIFIED",
                )
            elif contrast_status == "missing":
                result.add(
                    "blocking",
                    "CONTRAST_MISSING",
                    str(contrast_plan["message"]),
                    str(contrast_plan["suggestion"]),
                    status="MISSING",
                    affected="analysis configuration",
                    observed=str(contrast_plan["observed"]),
                    expected=str(contrast_plan["expected"]),
                )
                result.record_check(
                    "DESIGN-CONTRAST-001",
                    contrast_first_issue,
                    affected="analysis configuration",
                )
            elif contrast_status == "invalid":
                code = str(contrast_plan["code"])
                result.add(
                    "blocking",
                    code,
                    str(contrast_plan["message"]),
                    str(contrast_plan["suggestion"]),
                    affected="analysis configuration",
                    observed=str(contrast_plan["observed"]),
                    expected=str(contrast_plan["expected"]),
                )
                result.record_check(
                    "DESIGN-CONTRAST-001",
                    contrast_first_issue,
                    affected="analysis configuration",
                )
            else:
                declared = contrast_plan["declared"]
                if matrix_contrast_rejection is not None:
                    code, message = matrix_contrast_rejection
                    result.add(
                        "blocking",
                        code,
                        message,
                        _CONTRAST_SUGGESTIONS.get(
                            code,
                            "Fix the declared contrast and rerun; the "
                            "validator never changes or guesses contrast "
                            "direction.",
                        ),
                        affected="analysis configuration",
                        observed=message,
                    )
                    result.record_check(
                        "DESIGN-CONTRAST-001",
                        contrast_first_issue,
                        affected="analysis configuration",
                    )
                elif (
                    matrix_result is not None
                    and matrix_result.status == "ok"
                    and "(Intercept)" not in matrix_result.coefficient_names
                ):
                    # A no-intercept formula (0 or -1) has no reference-level
                    # coefficient, so the declared contrast cannot be
                    # evaluated as specified. Hold here instead of recording
                    # PASS; the validator never changes the formula.
                    coefficient_text = _preview_list(
                        matrix_result.coefficient_names
                    )
                    result.add(
                        "blocking",
                        "CONTRAST_NO_INTERCEPT_UNSUPPORTED",
                        (
                            "The design formula drops the intercept (0 or "
                            "-1), so the R design matrix has no "
                            "'(Intercept)' column; observed coefficients: ["
                            f"{coefficient_text}]. The declared contrast "
                            f"'{declared['column']}' '{declared['numerator']}' "
                            f"vs '{declared['denominator']}' needs the "
                            "denominator as the reference level of the "
                            "design matrix, which a no-intercept design does "
                            "not provide. Write the formula without 0 or -1 "
                            "so the intercept is kept; the validator never "
                            "changes the formula."
                        ),
                        _CONTRAST_SUGGESTIONS[
                            "CONTRAST_NO_INTERCEPT_UNSUPPORTED"
                        ],
                        affected="analysis configuration",
                        observed=(
                            f"design formula '{config.design_formula}' "
                            f"produced coefficients [{coefficient_text}]; "
                            "no '(Intercept)' column"
                        ),
                    )
                    result.record_check(
                        "DESIGN-CONTRAST-001",
                        contrast_first_issue,
                        affected="analysis configuration",
                    )
                elif (
                    matrix_result is not None
                    and matrix_result.status == "ok"
                    and matrix_result.contrast is not None
                    and all(
                        str(matrix_result.contrast.get(key)) == declared[key]
                        for key in ("column", "numerator", "denominator")
                    )
                    and (matrix_result.reference_levels or {}).get(
                        declared["column"]
                    )
                    == declared["denominator"]
                ):
                    contrast_accepted = True
                    result.record_check(
                        "DESIGN-CONTRAST-001",
                        contrast_first_issue,
                        affected="analysis configuration",
                        observed=(
                            f"Declared contrast column '{declared['column']}': "
                            f"numerator (test group) '{declared['numerator']}' "
                            "vs denominator (reference group) "
                            f"'{declared['denominator']}'; denominator is the "
                            "reference level in the R design matrix."
                        ),
                    )
                elif (
                    matrix_result is not None
                    and matrix_result.status == "ok"
                ):
                    result.check_error(
                        "DESIGN-CONTRAST-001",
                        (
                            "R design matrix response did not confirm the "
                            "declared contrast and denominator reference "
                            "level."
                        ),
                        affected="analysis configuration",
                    )
                else:
                    detail = (
                        matrix_result.message
                        if matrix_result is not None
                        else "design matrix was not built"
                    )
                    result.not_performed(
                        "DESIGN-CONTRAST-001",
                        (
                            "Declared contrast column and levels were "
                            "validated, but denominator reference-level "
                            "application in the design matrix could not be "
                            f"confirmed because matrix construction did not "
                            f"succeed: {detail}"
                        ),
                        affected="analysis configuration",
                        status="UNVERIFIED",
                    )

            # V13 Step 3b: record DESIGN-CONTRAST-002 on every path of this
            # block. The estimability computation runs only for a contrast
            # accepted by DESIGN-CONTRAST-001 (001 remains the sole authority
            # on acceptance); every other path records NOT_PERFORMED with a
            # reason and never PASS. An unassessed DESIGN-CONTRAST-002 is a
            # mandatory group prerequisite, so decisions.py holds
            # differential_expression; a non-estimable contrast adds a
            # blocking CONTRAST_NOT_ESTIMABLE issue that also holds.
            if contrast_accepted:
                if (
                    matrix_result is not None
                    and matrix_result.estimability_status == "ok"
                ):
                    coefficient_text = (
                        matrix_result.estimability_coefficient or "unknown"
                    )
                    if matrix_result.estimable:
                        result.record_check(
                            "DESIGN-CONTRAST-002",
                            contrast_first_issue,
                            affected="analysis configuration",
                            observed=(
                                f"Contrast vector c for coefficient "
                                f"'{coefficient_text}' is estimable: "
                                f"rank(rbind(X, c)) == rank(X) == "
                                f"{matrix_result.rank} under qr(LAPACK=FALSE, "
                                f"tol={matrix_result.rank_tolerance})."
                            ),
                        )
                    else:
                        # Fresh index: CONTRAST_NOT_ESTIMABLE is the only
                        # issue added between here and record_check.
                        estimability_first_issue = len(result.issues)
                        result.add(
                            "blocking",
                            "CONTRAST_NOT_ESTIMABLE",
                            (
                                "The declared contrast is not estimable "
                                "under the design matrix: "
                                f"rank(rbind(X, c)) = "
                                f"{matrix_result.contrast_rank} is above "
                                f"rank(X) = {matrix_result.rank}, so the "
                                f"contrast vector c for coefficient "
                                f"'{coefficient_text}' does not lie in the "
                                "row space of X. The requested comparison "
                                f"'{declared['column']}' "
                                f"'{declared['numerator']}' vs "
                                f"'{declared['denominator']}' cannot be "
                                "estimated from this design; "
                                "differential_expression is held. The "
                                "validator never changes the formula, the "
                                "data or the contrast."
                            ),
                            (
                                "Review the design for confounding between "
                                "the contrast column and other model terms "
                                "(for example, a condition level that "
                                "perfectly coincides with a batch level), "
                                "then declare a formula or contrast the "
                                "data can identify and rerun."
                            ),
                            affected="analysis configuration",
                            observed=(
                                f"column '{declared['column']}': numerator "
                                f"'{declared['numerator']}' vs denominator "
                                f"'{declared['denominator']}'; coefficient "
                                f"'{coefficient_text}'; rank(X) = "
                                f"{matrix_result.rank}, rank(rbind(X, c)) = "
                                f"{matrix_result.contrast_rank}; "
                                f"qr(LAPACK=FALSE, "
                                f"tol={matrix_result.rank_tolerance})"
                            ),
                            expected=(
                                "rank(rbind(X, c)) == rank(X) for the "
                                "contrast vector built from the "
                                "design-matrix columns"
                            ),
                        )
                        result.record_check(
                            "DESIGN-CONTRAST-002",
                            estimability_first_issue,
                            affected="analysis configuration",
                        )
                else:
                    if (
                        matrix_result is not None
                        and matrix_result.estimability_status == "failed"
                    ):
                        detail = (
                            f"{matrix_result.estimability_error_code}: "
                            f"{matrix_result.estimability_message}"
                        )
                    elif matrix_result is not None:
                        detail = (
                            matrix_result.message
                            or (
                                "the helper did not report an estimability "
                                "result"
                            )
                        )
                    else:
                        detail = "design matrix was not built"
                    result.not_performed(
                        "DESIGN-CONTRAST-002",
                        (
                            "The declared contrast was accepted, but "
                            "contrast estimability could not be assessed: "
                            f"{detail}"
                        ),
                        affected="analysis configuration",
                        status="UNVERIFIED",
                    )
            elif contrast_status == "valid":
                result.not_performed(
                    "DESIGN-CONTRAST-002",
                    (
                        "The declared contrast was not accepted by "
                        "DESIGN-CONTRAST-001, so contrast estimability was "
                        "not assessed; differential_expression remains "
                        "held until an estimable contrast is declared."
                    ),
                    affected="analysis configuration",
                    status="UNVERIFIED",
                )
            else:
                result.not_performed(
                    "DESIGN-CONTRAST-002",
                    (
                        "The declared contrast was not validated by "
                        "DESIGN-CONTRAST-001, so contrast estimability was "
                        "not assessed; differential_expression remains "
                        "held until an estimable contrast is declared."
                    ),
                    affected="analysis configuration",
                    status="UNVERIFIED",
                )

        # V13 Step 4b: the nested LRT check stays NOT_PERFORMED, but when a
        # reduced formula was declared the reason records the computed rank
        # comparison (or the calculation failure/timeout). DESIGN-MODEL-003
        # NOT_PERFORMED is an unassessed prerequisite, so decisions.py holds
        # differential_expression automatically; no new hold rule is added
        # here (hold rules are Step 4c).
        if (
            reduced_formula_valid
            and matrix_result is not None
            and matrix_result.status == "ok"
        ):
            if matrix_result.reduced_status == "ok":
                model_003_reason = (
                    "V13 is not cleared: Step 2 checked design-matrix "
                    "dimensions, rank and residual df, Step 3a checked "
                    "explicit contrast direction and reference-level "
                    "assignment, and Step 4b built the reduced design matrix "
                    f"(rank_full={matrix_result.rank}, "
                    f"rank_reduced={matrix_result.reduced_rank}, "
                    f"nested={'yes' if matrix_result.nested else 'no'}, "
                    f"rank_difference={matrix_result.rank_difference}); "
                    "contrast estimability is assessed separately by "
                    "DESIGN-CONTRAST-002; the nested LRT check is not "
                    "implemented."
                )
            elif matrix_result.reduced_status == "failed":
                model_003_reason = (
                    "V13 is not cleared: the Step 4b reduced design matrix "
                    "calculation failed "
                    f"({matrix_result.reduced_error_code or 'REDUCED_DESIGN_FAILED'}"
                    f": {matrix_result.reduced_message}); the nested LRT "
                    "check is not implemented and contrast estimability is "
                    "assessed separately by DESIGN-CONTRAST-002; "
                    "differential_expression is held while this "
                    "prerequisite is unassessed."
                )
            else:
                model_003_reason = (
                    "V13 is not cleared: the reduced formula was validated "
                    "but the R helper reported reduced_status "
                    f"'{matrix_result.reduced_status}'; the nested LRT check "
                    "is not implemented and contrast estimability is "
                    "assessed separately by DESIGN-CONTRAST-002; "
                    "differential_expression is held while this prerequisite "
                    "is unassessed."
                )
        elif (
            reduced_formula_valid
            and matrix_result is not None
            and matrix_result.status != "ok"
        ):
            # The whole design-matrix build failed (helper failure or
            # timeout) while a reduced formula was declared: NOT_PERFORMED
            # with the failure reason, differential_expression held.
            model_003_reason = (
                "V13 is not cleared: the design matrix build did not succeed "
                f"({matrix_result.error_code or 'HELPER_FAILURE'}: "
                f"{matrix_result.message}), so the Step 4b reduced model "
                "comparison is NOT_PERFORMED; the nested LRT check is not "
                "implemented and contrast estimability is assessed "
                "separately by DESIGN-CONTRAST-002; "
                "differential_expression is held while this prerequisite is "
                "unassessed."
            )
        else:
            model_003_reason = (
                "V13 is not cleared: Step 2 checked design-matrix "
                "dimensions, rank and residual df, and Step 3a checked "
                "explicit contrast direction and reference-level assignment "
                "only; contrast estimability is assessed separately by "
                "DESIGN-CONTRAST-002; the nested LRT check is not "
                "implemented."
            )
        result.not_performed(
            "DESIGN-MODEL-003",
            model_003_reason,
            affected="analysis configuration",
            status="UNVERIFIED",
        )
    elif config.analysis_type in {"deseq2", "limma_processed"}:
        result.not_performed(
            "DESIGN-MODEL-003",
            (
                "V13 is not cleared: design_formula is required for "
                f"{config.analysis_type} analysis and was not supplied. Supply "
                "design_formula in the configuration; the validator will not "
                "guess a formula. Rank, residual df, contrast estimability and "
                "nested LRT checks are also not implemented."
            ),
            affected="analysis configuration",
            status="UNVERIFIED",
        )

    # These checks need resources that count-matrix v1 does not receive.
    result.not_performed(
        "A2-021",
        (
            "No FASTQ files are supplied with the count-matrix v1 input; "
            "FASTQ inventory and R1/R2 pairing are deferred to Phase 3."
        ),
        affected="FASTQ files",
    )
    result.not_performed(
        "A2-022",
        (
            "No repository accession or network lookup is configured in "
            "this deterministic v1 run."
        ),
        affected="repository records",
    )

    _run_rule(
        result,
        "A2-001",
        check_raw_header_duplicates,
        read_header(metadata_path),
        "Metadata",
        affected="metadata header",
        observed="Metadata header has no duplicate columns.",
    )
    _run_rule(
        result,
        "A2-001",
        check_raw_header_duplicates,
        read_header(counts_path),
        "Count matrix",
        affected="count matrix header",
        observed="Count-matrix header has no duplicate columns.",
    )

    has_sample_id = "sample_id" in md.columns
    has_condition = "condition" in md.columns
    has_batch = "batch" in md.columns
    has_replicate_id = "biological_replicate_id" in md.columns
    has_gene_id = "gene_id" in counts.columns

    missing = _run_rule(
        result,
        "A2-002",
        check_required_columns,
        md,
        config=config,
        affected="metadata schema",
        observed="All required metadata columns are present.",
        default=[],
    )
    _run_rule(
        result,
        "META-INPUT-001",
        check_input_provenance,
        md,
        config=config,
        affected="provenance fields",
        observed="Provenance fields are complete when required.",
    )
    _run_rule(
        result,
        "A2-003",
        check_rows,
        md,
        skip_fields=frozenset(missing),
        affected="metadata rows",
        observed="Every metadata row satisfies the value contract.",
    )
    _run_rule(
        result,
        "A2-004",
        check_duplicate_sample_ids,
        md,
        performed=has_sample_id,
        reason="Skipped because the sample_id column is missing.",
        affected="sample_id",
        observed="All sample IDs are unique.",
    )
    _run_rule(
        result,
        "A2-005",
        check_whitespace,
        md,
        affected="metadata fields",
        observed="No leading or trailing whitespace found.",
    )
    _run_rule(
        result,
        "META-NA-001",
        check_placeholders,
        md,
        config=config,
        affected="metadata fields",
        observed="No placeholder values found.",
    )
    _run_rule(
        result,
        "META-SEX-001",
        check_subject_sex_consistency,
        md,
        affected="subject_id",
        observed="Sex values are consistent within each subject.",
    )
    _run_rule(
        result,
        "A2-007",
        check_near_duplicate_levels,
        md,
        affected="metadata factor levels",
        observed="No case or spacing variants of factor levels found.",
    )
    _run_rule(
        result,
        "A2-008",
        check_recommended,
        md,
        affected="recommended metadata fields",
        observed="Recommended fields are present and filled.",
    )
    _run_rule(
        result,
        "A2-009",
        check_organism,
        md,
        performed="organism" in md.columns,
        reason="Skipped because the organism column is missing.",
        affected="organism",
        observed="Organism is within supported scope.",
    )
    _run_rule(
        result,
        "A2-010",
        check_strandedness,
        md,
        performed="strandedness" in md.columns,
        reason="Skipped because the strandedness column is missing.",
        affected="strandedness",
        observed="Strandedness is resolved.",
    )
    _run_rule(
        result,
        "A2-011",
        check_condition,
        md,
        performed=has_condition,
        reason="Skipped because the condition column is missing.",
        affected="condition",
        observed="Condition levels and group sizes are usable.",
    )
    _run_rule(
        result,
        "A2-012",
        check_replicates,
        md,
        performed=has_replicate_id and has_condition,
        reason=(
            "Skipped because biological_replicate_id or condition is missing."
        ),
        affected="biological_replicate_id",
        observed="Each condition has at least two biological replicates.",
    )
    _run_rule(
        result,
        "A2-013",
        check_batch,
        md,
        performed=has_batch and has_condition,
        reason="Skipped because batch or condition is missing.",
        affected="batch",
        observed="Batch is not confounded with condition.",
    )

    _run_rule(
        result,
        "DESIGN-PAIR-002",
        check_pairing_declaration,
        md,
        config=config,
        affected="analysis configuration",
        observed="Pairing declaration is consistent with design_type.",
    )

    unit_column = config.pairing_variable or "biological_replicate_id"
    design_performed = has_condition and unit_column in md.columns
    if design_performed:
        first_issue = len(result.issues)
        ok, evaluated = _guard_direct(
            result,
            "DESIGN-REP-001",
            check_design_replicates,
            md,
            config=config,
            affected="condition groups",
        )
        if not ok:
            for design_rule in ("DESIGN-REP-002", "DESIGN-REP-003"):
                result.not_performed(
                    design_rule,
                    "Not performed because the design-replicate check failed.",
                    affected="condition groups",
                )
        elif evaluated == 0:
            for design_rule in (
                "DESIGN-REP-001",
                "DESIGN-REP-002",
                "DESIGN-REP-003",
            ):
                result.not_performed(
                    design_rule,
                    "Skipped because no non-empty condition group was found.",
                    affected="condition groups",
                )
        else:
            fired = {
                issue.rule_id
                for issue in result.issues[first_issue:]
            }
            if "DESIGN-REP-001" in fired:
                design_rule = "DESIGN-REP-001"
            elif "DESIGN-REP-002" in fired:
                design_rule = "DESIGN-REP-002"
            else:
                design_rule = "DESIGN-REP-003"
            result.record_check(
                design_rule,
                first_issue,
                affected="condition groups",
                observed="Independent units were counted per condition group.",
            )
    else:
        for design_rule in (
            "DESIGN-REP-001",
            "DESIGN-REP-002",
            "DESIGN-REP-003",
        ):
            result.not_performed(
                design_rule,
                (
                    "Skipped because condition or the independent-unit column "
                    f"'{unit_column}' is missing."
                ),
                affected="condition groups",
            )

    first_issue = len(result.issues)
    ok, evaluated = _guard_direct(
        result,
        "DESIGN-REP-004",
        check_design_subject_reuse,
        md,
        affected="subject_id",
    )
    # A zero return means the check already recorded NOT_PERFORMED and its reason.
    if ok and evaluated:
        result.record_check(
            "DESIGN-REP-004",
            first_issue,
            affected="subject_id",
            observed="Subject reuse was counted within each condition.",
        )

    if config.design_type != "paired":
        result.not_performed(
            "DESIGN-PAIR-001",
            (
                "Skipped because design_type is 'unpaired'; paired "
                "completeness is not applicable."
            ),
            affected="paired subjects",
        )
    elif not (has_condition and config.pairing_variable in md.columns):
        result.not_performed(
            "DESIGN-PAIR-001",
            (
                "Skipped because condition or pairing_variable "
                f"'{config.pairing_variable}' is missing."
            ),
            affected="paired subjects",
        )
    else:
        first_issue = len(result.issues)
        ok, evaluated = _guard_direct(
            result,
            "DESIGN-PAIR-001",
            check_design_pairs,
            md,
            config=config,
            affected=config.pairing_variable,
        )
        if not ok:
            pass
        elif evaluated:
            result.record_check(
                "DESIGN-PAIR-001",
                first_issue,
                affected=config.pairing_variable,
                observed="Complete pairs were counted across condition levels.",
            )
        else:
            result.not_performed(
                "DESIGN-PAIR-001",
                (
                    "Skipped because fewer than two non-empty condition "
                    "levels were found; there is no pair contrast."
                ),
                affected="paired subjects",
            )

    processed = is_processed_input(config)
    if processed:
        first_issue = len(result.issues)
        ok, _ = _guard_direct(
            result,
            "PROCESSING-001",
            check_processing_description,
            config=config,
            affected="analysis configuration",
        )
        if ok:
            result.record_check(
                "PROCESSING-001",
                first_issue,
                affected="analysis configuration",
                observed="Processed input has a processing description.",
            )
    else:
        result.not_performed(
            "PROCESSING-001",
            (
                "Skipped because the declared input is not processed; a "
                "processing description is not required."
            ),
            affected="analysis configuration",
        )

    transposed = _run_rule(
        result,
        "A2-015",
        check_transposed_matrix,
        md,
        counts,
        affected="count matrix",
        observed="Count matrix is genes-by-samples.",
        default=False,
    )

    def processed_skip_reason(label: str) -> str:
        if config.analysis_type == "limma_processed":
            return (
                "Not applicable: analysis_type is limma_processed; the "
                f"{label} check is skipped for processed input."
            )
        return (
            f"Not applicable: input_data_type is {config.input_data_type}; "
            f"the {label} check is skipped for processed input."
        )

    def run_count_profile_check(rule_id: str, check, label: str) -> None:
        if processed:
            result.not_performed(
                rule_id,
                processed_skip_reason(label),
                affected="count matrix",
            )
            return
        first_issue = len(result.issues)
        ok, evaluated = _guard_direct(
            result,
            rule_id,
            check,
            counts,
            config=config,
            affected="count matrix",
        )
        if not ok:
            return
        if evaluated:
            result.record_check(
                rule_id,
                first_issue,
                affected="count matrix",
                observed=f"{label} check completed.",
            )
        elif rule_id == "DATA-INT-001" and config.input_data_type != "raw_counts":
            result.not_performed(
                rule_id,
                (
                    "Not applicable: the integer check applies only to "
                    "raw_counts; estimated_counts may be fractional."
                ),
                affected="count matrix",
            )
        elif config.input_data_type not in {"raw_counts", "estimated_counts"}:
            result.not_performed(
                rule_id,
                (
                    f"Not applicable: input_data_type is "
                    f"{config.input_data_type}; the {label} check applies only "
                    "to count-like input."
                ),
                affected="count matrix",
            )
        else:
            result.not_performed(
                rule_id,
                (
                    f"Could not run the {label} check because the matrix has "
                    "no usable numeric and finite sample columns."
                ),
                affected="count matrix",
            )

    if transposed:
        result.not_performed(
            "A2-014",
            "Skipped because TRANSPOSED_MATRIX was detected; transpose first.",
            affected="count matrix",
        )
        result.not_performed(
            "A2-016",
            "Skipped because the count matrix is transposed.",
            affected="sample IDs",
        )
        result.not_performed(
            "A2-017",
            "Skipped because the count matrix is transposed.",
            affected="count matrix",
        )
        result.not_performed(
            "A2-018",
            "Skipped because the count matrix is transposed.",
            affected="gene_id",
        )
        for rule_id in (
            "DATA-INPUT-001",
            "DATA-INT-001",
            "DATA-GENEID-001",
            "DATA-SUMMARY-001",
            "DATA-RAW-001",
            "DATA-LIBSIZE-001",
            "DATA-SIZEFACTOR-001",
            "DATA-DIST-001",
            "DATA-MISS-001",
        ):
            result.not_performed(
                rule_id,
                "Skipped because the count matrix is transposed.",
                affected="count matrix",
            )
    else:
        _run_rule(
            result,
            "A2-014",
            check_gene_column,
            counts,
            affected="count matrix",
            observed="Count matrix has a gene_id column.",
        )
        _run_rule(
            result,
            "A2-016",
            check_id_matching,
            md,
            counts,
            performed=has_sample_id and has_gene_id,
            reason=(
                "Skipped because sample_id or gene_id is missing."
            ),
            affected="sample IDs",
            observed="Metadata and matrix sample IDs match exactly.",
        )
        _run_rule(
            result,
            "A2-017",
            check_counts_values,
            counts,
            config=config,
            performed=has_gene_id,
            reason="Skipped because the gene_id column is missing.",
            affected="count matrix",
            observed="Count values are numeric and finite.",
        )
        if not has_gene_id:
            for rule_id in (
                "DATA-INPUT-001",
                "DATA-INT-001",
                "DATA-RAW-001",
                "DATA-LIBSIZE-001",
                "DATA-SIZEFACTOR-001",
                "DATA-DIST-001",
                "DATA-MISS-001",
            ):
                result.not_performed(
                    rule_id,
                    "Skipped because the gene_id column is missing.",
                    affected="count matrix",
                )
        else:
            if config.input_data_type == "fastq":
                result.not_performed(
                    "DATA-INPUT-001",
                    (
                        "Declared input is FASTQ; the count-matrix value comparison "
                        "is not applicable in count-matrix v1."
                    ),
                    affected="count matrix",
                )
            else:
                first_issue = len(result.issues)
                ok, evaluated = _guard_direct(
                    result,
                    "DATA-INPUT-001",
                    check_data_input,
                    counts,
                    config=config,
                    affected="count matrix",
                )
                if not ok:
                    pass
                elif evaluated:
                    result.record_check(
                        "DATA-INPUT-001",
                        first_issue,
                        affected="count matrix",
                        observed="Declared input type was compared with observed values.",
                    )
                else:
                    result.not_performed(
                        "DATA-INPUT-001",
                        (
                            "Could not compare the declared input type because the "
                            "matrix has no usable numeric sample columns."
                        ),
                        affected="count matrix",
                    )

            run_count_profile_check(
                "DATA-INT-001", check_integer_counts, "integer"
            )
            run_count_profile_check(
                "DATA-RAW-001", check_raw_counts, "raw-count"
            )
            run_count_profile_check(
                "DATA-LIBSIZE-001", check_library_sizes, "library-size"
            )
            run_count_profile_check(
                "DATA-SIZEFACTOR-001", check_size_factors, "size-factor"
            )

            if not processed:
                result.not_performed(
                    "DATA-DIST-001",
                    (
                        "Skipped because the input is not processed; the "
                        "per-sample MAD distribution check applies to processed input."
                    ),
                    affected="count matrix",
                )
            else:
                first_issue = len(result.issues)
                evaluated = check_processed_distribution(counts, result, config)
                if evaluated:
                    result.record_check(
                        "DATA-DIST-001",
                        first_issue,
                        affected="count matrix",
                        observed=(
                            "Per-sample medians were compared with the median "
                            "of sample medians."
                        ),
                    )
                else:
                    result.not_performed(
                        "DATA-DIST-001",
                        (
                            "Could not run the per-sample distribution check "
                            "because the matrix has no usable numeric and finite "
                            "sample columns."
                        ),
                        affected="count matrix",
                    )

            if not processed:
                result.not_performed(
                    "DATA-MISS-001",
                    (
                        "Skipped because the input is not processed; "
                        "missing-expression review applies to processed input."
                    ),
                    affected="count matrix",
                )
            else:
                first_issue = len(result.issues)
                evaluated = check_missing_expression(counts, result, config)
                if evaluated:
                    result.record_check(
                        "DATA-MISS-001",
                        first_issue,
                        affected="count matrix",
                        observed=(
                            "Missing expression cells were counted for the "
                            "processed matrix."
                        ),
                    )
                else:
                    result.not_performed(
                        "DATA-MISS-001",
                        (
                            "Could not count missing expression cells because "
                            "the matrix has no sample columns."
                        ),
                        affected="count matrix",
                    )

        _run_rule(
            result,
            "A2-018",
            check_duplicate_genes,
            counts,
            performed=has_gene_id,
            reason="Skipped because the gene_id column is missing.",
            affected="gene_id",
            observed="Gene IDs are unique.",
        )

        _run_rule(
            result,
            "DATA-GENEID-001",
            check_gene_id_versions,
            counts,
            performed=has_gene_id,
            reason="Skipped because the gene_id column is missing.",
            affected="gene_id",
            observed="Gene ID version suffixes were counted.",
        )

        _run_rule(
            result,
            "DATA-SUMMARY-001",
            check_summary_rows,
            counts,
            performed=has_gene_id,
            reason="Skipped because the gene_id column is missing.",
            affected="gene_id",
            observed="No aligner/quantifier summary rows in gene_id.",
        )

    if identity_manifest is None:
        result.not_performed(
            "IDENTITY-001",
            (
                "Sample identity verification not performed: no trusted "
                "identity manifest was supplied, so sample identity remains "
                "unverified."
            ),
            affected="count matrix",
            status="UNVERIFIED",
        )
    elif transposed:
        result.not_performed(
            "IDENTITY-001",
            "Skipped because the count matrix is transposed.",
            affected="count matrix",
        )
    else:
        _run_rule(
            result,
            "IDENTITY-001",
            check_identity_manifest,
            counts,
            Path(identity_manifest),
            affected="count matrix",
            observed="Sample identity fingerprints match the trusted manifest.",
        )

    if processed:
        result.not_performed(
            "DATA-TMM-001",
            (
                "Not applicable: TMM normalization is not run for processed "
                "input; the values are already normalized or transformed."
            ),
            affected="count matrix",
        )
    else:
        result.not_performed(
            "DATA-TMM-001",
            (
                "Not performed in count-matrix v1: TMM is an edgeR-specific "
                "normalization diagnostic delegated to the analysis engine."
            ),
            affected="count matrix",
        )

    _run_rule(
        result,
        "A2-019",
        add_summary,
        md,
        counts,
        layout_unrecognized=transposed or not has_gene_id,
        affected="dataset",
        observed="Dataset dimensions recorded.",
    )
    if result.errors:
        result.check_error(
            "A2-020",
            "One or more checks raised an exception; see the ERROR check(s).",
            affected="validator",
            add_issue=False,
        )
    else:
        result.record_check(
            "A2-020",
            len(result.issues),
            affected="validator",
            observed="Validator completed and produced a verdict.",
        )

    sample_columns = matrix_sample_ids(counts) if has_gene_id else []
    if transposed or not has_gene_id:
        dataset = {
            "metadata_rows": len(md),
            "metadata_fields": len(md.columns),
            "matrix_samples": None,
            "genes": None,
        }
    else:
        dataset = {
            "metadata_rows": len(md),
            "metadata_fields": len(md.columns),
            "matrix_samples": len(sample_columns),
            "genes": len(counts),
        }
    audit_path, report_path, audit = _write_outputs(
        result,
        out,
        metadata_path,
        counts_path,
        dataset=dataset,
        config=config,
        identity_manifest=identity_manifest,
        r_environment=r_environment,
        design_matrix=design_matrix_record,
    )

    if result.errors:
        failing = [check for check in result.errors if check.rule_id != "A2-020"]
        print(f"ERROR: {len(failing)} check(s) could not complete.")
        print(f"Report: {report_path}")
        print(f"Audit:  {audit_path}")
        return 2

    dictionary_path = write_data_dictionary(out)

    release_decision = audit["release_decision"]
    if release_decision["decision"] == "HOLD":
        # Release gate: a held task must never leave a file that looks like an
        # approved metadata export (the stale file was removed at run start).
        stale_clean = out / "metadata_clean.tsv"
        if stale_clean.exists():
            stale_clean.unlink()
        if result.blocking:
            print(f"FAIL: {len(result.blocking)} blocking issue(s).")
        else:
            print(
                "FAIL: release decision Hold; metadata_clean.tsv was not written."
            )
        print(f"Report: {report_path}")
        print(f"Audit:  {audit_path}")
        print(f"Dictionary: {dictionary_path}")
        return 1

    clean_path = out / "metadata_clean.tsv"
    md.to_csv(clean_path, sep="\t", index=False)
    print("PASS: no blocking issues.")
    print(f"Report:     {report_path}")
    print(f"Audit:      {audit_path}")
    print(f"Clean file: {clean_path}")
    print(f"Dictionary: {dictionary_path}")
    return 0


def _parse_cli_contrast(
    contrast: str | None,
    column: str | None,
    numerator: str | None,
    denominator: str | None,
) -> Mapping[str, str] | None:
    split_given = (column, numerator, denominator)
    if contrast is not None and any(
        value is not None for value in split_given
    ):
        raise ConfigError(
            "Use either --contrast COLUMN=NUMERATOR/DENOMINATOR or the "
            "--contrast-column/--contrast-numerator/--contrast-denominator "
            "options, not both."
        )
    if contrast is not None:
        if contrast.count("=") != 1 or contrast.count("/") != 1:
            raise ConfigError(
                "Invalid --contrast value: expected "
                "COLUMN=NUMERATOR/DENOMINATOR with exactly one '=' and one '/'."
            )
        col, rest = contrast.split("=")
        num, den = rest.split("/")
        if not col or not num or not den:
            raise ConfigError(
                "Invalid --contrast value: column, numerator (test group) and "
                "denominator (reference group) must all be non-empty."
            )
        return {"column": col, "numerator": num, "denominator": den}
    if any(value is not None for value in split_given):
        if any(value is None or value == "" for value in split_given):
            raise ConfigError(
                "Incomplete contrast options: --contrast-column, "
                "--contrast-numerator and --contrast-denominator must all be "
                "provided together; alternatively use --contrast "
                "COLUMN=NUMERATOR/DENOMINATOR."
            )
        return {
            "column": str(column),
            "numerator": str(numerator),
            "denominator": str(denominator),
        }
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Agent 2: deterministic data and metadata audit (v0.1).",
        epilog=config_help(),
    )
    parser.add_argument("--metadata", required=True, help="Path to metadata TSV.")
    parser.add_argument(
        "--counts", required=True, help="Path to genes-by-samples count-matrix TSV."
    )
    parser.add_argument("--out", default="reports/latest", help="Output directory.")
    parser.add_argument(
        "--config",
        help=(
            "YAML file with analysis_type, input_data_type, design_variables, "
            "design_type and optional pairing_variable/processing_description."
        ),
    )
    parser.add_argument(
        "--analysis-type", choices=ANALYSIS_TYPES, help="Declared analysis type."
    )
    parser.add_argument(
        "--input-data-type",
        choices=INPUT_DATA_TYPES,
        help="Declared input data type.",
    )
    parser.add_argument(
        "--design-variable",
        dest="design_variables",
        action="append",
        metavar="NAME",
        help="Design variable column; repeat for each variable.",
    )
    parser.add_argument(
        "--design-type",
        choices=DESIGN_TYPES,
        help="Paired or unpaired design (mandatory).",
    )
    parser.add_argument(
        "--pairing-variable",
        help="Column that identifies paired subjects; required when design_type=paired.",
    )
    parser.add_argument(
        "--processing-description",
        help="Free-text normalization/transformation for processed input.",
    )
    parser.add_argument(
        "--outlier-mad",
        type=float,
        help="MAD threshold for the processed per-sample distribution check (default 3.0).",
    )
    parser.add_argument(
        "--design-formula",
        help=(
            "Right-hand-side-only design formula validated in R before "
            "evaluation (for example '~ batch + condition')."
        ),
    )
    parser.add_argument(
        "--reduced-formula",
        help=(
            "Optional right-hand-side-only reduced formula validated in R "
            "before evaluation with the same safe subset as --design-formula "
            "(requires --design-formula; for example '~ batch'). Nesting, "
            "rank and LRT checks are not implemented yet."
        ),
    )
    parser.add_argument(
        "--rscript-path",
        help="Configured Rscript executable path; otherwise RSCRIPT then PATH.",
    )
    parser.add_argument(
        "--column-type",
        dest="column_types",
        action="append",
        metavar="COLUMN=TYPE",
        help=(
            "Declare a metadata column as factor or numeric for the design "
            "matrix; repeat for each column."
        ),
    )
    parser.add_argument(
        "--contrast",
        metavar="COLUMN=NUMERATOR/DENOMINATOR",
        help=(
            "Explicit DESeq2 contrast direction: factor column, numerator "
            "(test group) and denominator (reference group), for example "
            "condition=drug/vehicle; denominator becomes the reference level."
        ),
    )
    parser.add_argument(
        "--contrast-column",
        help="Contrast factor column (use with the numerator/denominator flags).",
    )
    parser.add_argument(
        "--contrast-numerator",
        help="Contrast numerator (test group) level.",
    )
    parser.add_argument(
        "--contrast-denominator",
        help="Contrast denominator (reference group) level.",
    )
    parser.add_argument(
        "--identity-manifest",
        help=(
            "Trusted genes-by-samples TSV identity manifest built from "
            "per-sample source values; required to verify sample identity."
        ),
    )
    args = parser.parse_args(argv)
    try:
        contrast = _parse_cli_contrast(
            args.contrast,
            args.contrast_column,
            args.contrast_numerator,
            args.contrast_denominator,
        )
    except ConfigError as exc:
        out = Path(args.out)
        try:
            out.mkdir(parents=True, exist_ok=True)
            for stale_name in ("metadata_clean.tsv", "data_dictionary.md"):
                stale = out / stale_name
                if stale.exists():
                    stale.unlink()
        except OSError as write_exc:
            print(
                f"ERROR: Cannot prepare output directory '{out}' "
                f"or remove stale outputs: {write_exc}"
            )
            return 2
        return _write_error(
            exc,
            out,
            Path(args.metadata),
            Path(args.counts),
            None,
            "Invalid analysis configuration",
            identity_manifest=args.identity_manifest,
        )
    column_types: Any = None
    if args.column_types is not None:
        parsed_types: dict[str, str] = {}
        valid = True
        for item in args.column_types:
            if "=" not in item:
                valid = False
                break
            name, kind = item.split("=", 1)
            name = name.strip()
            kind = kind.strip()
            if not name or not kind:
                valid = False
                break
            parsed_types[name] = kind
        column_types = parsed_types if valid else list(args.column_types)
    return run(
        Path(args.metadata),
        Path(args.counts),
        Path(args.out),
        config_path=args.config,
        analysis_type=args.analysis_type,
        input_data_type=args.input_data_type,
        design_variables=args.design_variables,
        pairing_variable=args.pairing_variable,
        design_type=args.design_type,
        processing_description=args.processing_description,
        outlier_mad=args.outlier_mad,
        design_formula=args.design_formula,
        reduced_formula=args.reduced_formula,
        rscript_path=args.rscript_path,
        column_types=column_types,
        contrast=contrast,
        identity_manifest=args.identity_manifest,
    )


if __name__ == "__main__":
    sys.exit(main())
