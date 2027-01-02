"""R/DESeq2 discovery and the V13 formula-safety bridge.

Formula parsing and AST restriction happen only inside ``r_helper.R``. Python
sends request data as hexadecimal fields in a temporary text file and invokes
Rscript with an argument list (never a shell string). No Python fallback parses
or evaluates formulas. Rank, contrast and the V13 Step 4b reduced-model nested
check are computed inside ``r_helper.R`` only; Python decodes those results and
never recomputes them.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping

import pandas as pd

from .schema import PLACEHOLDER_VALUES

# 60 s timeout. Source: measured on the reference machine (2026-12-28,
# R 4.5.3, DESeq2 1.50.2), where requireNamespace("DESeq2", quietly=TRUE) in a
# fresh Rscript process took 12.6-18.6 s, plus ~1-2 s for R startup. 60 s gives
# about 3x headroom over the slowest measured load for cold disk/antivirus
# overhead while still bounding a hung candidate or helper.
R_TIMEOUT_SECONDS = 60.0

# Arbitrary helper names; the fixed R helper lives beside this module.
R_HELPER_PATH = Path(__file__).resolve().with_name("r_helper.R")


@dataclass
class RDiscovery:
    """Result of finding and verifying one Rscript candidate."""

    status: str = "unavailable"
    rscript_path: str | None = None
    r_version: str | None = None
    r_platform: str | None = None
    deseq2_available: bool = False
    deseq2_version: str | None = None
    attempts: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None

    @property
    def available(self) -> bool:
        return self.status == "available" and bool(self.rscript_path)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "rscript_path": self.rscript_path,
            "r_version": self.r_version,
            "r_platform": self.r_platform,
            "deseq2_available": self.deseq2_available,
            "deseq2_version": self.deseq2_version,
            "attempts": [dict(attempt) for attempt in self.attempts],
            "error": self.error,
        }


@dataclass(frozen=True)
class FormulaValidation:
    """Structured result returned by the R helper for one formula."""

    status: str
    error_code: str | None
    symbols: tuple[str, ...] = ()
    interaction_symbols: tuple[str, ...] = ()
    message: str = ""


@dataclass(frozen=True)
class DesignMatrixResult:
    """Structured result of R model.matrix() plus non-LAPACK QR rank."""

    status: str
    error_code: str | None = None
    message: str = ""
    symbols: tuple[str, ...] = ()
    r_version: str | None = None
    r_platform: str | None = None
    n: int | None = None
    p: int | None = None
    rank: int | None = None
    residual_df: int | None = None
    coefficient_names: tuple[str, ...] = ()
    sample_order: tuple[str, ...] = ()
    factor_levels: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    reference_levels: Mapping[str, str] = field(default_factory=dict)
    symbol_types: Mapping[str, str] = field(default_factory=dict)
    symbol_declarations: Mapping[str, str] = field(default_factory=dict)
    contrast_coding: str = ""
    contrast: Mapping[str, str] | None = None
    contrast_reference_level: str | None = None
    rank_tolerance: float = 1e-7
    unstable_rank: bool = False
    qr_method: str = ""
    scaling: str = ""
    units: str = ""
    # V13 Step 4b: reduced design matrix results. reduced_status is one of
    # "not_requested", "ok" or "failed". When the reduced side failed, the
    # full-matrix fields above are unaffected; reduced_p/reduced_rank/nested/
    # rank_difference stay None and reduced_error_code/reduced_message carry
    # the reason. nested is None unless the reduced computation succeeded.
    reduced_status: str = "not_requested"
    reduced_error_code: str = ""
    reduced_message: str = ""
    reduced_p: int | None = None
    reduced_rank: int | None = None
    nested: bool | None = None
    rank_difference: int | None = None
    reduced_coefficient_names: tuple[str, ...] = ()
    # V13 Step 3b: contrast estimability results. estimability_status is
    # one of "not_requested", "ok" or "failed". When the check failed, the
    # full-matrix fields above are unaffected; estimable/contrast_rank stay
    # None and estimability_error_code/estimability_message carry the
    # reason.
    estimability_status: str = "not_requested"
    estimability_error_code: str = ""
    estimability_message: str = ""
    estimable: bool | None = None
    contrast_rank: int | None = None
    estimability_coefficient: str = ""


def _encode_hex(value: str) -> str:
    return str(value).encode("utf-8").hex()


def _decode_hex(value: str | None) -> str:
    if not value:
        return ""
    try:
        return bytes.fromhex(value).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError(f"Invalid hexadecimal response field: {exc}") from exc


def _parse_response(path: Path) -> dict[str, str]:
    response: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        if "=" not in line:
            raise ValueError("Malformed helper response line")
        key, value = line.split("=", 1)
        if key in response:
            raise ValueError(f"Duplicate helper response key: {key}")
        response[key] = value
    return response


def _write_request(path: Path, fields: Mapping[str, Any]) -> None:
    lines = [f"{key}={value}" for key, value in fields.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def invoke_helper(
    rscript_path: str | Path,
    fields: Mapping[str, Any],
    *,
    timeout: float | None = None,
) -> tuple[dict[str, str] | None, str | None]:
    """Run the fixed R helper with a request file and return its response.

    The Rscript candidate is invoked directly with an argument list; no shell
    is used and no user-controlled text is placed in the R source or command.
    """
    timeout_value = R_TIMEOUT_SECONDS if timeout is None else timeout
    if not R_HELPER_PATH.is_file():
        return None, f"R helper script is missing: {R_HELPER_PATH}"
    try:
        with tempfile.TemporaryDirectory(prefix="agent2_r_") as temp_dir:
            request_path = Path(temp_dir) / "request.txt"
            response_path = Path(temp_dir) / "response.txt"
            _write_request(request_path, fields)
            command = [
                str(rscript_path),
                "--vanilla",
                str(R_HELPER_PATH),
                str(request_path),
                str(response_path),
            ]
            try:
                completed = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout_value,
                )
            except subprocess.TimeoutExpired:
                return (
                    None,
                    f"R helper timed out after {timeout_value} seconds",
                )
            except OSError as exc:
                return None, f"R helper could not start: {exc}"
            if response_path.is_file():
                try:
                    response = _parse_response(response_path)
                except (OSError, ValueError) as exc:
                    return None, f"R helper response was malformed: {exc}"
                return response, None
            detail = (completed.stderr or completed.stdout or "").strip()
            if len(detail) > 400:
                detail = detail[:400] + "..."
            if completed.returncode != 0:
                suffix = f": {detail}" if detail else ""
                return (
                    None,
                    f"R helper failed with exit code {completed.returncode}{suffix}",
                )
            return None, "R helper produced no response file"
    except OSError as exc:
        return None, f"R helper request could not be written: {exc}"


def _path_rscript_candidates() -> list[str]:
    """Return every Rscript executable resolved from PATH entries in order."""
    results: list[str] = []
    seen: set[str] = set()
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if not entry:
            continue
        found = shutil.which("Rscript", path=entry)
        if not found:
            continue
        key = os.path.normcase(os.path.abspath(found))
        if key in seen:
            continue
        seen.add(key)
        results.append(str(Path(found)))
    return results


def _probe_candidate(
    candidate: str,
    *,
    timeout: float,
) -> tuple[dict[str, str] | None, str | None]:
    """Verify a candidate with --version and a real helper smoke test."""
    path = Path(candidate)
    if not path.is_file():
        return None, f"Rscript candidate does not exist: {candidate}"
    try:
        completed = subprocess.run(
            [candidate, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None, f"Rscript --version timed out after {timeout} seconds"
    except OSError as exc:
        return None, f"Rscript --version could not start: {exc}"
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        if len(detail) > 300:
            detail = detail[:300] + "..."
        suffix = f": {detail}" if detail else ""
        return (
            None,
            f"Rscript --version failed with exit code {completed.returncode}{suffix}",
        )

    response, error = invoke_helper(
        candidate,
        {"action": "probe"},
        timeout=timeout,
    )
    if error is not None:
        return None, f"R helper smoke test failed: {error}"
    if not response or response.get("status") != "ok":
        detail = "missing response" if not response else response.get("error_code", "")
        return None, f"R helper smoke test failed: {detail}"
    if response.get("smoke_ok") != "true":
        return None, "R helper smoke test failed: smoke check was not true"
    try:
        r_version = _decode_hex(response.get("r_version_hex"))
        r_platform = _decode_hex(response.get("r_platform_hex"))
        deseq2_available = response.get("deseq2_available") == "true"
        deseq2_version = _decode_hex(response.get("deseq2_version_hex"))
    except ValueError as exc:
        return None, f"R helper smoke test failed: {exc}"
    if not r_version:
        return None, "R helper smoke test failed: R version was not reported"
    return (
        {
            "r_version": r_version,
            "r_platform": r_platform,
            "deseq2_available": "true" if deseq2_available else "false",
            "deseq2_version": deseq2_version,
        },
        None,
    )


def discover_rscript(configured_path: str | Path | None = None) -> RDiscovery:
    """Find and verify Rscript: configured path, RSCRIPT env, then PATH.

    Every candidate must run ``--version`` and the fixed R helper smoke probe.
    Existing files that fail either check are recorded as failed attempts and
    never accepted. There is no Python fallback.
    """
    discovery = RDiscovery()
    candidates: list[tuple[str, str]] = []

    if configured_path is not None and str(configured_path).strip():
        candidates.append(("configured", str(Path(configured_path))))

    env_path = os.environ.get("RSCRIPT")
    if env_path and env_path.strip():
        candidates.append(("RSCRIPT", str(Path(env_path))))

    for path_candidate in _path_rscript_candidates():
        candidates.append(("PATH", path_candidate))

    if not candidates:
        discovery.error = (
            "No Rscript candidate was found after checking the configured path, "
            "the RSCRIPT environment variable, and PATH."
        )
        return discovery

    for source, candidate in candidates:
        attempt: dict[str, Any] = {
            "source": source,
            "path": candidate,
            "ok": False,
            "error": "",
        }
        probe, error = _probe_candidate(
            candidate, timeout=R_TIMEOUT_SECONDS
        )
        if probe is not None:
            attempt["ok"] = True
            attempt["error"] = ""
            discovery.attempts.append(attempt)
            discovery.status = "available"
            discovery.rscript_path = candidate
            discovery.r_version = probe["r_version"]
            discovery.r_platform = probe["r_platform"]
            discovery.deseq2_available = probe["deseq2_available"] == "true"
            discovery.deseq2_version = probe["deseq2_version"] or None
            discovery.error = None
            return discovery
        attempt["error"] = error or "unknown Rscript verification failure"
        discovery.attempts.append(attempt)

    last_error = discovery.attempts[-1]["error"] if discovery.attempts else ""
    discovery.status = "unavailable"
    discovery.error = f"No usable Rscript candidate: {last_error}"
    return discovery


def validate_formula(
    formula: str,
    metadata: pd.DataFrame,
    discovery: RDiscovery,
) -> FormulaValidation:
    """Ask the R helper to parse/restrict/validate a formula before evaluation.

    Metadata values and the formula travel as hex-encoded request fields. The
    R helper parses the formula text and walks the AST before any evaluation;
    this Python function never parses or evaluates the formula.
    """
    if not discovery.available or not discovery.rscript_path:
        return FormulaValidation(
            status="error",
            error_code="R_BRIDGE_UNAVAILABLE",
            message=discovery.error or "Rscript is not available",
        )

    columns = [str(column) for column in metadata.columns]
    fields: dict[str, Any] = {
        "action": "validate_formula",
        "formula_hex": _encode_hex(formula),
        "n_columns": len(columns),
        "n_rows": len(metadata),
        "n_placeholders": len(PLACEHOLDER_VALUES),
    }
    encoded_placeholders = sorted(
        placeholder.casefold() for placeholder in PLACEHOLDER_VALUES
    )
    for index, placeholder in enumerate(encoded_placeholders):
        fields[f"placeholder_{index}_hex"] = _encode_hex(placeholder)
    for column_index, column in enumerate(columns):
        fields[f"column_{column_index}_name_hex"] = _encode_hex(column)
        series = metadata.iloc[:, column_index]
        for row_index, value in enumerate(series.tolist()):
            text = "" if pd.isna(value) else str(value)
            fields[f"column_{column_index}_row_{row_index}_hex"] = _encode_hex(
                text
            )

    response, error = invoke_helper(discovery.rscript_path, fields)
    if error is not None:
        return FormulaValidation(
            status="error",
            error_code="R_HELPER_FAILURE",
            message=error,
        )
    if response is None:
        return FormulaValidation(
            status="error",
            error_code="R_HELPER_FAILURE",
            message="R helper returned no response",
        )
    try:
        status = response.get("status", "error")
        error_code = response.get("error_code") or None
        message = _decode_hex(response.get("message_hex"))
        symbols_hex = response.get("symbols_hex", "")
        symbols = tuple(
            _decode_hex(part)
            for part in symbols_hex.split(",")
            if part
        )
        interaction_symbols_hex = response.get(
            "interaction_symbols_hex", ""
        )
        interaction_symbols = tuple(
            _decode_hex(part)
            for part in interaction_symbols_hex.split(",")
            if part
        )
    except ValueError as exc:
        return FormulaValidation(
            status="error",
            error_code="R_HELPER_RESPONSE_INVALID",
            message=str(exc),
        )
    if status == "ok":
        return FormulaValidation(
            status="ok",
            error_code=None,
            symbols=symbols,
            interaction_symbols=interaction_symbols,
            message="",
        )
    if status == "rejected":
        return FormulaValidation(
            status="rejected",
            error_code=error_code or "FORMULA_UNSAFE",
            symbols=symbols,
            interaction_symbols=interaction_symbols,
            message=message or "Formula was rejected by the R helper.",
        )
    return FormulaValidation(
        status="error",
        error_code=error_code or "R_HELPER_FAILURE",
        symbols=symbols,
        interaction_symbols=interaction_symbols,
        message=message or "R helper returned an error response.",
    )


def _decode_hex_list(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(_decode_hex(part) for part in value.split(",") if part)


def _decode_named_strings(value: str | None) -> dict[str, str]:
    result: dict[str, str] = {}
    if not value:
        return result
    for entry in value.split(";"):
        if not entry:
            continue
        if ":" not in entry:
            raise ValueError("Malformed named-string helper response field")
        name_hex, value_hex = entry.split(":", 1)
        result[_decode_hex(name_hex)] = _decode_hex(value_hex)
    return result


def _decode_named_lists(value: str | None) -> dict[str, tuple[str, ...]]:
    result: dict[str, tuple[str, ...]] = {}
    if not value:
        return result
    for entry in value.split(";"):
        if not entry:
            continue
        if "=" not in entry:
            raise ValueError("Malformed named-list helper response field")
        name_hex, values_hex = entry.split("=", 1)
        levels = tuple(
            _decode_hex(part) for part in values_hex.split(",") if part
        )
        result[_decode_hex(name_hex)] = levels
    return result


def build_design_matrix(
    formula: str,
    metadata: pd.DataFrame,
    discovery: RDiscovery,
    *,
    column_types: Mapping[str, str] | None = None,
    contrast: Mapping[str, str] | None = None,
    sample_ids: Iterable[str] | None = None,
    reduced_formula: str | None = None,
    timeout: float | None = None,
) -> DesignMatrixResult:
    """Ask the R helper to build model.matrix() and compute QR rank/residual df."""
    if not discovery.available or not discovery.rscript_path:
        return DesignMatrixResult(
            status="error",
            error_code="R_BRIDGE_UNAVAILABLE",
            message=discovery.error or "Rscript is not available",
        )
    if sample_ids is None:
        if "sample_id" in metadata.columns:
            resolved_sample_ids = [
                str(value) for value in metadata["sample_id"].tolist()
            ]
        else:
            resolved_sample_ids = []
    else:
        resolved_sample_ids = [str(value) for value in sample_ids]

    columns = [str(column) for column in metadata.columns]
    fields: dict[str, Any] = {
        "action": "build_design_matrix",
        "formula_hex": _encode_hex(formula),
        "n_columns": len(columns),
        "n_rows": len(metadata),
        "n_placeholders": len(PLACEHOLDER_VALUES),
    }
    encoded_placeholders = sorted(
        placeholder.casefold() for placeholder in PLACEHOLDER_VALUES
    )
    for index, placeholder in enumerate(encoded_placeholders):
        fields[f"placeholder_{index}_hex"] = _encode_hex(placeholder)
    for column_index, column in enumerate(columns):
        fields[f"column_{column_index}_name_hex"] = _encode_hex(column)
        series = metadata.iloc[:, column_index]
        for row_index, value in enumerate(series.tolist()):
            text = "" if pd.isna(value) else str(value)
            fields[f"column_{column_index}_row_{row_index}_hex"] = _encode_hex(
                text
            )
    declared_types = dict(
        sorted(
            (str(name), str(kind))
            for name, kind in (column_types or {}).items()
        )
    )
    fields["n_types"] = len(declared_types)
    for index, (name, kind) in enumerate(declared_types.items()):
        fields[f"type_{index}_name_hex"] = _encode_hex(name)
        fields[f"type_{index}_value_hex"] = _encode_hex(kind)
    fields["n_samples"] = len(resolved_sample_ids)
    for index, sample_id in enumerate(resolved_sample_ids):
        fields[f"sample_{index}_hex"] = _encode_hex(sample_id)
    if contrast is None:
        fields["contrast_present"] = "false"
    else:
        fields["contrast_present"] = "true"
        fields["contrast_column_hex"] = _encode_hex(
            str(contrast.get("column", ""))
        )
        fields["contrast_numerator_hex"] = _encode_hex(
            str(contrast.get("numerator", ""))
        )
        fields["contrast_denominator_hex"] = _encode_hex(
            str(contrast.get("denominator", ""))
        )
    if reduced_formula is not None:
        # V13 Step 4b: the reduced formula is forwarded only when the caller
        # already validated it in Step 4a. It is never guessed, filled in or
        # defaulted here; when None, the request carries no reduced-formula
        # key at all and the R helper reports reduced_status "not_requested".
        fields["reduced_formula_hex"] = _encode_hex(reduced_formula)

    response, error = invoke_helper(
        discovery.rscript_path, fields, timeout=timeout
    )
    if error is not None:
        return DesignMatrixResult(
            status="error",
            error_code="R_HELPER_FAILURE",
            message=error,
        )
    if response is None:
        return DesignMatrixResult(
            status="error",
            error_code="R_HELPER_FAILURE",
            message="R helper returned no response",
        )
    try:
        status = response.get("status", "error")
        error_code = response.get("error_code") or None
        message = _decode_hex(response.get("message_hex"))
        symbols = _decode_hex_list(response.get("symbols_hex", ""))
        r_version = _decode_hex(response.get("r_version_hex")) or None
        r_platform = _decode_hex(response.get("r_platform_hex")) or None
        if status == "rejected":
            return DesignMatrixResult(
                status="rejected",
                error_code=error_code or "DESIGN_MATRIX_FAILED",
                message=message
                or "Design matrix request was rejected by the R helper.",
                symbols=symbols,
                r_version=r_version,
                r_platform=r_platform,
            )
        if status != "ok":
            return DesignMatrixResult(
                status="error",
                error_code=error_code or "R_HELPER_FAILURE",
                message=message or "R helper returned an error response.",
                symbols=symbols,
                r_version=r_version,
                r_platform=r_platform,
            )

        def _int_field(key: str) -> int:
            raw = response.get(key)
            if raw is None or raw == "":
                raise ValueError(f"missing integer response field: {key}")
            return int(raw)

        raw_tolerance = response.get("rank_tolerance", "")
        rank_tolerance = float(raw_tolerance) if raw_tolerance else 1e-7
        contrast_applied = response.get("contrast_applied") == "true"
        contrast_info: dict[str, str] | None = None
        contrast_reference_level: str | None = None
        if contrast_applied:
            contrast_info = {
                "column": _decode_hex(
                    response.get("contrast_column_hex")
                ),
                "numerator": _decode_hex(
                    response.get("contrast_numerator_hex")
                ),
                "denominator": _decode_hex(
                    response.get("contrast_denominator_hex")
                ),
            }
            contrast_reference_level = (
                _decode_hex(response.get("contrast_reference_level_hex"))
                or None
            )

        # V13 Step 4b: reduced design matrix results. Lenient parsing so a
        # missing/empty reduced value never breaks a previously working
        # full-matrix response; an unexpected reduced_status is a protocol
        # error (ValueError -> R_HELPER_RESPONSE_INVALID).
        reduced_status = response.get("reduced_status", "not_requested")
        if reduced_status not in ("not_requested", "ok", "failed"):
            raise ValueError(
                "unexpected reduced_status response field: "
                f"{reduced_status!r}"
            )

        def _optional_int_field(key: str) -> int | None:
            raw = response.get(key)
            if raw is None or raw == "":
                return None
            return int(raw)

        reduced_p: int | None = None
        reduced_rank: int | None = None
        nested: bool | None = None
        rank_difference: int | None = None
        if reduced_status == "ok":
            reduced_p = _optional_int_field("reduced_p")
            reduced_rank = _optional_int_field("reduced_rank")
            rank_difference = _optional_int_field("rank_difference")
            raw_nested = response.get("nested", "")
            if raw_nested not in ("true", "false"):
                raise ValueError(
                    "unexpected nested response field: "
                    f"{raw_nested!r} for reduced_status 'ok'"
                )
            nested = raw_nested == "true"
            if reduced_p is None or reduced_rank is None or rank_difference is None:
                raise ValueError(
                    "reduced_status 'ok' requires reduced_p, reduced_rank "
                    "and rank_difference integer fields"
                )

        # V13 Step 3b: contrast estimability results. Lenient parsing
        # mirroring the reduced block above; an unexpected estimability
        # status or missing 'ok' fields is a protocol error (ValueError ->
        # R_HELPER_RESPONSE_INVALID), never a silently wrong verdict.
        estimability_status = response.get("estimability_status", "not_requested")
        if estimability_status not in ("not_requested", "ok", "failed"):
            raise ValueError(
                "unexpected estimability_status response field: "
                f"{estimability_status!r}"
            )
        estimable: bool | None = None
        contrast_rank: int | None = None
        if estimability_status == "ok":
            raw_estimable = response.get("estimable", "")
            if raw_estimable not in ("true", "false"):
                raise ValueError(
                    "unexpected estimable response field: "
                    f"{raw_estimable!r} for estimability_status 'ok'"
                )
            estimable = raw_estimable == "true"
            contrast_rank = _optional_int_field("contrast_rank")
            if contrast_rank is None:
                raise ValueError(
                    "estimability_status 'ok' requires the contrast_rank "
                    "integer field"
                )
        return DesignMatrixResult(
            status="ok",
            error_code=None,
            message=message,
            symbols=symbols,
            r_version=r_version,
            r_platform=r_platform,
            n=_int_field("n"),
            p=_int_field("p"),
            rank=_int_field("rank"),
            residual_df=_int_field("residual_df"),
            coefficient_names=_decode_hex_list(
                response.get("coefficient_names_hex")
            ),
            sample_order=_decode_hex_list(response.get("sample_order_hex")),
            factor_levels=_decode_named_lists(
                response.get("factor_levels_hex")
            ),
            reference_levels=_decode_named_strings(
                response.get("reference_levels_hex")
            ),
            symbol_types=_decode_named_strings(
                response.get("symbol_types_hex")
            ),
            symbol_declarations=_decode_named_strings(
                response.get("symbol_declarations_hex")
            ),
            contrast_coding=_decode_hex(response.get("contrast_coding_hex")),
            contrast=contrast_info,
            contrast_reference_level=contrast_reference_level,
            rank_tolerance=rank_tolerance,
            unstable_rank=response.get("unstable_rank") == "true",
            qr_method=_decode_hex(response.get("qr_method_hex")),
            scaling=_decode_hex(response.get("scaling_hex")),
            units=_decode_hex(response.get("units_hex")),
            reduced_status=reduced_status,
            reduced_error_code=response.get("reduced_error_code", ""),
            reduced_message=_decode_hex(
                response.get("reduced_message_hex")
            ),
            reduced_p=reduced_p,
            reduced_rank=reduced_rank,
            nested=nested,
            rank_difference=rank_difference,
            reduced_coefficient_names=_decode_hex_list(
                response.get("reduced_coefficient_names_hex")
            ),
            estimability_status=estimability_status,
            estimability_error_code=response.get(
                "estimability_error_code", ""
            ),
            estimability_message=_decode_hex(
                response.get("estimability_message_hex")
            ),
            estimable=estimable,
            contrast_rank=contrast_rank,
            estimability_coefficient=_decode_hex(
                response.get("estimability_coefficient_hex")
            ),
        )
    except (TypeError, ValueError) as exc:
        return DesignMatrixResult(
            status="error",
            error_code="R_HELPER_RESPONSE_INVALID",
            message=str(exc),
        )
