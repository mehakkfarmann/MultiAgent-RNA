"""Spec section 11 severity, task-specific decisions and release gates.

This module is deterministic and side-effect free. It does not change any
legacy issue/check/verdict field. It adds the five-level severity vocabulary
from docs/spec/final_report.md section 11.1, maps each existing finding with a
documented reason, computes a decision per task, and combines those decisions
into the release gate.

Owner decisions listed in docs/qa/PHASES.md are not silently decided here:
D1 findings (subject sex conflict, repeated subject within condition,
incomplete paired subjects, unpaired pairing declaration) keep their existing
non-HOLD behavior; D2 is not added as a legacy verdict word; D6 has no
acknowledgement override path.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from .config import has_verified_adapter

SPEC_SEVERITIES = (
    "Critical error",
    "Major error",
    "Warning",
    "Minor issue",
    "Informational message",
)
CRITICAL = SPEC_SEVERITIES[0]
MAJOR = SPEC_SEVERITIES[1]
WARNING = SPEC_SEVERITIES[2]
MINOR = SPEC_SEVERITIES[3]
INFORMATIONAL = SPEC_SEVERITIES[4]

TASK_DECISIONS = ("HOLD", "PROCEED_WITH_LIMITATION", "PROCEED")
TASK_DECISION_LABELS = {
    "HOLD": "Hold",
    "PROCEED_WITH_LIMITATION": "Proceed with limitation",
    "PROCEED": "Proceed",
}

# Default action per severity, copied from docs/spec/final_report.md section
# 11.1 table ("Default action for the affected task").
DEFAULT_DECISION_BY_SEVERITY = {
    CRITICAL: "HOLD",
    MAJOR: "HOLD",
    WARNING: "PROCEED_WITH_LIMITATION",
    MINOR: "PROCEED",
    INFORMATIONAL: "PROCEED",
}
DEFAULT_ACTION_BY_SEVERITY = {
    severity: TASK_DECISION_LABELS[decision]
    for severity, decision in DEFAULT_DECISION_BY_SEVERITY.items()
}

TASK_IDS = ("metadata_export", "differential_expression")

# Rules whose findings compromise only the declared analysis task. Metadata
# export (the validated metadata table) stays independent unless a finding is
# about metadata structure, identity, values or provenance.
ANALYSIS_ONLY_RULES = frozenset(
    {
        "A2-011",  # condition levels / group sizes for a comparison
        "A2-012",  # biological replicates for a comparison
        "A2-013",  # batch confounding in a design
        "A2-014",  # count-matrix gene_id column
        "A2-015",  # count-matrix orientation
        "A2-016",  # metadata/matrix sample-ID matching
        "A2-017",  # numeric/finite count values
        "A2-018",  # unique gene IDs
        "IDENTITY-001",  # trusted sample identity fingerprints
        "DATA-INPUT-001",  # declared input type versus matrix/analysis
        "DATA-INT-001",  # integer raw counts
        "DATA-GENEID-001",  # gene ID version suffixes
        "DATA-SUMMARY-001",  # summary rows in gene_id are not gene features
        "DATA-RAW-001",  # non-negative count-like values
        "DATA-LIBSIZE-001",  # positive library sizes
        "DATA-SIZEFACTOR-001",  # size-factor estimability
        "DATA-TMM-001",  # edgeR TMM diagnostic
        "DATA-DIST-001",  # processed per-sample distributions
        "DATA-MISS-001",  # processed missing expression values
        "PROCESSING-001",  # processed-input processing description
        "DESIGN-PAIR-001",  # paired completeness
        "DESIGN-PAIR-002",  # pairing declaration
        "DESIGN-REP-001",  # independent units
        "DESIGN-REP-002",  # independent units
        "DESIGN-REP-003",  # independent units (positive note)
        "DESIGN-REP-004",  # repeated subject within one condition
        "DESIGN-MODEL-001",  # verified analysis adapter
        "DESIGN-MODEL-002",  # R formula restriction / bridge
        "DESIGN-MODEL-003",  # V13 remaining model-matrix/contrast work
        "DESIGN-MODEL-004",  # R design-matrix dimensions, rank and residual df
        "DESIGN-MODEL-005",  # nested LRT reduced-formula hold rules
        "DESIGN-CONTRAST-001",  # explicit contrast direction and reference level
        "DESIGN-CONTRAST-002",  # contrast estimability (Step 3b)
    }
)

# Explicit legacy -> spec mapping keyed by (issue code, legacy source severity).
# Every entry carries a reason traceable to docs/spec/final_report.md section
# 11.1 (or sections 11.2 / 12.2 where stated). Do not equate BLOCK/WARNING/
# REVIEW/PASS wholesale: the same code can map differently by context.
_SEVERITY_MAP: dict[tuple[str, str], tuple[str, str]] = {
    # ---------------------------------------------------------- blocking
    (
        "DUPLICATE_COLUMNS",
        "blocking",
    ): (
        MAJOR,
        "Spec 11.1 Major: duplicate input headers leave column identity/assignment "
        "ambiguous even though parsing may rename columns and software may run.",
    ),
    (
        "MISSING_COLUMNS",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: required metadata columns are absent, so reliable "
        "processing or the requested inference is impossible with current inputs.",
    ),
    (
        "META-INPUT-001",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: provenance fields required for FASTQ input are "
        "missing, so reliable FASTQ processing cannot proceed.",
    ),
    (
        "INVALID_ROW",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: required metadata values violate the declared value "
        "contract, so reliable processing is impossible with current inputs.",
    ),
    (
        "DUPLICATE_SAMPLE_ID",
        "blocking",
    ): (
        MAJOR,
        "Spec 11.1 Major: a duplicated sample_id puts material sample identity and "
        "assignment in doubt even though the table can be read.",
    ),
    (
        "WHITESPACE",
        "blocking",
    ): (
        MAJOR,
        "Spec 11.1 Major: whitespace in an identity or design metadata field can "
        "change sample/group assignment, putting material assignment in doubt.",
    ),
    (
        "META-NA-001",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: a placeholder/blank in a critical field (sample_id "
        "or a declared design/pairing variable) prevents reliable assignment of "
        "the requested comparison/export.",
    ),
    (
        "NEAR_DUPLICATE_LEVELS",
        "blocking",
    ): (
        MAJOR,
        "Spec 11.1 Major: case/spacing variants make factor-level assignment "
        "ambiguous; hold until the intended spelling is confirmed even though "
        "software may run.",
    ),
    (
        "CONDITION_LEVELS",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical and boundary case: a confirmed absent comparator "
        "(fewer than two condition levels) makes the requested contrast impossible.",
    ),
    (
        "GROUP_SIZE",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: a condition group has fewer than two samples, so "
        "reliable inference for the comparison is impossible with current inputs.",
    ),
    (
        "REPLICATES",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: a condition lacks at least two distinct biological "
        "replicates, so independent inference is impossible with current inputs.",
    ),
    (
        "DESIGN-REP-001",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: a condition group has at most one independent unit, "
        "so a reliable comparison is impossible with current inputs.",
    ),
    (
        "DESIGN-PAIR-001",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical and boundary case: a paired design has at most one "
        "complete pair, a confirmed absent comparator for the requested paired "
        "inference.",
    ),
    (
        "BATCH_CONFOUNDING",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical example: treatment/condition is perfectly confounded "
        "with batch, so the requested adjusted inference is impossible.",
    ),
    (
        "GENE_COLUMN",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the count matrix lacks the required gene_id column, "
        "so reliable count-matrix processing is impossible without reshaping.",
    ),
    (
        "TRANSPOSED_MATRIX",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: matrix orientation is samples-by-genes rather than "
        "genes-by-samples, so reliable count-matrix processing is impossible "
        "without transposition.",
    ),
    (
        "SAMPLE_MISSING_IN_MATRIX",
        "blocking",
    ): (
        MAJOR,
        "Spec 11.1 Major and boundary case: metadata and matrix disagree about "
        "sample membership, putting material sample assignment in doubt until "
        "reconciled.",
    ),
    (
        "SAMPLE_MISSING_IN_METADATA",
        "blocking",
    ): (
        MAJOR,
        "Spec 11.1 Major and boundary case: metadata and matrix disagree about "
        "sample membership, putting material sample assignment in doubt until "
        "reconciled.",
    ),
    (
        "MATRIX_EMPTY",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the count matrix has no sample columns, so "
        "processing/inference is impossible.",
    ),
    (
        "NON_NUMERIC_COUNTS",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: non-numeric count values make reliable numeric "
        "processing impossible.",
    ),
    (
        "NON_FINITE_COUNTS",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: non-finite count values make reliable numeric "
        "processing impossible.",
    ),
    (
        "NON_INTEGER_COUNTS",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: declared raw_counts contain non-integer values, so "
        "the raw-count prerequisite fails and processing cannot proceed reliably "
        "as declared.",
    ),
    (
        "NEGATIVE_COUNTS",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: negative count-like values are invalid inputs for "
        "the requested count-based analysis.",
    ),
    (
        "LIBRARY_SIZE",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: a sample has non-positive library size, so "
        "normalization/model processing cannot proceed reliably.",
    ),
    (
        "PROCESSING-001",
        "blocking",
    ): (
        MAJOR,
        "Spec 11.1 Major: processed input lacks its processing description, "
        "leaving scale/transformation interpretation in doubt even though "
        "software may run; no automatic correction is allowed.",
    ),
    (
        "DATA-INPUT-001",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: declared input type is incompatible with the "
        "requested analysis without a defined transformation, so reliable "
        "inference is impossible with current inputs.",
    ),
    (
        "DUPLICATE_GENE_ID",
        "blocking",
    ): (
        MAJOR,
        "Spec 11.1 Major: duplicate gene IDs leave feature identity/aggregation "
        "ambiguous, putting interpretation in doubt even though software may run.",
    ),
    (
        "SUMMARY_ROW",
        "blocking",
    ): (
        MAJOR,
        "Spec 11.1 Major: aligner/quantifier summary rows in gene_id are not "
        "gene features, putting differential-expression interpretation in doubt "
        "until the user removes them; metadata export remains independent.",
    ),
    (
        "SAMPLE_IDENTITY_MISMATCH",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical and section 4.3: a sample column's trusted "
        "fingerprint does not match the manifest, so the observation identity "
        "and any inference using that column are unreliable.",
    ),
    (
        "IDENTITY_MANIFEST_INVALID",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical and section 4.3: the trusted identity manifest is "
        "malformed, incomplete or unreadable, so sample identity cannot be "
        "verified and the dependent analysis must be held.",
    ),
    (
        "CHECK_ERROR",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical and 11.2 step 2/3: a required check could not be "
        "assessed (unverified), so task readiness is held until it can complete.",
    ),
    (
        "FORMULA_UNSAFE",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the requested design formula contains syntax "
        "outside the safe R AST subset, so the model cannot be evaluated "
        "without risking code execution in the analysis engine.",
    ),
    (
        "FORMULA_UNKNOWN_COLUMN",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the design formula names a symbol that is not a "
        "declared metadata column, so the requested model cannot be constructed "
        "from the supplied data.",
    ),
    (
        "FORMULA_MISSING_VALUE",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: a metadata column referenced by the design formula "
        "contains a missing or placeholder value, so the model matrix is not "
        "defined on the supplied observations.",
    ),
    (
        "FORMULA_NONFINITE_VALUE",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: a metadata column referenced by the design formula "
        "contains a non-finite value, so the requested model cannot be evaluated "
        "reliably.",
    ),
    (
        "REDUCED_FORMULA_REJECTED",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the requested reduced formula contains syntax "
        "outside the safe R AST subset or names data the model cannot be "
        "built from, so the requested reduced-model comparison cannot be "
        "evaluated without risking code execution in the analysis engine.",
    ),
    (
        "COLUMN_TYPE_UNDECLARED",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: a formula column has numeric or mixed "
        "numeric/non-numeric values but no declared factor/numeric type, so the "
        "model matrix coding is ambiguous and the validator will not guess it.",
    ),
    (
        "COLUMN_TYPE_UNKNOWN_COLUMN",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: column_types declares a column absent from the "
        "metadata, so the declared model matrix cannot be built as configured.",
    ),
    (
        "DESIGN_NUMERIC_INVALID",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical and section 8.2: a declared numeric covariate has "
        "missing, non-numeric or non-finite values, so the model matrix is not "
        "defined before construction.",
    ),
    (
        "DESIGN_SAMPLE_MISMATCH",
        "blocking",
    ): (
        MAJOR,
        "Spec 11.1 Major and section 8.2: metadata rows and count-matrix sample "
        "columns disagree or are duplicated, putting modeled observation "
        "identity and order in doubt until reconciled.",
    ),
    (
        "DESIGN_MATRIX_FAILED",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: R model.matrix() could not construct the declared "
        "design matrix, so reliable fixed-design inference is impossible with "
        "the supplied data.",
    ),
    (
        "DESIGN_MATRIX_RANK_DEFICIENT",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical and section 8: the design matrix QR rank is below "
        "its column count, so the requested model effects are not jointly "
        "estimable with current inputs.",
    ),
    (
        "DESIGN_MATRIX_NO_RESIDUAL_DF",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical and section 8: n - rank equals zero, so dispersion "
        "estimation and standard fixed-design inference have no residual "
        "degrees of freedom.",
    ),
    (
        "CONTRAST_MISSING",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: no explicit contrast was supplied, so the test "
        "group versus reference direction cannot be chosen or guessed from "
        "alphabetical order or names such as control.",
    ),
    (
        "CONTRAST_COLUMN_UNKNOWN",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the declared contrast names a column absent from "
        "the metadata, so the requested comparison cannot be defined or "
        "assessed.",
    ),
    (
        "CONTRAST_COLUMN_NOT_IN_FORMULA",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the declared contrast column is not part of the "
        "design formula, so the requested comparison is not represented by "
        "the model.",
    ),
    (
        "CONTRAST_NUMERIC_UNSUPPORTED",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the declared contrast column is numeric and "
        "numeric contrasts remain unsupported on hold in this step, so the "
        "comparison cannot be assessed.",
    ),
    (
        "CONTRAST_INTERACTION_UNSUPPORTED",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the declared contrast column participates in a "
        "formula interaction and interaction contrasts remain unsupported on "
        "hold in this step.",
    ),
    (
        "CONTRAST_NUMERATOR_EQUALS_DENOMINATOR",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: contrast numerator and denominator name the same "
        "group, so no directional comparison exists and the requested "
        "contrast is undefined.",
    ),
    (
        "CONTRAST_LEVEL_UNKNOWN",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: contrast numerator or denominator is not an "
        "observed level of the contrast column, so the requested comparison "
        "cannot be defined.",
    ),
    (
        "CONTRAST_NO_INTERCEPT_UNSUPPORTED",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the design formula drops the intercept (0 or "
        "-1), so the design matrix has no reference-level coefficient and "
        "the declared contrast cannot be evaluated against a reference "
        "group as specified.",
    ),
    (
        "CONTRAST_NOT_ESTIMABLE",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the declared contrast vector is not in the row "
        "space of the design matrix (rank(rbind(X, c)) is above rank(X)), "
        "so the requested comparison is not estimable and differential "
        "expression cannot proceed as specified.",
    ),
    (
        "REDUCED_NOT_NESTED",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical with section 8.2: the reduced design matrix is "
        "not nested in the full design matrix (rank(cbind(X_full, "
        "X_reduced)) is below rank(X_full)), so the reduced column space is "
        "not a subspace and the likelihood-ratio test is not valid as "
        "specified.",
    ),
    (
        "REDUCED_SAME_MODEL",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical with section 8.2: the full-minus-reduced rank "
        "difference is 0, so the reduced model spans the same column space "
        "as the full model and there is no joint null hypothesis for the "
        "likelihood-ratio test to reject.",
    ),
    (
        "REDUCED_RANK_DEFICIENT",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical with section 8.2: the reduced design matrix is "
        "rank deficient (its QR rank is below its column count), so the "
        "package full-rank requirement for the reduced fit is not met and "
        "the likelihood-ratio test cannot be evaluated.",
    ),
    (
        "REDUCED_NO_INTERCEPT_UNSUPPORTED",
        "blocking",
    ): (
        CRITICAL,
        "Spec 11.1 Critical: the reduced formula drops the intercept (0 or "
        "-1), and version 1 does not support a no-intercept reduced model "
        "in a nested likelihood-ratio test; the validator never changes a "
        "formula.",
    ),
    # ----------------------------------------------------------- warnings
    (
        "WHITESPACE",
        "warning",
    ): (
        MINOR,
        "Spec 11.1 Minor: whitespace is confined to a non-key metadata field, a "
        "presentation/organization discrepancy that preserves identities and "
        "scientific meaning for the selected task.",
    ),
    (
        "RECOMMENDED_MISSING",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: missing recommended metadata can limit attribution, "
        "interpretation or a later question; the declared task can still be "
        "performed with that limitation.",
    ),
    (
        "RECOMMENDED_EMPTY",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: empty recommended metadata values limit "
        "interpretation or a later question; the declared task can still be "
        "performed with that limitation.",
    ),
    (
        "ORGANISM_SUPPORT",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: an organism outside v0.1 support needs annotation "
        "setup, limiting the declared task rather than proving it impossible.",
    ),
    (
        "STRANDEDNESS_UNKNOWN",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: unknown/blank strandedness is acceptable for "
        "count-matrix input but limits interpretation or a later FASTQ question.",
    ),
    (
        "SUBJECT_SEX_CONFLICT",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: conflicting sex values for a subject limit "
        "interpretation while the declared task can still be performed; whether "
        "this should become a Hold is pending owner decision D1.",
    ),
    (
        "GROUP_SIZE",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: a group with two samples has low power; the task can "
        "proceed with a stated power limitation.",
    ),
    (
        "DESIGN-REP-002",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: two independent units give low power for that group; "
        "the task can proceed with a stated power limitation.",
    ),
    (
        "DESIGN-PAIR-001",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: only two complete pairs give low power; the paired "
        "task can proceed with a stated power limitation.",
    ),
    (
        "DESIGN-REP-004",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: a subject repeated within one condition is not an "
        "independent unit, limiting interpretation while remaining visible; "
        "whether this should become a Hold is pending owner decision D1.",
    ),
    (
        "BATCH_CONFOUNDING",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: some batches contain only one condition, so batch "
        "attribution is limited; the task can proceed with that stated limitation.",
    ),
    (
        "SIZE_FACTOR_ESTIMABILITY",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: no all-positive gene prevents median-of-ratios "
        "size-factor estimation; this is a structural limitation, not proof the "
        "experiment is invalid.",
    ),
    (
        "GENE_ID_VERSION",
        "warning",
    ): (
        WARNING,
        "Spec 11.1 Warning: mixed Ensembl version suffixes may complicate "
        "annotation matching; the task can proceed with that stated limitation.",
    ),
    # --------------------------------------------------------------- info
    (
        "META-INPUT-001",
        "info",
    ): (
        INFORMATIONAL,
        "Spec 11.1 Informational: missing provenance fields are provenance-only "
        "for this input type, a useful observation with no current defect for the "
        "declared task.",
    ),
    (
        "META-NA-001",
        "info",
    ): (
        WARNING,
        "Spec 11.1 Warning: a placeholder/blank in a non-critical field, or "
        "missingness concentrated in one condition, limits interpretation but "
        "does not prevent the declared task.",
    ),
    (
        "CONDITION_LEVELS",
        "info",
    ): (
        INFORMATIONAL,
        "Spec 11.1 Informational: more than two condition levels is context for "
        "defining contrasts/reference, not a current defect.",
    ),
    (
        "DESIGN-PAIR-002",
        "info",
    ): (
        WARNING,
        "Spec 11.1 Warning: pairing_variable is set while design_type is "
        "unpaired; this configuration mismatch could matter for design "
        "interpretation, so proceed with a limitation pending confirmation.",
    ),
    (
        "DESIGN-PAIR-001",
        "info",
    ): (
        WARNING,
        "Spec 11.1 Warning: incomplete paired subjects limit interpretation of "
        "the paired comparison; whether structural paired-design contradictions "
        "should become a Hold is pending owner decision D1.",
    ),
    (
        "PROCESSING-001",
        "info",
    ): (
        WARNING,
        "Spec 11.1 Warning: a processing description is present but its match to "
        "the matrix scale is unverified, limiting confidence in interpretation "
        "while processed input is never auto-approved.",
    ),
    (
        "DATA-INPUT-001",
        "info",
    ): (
        INFORMATIONAL,
        "Spec 11.1 Informational: an input-type caveat (for example integers do "
        "not prove raw counts, or a provenance/workflow note) is useful context "
        "with no observed current defect.",
    ),
    (
        "GENE_ID_VERSION",
        "info",
    ): (
        INFORMATIONAL,
        "Spec 11.1 Informational: uniform versioned Ensembl IDs are a useful "
        "annotation caveat with no observed current defect.",
    ),
    (
        "MISSING_EXPRESSION",
        "info",
    ): (
        WARNING,
        "Spec 11.1 Warning: missing expression cells require a documented policy "
        "and limit interpretation of processed input, though the task can proceed "
        "with that limitation.",
    ),
    (
        "DATA-DIST-001",
        "info",
    ): (
        WARNING,
        "Spec 11.1 Warning: sample medians beyond the configured MAD threshold "
        "identify potential outliers; inspect them, but the task can proceed with "
        "that limitation.",
    ),
    (
        "BATCH_DESIGN",
        "info",
    ): (
        INFORMATIONAL,
        "Spec 11.1 Informational: condition is crossed with batch, a useful "
        "positive observation with no current defect.",
    ),
    (
        "DESIGN-REP-003",
        "info",
    ): (
        INFORMATIONAL,
        "Spec 11.1 Informational: a condition group has three or more "
        "independent units, a useful positive observation with no current defect.",
    ),
    (
        "DESIGN_MATRIX_RANK_UNSTABLE",
        "info",
    ): (
        WARNING,
        "Spec 11.1 Warning and section 8.2: the QR rank changes under a "
        "sensitivity probe around the recorded tolerance, so the rank decision "
        "needs review even though the matrix was built.",
    ),
    (
        "SUMMARY",
        "info",
    ): (
        INFORMATIONAL,
        "Spec 11.1 Informational: dataset dimensions are a neutral observation "
        "with no current defect.",
    ),
}

# Public, read-only view used by documentation tests and audits.
SEVERITY_MAPPING_TABLE = tuple(
    {
        "code": code,
        "legacy_severity": legacy,
        "spec_severity": severity,
        "reason": reason,
    }
    for (code, legacy), (severity, reason) in _SEVERITY_MAP.items()
)


def legacy_source_severity(issue: Mapping[str, Any]) -> str:
    """Return the original result.add() severity (blocking/warning/info)."""
    value = issue.get("legacy_severity")
    if value in {"blocking", "warning", "info"}:
        return str(value)
    canonical = issue.get("severity")
    if canonical == "BLOCK":
        return "blocking"
    if canonical == "WARNING":
        return "warning"
    return "info"


def classify_issue(issue: Mapping[str, Any]) -> tuple[str, str]:
    """Map one legacy issue to (spec severity, traceable reason).

    Unknown combinations raise instead of silently guessing a mapping.
    """
    key = (str(issue.get("code", "")), legacy_source_severity(issue))
    try:
        severity, reason = _SEVERITY_MAP[key]
    except KeyError as exc:
        raise ValueError(
            "No spec section 11.1 severity mapping for code/legacy pair: "
            f"{key!r}"
        ) from exc
    if severity not in SPEC_SEVERITIES:
        raise ValueError(f"Unknown spec severity: {severity!r}")
    return severity, reason


def _is_processed_input(config: Any) -> bool:
    """Mirror agent2.checks.is_processed_input without importing checks."""
    return (
        getattr(config, "analysis_type", None) == "limma_processed"
        or getattr(config, "input_data_type", None)
        in {"cpm", "fpkm", "tpm", "log2_expression", "vst_rlog"}
    )


def _unique_groups(groups: Sequence[tuple[str, ...]]) -> tuple[tuple[str, ...], ...]:
    seen: set[tuple[str, ...]] = set()
    result: list[tuple[str, ...]] = []
    for group in groups:
        if group not in seen:
            seen.add(group)
            result.append(tuple(group))
    return tuple(result)


def task_specs(config: Any) -> tuple[dict[str, Any], ...]:
    """Return deterministic task definitions with mandatory check groups."""
    metadata_groups = _unique_groups(
        (
            ("A2-001",),
            ("A2-002",),
            ("A2-003",),
            ("A2-004",),
            ("A2-005",),
            ("A2-007",),
            ("A2-008",),
            ("A2-009",),
            ("A2-010",),
            ("META-INPUT-001",),
            ("META-NA-001",),
        )
    )
    metadata_scope = (
        "Prepare and export the validated metadata table (metadata_clean.tsv) "
        "from the supplied metadata TSV."
    )

    if getattr(config, "design_formula", None):
        model_groups_list: list[tuple[str, ...]] = [
            ("DESIGN-MODEL-002",),
            ("DESIGN-MODEL-004",),
            ("DESIGN-MODEL-003",),
        ]
        if getattr(config, "analysis_type", None) == "deseq2":
            model_groups_list.append(("DESIGN-CONTRAST-001",))
            model_groups_list.append(("DESIGN-CONTRAST-002",))
        model_groups: tuple[tuple[str, ...], ...] = tuple(model_groups_list)
    elif getattr(config, "analysis_type", None) in {"deseq2", "limma_processed"}:
        model_groups = (("DESIGN-MODEL-003",),)
    else:
        model_groups = ()

    analysis_groups: list[tuple[str, ...]] = list(metadata_groups)
    analysis_groups += [
        ("A2-011",),
        ("A2-012",),
        ("DESIGN-REP-001", "DESIGN-REP-002", "DESIGN-REP-003"),
        ("DESIGN-MODEL-001",),
        *model_groups,
        ("A2-014",),
        ("A2-015",),
        ("A2-016",),
        ("A2-017",),
        ("A2-018",),
        ("IDENTITY-001",),
    ]
    if config is None:
        analysis_scope = (
            "Declared differential-expression analysis (analysis configuration "
            "was unavailable for this run)."
        )
    else:
        design_type = getattr(config, "design_type", "unknown")
        design_variables = ", ".join(
            getattr(config, "design_variables", ()) or ()
        ) or "none"
        analysis_scope = (
            f"{getattr(config, 'analysis_type', 'unknown')} differential "
            f"expression on {getattr(config, 'input_data_type', 'unknown')} "
            f"with design variables [{design_variables}] ({design_type})."
        )
        design_variables_raw = tuple(
            getattr(config, "design_variables", ()) or ()
        )
        if "batch" in design_variables_raw:
            analysis_groups.append(("A2-013",))
        if design_type == "paired":
            analysis_groups.append(("DESIGN-PAIR-001",))
        input_type = getattr(config, "input_data_type", None)
        if input_type == "raw_counts":
            analysis_groups.append(("DATA-INT-001",))
        if input_type in {"raw_counts", "estimated_counts"}:
            analysis_groups.append(("DATA-RAW-001",))
            analysis_groups.append(("DATA-LIBSIZE-001",))
            analysis_groups.append(("DATA-SIZEFACTOR-001",))
        if _is_processed_input(config):
            # PROCESSING-001 is the mandatory processed-input prerequisite.
            # DATA-DIST-001 and DATA-MISS-001 are review diagnostics that can
            # be NOT_PERFORMED when placeholder cells make numeric profiling
            # impossible; MISSING_EXPRESSION already reports that condition.
            analysis_groups.append(("PROCESSING-001",))

    return (
        {
            "task": "metadata_export",
            "scope": metadata_scope,
            "mandatory_groups": metadata_groups,
        },
        {
            "task": "differential_expression",
            "scope": analysis_scope,
            "mandatory_groups": _unique_groups(analysis_groups),
        },
    )


def affected_tasks_for_issue(issue: Mapping[str, Any]) -> list[str]:
    """Return tasks compromised by one finding, in deterministic order."""
    rule_id = str(issue.get("rule_id", ""))
    if rule_id in ANALYSIS_ONLY_RULES:
        return ["differential_expression"]
    # Metadata structure/value/provenance and design-independent bookkeeping
    # findings compromise both the metadata export and the analysis.
    return ["metadata_export", "differential_expression"]


def _assess_prerequisites(
    checks: Sequence[Mapping[str, Any]],
    groups: Sequence[tuple[str, ...]],
) -> list[dict[str, Any]]:
    """Return mandatory prerequisite groups that were not assessed."""
    unassessed: list[dict[str, Any]] = []
    for group in groups:
        matching = [check for check in checks if check.get("rule_id") in group]
        label = ", ".join(group)
        if not matching:
            unassessed.append(
                {
                    "rule_ids": list(group),
                    "reason": f"No recorded check for mandatory prerequisite {label}.",
                }
            )
            continue
        errors = [check for check in matching if check.get("outcome") == "ERROR"]
        if errors:
            first = errors[0]
            unassessed.append(
                {
                    "rule_ids": list(group),
                    "reason": (
                        f"Mandatory prerequisite {first.get('rule_id')} could not "
                        f"be assessed (ERROR): {first.get('reason') or first.get('observed', '')}"
                    ),
                }
            )
            continue
        not_performed = [
            check for check in matching if check.get("outcome") == "NOT_PERFORMED"
        ]
        assessed = [
            check
            for check in matching
            if check.get("outcome") not in {"NOT_PERFORMED", "ERROR"}
        ]
        if len(group) == 1:
            if not_performed:
                first = not_performed[0]
                unassessed.append(
                    {
                        "rule_ids": list(group),
                        "reason": (
                            f"Mandatory prerequisite {first.get('rule_id')} was not "
                            f"performed: {first.get('reason') or first.get('observed', '')}"
                        ),
                    }
                )
                continue
        if not assessed:
            first = not_performed[0] if not_performed else matching[0]
            unassessed.append(
                {
                    "rule_ids": list(group),
                    "reason": (
                        f"Mandatory prerequisite {first.get('rule_id')} was not "
                        f"assessed: {first.get('reason') or first.get('observed', '')}"
                    ),
                }
            )
    return unassessed


def decide_task_decision(
    findings: Sequence[Mapping[str, Any]],
    unassessed_prerequisites: Sequence[Mapping[str, Any]],
) -> str:
    """Apply the section 11.2 step 3 decision order for one task."""
    if unassessed_prerequisites:
        return "HOLD"
    severities = {finding.get("severity") for finding in findings}
    if CRITICAL in severities or MAJOR in severities:
        return "HOLD"
    if WARNING in severities:
        return "PROCEED_WITH_LIMITATION"
    return "PROCEED"


def _owner_role(rule_id: str) -> str:
    if rule_id.startswith("A2-0") and rule_id <= "A2-013":
        return "Data provider"
    if rule_id.startswith("META-") or rule_id == "A2-004":
        return "Data provider"
    if rule_id in {"A2-014", "A2-015", "A2-016", "A2-017", "A2-018"} or (
        rule_id.startswith("DATA-")
    ) or rule_id == "IDENTITY-001":
        return "Sequencing/data provider"
    if rule_id.startswith("DESIGN-"):
        return "Study investigator"
    if rule_id == "A2-020" or rule_id == "CHECK_ERROR":
        return "Validator maintainer"
    return "Responsible reviewer"


def _corrective_action(issue: Mapping[str, Any], severity: str) -> str:
    suggestion = str(issue.get("suggestion") or "").strip()
    if severity == INFORMATIONAL:
        text = "No correction required."
        if suggestion:
            text += f" Optional improvement: {suggestion}"
        return text
    if suggestion:
        return suggestion
    return "Provide the missing or corrected evidence and rerun the validator."


def _consequence_text(severity: str, task_id: str) -> str:
    task_label = TASK_DECISION_LABELS[DEFAULT_DECISION_BY_SEVERITY[severity]]
    if severity == CRITICAL:
        return (
            f"{task_id} is on Hold: the evidence establishes that reliable "
            "processing or the requested inference is impossible with the "
            "current inputs. Independent work outside this task may still be "
            "assessed."
        )
    if severity == MAJOR:
        return (
            f"{task_id} is on Hold while the unresolved discrepancy is "
            "investigated; software may run, but the affected conclusion/export "
            "is withheld and independent work remains available."
        )
    if severity == WARNING:
        return (
            f"{task_id} can Proceed with limitation ({task_label}): state the "
            "unsupported claim and what evidence would clarify it."
        )
    if severity == MINOR:
        return (
            f"{task_id} can Proceed: the discrepancy is confined to presentation "
            "or organization, with identities and scientific meaning preserved."
        )
    return (
        f"{task_id} can Proceed: this is a useful observation or optional "
        "improvement with no current defect."
    )


def _what_must_happen(severity: str) -> str:
    if severity in {CRITICAL, MAJOR}:
        return (
            "Resolve the root finding with supporting evidence (see corrective "
            "action), create a new revision, and rerun the dependent checks "
            "before lifting the Hold."
        )
    if severity == WARNING:
        return (
            "Provide the clarifying evidence to remove the limitation; "
            "otherwise retain and state the limitation in the review."
        )
    if severity == MINOR:
        return (
            "No Hold applies; record any deterministic formatting correction in "
            "a derived copy rather than changing source data silently."
        )
    return "No hold applies; no correction is required."


def _finding_id(index: int) -> str:
    return f"F{index:02d}"


def _human_intervention(
    issue: Mapping[str, Any],
    severity: str,
    finding_id: str,
) -> dict[str, Any]:
    code = str(issue.get("code", ""))
    rule_id = str(issue.get("rule_id", ""))
    affected = str(issue.get("affected", ""))
    observed = str(issue.get("observed", issue.get("message", "")))
    expected = str(issue.get("expected", ""))
    if severity in {CRITICAL, MAJOR}:
        to_proceed, to_resolve = "Yes", "Yes"
    elif severity == WARNING:
        to_proceed, to_resolve = "No", "Yes"
    else:
        to_proceed, to_resolve = "No", "No"

    if to_proceed == "Yes" or to_resolve == "Yes":
        owner = _owner_role(rule_id)
        question = (
            f"Can you resolve finding {finding_id} ({code}) affecting "
            f"'{affected}'? Observed: {observed}. Expected: {expected}."
        )
        action = (
            "Hold until a responsible human supplies or confirms the evidence; "
            "no automatic value change is made to the source data."
            if to_proceed == "Yes"
            else "Proceed with the stated limitation; human evidence is needed "
            "to resolve the underlying finding."
        )
    else:
        owner = ""
        question = ""
        if severity == MINOR:
            action = (
                "No human intervention is required to proceed or resolve; no "
                "automatic change is made to source data. Any formatting change "
                "belongs in a derived copy."
            )
        else:
            action = (
                "No human intervention is required to proceed or resolve; "
                "retain this observation as context. No correction is required."
            )
    return {
        "human_to_proceed": to_proceed,
        "human_to_resolve": to_resolve,
        "owner": owner,
        "question": question,
        "action": action,
    }


def build_decision_model(
    issues: Sequence[Mapping[str, Any]],
    checks: Sequence[Mapping[str, Any]],
    config: Any,
    revision: str,
) -> dict[str, Any]:
    """Build the full spec 11 decision record from current audit findings."""
    tasks = task_specs(config)
    task_ids = [task["task"] for task in tasks]

    enriched_issues: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    findings_by_task: dict[str, list[str]] = {task_id: [] for task_id in task_ids}

    for index, issue in enumerate(issues, start=1):
        severity, severity_reason = classify_issue(issue)
        affected_tasks = [
            task_id
            for task_id in affected_tasks_for_issue(issue)
            if task_id in task_ids
        ]
        finding_id = _finding_id(index)
        default_decision = DEFAULT_DECISION_BY_SEVERITY[severity]
        human = _human_intervention(issue, severity, finding_id)
        problem = str(issue.get("message", ""))
        affected = str(issue.get("affected", ""))
        observed = str(issue.get("observed", problem))
        expected = str(issue.get("expected", ""))
        status = str(issue.get("status", "CONFIRMED"))

        enriched = dict(issue)
        enriched.update(
            {
                "spec_severity": severity,
                "severity_reason": severity_reason,
                "default_action": DEFAULT_ACTION_BY_SEVERITY[severity],
                "default_decision": default_decision,
                "affected_tasks": affected_tasks,
            }
        )
        enriched_issues.append(enriched)

        for task_id in affected_tasks:
            findings_by_task[task_id].append(finding_id)

        finding: dict[str, Any] = {
            "finding_id": finding_id,
            "revision": revision,
            "rule_id": str(issue.get("rule_id", "")),
            "code": str(issue.get("code", "")),
            "title": str(issue.get("title", "")),
            "severity": severity,
            "severity_reason": severity_reason,
            "default_action": DEFAULT_ACTION_BY_SEVERITY[severity],
            "default_decision": default_decision,
            "status": status,
            "issue_status": status,
            "closure_state": "OPEN",
            "evidence_location": affected,
            "evidence": {
                "affected": affected,
                "observed": observed,
                "expected": expected,
                "message": problem,
            },
            "affected_records": [
                {
                    "record": affected,
                    "observed": observed,
                    "expected": expected,
                }
            ],
            "tasks": affected_tasks,
            "problem": problem,
            "cause": "Cause unverified.",
            "possible_cause": "Cause unverified.",
            "missing_reason": "not recorded" if status == "MISSING" else None,
            "consequence": (
                "See task_decisions: one consequence and decision per affected task."
                if len(affected_tasks) != 1
                else _consequence_text(severity, affected_tasks[0])
            ),
            "corrective_action": _corrective_action(issue, severity),
            "suggested_source": (
                "Not recorded in validator output; see corrective_action."
            ),
            "human_to_proceed": human["human_to_proceed"],
            "human_to_resolve": human["human_to_resolve"],
            "owner": human["owner"],
            "question": human["question"],
            "action": human["action"],
            "human_intervention": human,
            "acknowledged": False,
            "task_decisions": [],  # filled after task decisions are computed
        }
        findings.append(finding)

    task_decisions: list[dict[str, Any]] = []
    decision_by_task: dict[str, str] = {}
    for task in tasks:
        task_id = task["task"]
        task_findings = [
            finding for finding in findings if task_id in finding["tasks"]
        ]
        unassessed = _assess_prerequisites(checks, task["mandatory_groups"])
        if (
            task_id == "differential_expression"
            and config is not None
            and not has_verified_adapter(
                getattr(config, "analysis_type", None)
            )
            and not any(
                "DESIGN-MODEL-001" in item["rule_ids"] for item in unassessed
            )
        ):
            unassessed.append(
                {
                    "rule_ids": ["DESIGN-MODEL-001"],
                    "reason": (
                        "Model check is not assessed: no verified adapter is "
                        "implemented for analysis_type "
                        f"'{getattr(config, 'analysis_type', None)}'."
                    ),
                }
            )
        decision = decide_task_decision(task_findings, unassessed)
        decision_by_task[task_id] = decision

        reasons: list[str] = []
        for item in unassessed:
            reasons.append("Unassessed mandatory prerequisite: " + item["reason"])
        if any(f["severity"] == CRITICAL for f in task_findings):
            critical = [f for f in task_findings if f["severity"] == CRITICAL]
            reasons.append(
                f"{len(critical)} Critical error finding(s) require Hold."
            )
        if any(f["severity"] == MAJOR for f in task_findings):
            major = [f for f in task_findings if f["severity"] == MAJOR]
            reasons.append(
                f"{len(major)} Major error finding(s) require Hold."
            )
        if any(f["severity"] == WARNING for f in task_findings):
            warnings = [f for f in task_findings if f["severity"] == WARNING]
            reasons.append(
                f"{len(warnings)} Warning finding(s) require Proceed with limitation."
            )
        minor_or_info = [
            f for f in task_findings if f["severity"] in {MINOR, INFORMATIONAL}
        ]
        if minor_or_info and decision != "HOLD":
            reasons.append(
                f"{len(minor_or_info)} Minor/Informational finding(s) do not hold "
                "the task."
            )
        if not reasons:
            reasons.append(
                "Applicable checks completed with no open finding; task may Proceed."
            )

        task_decisions.append(
            {
                "task": task_id,
                "scope": task["scope"],
                "decision": decision,
                "display_decision": TASK_DECISION_LABELS[decision],
                "validation_status": (
                    "UNASSESSED_PREREQUISITE" if unassessed else "ASSESSED"
                ),
                "finding_ids": findings_by_task[task_id],
                "open_findings": len(task_findings),
                "unassessed_mandatory_prerequisites": unassessed,
                "mandatory_prerequisites": [
                    list(group) for group in task["mandatory_groups"]
                ],
                "reasons": reasons,
                "acknowledgement": {
                    "recorded": False,
                    "recorded_items": [],
                    "note": (
                        "No acknowledgement recorded. Acknowledgement is separate "
                        "from validation and cannot override a task decision; "
                        "approval rules are pending owner decision D6."
                    ),
                },
            }
        )

    for finding in findings:
        per_task = []
        for task_id in finding["tasks"]:
            decision = decision_by_task[task_id]
            per_task.append(
                {
                    "task": task_id,
                    "decision": decision,
                    "display_decision": TASK_DECISION_LABELS[decision],
                    "consequence": _consequence_text(finding["severity"], task_id),
                    "what_must_happen": _what_must_happen(finding["severity"]),
                }
            )
        finding["task_decisions"] = per_task
        finding["downstream_decision"] = per_task
        if len(per_task) == 1:
            finding["task"] = per_task[0]["task"]
            finding["decision"] = per_task[0]["decision"]
        else:
            finding["task"] = None
            finding["decision"] = None

    held_tasks = [
        task_id for task_id in task_ids if decision_by_task[task_id] == "HOLD"
    ]
    limitation_tasks = [
        task_id
        for task_id in task_ids
        if decision_by_task[task_id] == "PROCEED_WITH_LIMITATION"
    ]
    proceed_tasks = [
        task_id for task_id in task_ids if decision_by_task[task_id] == "PROCEED"
    ]
    if held_tasks:
        release_decision = "HOLD"
    elif limitation_tasks:
        release_decision = "PROCEED_WITH_LIMITATION"
    else:
        release_decision = "PROCEED"

    has_errors = any(check.get("outcome") == "ERROR" for check in checks)
    export_allowed = release_decision != "HOLD" and not has_errors
    release_reasons: list[str] = []
    if held_tasks:
        release_reasons.append(
            "Required task(s) on Hold: " + ", ".join(held_tasks)
        )
    if limitation_tasks:
        release_reasons.append(
            "Required task(s) proceeding with limitation: "
            + ", ".join(limitation_tasks)
        )
    if not held_tasks and not limitation_tasks:
        release_reasons.append(
            "All required tasks may Proceed with applicable checks complete and "
            "no Critical/Major/Warning finding."
        )
    if has_errors:
        release_reasons.append(
            "One or more checks produced ERROR; metadata export is withheld."
        )

    acknowledgements = {
        "status": "NONE_RECORDED",
        "recorded": [],
        "can_override_validation": False,
        "policy": (
            "Acknowledgement is recorded separately and leaves limitations and "
            "findings visible (Spec 11.5). It never overrides severity, task "
            "decision, Hold, or validation, and no conversational-agent override "
            "path exists. Acknowledgement rules are pending owner decision D6."
        ),
    }
    release_approval = {
        "approved": False,
        "status": "NOT_APPROVED",
        "approval_required": True,
        "eligible_for_review": export_allowed,
        "reason": (
            "Final export requires approval of this revision and its selected "
            "files (Spec 11.2/11.5). The validator cannot grant approval and no "
            "conversational-agent override path exists."
        ),
    }

    return {
        "legacy_verdict_note": (
            "Legacy verdict remains a validation status; task decisions and "
            "release decision are separate code-owned spec fields."
        ),
        "spec_severity_vocabulary": list(SPEC_SEVERITIES),
        "task_decision_vocabulary": list(TASK_DECISIONS),
        "task_decision_labels": dict(TASK_DECISION_LABELS),
        "default_decision_by_severity": dict(DEFAULT_DECISION_BY_SEVERITY),
        "issue_annotations": [
            {
                "spec_severity": enriched["spec_severity"],
                "severity_reason": enriched["severity_reason"],
                "default_action": enriched["default_action"],
                "default_decision": enriched["default_decision"],
                "affected_tasks": enriched["affected_tasks"],
            }
            for enriched in enriched_issues
        ],
        "enriched_issues": enriched_issues,
        "findings": findings,
        "task_decisions": task_decisions,
        "release_decision": {
            "decision": release_decision,
            "display_decision": TASK_DECISION_LABELS[release_decision],
            "reasons": release_reasons,
            "held_tasks": held_tasks,
            "limitation_tasks": limitation_tasks,
            "proceed_tasks": proceed_tasks,
            "metadata_clean_export_allowed": export_allowed,
            "cli_exit_code": 2 if has_errors else (0 if export_allowed else 1),
        },
        "acknowledgements": acknowledgements,
        "release_approval": release_approval,
    }


def release_gate(decision: Mapping[str, Any]) -> tuple[bool, int]:
    """Return (metadata_clean_export_allowed, cli_exit_code) from a release record."""
    release = decision.get("release_decision", decision)
    allowed = bool(release.get("metadata_clean_export_allowed", False))
    if "cli_exit_code" in release:
        return allowed, int(release["cli_exit_code"])
    return allowed, (0 if allowed else 1)
