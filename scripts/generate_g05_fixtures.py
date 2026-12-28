"""Generate deterministic fixtures for acceptance test G05.

The identity manifest is built by re-reading each per-sample source file under
``source_samples/``. It is never derived from the count matrix being checked.
All files are UTF-8 with explicit LF line endings so Windows PowerShell and
POSIX runs produce the same bytes.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "g05_fixtures"

GENE_IDS = tuple(
    f"ENSG{10000000000 + index:011d}.1" for index in range(6)
)

# sample_id, condition, subject_id, biological_replicate_id, batch, sex
SAMPLES = (
    ("S01", "control", "P1", "D1", "b1", "female"),
    ("S02", "treated", "P1", "D1", "b2", "female"),
    ("S03", "control", "P2", "D2", "b2", "male"),
    ("S04", "treated", "P2", "D2", "b1", "male"),
    ("S05", "control", "P3", "D3", "b1", "female"),
    ("S06", "treated", "P3", "D3", "b2", "female"),
    ("S07", "control", "P4", "D4", "b2", "male"),
    ("S08", "treated", "P4", "D4", "b1", "male"),
)

METADATA_COLUMNS = (
    "sample_id",
    "condition",
    "biological_replicate_id",
    "subject_id",
    "organism",
    "genome",
    "library_layout",
    "strandedness",
    "batch",
    "tissue",
    "sex",
)

CONFIG_TEXT = """analysis_type: deseq2
input_data_type: raw_counts
design_variables:
  - condition
  - batch
