"""Generate deterministic fixtures for V13 Step 3a (explicit contrast).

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
DEFAULT_OUT = ROOT / "data" / "v13_step3a_contrast_fixtures"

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
    replicate: str,
    subject: str,
    batch: str,
    extra: dict[str, str] | None = None,
) -> dict[str, str]:
    row = {
        "sample_id": sample_id,
        "condition": condition,
        "biological_replicate_id": replicate,
        "subject_id": subject,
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

    order = [row["sample_id"] for row in rows]
    counts_rows = [["gene_id", *order]]
    for gene_index, gene_id in enumerate(GENE_IDS):
        values = [
            str(40 + 13 * sample_index + 29 * gene_index)
            for sample_index in range(len(order))
        ]
        counts_rows.append([gene_id, *values])
    _write_tsv(case_dir / "counts.tsv", counts_rows)
    return case_dir


def generate_v13_step3a_contrast_fixtures(out_dir: Path = DEFAULT_OUT) -> Path:
    """Write all V13 Step 3a contrast fixture cases."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # Two groups, three samples each, with both batches crossed with condition.
    # Alphabetical default reference is 'drug'; an explicit denominator
    # 'vehicle' must move the reference level without changing values.
    _write_case(
        out,
        "two_groups",
        [
            _row("D1", "drug", replicate="R1", subject="S1", batch="batch1"),
            _row("D2", "drug", replicate="R2", subject="S2", batch="batch2"),
            _row("D3", "drug", replicate="R3", subject="S3", batch="batch1"),
            _row("V1", "vehicle", replicate="R4", subject="S4", batch="batch2"),
            _row("V2", "vehicle", replicate="R5", subject="S5", batch="batch1"),
            _row("V3", "vehicle", replicate="R6", subject="S6", batch="batch2"),
        ],
    )

    # Three groups with two samples each. Alphabetical level order is
    # high, low, vehicle; vehicle is not first and must become the reference
    # for contrast low/vehicle while 'high' remains in the model.
    _write_case(
        out,
        "three_groups",
        [
            _row("H1", "high", replicate="R1", subject="S1", batch="batch1"),
            _row("H2", "high", replicate="R2", subject="S2", batch="batch2"),
            _row("L1", "low", replicate="R3", subject="S3", batch="batch1"),
            _row("L2", "low", replicate="R4", subject="S4", batch="batch2"),
            _row("V1", "vehicle", replicate="R5", subject="S5", batch="batch1"),
            _row("V2", "vehicle", replicate="R6", subject="S6", batch="batch2"),
        ],
    )

    # Numeric-looking column with two samples per dose. Undeclared it is
    # ambiguous; declared numeric it is a numeric contrast; declared factor
    # it is a valid categorical contrast.
    dose_rows = [
        _row(
            "N1",
            "control",
            replicate="R1",
            subject="S1",
            batch="batch1",
            extra={"dose": "1"},
        ),
        _row(
            "N2",
            "control",
            replicate="R2",
            subject="S2",
            batch="batch2",
            extra={"dose": "2"},
        ),
        _row(
            "N3",
            "control",
            replicate="R3",
            subject="S3",
            batch="batch1",
            extra={"dose": "3"},
        ),
        _row(
            "N4",
            "treated",
            replicate="R4",
            subject="S4",
            batch="batch2",
            extra={"dose": "1"},
        ),
        _row(
            "N5",
            "treated",
            replicate="R5",
            subject="S5",
            batch="batch1",
            extra={"dose": "2"},
        ),
        _row(
            "N6",
            "treated",
            replicate="R6",
            subject="S6",
            batch="batch2",
            extra={"dose": "3"},
        ),
    ]
    _write_case(
        out,
        "numeric_dose",
        dose_rows,
        columns=BASE_COLUMNS + ("dose",),
    )

    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    generate_v13_step3a_contrast_fixtures(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
