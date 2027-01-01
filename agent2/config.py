"""Mandatory analysis configuration for Agent 2.

The validator never guesses what analysis is being prepared. The caller must
declare the analysis type, the input data type, and the design variables.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import yaml

ANALYSIS_TYPES = ("deseq2", "edger", "limma_voom", "limma_processed")
# T30: methods with an implemented preflight adapter in this validator.
# edger/limma_voom remain accepted config tokens but have no verified adapter,
# so the requested fit is marked not assessed and held.
VERIFIED_ANALYSIS_ADAPTERS = ("deseq2", "limma_processed")
DESIGN_TYPES = ("unpaired", "paired")
COLUMN_TYPE_DECLARATIONS = ("factor", "numeric")
CONTRAST_KEYS = ("column", "numerator", "denominator")
INPUT_DATA_TYPES = (
    "raw_counts",
    "estimated_counts",
    "cpm",
    "fpkm",
    "tpm",
    "log2_expression",
    "vst_rlog",
    "fastq",
)

REQUIRED_CONFIG_KEYS = (
    "analysis_type",
    "input_data_type",
    "design_variables",
    "design_type",
)


class ConfigError(ValueError):
    """Raised when the mandatory audit configuration is missing or invalid."""


def has_verified_adapter(analysis_type: str | None) -> bool:
    """Return whether the declared method has an implemented adapter."""
    return analysis_type in VERIFIED_ANALYSIS_ADAPTERS


@dataclass(frozen=True)
class AuditConfig:
    analysis_type: str
    input_data_type: str
    design_variables: tuple[str, ...]
    pairing_variable: str | None = None
    processing_description: str | None = None
    outlier_mad: float = 3.0
    # Keyword-only so older positional calls cannot silently set the wrong field.
    design_type: str = field(kw_only=True)
    design_formula: str | None = field(default=None, kw_only=True)
    # V13 Step 4a: optional reduced formula declared alongside the design
    # formula. Validation only; nesting/rank/LRT checks are not implemented.
    reduced_formula: str | None = field(default=None, kw_only=True)
    rscript_path: str | None = field(default=None, kw_only=True)
    column_types: Mapping[str, str] = field(
        default_factory=dict, kw_only=True
    )
    contrast: Mapping[str, str] | None = field(default=None, kw_only=True)

    def to_dict(self) -> dict[str, Any]:
        column_types = (
            {key: self.column_types[key] for key in sorted(self.column_types)}
            if isinstance(self.column_types, Mapping)
            else self.column_types
        )
        result: dict[str, Any] = {
            "analysis_type": self.analysis_type,
            "input_data_type": self.input_data_type,
            "design_variables": list(self.design_variables),
            "design_type": self.design_type,
            "pairing_variable": self.pairing_variable,
            "processing_description": self.processing_description,
            "outlier_mad": self.outlier_mad,
            "design_formula": self.design_formula,
            "rscript_path": self.rscript_path,
            "column_types": column_types,
        }
        # Backward compatibility: configs without a contrast keep the exact
        # earlier audit["config"] shape; a declared contrast is recorded.
        if self.contrast is not None:
            if isinstance(self.contrast, Mapping):
                result["contrast"] = {
                    key: self.contrast.get(key) for key in CONTRAST_KEYS
                }
            else:
                result["contrast"] = self.contrast
        # Backward compatibility: configs without a reduced formula keep the
        # exact earlier audit["config"] shape; a declared reduced formula is
        # recorded (V13 Step 4a).
        if self.reduced_formula is not None:
            result["reduced_formula"] = self.reduced_formula
        return result


def _config_error(message: str) -> ConfigError:
    return ConfigError(message)


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise _config_error(f"Cannot read config file '{path}': {exc}") from exc
    except yaml.YAMLError as exc:
        raise _config_error(f"Invalid YAML in config file '{path}': {exc}") from exc
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise _config_error(
            f"Config file '{path}' must contain a mapping with the keys "
            f"{', '.join(REQUIRED_CONFIG_KEYS)}."
        )
    return raw


def _normalize_design_variables(values: Iterable[str] | None) -> tuple[str, ...]:
    if values is None:
        return ()
    if isinstance(values, str):
        raise _config_error(
            "design_variables must be a list of column names, not a single string."
        )
    result: list[str] = []
    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise _config_error(
                "design_variables must contain non-empty column names."
            )
        result.append(value.strip())
    return tuple(result)


def _normalize_contrast(value: Any) -> dict[str, str] | None:
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise _config_error(
            "contrast must be a mapping with keys column, numerator "
            "(test group) and denominator (reference group). Use "
            "--contrast COLUMN=NUMERATOR/DENOMINATOR (or --contrast-column, "
            "--contrast-numerator and --contrast-denominator) or YAML "
            "contrast: {column, numerator, denominator}."
        )
    keys = list(value.keys())
    unknown = sorted(str(key) for key in keys if key not in CONTRAST_KEYS)
    if unknown:
        raise _config_error(
            "contrast contains unknown key(s): "
            + ", ".join(unknown)
            + ". Use only column, numerator and denominator."
        )
    missing = [key for key in CONTRAST_KEYS if key not in value]
    if missing:
        raise _config_error(
            "contrast is missing required key(s): "
            + ", ".join(missing)
            + ". Provide column, numerator (test group) and denominator "
            "(reference group)."
        )
    normalized: dict[str, str] = {}
    for key in CONTRAST_KEYS:
        item = value[key]
        if not isinstance(item, str) or not item.strip():
            raise _config_error(
                f"contrast.{key} must be a non-empty string."
            )
        if item != item.strip():
            raise _config_error(
                f"contrast.{key} must not have leading or trailing whitespace."
            )
        normalized[key] = item
    return normalized


def validate_config(config: AuditConfig) -> AuditConfig:
    """Validate an already constructed config object."""
    if not isinstance(config, AuditConfig):
        raise _config_error("A valid AuditConfig object is required.")
    if not isinstance(config.analysis_type, str) or (
        config.analysis_type not in ANALYSIS_TYPES
    ):
        raise _config_error(
            f"analysis_type must be one of {', '.join(ANALYSIS_TYPES)}; "
            f"got '{config.analysis_type}'."
        )
    if not isinstance(config.input_data_type, str) or (
        config.input_data_type not in INPUT_DATA_TYPES
    ):
        raise _config_error(
            f"input_data_type must be one of {', '.join(INPUT_DATA_TYPES)}; "
            f"got '{config.input_data_type}'."
        )
    if not isinstance(config.design_type, str) or (
        config.design_type not in DESIGN_TYPES
    ):
        raise _config_error(
            f"design_type must be one of {', '.join(DESIGN_TYPES)}; "
            f"got '{config.design_type}'."
        )
    if config.design_type == "paired" and not config.pairing_variable:
        raise _config_error(
            "design_type is 'paired', but pairing_variable is missing. "
            "Provide the subject column with --pairing-variable or in the YAML config."
        )
    if not config.design_variables:
        raise _config_error(
            "design_variables is mandatory and must contain at least one column."
        )
    if any(
        not isinstance(v, str) or not v.strip() for v in config.design_variables
    ):
        raise _config_error(
            "design_variables must contain non-empty column names."
        )
    if config.pairing_variable is not None and (
        not isinstance(config.pairing_variable, str)
        or not config.pairing_variable.strip()
    ):
        raise _config_error("pairing_variable must be non-empty when supplied.")
    if config.processing_description is not None and not isinstance(
        config.processing_description, str
    ):
        raise _config_error(
            "processing_description must be free text when supplied."
        )
    if isinstance(config.outlier_mad, bool) or not isinstance(
        config.outlier_mad, (int, float)
    ):
        raise _config_error("outlier_mad must be a positive number.")
    if config.outlier_mad <= 0:
        raise _config_error("outlier_mad must be greater than zero.")
    if config.design_formula is not None and (
        not isinstance(config.design_formula, str)
        or not config.design_formula.strip()
    ):
        raise _config_error(
            "design_formula must be a non-empty string when supplied."
        )
    if config.reduced_formula is not None and (
        not isinstance(config.reduced_formula, str)
        or not config.reduced_formula.strip()
    ):
        raise _config_error(
            "reduced_formula must be a non-empty string when supplied."
        )
    if config.reduced_formula is not None and config.design_formula is None:
        raise _config_error(
            "reduced_formula requires design_formula: supply both formulas or "
            "neither. The validator will not guess or derive a reduced formula "
            "from the design formula."
        )
    if config.rscript_path is not None and (
        not isinstance(config.rscript_path, str)
        or not config.rscript_path.strip()
    ):
        raise _config_error(
            "rscript_path must be a non-empty path or command when supplied."
        )
    if not isinstance(config.column_types, Mapping):
        raise _config_error(
            "column_types must be a mapping of column name to 'factor' or "
            "'numeric'."
        )
    for name, kind in config.column_types.items():
        if (
            not isinstance(name, str)
            or not name.strip()
            or name != name.strip()
        ):
            raise _config_error(
                "column_types keys must be non-empty column names without "
                "leading or trailing whitespace."
            )
        if not isinstance(kind, str) or kind not in COLUMN_TYPE_DECLARATIONS:
            raise _config_error(
                "column_types values must be one of "
                f"{", ".join(COLUMN_TYPE_DECLARATIONS)}; got '{kind}' for "
                f"column '{name}'."
            )
    _normalize_contrast(config.contrast)
    return config


def resolve_config(
    *,
    config_path: Path | None = None,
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
) -> AuditConfig:
    """Merge a YAML file with CLI overrides and validate the result.

    CLI values win over file values. A missing mandatory value is an error; no
    default is applied except for the documented ``outlier_mad`` default.
    """
    file_values: dict[str, Any] = {}
    if config_path is not None:
        file_values = _read_yaml(Path(config_path))

    chosen_analysis = (
        analysis_type
        if analysis_type is not None
        else file_values.get("analysis_type")
    )
    chosen_input = (
        input_data_type
        if input_data_type is not None
        else file_values.get("input_data_type")
    )
    chosen_design = (
        design_variables
        if design_variables is not None
        else file_values.get("design_variables")
    )
    chosen_pairing = (
        pairing_variable
        if pairing_variable is not None
        else file_values.get("pairing_variable")
    )
    chosen_design_type = (
        design_type
        if design_type is not None
        else file_values.get("design_type")
    )
    chosen_description = (
        processing_description
        if processing_description is not None
        else file_values.get("processing_description")
    )
    chosen_outlier_mad = (
        outlier_mad
        if outlier_mad is not None
        else file_values.get("outlier_mad", 3.0)
    )
    chosen_formula = (
        design_formula
        if design_formula is not None
        else file_values.get("design_formula")
    )
    chosen_reduced = (
        reduced_formula
        if reduced_formula is not None
        else file_values.get("reduced_formula")
    )
    chosen_rscript = (
        rscript_path
        if rscript_path is not None
        else file_values.get("rscript_path")
    )
    file_column_types = file_values.get("column_types", {})
    if file_column_types is None:
        file_column_types = {}
    if not isinstance(file_column_types, Mapping):
        raise _config_error(
            "column_types in the config file must be a mapping of column name "
            "to 'factor' or 'numeric'."
        )
    if column_types is not None and not isinstance(column_types, Mapping):
        raise _config_error(
            "column_types must be a mapping of column name to 'factor' or "
            "'numeric'."
        )
    chosen_column_types: dict[str, Any] = dict(file_column_types)
    if column_types is not None:
        chosen_column_types.update(column_types)
    if contrast is not None:
        chosen_contrast: Any = contrast
    elif "contrast" in file_values:
        chosen_contrast = file_values.get("contrast")
    elif any(
        key in file_values
        for key in (
            "contrast_column",
            "contrast_numerator",
            "contrast_denominator",
        )
    ):
        chosen_contrast = {
            "column": file_values.get("contrast_column"),
            "numerator": file_values.get("contrast_numerator"),
            "denominator": file_values.get("contrast_denominator"),
        }
        if any(value is None for value in chosen_contrast.values()):
            chosen_contrast = {
                key: value
                for key, value in chosen_contrast.items()
                if value is not None
            }
    else:
        chosen_contrast = None
    normalized_contrast = _normalize_contrast(chosen_contrast)

    missing = [
        key
        for key, value in (
            ("analysis_type", chosen_analysis),
            ("input_data_type", chosen_input),
            ("design_variables", chosen_design),
            ("design_type", chosen_design_type),
        )
        if value is None or (key == "design_variables" and not value)
    ]
    if missing:
        raise _config_error(
            "Missing mandatory configuration: "
            + ", ".join(missing)
            + ". Provide "
            + ", ".join(
                {
                    "analysis_type": "--analysis-type",
                    "input_data_type": "--input-data-type",
                    "design_variables": "--design-variable",
                    "design_type": "--design-type",
                }[key]
                for key in missing
            )
            + " or a YAML file with these keys."
        )

    if not isinstance(chosen_analysis, str) or not chosen_analysis.strip():
        raise _config_error("analysis_type must be a non-empty string.")
    if not isinstance(chosen_input, str) or not chosen_input.strip():
        raise _config_error("input_data_type must be a non-empty string.")
    if not isinstance(chosen_design_type, str) or not chosen_design_type.strip():
        raise _config_error("design_type must be a non-empty string.")

    normalized_design = _normalize_design_variables(chosen_design)
    if chosen_pairing is not None and not isinstance(chosen_pairing, str):
        raise _config_error(
            "pairing_variable must be a string column name when supplied."
        )
    chosen_pairing = (
        chosen_pairing.strip()
        if chosen_pairing is not None and chosen_pairing.strip()
        else None
    )
    if chosen_description is not None and not isinstance(
        chosen_description, str
    ):
        raise _config_error(
            "processing_description must be free text when supplied."
        )
    chosen_description = (
        chosen_description.strip()
        if isinstance(chosen_description, str) and chosen_description.strip()
        else None
    )
    if isinstance(chosen_formula, str):
        chosen_formula = chosen_formula.strip()
    if isinstance(chosen_reduced, str):
        chosen_reduced = chosen_reduced.strip()
    if isinstance(chosen_rscript, str):
        stripped_rscript = chosen_rscript.strip()
        chosen_rscript = str(Path(stripped_rscript)) if stripped_rscript else ""

    return validate_config(
        AuditConfig(
            analysis_type=chosen_analysis.strip(),
            input_data_type=chosen_input.strip(),
            design_variables=normalized_design,
            pairing_variable=chosen_pairing,
            processing_description=chosen_description,
            outlier_mad=chosen_outlier_mad,
            design_type=chosen_design_type.strip(),
            design_formula=chosen_formula,
            reduced_formula=chosen_reduced,
            rscript_path=chosen_rscript,
            column_types=chosen_column_types,
            contrast=normalized_contrast,
        )
    )


def config_help() -> str:
    return (
        "Mandatory config: --analysis-type {"
        + "|".join(ANALYSIS_TYPES)
        + "}, --input-data-type {"
        + "|".join(INPUT_DATA_TYPES)
        + "}, --design-variable NAME (repeatable), --design-type {"
        + "|".join(DESIGN_TYPES)
        + "}, or --config audit.yaml. Optional: --pairing-variable NAME, "
        "--processing-description TEXT, --outlier-mad NUMBER (default 3.0), "
        "--design-formula FORMULA, --reduced-formula FORMULA (optional; "
        "requires --design-formula), --rscript-path PATH, "
        "--column-type COLUMN=TYPE (repeatable; factor|numeric), "
        "--contrast COLUMN=NUMERATOR/DENOMINATOR (or --contrast-column NAME "
        "--contrast-numerator TEST_GROUP --contrast-denominator REFERENCE_GROUP); "
        "YAML: contrast: {column, numerator, denominator}, "
        "reduced_formula: FORMULA (optional; requires design_formula)."
    )