design_type: paired
pairing_variable: subject_id
"""


def source_value(sample_index: int, gene_index: int) -> str:
    """Deterministic positive integer source count for one sample/gene."""
    value = 50 + 17 * sample_index + 37 * gene_index + 3 * sample_index * gene_index
    return str(value)


def _write_tsv(path: Path, rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerows(rows)


def _read_source(path: Path) -> dict[str, str]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle, delimiter="\t"))
    header = rows[0]
    if header != ["gene_id", "value"]:
        raise ValueError(f"Unexpected source file header in {path}: {header}")
    values: dict[str, str] = {}
    for row in rows[1:]:
        gene_id, value = row
        values[gene_id] = value
    return values


def generate_g05_fixtures(out_dir: Path = DEFAULT_OUT) -> Path:
    """Write all G05 fixtures under ``out_dir`` from per-sample sources."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    source_dir = out / "source_samples"
    source_dir.mkdir(parents=True, exist_ok=True)
    for sample_index, row in enumerate(SAMPLES):
        sample_id = row[0]
        source_rows = [["gene_id", "value"]]
        for gene_index, gene_id in enumerate(GENE_IDS):
            source_rows.append(
                [gene_id, source_value(sample_index, gene_index)]
            )
        _write_tsv(source_dir / f"{sample_id}.tsv", source_rows)

    # The trusted manifest is built from the per-sample source files only.
    source_values = {
        row[0]: _read_source(source_dir / f"{row[0]}.tsv")
        for row in SAMPLES
    }
    manifest_rows = [["gene_id"] + [row[0] for row in SAMPLES]]
    for gene_id in GENE_IDS:
        manifest_rows.append(
            [gene_id]
            + [source_values[row[0]][gene_id] for row in SAMPLES]
        )
    manifest_path = out / "manifest.tsv"
    _write_tsv(manifest_path, manifest_rows)

    metadata_rows = [list(METADATA_COLUMNS)]
    for sample_id, condition, subject, replicate, batch, sex in SAMPLES:
        metadata_rows.append(
            [
                sample_id,
                condition,
                replicate,
                subject,
                "human",
                "GRCh38",
                "paired",
                "reverse",
                batch,
                "lung",
                sex,
            ]
        )
    _write_tsv(out / "metadata.tsv", metadata_rows)
    (out / "config.yaml").write_text(
        CONFIG_TEXT, encoding="utf-8", newline="\n"
    )

    clean_rows = [["gene_id"] + [row[0] for row in SAMPLES]]
    for gene_id in GENE_IDS:
        clean_rows.append(
            [gene_id]
            + [source_values[row[0]][gene_id] for row in SAMPLES]
        )
    clean_counts = out / "counts.tsv"
    _write_tsv(clean_counts, clean_rows)

    # G05 fault: swap only the S01 and S03 headers, leaving values fixed.
    swapped_rows = [list(clean_rows[0])]
    swapped_rows[0][1], swapped_rows[0][3] = (
        swapped_rows[0][3],
        swapped_rows[0][1],
    )
    swapped_rows.extend(list(row) for row in clean_rows[1:])
    _write_tsv(out / "variants" / "swapped_headers.tsv", swapped_rows)

    # Gene row order is not identity: reverse the feature rows.
    reordered_rows = [list(clean_rows[0])]
    reordered_rows.extend(list(row) for row in reversed(clean_rows[1:]))
    _write_tsv(out / "variants" / "reordered_genes.tsv", reordered_rows)

    # Move intact sample columns (labels and values together) and reorder
    # metadata rows. Both orders are irrelevant to the trusted sample keys.
    moved_order = ["S08", "S02", "S01", "S03", "S04", "S05", "S06", "S07"]
    clean_header = clean_rows[0]
    moved_indices = [clean_header.index(sample_id) for sample_id in moved_order]
    moved_rows = [[clean_header[0]] + moved_order]
    for row in clean_rows[1:]:
        moved_rows.append([row[0]] + [row[index] for index in moved_indices])
    _write_tsv(out / "variants" / "columns_moved.tsv", moved_rows)
    moved_metadata = [list(metadata_rows[0])] + list(
        reversed(metadata_rows[1:])
    )
    _write_tsv(out / "variants" / "moved_metadata.tsv", moved_metadata)

    manifests = out / "manifests"
    manifests.mkdir(parents=True, exist_ok=True)

    missing_gene_id = [list(manifest_rows[0])]
    missing_gene_id[0][0] = "feature"
    missing_gene_id.extend(list(row) for row in manifest_rows[1:])
    _write_tsv(manifests / "malformed_missing_gene_id.tsv", missing_gene_id)

    short_row = [list(row) for row in manifest_rows]
    short_row.append(["S99"])
    _write_tsv(manifests / "malformed_short_row.tsv", short_row)

    duplicate_sample = [list(row) for row in manifest_rows]
    duplicate_sample[0][2] = "S01"
    _write_tsv(
        manifests / "duplicate_sample_header.tsv", duplicate_sample
    )

    duplicate_gene = [list(row) for row in manifest_rows]
    duplicate_gene.insert(2, list(manifest_rows[1]))
    _write_tsv(manifests / "duplicate_gene_row.tsv", duplicate_gene)

    missing_sample = [
        [
            value
            for column_index, value in enumerate(row)
            if column_index != 3
        ]
        for row in manifest_rows
    ]
    _write_tsv(manifests / "missing_sample.tsv", missing_sample)

    missing_gene = [list(manifest_rows[0])] + [
        list(row) for row in manifest_rows[2:]
    ]
    _write_tsv(manifests / "missing_gene.tsv", missing_gene)

    extra_sample = [list(row) + ["S99"] for row in manifest_rows]
    extra_sample[0][-1] = "S99"
    for row_index in range(1, len(extra_sample)):
        extra_sample[row_index][-1] = source_value(8, row_index - 1)
    _write_tsv(manifests / "extra_sample.tsv", extra_sample)

    blank_value = [list(row) for row in manifest_rows]
    blank_value[1][2] = ""
    _write_tsv(manifests / "blank_value.tsv", blank_value)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT),
        help="Directory where generated G05 fixtures are written.",
    )
    args = parser.parse_args(argv)
    out = generate_g05_fixtures(Path(args.out))
    print(f"Generated G05 fixtures at {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
