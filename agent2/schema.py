"""v0.1 metadata contract for the bulk RNA-seq audit.

The contract lives in code, not in the LLM. Change these lists to change what
the validator expects. Every rule that reads them is deterministic.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

# Required for every project. A missing or blank value blocks Gate G2.
REQUIRED_FIELDS = [
    "sample_id",
    "condition",
    "biological_replicate_id",
    "organism",
    "genome",
    "library_layout",
    "strandedness",
]

# Missing values produce warnings, not blocks.
RECOMMENDED_FIELDS = [
    "batch",
    "subject_id",
    "tissue",
    "sex",
]

ALLOWED_VALUES = {
    "library_layout": {"single", "paired"},
    "strandedness": {"forward", "reverse", "unstranded", "unknown"},
}

SUPPORTED_ORGANISMS = {"human", "mouse"}

# Values that usually mean "missing" but arrive as text. They block the gate.
PLACEHOLDER_VALUES = {"na", "n/a", "none", "null", "nan", "missing"}

# Whitespace in these fields changes how R reads factor levels or sample IDs.
BLOCKING_WHITESPACE_FIELDS = {
    "sample_id",
    "condition",
    "batch",
    "biological_replicate_id",
    "subject_id",
    "library_layout",
    "strandedness",
}

# Categorical columns where "Control" and "control" must be flagged.
LEVEL_COLUMNS = [
    "condition",
    "batch",
    "biological_replicate_id",
    "subject_id",
    "organism",
    "library_layout",
    "strandedness",
    "tissue",
    "sex",
]

# Count-matrix columns that are annotations, not samples.
ANNOTATION_COLUMNS = {
    "gene_name",
    "gene_symbol",
    "gene_biotype",
    "gene_type",
    "chromosome",
    "chr",
    "start",
    "end",
    "strand",
    "length",
    "entrez_id",
    "ensembl_id",
    "transcript_id",
    "description",
}


class SampleRecord(BaseModel):
    """One metadata row. Extra columns are allowed and preserved."""

    model_config = ConfigDict(extra="allow")

    sample_id: str
    condition: str
    biological_replicate_id: str
    organism: str
    genome: str
    library_layout: Literal["single", "paired"]
    strandedness: Literal["forward", "reverse", "unstranded", "unknown"]

    @field_validator(
        "sample_id",
        "condition",
        "biological_replicate_id",
        "organism",
        "genome",
    )
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value
