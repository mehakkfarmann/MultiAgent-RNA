"""Stable rule registry for the Agent 2 audit.

Rule IDs are the contract. Issue codes describe the specific finding; the
rule describes the check that produced it. This registry is the single place
where titles, default severities and expected conditions are defined.
"""

from __future__ import annotations

from dataclasses import dataclass

RULESET_VERSION = "1.3.0"

# Severity vocabulary used by the audit contract.
SEVERITIES = ("BLOCK", "WARNING", "REVIEW", "PASS")

# Existing v0.1 display groups stay intact for report compatibility.
LEGACY_TO_SEVERITY = {
    "blocking": "BLOCK",
    "warning": "WARNING",
    "info": "REVIEW",
}

# Informational notes that mean "the check ran clean", not "review needed".
INFORMATIONAL_PASS_CODES = {"BATCH_DESIGN", "SUMMARY", "DESIGN-REP-003"}

STATUS_LABELS = (
    "CONFIRMED",
    "POTENTIAL",
    "MISSING",
    "UNKNOWN",
    "AMBIGUOUS",
    "CONFLICTING",
    "UNVERIFIED",
    "NOT_APPLICABLE",
)


@dataclass(frozen=True)
class Rule:
    rule_id: str
    title: str
    default_severity: str
    check: str
    affected: str
    expected: str

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "title": self.title,
            "default_severity": self.default_severity,
            "check": self.check,
            "affected": self.affected,
            "expected": self.expected,
        }


RULES: dict[str, Rule] = {}


def _rule(
    rule_id: str,
    title: str,
    default_severity: str,
    check: str,
    affected: str,
    expected: str,
) -> None:
    RULES[rule_id] = Rule(
        rule_id=rule_id,
        title=title,
        default_severity=default_severity,
        check=check,
        affected=affected,
        expected=expected,
    )


# Structure and field-level checks.
_rule(
    "A2-001",
    "Input headers contain no duplicate columns",
    "BLOCK",
    "check_raw_header_duplicates",
    "input header",
    "each column name appears exactly once",
)
_rule(
    "A2-002",
    "All required metadata columns are present",
    "BLOCK",
    "check_required_columns",
    "metadata schema",
    "all required columns exist",
)
_rule(
    "A2-003",
    "Every metadata row satisfies the value contract",
    "BLOCK",
    "check_rows",
    "metadata row",
    "each row matches the declared types and allowed values",
)
_rule(
    "A2-004",
    "Sample IDs are unique",
    "BLOCK",
    "check_duplicate_sample_ids",
    "sample_id",
    "each sample_id appears in exactly one row",
)
_rule(
    "A2-005",
    "Design values have no leading or trailing whitespace",
    "BLOCK",
    "check_whitespace",
    "metadata fields",
    "no leading or trailing whitespace in any value",
)
_rule(
    "A2-007",
    "Factor levels use one exact spelling",
    "BLOCK",
    "check_near_duplicate_levels",
    "metadata factor levels",
    "one spelling per factor level, with no case or spacing variants",
)
_rule(
    "A2-008",
    "Recommended fields are present and filled",
    "WARNING",
    "check_recommended",
    "recommended metadata fields",
    "recommended fields are filled when the information is known",
)
_rule(
    "A2-009",
    "Organism is within supported scope",
    "WARNING",
    "check_organism",
    "organism",
    "human or mouse for the v0.1 workflow",
)
_rule(
    "A2-010",
    "Library strandedness is resolved",
    "WARNING",
    "check_strandedness",
    "strandedness",
    "known strandedness (forward, reverse or unstranded)",
)

# Experimental-design checks.
_rule(
    "A2-011",
    "Condition levels and group sizes support a comparison",
    "BLOCK",
    "check_condition",
    "condition",
    "two or more levels and at least two samples per level",
)
_rule(
    "A2-012",
    "Each condition has biological replicates",
    "BLOCK",
    "check_replicates",
    "biological_replicate_id",
    "at least two distinct biological replicates per condition",
)
_rule(
    "A2-013",
    "Batch is not confounded with condition",
    "BLOCK",
    "check_batch",
    "batch",
    "condition remains estimable after batch adjustment",
)

# Count-matrix checks.
_rule(
    "A2-014",
    "Count matrix has a gene_id column",
    "BLOCK",
    "check_gene_column",
    "count matrix",
    "a gene_id column on a genes-by-samples matrix",
)
_rule(
    "A2-015",
    "Count matrix orientation is genes-by-samples",
    "BLOCK",
    "check_transposed_matrix",
    "count matrix",
    "genes as rows and samples as columns",
)
_rule(
    "A2-016",
    "Metadata and matrix sample IDs match exactly",
    "BLOCK",
    "check_id_matching",
    "sample IDs",
    "identical sample-ID sets in metadata and count-matrix columns",
)
_rule(
    "A2-017",
    "Count values are numeric and finite",
    "BLOCK",
    "check_counts_values",
    "count matrix",
    "numeric, finite values in every sample column",
)
_rule(
    "A2-018",
    "Gene IDs are unique",
    "BLOCK",
    "check_duplicate_genes",
    "gene_id",
    "one row per gene ID before differential expression",
)
_rule(
    "IDENTITY-001",
    "Count-matrix sample identity matches the trusted manifest",
    "BLOCK",
    "check_identity_manifest",
    "count matrix",
    "each sample column matches its trusted per-sample gene/value fingerprint",
)

