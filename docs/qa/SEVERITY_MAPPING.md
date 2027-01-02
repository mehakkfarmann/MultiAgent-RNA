# Severity, task decision and release gate mapping

Generated from `agent2/decisions.py` (`SEVERITY_MAPPING_TABLE`, `DEFAULT_DECISION_BY_SEVERITY`) with a script; regenerate instead of hand-editing the table.

Source of the vocabulary and default actions: `docs/spec/final_report.md` section 11.1 table (lines 725-733) and section 11.2 decision order (lines 735-740). Legacy fields (`BLOCK`/`WARNING`/`REVIEW`/`PASS`, `summary`, `verdict`) are kept unchanged; the five-level vocabulary is additive in `spec_severity`.

## Vocabulary

- Critical error
- Major error
- Warning
- Minor issue
- Informational message

Task decisions: `HOLD` (Hold), `PROCEED_WITH_LIMITATION` (Proceed with limitation), `PROCEED` (Proceed)

## Default action by severity (spec section 11.1)

| Severity | Decision | Default action label |
|---|---|---|
| Critical error | `HOLD` | Hold |
| Major error | `HOLD` | Hold |
| Warning | `PROCEED_WITH_LIMITATION` | Proceed with limitation |
| Minor issue | `PROCEED` | Proceed |
| Informational message | `PROCEED` | Proceed |

## Legacy issue mapping

Each row is one `(code, legacy source severity)` pair. Mapping is not a blanket `BLOCK`/`WARNING`/`REVIEW`/`PASS` rename: the same code can map to different levels in different contexts. Unmapped pairs raise `ValueError` in `classify_issue` rather than being guessed.

