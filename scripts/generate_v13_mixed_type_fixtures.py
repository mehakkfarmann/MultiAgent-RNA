"""Generate deterministic fixtures for undeclared mixed-type formula columns.

Every fixture is generated from explicit rows below; no file in data/ is
edited by hand. Files are UTF-8 without BOM with LF line endings for
byte-identical regeneration.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "v13_mixed_type_fixtures"

GENE_IDS = tuple(
    f"ENSG{31000000000 + index:011d}.1" for index in range(4)
)

BASE_COLUMNS = (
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


def _write_tsv(path: Path, rows: Iterable[Iterable[object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerows(rows)


def _row(
    sample_id: str,
    condition: str,
    *,
    replicate: str | None = None,
    subject: str | None = None,
    batch: str = "batch1",
    extra: dict[str, str] | None = None,
) -> dict[str, str]:
    row = {
        "sample_id": sample_id,
        "condition": condition,
        "biological_replicate_id": replicate or sample_id,
        "subject_id": subject or sample_id,
        "organism": "human",
        "genome": "GRCh38",
        "library_layout": "paired",
        "strandedness": "reverse",
        "batch": batch,
        "tissue": "lung",
        "sex": "female",
    }
    if extra:
        row.update(extra)
    return row


def _write_case(
    out_dir: Path,
    name: str,
    rows: list[dict[str, str]],
    *,
    columns: tuple[str, ...] = BASE_COLUMNS,
) -> Path:
    case_dir = out_dir / name
    case_dir.mkdir(parents=True, exist_ok=True)
    metadata_rows = [list(columns)]
    for row in rows:
        metadata_rows.append([row.get(column, "") for column in columns])
    _write_tsv(case_dir / "metadata.tsv", metadata_rows)

    counts_rows = [["gene_id", *[row["sample_id"] for row in rows]]]
    for gene_index, gene_id in enumerate(GENE_IDS):
        values = [
            str(40 + 13 * sample_index + 29 * gene_index)
            for sample_index in range(len(rows))
        ]
        counts_rows.append([gene_id, *values])
    _write_tsv(case_dir / "counts.tsv", counts_rows)
    return case_dir


def generate_v13_mixed_type_fixtures(out_dir: Path = DEFAULT_OUT) -> Path:
    """Write all mixed-type formula column fixture cases."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # Ten samples: four numeric dose values and six non-numeric dose values.
    # The count of non-numeric values exceeds the five-item report preview.
    dose_values = ("1", "1", "2", "2", "x", "y", "z", "w", "v", "u")
    mixed_rows = [
        _row(
            f"D{index + 1}",
            "control" if index % 2 == 0 else "treated",
            replicate=f"DR{index + 1}",
            subject=f"DS{index + 1}",
            batch="batch1" if index % 2 == 0 else "batch2",
            extra={"dose": dose},
        )
        for index, dose in enumerate(dose_values)
    ]
    _write_case(
        out,
        "mixed_dose",
        mixed_rows,
        columns=BASE_COLUMNS + ("dose",),
    )

    # Undeclared all-text column stays a default text factor.
    group_values = ("A", "B", "C", "A", "B", "C")
    text_rows = [
        _row(
            f"T{index + 1}",
            "control" if index % 2 == 0 else "treated",
            replicate=f"TR{index + 1}",
            subject=f"TS{index + 1}",
            batch="batch1" if index % 2 == 0 else "batch2",
            extra={"group": group},
        )
        for index, group in enumerate(group_values)
    ]
    _write_case(
        out,
        "text_group",
        text_rows,
        columns=BASE_COLUMNS + ("group",),
    )

    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    generate_v13_mixed_type_fixtures(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
