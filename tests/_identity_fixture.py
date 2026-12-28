"""Test-only helpers for supplying a matching identity manifest.

G05's own acceptance test builds its trusted manifest from independent
per-sample source files. Existing regression tests predate the optional
manifest input and exercise unrelated checks, so these helpers write a
manifest copy of the exact expected fixture values they are validating.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

from agent2.checks import matrix_sample_ids


def write_identity_manifest(counts: pd.DataFrame, path: Path) -> Path | None:
    """Write a genes-by-samples manifest from expected fixture counts.

    Returns None when the fixture itself has a malformed identity shape, so
    unrelated regression tests keep exercising their original fault instead
    of receiving an invalid test manifest as an extra finding.
    """
    if "gene_id" not in counts.columns:
        return None
    gene_ids = [str(value) for value in counts["gene_id"].tolist()]
    if (
        not gene_ids
        or any(gene_id.strip() == "" for gene_id in gene_ids)
        or len(set(gene_ids)) != len(gene_ids)
    ):
        return None
    sample_columns = [str(column) for column in matrix_sample_ids(counts)]
    if (
        not sample_columns
        or any(sample_id.strip() == "" for sample_id in sample_columns)
        or len(set(sample_columns)) != len(sample_columns)
    ):
        return None
    if any(
        str(row[column]).strip() == ""
        for _, row in counts.iterrows()
        for column in sample_columns
    ):
        return None
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(["gene_id", *sample_columns])
        for _, row in counts.iterrows():
            writer.writerow(
                [str(row["gene_id"]), *[str(row[c]) for c in sample_columns]]
            )
    return path


def write_identity_manifest_from_tsv(
    counts_path: Path, path: Path
) -> Path | None:
    """Read a fixture count TSV and write its matching test manifest."""
    counts = pd.read_csv(
        counts_path,
        sep="\t",
        dtype=str,
        keep_default_na=False,
        encoding="utf-8",
    )
    return write_identity_manifest(counts, path)