| Code | Legacy source severity | Spec severity | Traceable reason |
|---|---|---|---|
| `DUPLICATE_COLUMNS` | `blocking` | Major error | Spec 11.1 Major: duplicate input headers leave column identity/assignment ambiguous even though parsing may rename columns and software may run. |
| `MISSING_COLUMNS` | `blocking` | Critical error | Spec 11.1 Critical: required metadata columns are absent, so reliable processing or the requested inference is impossible with current inputs. |
| `META-INPUT-001` | `blocking` | Critical error | Spec 11.1 Critical: provenance fields required for FASTQ input are missing, so reliable FASTQ processing cannot proceed. |
| `INVALID_ROW` | `blocking` | Critical error | Spec 11.1 Critical: required metadata values violate the declared value contract, so reliable processing is impossible with current inputs. |
| `DUPLICATE_SAMPLE_ID` | `blocking` | Major error | Spec 11.1 Major: a duplicated sample_id puts material sample identity and assignment in doubt even though the table can be read. |
| `WHITESPACE` | `blocking` | Major error | Spec 11.1 Major: whitespace in an identity or design metadata field can change sample/group assignment, putting material assignment in doubt. |
| `META-NA-001` | `blocking` | Critical error | Spec 11.1 Critical: a placeholder/blank in a critical field (sample_id or a declared design/pairing variable) prevents reliable assignment of the requested comparison/export. |
| `NEAR_DUPLICATE_LEVELS` | `blocking` | Major error | Spec 11.1 Major: case/spacing variants make factor-level assignment ambiguous; hold until the intended spelling is confirmed even though software may run. |
| `CONDITION_LEVELS` | `blocking` | Critical error | Spec 11.1 Critical and boundary case: a confirmed absent comparator (fewer than two condition levels) makes the requested contrast impossible. |
| `GROUP_SIZE` | `blocking` | Critical error | Spec 11.1 Critical: a condition group has fewer than two samples, so reliable inference for the comparison is impossible with current inputs. |
| `REPLICATES` | `blocking` | Critical error | Spec 11.1 Critical: a condition lacks at least two distinct biological replicates, so independent inference is impossible with current inputs. |
| `DESIGN-REP-001` | `blocking` | Critical error | Spec 11.1 Critical: a condition group has at most one independent unit, so a reliable comparison is impossible with current inputs. |
| `DESIGN-PAIR-001` | `blocking` | Critical error | Spec 11.1 Critical and boundary case: a paired design has at most one complete pair, a confirmed absent comparator for the requested paired inference. |
| `BATCH_CONFOUNDING` | `blocking` | Critical error | Spec 11.1 Critical example: treatment/condition is perfectly confounded with batch, so the requested adjusted inference is impossible. |
| `GENE_COLUMN` | `blocking` | Critical error | Spec 11.1 Critical: the count matrix lacks the required gene_id column, so reliable count-matrix processing is impossible without reshaping. |
| `TRANSPOSED_MATRIX` | `blocking` | Critical error | Spec 11.1 Critical: matrix orientation is samples-by-genes rather than genes-by-samples, so reliable count-matrix processing is impossible without transposition. |
| `SAMPLE_MISSING_IN_MATRIX` | `blocking` | Major error | Spec 11.1 Major and boundary case: metadata and matrix disagree about sample membership, putting material sample assignment in doubt until reconciled. |
| `SAMPLE_MISSING_IN_METADATA` | `blocking` | Major error | Spec 11.1 Major and boundary case: metadata and matrix disagree about sample membership, putting material sample assignment in doubt until reconciled. |
| `MATRIX_EMPTY` | `blocking` | Critical error | Spec 11.1 Critical: the count matrix has no sample columns, so processing/inference is impossible. |
| `NON_NUMERIC_COUNTS` | `blocking` | Critical error | Spec 11.1 Critical: non-numeric count values make reliable numeric processing impossible. |
| `NON_FINITE_COUNTS` | `blocking` | Critical error | Spec 11.1 Critical: non-finite count values make reliable numeric processing impossible. |
| `NON_INTEGER_COUNTS` | `blocking` | Critical error | Spec 11.1 Critical: declared raw_counts contain non-integer values, so the raw-count prerequisite fails and processing cannot proceed reliably as declared. |
| `NEGATIVE_COUNTS` | `blocking` | Critical error | Spec 11.1 Critical: negative count-like values are invalid inputs for the requested count-based analysis. |
| `LIBRARY_SIZE` | `blocking` | Critical error | Spec 11.1 Critical: a sample has non-positive library size, so normalization/model processing cannot proceed reliably. |
| `PROCESSING-001` | `blocking` | Major error | Spec 11.1 Major: processed input lacks its processing description, leaving scale/transformation interpretation in doubt even though software may run; no automatic correction is allowed. |
| `DATA-INPUT-001` | `blocking` | Critical error | Spec 11.1 Critical: declared input type is incompatible with the requested analysis without a defined transformation, so reliable inference is impossible with current inputs. |
| `DUPLICATE_GENE_ID` | `blocking` | Major error | Spec 11.1 Major: duplicate gene IDs leave feature identity/aggregation ambiguous, putting interpretation in doubt even though software may run. |
| `SUMMARY_ROW` | `blocking` | Major error | Spec 11.1 Major: aligner/quantifier summary rows in gene_id are not gene features, putting differential-expression interpretation in doubt until the user removes them; metadata export remains independent. |
| `SAMPLE_IDENTITY_MISMATCH` | `blocking` | Critical error | Spec 11.1 Critical and section 4.3: a sample column's trusted fingerprint does not match the manifest, so the observation identity and any inference using that column are unreliable. |
| `IDENTITY_MANIFEST_INVALID` | `blocking` | Critical error | Spec 11.1 Critical and section 4.3: the trusted identity manifest is malformed, incomplete or unreadable, so sample identity cannot be verified and the dependent analysis must be held. |
| `CHECK_ERROR` | `blocking` | Critical error | Spec 11.1 Critical and 11.2 step 2/3: a required check could not be assessed (unverified), so task readiness is held until it can complete. |
| `FORMULA_UNSAFE` | `blocking` | Critical error | Spec 11.1 Critical: the requested design formula contains syntax outside the safe R AST subset, so the model cannot be evaluated without risking code execution in the analysis engine. |
| `FORMULA_UNKNOWN_COLUMN` | `blocking` | Critical error | Spec 11.1 Critical: the design formula names a symbol that is not a declared metadata column, so the requested model cannot be constructed from the supplied data. |
| `FORMULA_MISSING_VALUE` | `blocking` | Critical error | Spec 11.1 Critical: a metadata column referenced by the design formula contains a missing or placeholder value, so the model matrix is not defined on the supplied observations. |
| `FORMULA_NONFINITE_VALUE` | `blocking` | Critical error | Spec 11.1 Critical: a metadata column referenced by the design formula contains a non-finite value, so the requested model cannot be evaluated reliably. |
| `REDUCED_FORMULA_REJECTED` | `blocking` | Critical error | Spec 11.1 Critical: the requested reduced formula contains syntax outside the safe R AST subset or names data the model cannot be built from, so the requested reduced-model comparison cannot be evaluated without risking code execution in the analysis engine. |
| `COLUMN_TYPE_UNDECLARED` | `blocking` | Critical error | Spec 11.1 Critical: a formula column has numeric or mixed numeric/non-numeric values but no declared factor/numeric type, so the model matrix coding is ambiguous and the validator will not guess it. |
| `COLUMN_TYPE_UNKNOWN_COLUMN` | `blocking` | Critical error | Spec 11.1 Critical: column_types declares a column absent from the metadata, so the declared model matrix cannot be built as configured. |
| `DESIGN_NUMERIC_INVALID` | `blocking` | Critical error | Spec 11.1 Critical and section 8.2: a declared numeric covariate has missing, non-numeric or non-finite values, so the model matrix is not defined before construction. |
| `DESIGN_SAMPLE_MISMATCH` | `blocking` | Major error | Spec 11.1 Major and section 8.2: metadata rows and count-matrix sample columns disagree or are duplicated, putting modeled observation identity and order in doubt until reconciled. |
| `DESIGN_MATRIX_FAILED` | `blocking` | Critical error | Spec 11.1 Critical: R model.matrix() could not construct the declared design matrix, so reliable fixed-design inference is impossible with the supplied data. |
| `DESIGN_MATRIX_RANK_DEFICIENT` | `blocking` | Critical error | Spec 11.1 Critical and section 8: the design matrix QR rank is below its column count, so the requested model effects are not jointly estimable with current inputs. |
| `DESIGN_MATRIX_NO_RESIDUAL_DF` | `blocking` | Critical error | Spec 11.1 Critical and section 8: n - rank equals zero, so dispersion estimation and standard fixed-design inference have no residual degrees of freedom. |
| `CONTRAST_MISSING` | `blocking` | Critical error | Spec 11.1 Critical: no explicit contrast was supplied, so the test group versus reference direction cannot be chosen or guessed from alphabetical order or names such as control. |
| `CONTRAST_COLUMN_UNKNOWN` | `blocking` | Critical error | Spec 11.1 Critical: the declared contrast names a column absent from the metadata, so the requested comparison cannot be defined or assessed. |
| `CONTRAST_COLUMN_NOT_IN_FORMULA` | `blocking` | Critical error | Spec 11.1 Critical: the declared contrast column is not part of the design formula, so the requested comparison is not represented by the model. |
| `CONTRAST_NUMERIC_UNSUPPORTED` | `blocking` | Critical error | Spec 11.1 Critical: the declared contrast column is numeric and numeric contrasts remain unsupported on hold in this step, so the comparison cannot be assessed. |
| `CONTRAST_INTERACTION_UNSUPPORTED` | `blocking` | Critical error | Spec 11.1 Critical: the declared contrast column participates in a formula interaction and interaction contrasts remain unsupported on hold in this step. |
| `CONTRAST_NUMERATOR_EQUALS_DENOMINATOR` | `blocking` | Critical error | Spec 11.1 Critical: contrast numerator and denominator name the same group, so no directional comparison exists and the requested contrast is undefined. |
| `CONTRAST_LEVEL_UNKNOWN` | `blocking` | Critical error | Spec 11.1 Critical: contrast numerator or denominator is not an observed level of the contrast column, so the requested comparison cannot be defined. |
| `CONTRAST_NO_INTERCEPT_UNSUPPORTED` | `blocking` | Critical error | Spec 11.1 Critical: the design formula drops the intercept (0 or -1), so the design matrix has no reference-level coefficient and the declared contrast cannot be evaluated against a reference group as specified. |
| `CONTRAST_NOT_ESTIMABLE` | `blocking` | Critical error | Spec 11.1 Critical: the declared contrast vector is not in the row space of the design matrix (rank(rbind(X, c)) is above rank(X)), so the requested comparison is not estimable and differential expression cannot proceed as specified. |
| `REDUCED_NOT_NESTED` | `blocking` | Critical error | Spec 11.1 Critical with section 8.2: the reduced design matrix is not nested in the full design matrix (rank(cbind(X_full, X_reduced)) is below rank(X_full)), so the reduced column space is not a subspace and the likelihood-ratio test is not valid as specified. |
| `REDUCED_SAME_MODEL` | `blocking` | Critical error | Spec 11.1 Critical with section 8.2: the full-minus-reduced rank difference is 0, so the reduced model spans the same column space as the full model and there is no joint null hypothesis for the likelihood-ratio test to reject. |
| `REDUCED_RANK_DEFICIENT` | `blocking` | Critical error | Spec 11.1 Critical with section 8.2: the reduced design matrix is rank deficient (its QR rank is below its column count), so the package full-rank requirement for the reduced fit is not met and the likelihood-ratio test cannot be evaluated. |
| `REDUCED_NO_INTERCEPT_UNSUPPORTED` | `blocking` | Critical error | Spec 11.1 Critical: the reduced formula drops the intercept (0 or -1), and version 1 does not support a no-intercept reduced model in a nested likelihood-ratio test; the validator never changes a formula. |
| `WHITESPACE` | `warning` | Minor issue | Spec 11.1 Minor: whitespace is confined to a non-key metadata field, a presentation/organization discrepancy that preserves identities and scientific meaning for the selected task. |
| `RECOMMENDED_MISSING` | `warning` | Warning | Spec 11.1 Warning: missing recommended metadata can limit attribution, interpretation or a later question; the declared task can still be performed with that limitation. |
| `RECOMMENDED_EMPTY` | `warning` | Warning | Spec 11.1 Warning: empty recommended metadata values limit interpretation or a later question; the declared task can still be performed with that limitation. |
| `ORGANISM_SUPPORT` | `warning` | Warning | Spec 11.1 Warning: an organism outside v0.1 support needs annotation setup, limiting the declared task rather than proving it impossible. |
| `STRANDEDNESS_UNKNOWN` | `warning` | Warning | Spec 11.1 Warning: unknown/blank strandedness is acceptable for count-matrix input but limits interpretation or a later FASTQ question. |
| `SUBJECT_SEX_CONFLICT` | `warning` | Warning | Spec 11.1 Warning: conflicting sex values for a subject limit interpretation while the declared task can still be performed; whether this should become a Hold is pending owner decision D1. |
| `GROUP_SIZE` | `warning` | Warning | Spec 11.1 Warning: a group with two samples has low power; the task can proceed with a stated power limitation. |
| `DESIGN-REP-002` | `warning` | Warning | Spec 11.1 Warning: two independent units give low power for that group; the task can proceed with a stated power limitation. |
| `DESIGN-PAIR-001` | `warning` | Warning | Spec 11.1 Warning: only two complete pairs give low power; the paired task can proceed with a stated power limitation. |
| `DESIGN-REP-004` | `warning` | Warning | Spec 11.1 Warning: a subject repeated within one condition is not an independent unit, limiting interpretation while remaining visible; whether this should become a Hold is pending owner decision D1. |
| `BATCH_CONFOUNDING` | `warning` | Warning | Spec 11.1 Warning: some batches contain only one condition, so batch attribution is limited; the task can proceed with that stated limitation. |
| `SIZE_FACTOR_ESTIMABILITY` | `warning` | Warning | Spec 11.1 Warning: no all-positive gene prevents median-of-ratios size-factor estimation; this is a structural limitation, not proof the experiment is invalid. |
| `GENE_ID_VERSION` | `warning` | Warning | Spec 11.1 Warning: mixed Ensembl version suffixes may complicate annotation matching; the task can proceed with that stated limitation. |
| `META-INPUT-001` | `info` | Informational message | Spec 11.1 Informational: missing provenance fields are provenance-only for this input type, a useful observation with no current defect for the declared task. |
| `META-NA-001` | `info` | Warning | Spec 11.1 Warning: a placeholder/blank in a non-critical field, or missingness concentrated in one condition, limits interpretation but does not prevent the declared task. |
| `CONDITION_LEVELS` | `info` | Informational message | Spec 11.1 Informational: more than two condition levels is context for defining contrasts/reference, not a current defect. |
| `DESIGN-PAIR-002` | `info` | Warning | Spec 11.1 Warning: pairing_variable is set while design_type is unpaired; this configuration mismatch could matter for design interpretation, so proceed with a limitation pending confirmation. |
| `DESIGN-PAIR-001` | `info` | Warning | Spec 11.1 Warning: incomplete paired subjects limit interpretation of the paired comparison; whether structural paired-design contradictions should become a Hold is pending owner decision D1. |
| `PROCESSING-001` | `info` | Warning | Spec 11.1 Warning: a processing description is present but its match to the matrix scale is unverified, limiting confidence in interpretation while processed input is never auto-approved. |
| `DATA-INPUT-001` | `info` | Informational message | Spec 11.1 Informational: an input-type caveat (for example integers do not prove raw counts, or a provenance/workflow note) is useful context with no observed current defect. |
| `GENE_ID_VERSION` | `info` | Informational message | Spec 11.1 Informational: uniform versioned Ensembl IDs are a useful annotation caveat with no observed current defect. |
| `MISSING_EXPRESSION` | `info` | Warning | Spec 11.1 Warning: missing expression cells require a documented policy and limit interpretation of processed input, though the task can proceed with that limitation. |
| `DATA-DIST-001` | `info` | Warning | Spec 11.1 Warning: sample medians beyond the configured MAD threshold identify potential outliers; inspect them, but the task can proceed with that limitation. |
| `BATCH_DESIGN` | `info` | Informational message | Spec 11.1 Informational: condition is crossed with batch, a useful positive observation with no current defect. |
| `DESIGN-REP-003` | `info` | Informational message | Spec 11.1 Informational: a condition group has three or more independent units, a useful positive observation with no current defect. |
| `DESIGN_MATRIX_RANK_UNSTABLE` | `info` | Warning | Spec 11.1 Warning and section 8.2: the QR rank changes under a sensitivity probe around the recorded tolerance, so the rank decision needs review even though the matrix was built. |
| `SUMMARY` | `info` | Informational message | Spec 11.1 Informational: dataset dimensions are a neutral observation with no current defect. |

## Task scope and mandatory prerequisites

The validator declares two tasks in `agent2/decisions.py` (`task_specs`): `metadata_export` and `differential_expression`. The second task includes the metadata prerequisites plus design and count-matrix checks that apply to the declared configuration. Metadata structure/value/provenance findings affect both tasks; analysis-only rules affect only `differential_expression` (`ANALYSIS_ONLY_RULES`).

Mandatory prerequisite groups are assessed in `_assess_prerequisites`: a group with no recorded check, an `ERROR` outcome, or a `NOT_PERFORMED` mandatory check holds the task before any severity combination (spec section 11.2 step 3 and section 12.2).

## Owner decisions not silently decided

Pending decisions D1 (Hold severity for subject sex conflict, uncollapsed technical replicates and structural paired-design contradictions), D2 (new verdict word), D3 (`input_data_type=fastq` with a count matrix), and D6 (acknowledgement rules) remain pending in `docs/qa/PHASES.md`. The current mapping keeps those findings at their existing non-HOLD legacy behavior, does not add a legacy verdict word, and provides no acknowledgement override path (`acknowledgements.can_override_validation` is false; `release_approval.approved` is false because the validator cannot grant approval).