# Audit bookkeeping.
_rule(
    "A2-019",
    "Dataset dimensions are recorded",
    "PASS",
    "add_summary",
    "dataset",
    "metadata rows, matrix samples and genes are reported",
)
_rule(
    "A2-020",
    "Validator completes and produces a verdict",
    "BLOCK",
    "run",
    "validator",
    "the audit completes without an unhandled error",
)

# Step 2: analysis configuration and declared-input rules.
_rule(
    "META-INPUT-001",
    "Provenance fields are present when the input requires them",
    "REVIEW",
    "check_input_provenance",
    "provenance fields",
    "genome, library_layout and strandedness are declared when required",
)
_rule(
    "META-NA-001",
    "Placeholder values are handled according to field role",
    "BLOCK",
    "check_placeholders",
    "metadata fields",
    "no placeholders in critical fields, and missingness is not group-concentrated",
)
_rule(
    "META-SEX-001",
    "A subject has one consistent sex value",
    "WARNING",
    "check_subject_sex_consistency",
    "subject_id",
    "each subject_id has the same sex value in every row",
)
_rule(
    "DATA-INPUT-001",
    "Declared input type matches observed values and analysis",
    "BLOCK",
    "check_data_input",
    "count matrix",
    "declared input type is compatible with observed values and the analysis",
)
_rule(
    "DATA-INT-001",
    "Raw counts are integer-valued",
    "BLOCK",
    "check_integer_counts",
    "count matrix",
    "raw_counts are integer-valued",
)
_rule(
    "DATA-GENEID-001",
    "Gene ID version suffixes are consistent",
    "WARNING",
    "check_gene_id_versions",
    "gene_id",
    "Ensembl gene IDs are either all versioned or all unversioned",
)
_rule(
    "DATA-SUMMARY-001",
    "Count matrix gene_id excludes summary rows",
    "BLOCK",
    "check_summary_rows",
    "gene_id",
    "only gene features in gene_id, without aligner/quantifier summary rows",
)
_rule(
    "DATA-RAW-001",
    "Raw-count-like values are non-negative",
    "BLOCK",
    "check_raw_counts",
    "count matrix",
    "raw_counts and estimated_counts are non-negative",
)
_rule(
    "DATA-LIBSIZE-001",
    "Library sizes are positive",
    "BLOCK",
    "check_library_sizes",
    "count matrix",
    "every sample has a positive total library size",
)
_rule(
    "DATA-SIZEFACTOR-001",
    "Size factors are estimable",
    "WARNING",
    "check_size_factors",
    "count matrix",
    "at least one gene has positive counts in every sample",
)
_rule(
    "DATA-TMM-001",
    "TMM normalization is applicable",
    "WARNING",
    "tmm_normalization",
    "count matrix",
    "TMM diagnostics are run only for count-like input and are delegated to edgeR",
)
_rule(
    "DATA-DIST-001",
    "Processed per-sample distributions are consistent",
    "REVIEW",
    "check_processed_distribution",
    "count matrix",
    "sample medians are within the configured MAD threshold",
)
_rule(
    "DATA-MISS-001",
    "Missing expression values are reviewed for processed input",
    "REVIEW",
    "check_missing_expression",
    "count matrix",
    "missing expression values are explained or absent",
)
_rule(
    "PROCESSING-001",
    "Processed input has a documented processing description",
    "BLOCK",
    "check_processing_description",
    "analysis configuration",
    "normalization and transformation are described for processed input",
)
_rule(
    "DESIGN-PAIR-001",
    "Paired subjects have complete condition pairs",
    "BLOCK",
    "check_design_pairs",
    "paired subjects",
    "each subject has every contrast condition level",
)
_rule(
    "DESIGN-PAIR-002",
    "Pairing variable matches the declared design type",
    "REVIEW",
    "check_pairing_declaration",
    "analysis configuration",
    "pairing_variable is set only when design_type is paired",
)
_rule(
    "DESIGN-REP-001",
    "Condition group has only one independent unit",
    "BLOCK",
    "check_design_replicates",
    "condition group",
    "at least three independent units per condition group",
)
_rule(
    "DESIGN-REP-002",
    "Condition group has two independent units",
    "WARNING",
    "check_design_replicates",
    "condition group",
    "at least three independent units per condition group",
)
_rule(
    "DESIGN-REP-003",
    "Condition group has three or more independent units",
    "PASS",
    "check_design_replicates",
    "condition group",
    "at least three independent units per condition group",
)
_rule(
    "DESIGN-REP-004",
    "A subject appears in more than one sample row within a condition",
    "WARNING",
    "check_design_subject_reuse",
    "subject_id",
    "each subject_id appears in at most one sample row per condition",
)
_rule(
    "DESIGN-MODEL-001",
    "Requested analysis method has a verified adapter",
    "REVIEW",
    "check_analysis_adapter",
    "analysis configuration",
    "analysis_type is supported by an implemented adapter",
)
_rule(
    "DESIGN-MODEL-002",
    "Design formula is restricted and validated in R before evaluation",
    "BLOCK",
    "check_design_formula_r",
    "analysis configuration",
    (
        "Rscript and DESeq2 are verified, and the formula uses only declared "
        "metadata columns, allowed operators and 0/1/-1 intercept constants"
    ),
)
_rule(
    "DESIGN-MODEL-003",
    "V13 model matrix, rank and contrast checks remain not assessed",
    "REVIEW",
    "v13_remaining_checks",
    "analysis configuration",
    (
        "rank, residual df, contrast estimability and nested LRT checks are "
        "implemented and assessed before V13 is cleared"
    ),
)
_rule(
    "DESIGN-MODEL-004",
    "Design matrix dimensions, rank and residual degrees of freedom match R",
    "BLOCK",
    "check_design_matrix_r",
    "analysis configuration",
    (
        "metadata columns are typed explicitly, rows align to the count-matrix "
        "sample order without dropping rows, model.matrix() uses the declared "
        "formula, QR rank is not below the column count and residual df is "
        "positive"
    ),
)
_rule(
    "DESIGN-MODEL-005",
    "Reduced formula forms a valid nested likelihood-ratio comparison",
    "BLOCK",
    "check_reduced_lrt",
    "analysis configuration",
    (
        "a declared reduced formula is built on the same metadata rows as the "
        "full model, its column space lies inside the full column space "
        "(rank(cbind(X_full, X_reduced)) == rank(X_full)), its QR rank is "
        "not below its column count, the full-minus-reduced rank difference "
        "is positive so a joint null hypothesis remains to test, and the "
        "reduced model keeps an intercept in version 1"
    ),
)

_rule(
    "DESIGN-CONTRAST-001",
    "Declared contrast uses an observed factor column and two distinct groups",
    "BLOCK",
    "check_contrast",
    "analysis configuration",
    (
        "contrast column exists in metadata and design_formula, is a "
        "categorical factor, numerator (test group) and denominator "
        "(reference group) are observed levels that differ, and the "
        "denominator is used as the reference level in the design matrix; "
        "numeric and interaction contrasts remain on hold"
    ),
)

_rule(
    "DESIGN-CONTRAST-002",
    "Declared contrast vector is estimable under the design matrix",
    "BLOCK",
    "check_contrast_estimability",
    "analysis configuration",
    (
        "the contrast vector c built from the design-matrix columns "
        "lies in the row space of X: rank(rbind(X, c)) == rank(X) "
        "under qr(LAPACK = FALSE, tol = 1e-7); a contrast that is "
        "not estimable holds differential_expression"
    ),
)

# Checks that cannot run in count-matrix v1 are documented, not hidden.
_rule(
    "A2-021",
    "FASTQ inventory and R1/R2 pairing",
    "REVIEW",
    "fastq_inventory",
    "FASTQ files",
    "FASTQ files are available and paired-end mates are associated",
)
_rule(
    "A2-022",
    "Repository metadata cross-check",
    "REVIEW",
    "repository_lookup",
    "repository records",
    "BioSample/SRA/GEO/ENA records are available and consistent",
)


CODE_TO_RULE: dict[str, str] = {
    "DUPLICATE_COLUMNS": "A2-001",
    "MISSING_COLUMNS": "A2-002",
    "INVALID_ROW": "A2-003",
    "DUPLICATE_SAMPLE_ID": "A2-004",
    "WHITESPACE": "A2-005",
    "NEAR_DUPLICATE_LEVELS": "A2-007",
    "RECOMMENDED_MISSING": "A2-008",
    "RECOMMENDED_EMPTY": "A2-008",
    "ORGANISM_SUPPORT": "A2-009",
    "STRANDEDNESS_UNKNOWN": "A2-010",
    "CONDITION_LEVELS": "A2-011",
    "GROUP_SIZE": "A2-011",
    "REPLICATES": "A2-012",
    "BATCH_CONFOUNDING": "A2-013",
    "BATCH_DESIGN": "A2-013",
    "GENE_COLUMN": "A2-014",
    "TRANSPOSED_MATRIX": "A2-015",
    "SAMPLE_MISSING_IN_MATRIX": "A2-016",
    "SAMPLE_MISSING_IN_METADATA": "A2-016",
    "MATRIX_EMPTY": "A2-017",
    "NON_NUMERIC_COUNTS": "A2-017",
    "NON_FINITE_COUNTS": "A2-017",
    "DUPLICATE_GENE_ID": "A2-018",
    "SAMPLE_IDENTITY_MISMATCH": "IDENTITY-001",
    "IDENTITY_MANIFEST_INVALID": "IDENTITY-001",
    "SUMMARY": "A2-019",
    "CHECK_ERROR": "A2-020",
    "META-INPUT-001": "META-INPUT-001",
    "META-NA-001": "META-NA-001",
    "SUBJECT_SEX_CONFLICT": "META-SEX-001",
    "DATA-INPUT-001": "DATA-INPUT-001",
    "NON_INTEGER_COUNTS": "DATA-INT-001",
    "DATA-GENEID-001": "DATA-GENEID-001",
    "GENE_ID_VERSION": "DATA-GENEID-001",
    "SUMMARY_ROW": "DATA-SUMMARY-001",
    "NEGATIVE_COUNTS": "DATA-RAW-001",
    "LIBRARY_SIZE": "DATA-LIBSIZE-001",
    "SIZE_FACTOR_ESTIMABILITY": "DATA-SIZEFACTOR-001",
    "TMM_NORMALIZATION": "DATA-TMM-001",
    "DATA-DIST-001": "DATA-DIST-001",
    "MISSING_EXPRESSION": "DATA-MISS-001",
    "PROCESSING-001": "PROCESSING-001",
    "DESIGN-PAIR-001": "DESIGN-PAIR-001",
    "DESIGN-PAIR-002": "DESIGN-PAIR-002",
    "DESIGN-REP-001": "DESIGN-REP-001",
    "DESIGN-REP-002": "DESIGN-REP-002",
    "DESIGN-REP-003": "DESIGN-REP-003",
    "DESIGN-REP-004": "DESIGN-REP-004",
    "FORMULA_UNSAFE": "DESIGN-MODEL-002",
    "FORMULA_UNKNOWN_COLUMN": "DESIGN-MODEL-002",
    "FORMULA_MISSING_VALUE": "DESIGN-MODEL-002",
    "FORMULA_NONFINITE_VALUE": "DESIGN-MODEL-002",
    "REDUCED_FORMULA_REJECTED": "DESIGN-MODEL-002",
    "COLUMN_TYPE_UNDECLARED": "DESIGN-MODEL-004",
    "COLUMN_TYPE_UNKNOWN_COLUMN": "DESIGN-MODEL-004",
    "DESIGN_NUMERIC_INVALID": "DESIGN-MODEL-004",
    "DESIGN_SAMPLE_MISMATCH": "DESIGN-MODEL-004",
    "DESIGN_MATRIX_FAILED": "DESIGN-MODEL-004",
    "DESIGN_MATRIX_RANK_DEFICIENT": "DESIGN-MODEL-004",
    "DESIGN_MATRIX_NO_RESIDUAL_DF": "DESIGN-MODEL-004",
    "DESIGN_MATRIX_RANK_UNSTABLE": "DESIGN-MODEL-004",
    "REDUCED_NOT_NESTED": "DESIGN-MODEL-005",
    "REDUCED_SAME_MODEL": "DESIGN-MODEL-005",
    "REDUCED_RANK_DEFICIENT": "DESIGN-MODEL-005",
    "REDUCED_NO_INTERCEPT_UNSUPPORTED": "DESIGN-MODEL-005",
    "CONTRAST_MISSING": "DESIGN-CONTRAST-001",
    "CONTRAST_COLUMN_UNKNOWN": "DESIGN-CONTRAST-001",
    "CONTRAST_COLUMN_NOT_IN_FORMULA": "DESIGN-CONTRAST-001",
    "CONTRAST_NUMERIC_UNSUPPORTED": "DESIGN-CONTRAST-001",
    "CONTRAST_INTERACTION_UNSUPPORTED": "DESIGN-CONTRAST-001",
    "CONTRAST_NUMERATOR_EQUALS_DENOMINATOR": "DESIGN-CONTRAST-001",
    "CONTRAST_LEVEL_UNKNOWN": "DESIGN-CONTRAST-001",
    "CONTRAST_NO_INTERCEPT_UNSUPPORTED": "DESIGN-CONTRAST-001",
    "CONTRAST_NOT_ESTIMABLE": "DESIGN-CONTRAST-002",
}


def rule_for_code(code: str) -> Rule:
    return RULES[CODE_TO_RULE[code]]


def rule_dicts() -> list[dict]:
    return [rule.to_dict() for rule in RULES.values()]
