"""Generate deterministic fixtures for V13 Step 2 (design matrix and rank).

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
DEFAULT_OUT = ROOT / "data" / "v13_step2_fixtures"

GENE_IDS = tuple(
    f"ENSG{30000000000 + index:011d}.1" for index in range(4)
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
    sex: str = "female",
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
        "sex": sex,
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
    counts_order: list[str] | None = None,
    processed: bool = False,
) -> Path:
    case_dir = out_dir / name
    case_dir.mkdir(parents=True, exist_ok=True)
    metadata_rows = [list(columns)]
    for row in rows:
        metadata_rows.append([row.get(column, "") for column in columns])
    _write_tsv(case_dir / "metadata.tsv", metadata_rows)

    order = list(counts_order or [row["sample_id"] for row in rows])
    counts_rows = [["gene_id", *order]]
    for gene_index, gene_id in enumerate(GENE_IDS):
        values: list[str] = []
        for sample_index, _sample_id in enumerate(order):
            if processed:
                value = (
                    -2.0
                    if gene_index == 0
                    else 4.0 + 0.2 * gene_index + 0.01 * sample_index
                )
                values.append(f"{value:.2f}")
            else:
                values.append(
                    str(40 + 13 * sample_index + 29 * gene_index)
                )
        counts_rows.append([gene_id, *values])
    _write_tsv(case_dir / "counts.tsv", counts_rows)
    return case_dir


def generate_v13_step2_fixtures(out_dir: Path = DEFAULT_OUT) -> Path:
    """Write all V13 Step 2 fixture cases."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # 1 vs 3: ~ condition -> n=4, p=2, rank=2, residual=2.
    _write_case(
        out,
        "rank_1v3",
        [
            _row("S1", "control", replicate="R1"),
            _row("S2", "treated", replicate="R2"),
            _row("S3", "treated", replicate="R3"),
            _row("S4", "treated", replicate="R4"),
        ],
    )

    # 2 vs 2 fully confounded: ~ batch + condition -> n=4, p=3, rank=2, residual=2.
    _write_case(
        out,
        "confounded_2v2",
        [
            _row("S1", "control", replicate="R1", batch="batch1"),
            _row("S2", "control", replicate="R2", batch="batch1"),
            _row("S3", "treated", replicate="R3", batch="batch2"),
            _row("S4", "treated", replicate="R4", batch="batch2"),
        ],
    )

    # Groups A,B in batch1 and C in batch2, two each, ~ batch + group:
    # n=6, p=4, rank=3, residual=3.
    groups_rows = [
        _row("S1", "control", replicate="R1", batch="batch1", extra={"group": "A"}),
        _row("S2", "treated", replicate="R2", batch="batch1", extra={"group": "A"}),
        _row("S3", "control", replicate="R3", batch="batch1", extra={"group": "B"}),
        _row("S4", "treated", replicate="R4", batch="batch1", extra={"group": "B"}),
        _row("S5", "control", replicate="R5", batch="batch2", extra={"group": "C"}),
        _row("S6", "treated", replicate="R6", batch="batch2", extra={"group": "C"}),
    ]
    _write_case(
        out,
        "groups_batch",
        groups_rows,
        columns=BASE_COLUMNS + ("group",),
    )

    # 2x2 with one sample per cell.
    crossed_rows = [
        _row("S1", "control", replicate="R1", batch="batch1"),
        _row("S2", "control", replicate="R2", batch="batch2"),
        _row("S3", "treated", replicate="R3", batch="batch1"),
        _row("S4", "treated", replicate="R4", batch="batch2"),
    ]
    # ~ batch + condition -> n=4, p=3, rank=3, residual=1.
    _write_case(out, "crossed_additive", crossed_rows)
    # ~ batch * condition -> n=4, p=4, rank=4, residual=0.
    _write_case(out, "crossed_interaction", crossed_rows)

    # Two groups x two subjects x two conditions (8 rows).
    subject_rows: list[dict[str, str]] = []
    subject_specs = (
        ("S1", "G1", "1"),
        ("S2", "G1", "2"),
        ("S3", "G2", "1"),
        ("S4", "G2", "2"),
    )
    for subject, group, ind in subject_specs:
        for condition in ("control", "treated"):
            subject_rows.append(
                _row(
                    f"{subject}_{condition}",
                    condition,
                    replicate=subject,
                    subject=subject,
                    batch="batch1" if ind == "1" else "batch2",
                    extra={"group": group, "ind": ind},
                )
            )
    _write_case(
        out,
        "subjects_2x2",
        subject_rows,
        columns=BASE_COLUMNS + ("group", "ind"),
    )

    # Numeric-looking dose column: 1, 2, 3 repeated twice (6 samples).
    dose_values = ("1", "2", "3", "1", "2", "3")
    dose_conditions = ("control", "treated", "control", "treated", "control", "treated")
    dose_rows = [
        _row(
            f"D{index + 1}",
            condition,
            replicate=f"DR{index + 1}",
            subject=f"DS{index + 1}",
            batch="batch1" if index % 2 == 0 else "batch2",
            extra={"dose": dose},
        )
        for index, (dose, condition) in enumerate(
            zip(dose_values, dose_conditions)
        )
    ]
    _write_case(
        out,
        "numeric_dose",
        dose_rows,
        columns=BASE_COLUMNS + ("dose",),
    )
    _write_case(
        out,
        "numeric_invalid",
        [
            {**row, "dose": f"bad{index + 1}"}
            for index, row in enumerate(dose_rows)
        ],
        columns=BASE_COLUMNS + ("dose",),
    )
    _write_case(
        out,
        "numeric_nonfinite",
        [
            {**row, "dose": "1e999" if index in {2, 5} else row["dose"]}
            for index, row in enumerate(dose_rows)
        ],
        columns=BASE_COLUMNS + ("dose",),
    )
    _write_case(
        out,
        "numeric_missing",
        [
            {**row, "dose": "" if index == 1 else row["dose"]}
            for index, row in enumerate(dose_rows)
        ],
        columns=BASE_COLUMNS + ("dose",),
    )

    # Count-matrix column order differs from metadata row order.
    order_rows = [
        _row("S1", "control", replicate="R1"),
        _row("S2", "control", replicate="R2"),
        _row("S3", "treated", replicate="R3"),
        _row("S4", "treated", replicate="R4"),
    ]
    _write_case(
        out,
        "sample_order",
        order_rows,
        counts_order=["S3", "S4", "S1", "S2"],
    )

    # Metadata has an extra row not present in the count matrix.
    extra_rows = order_rows + [
        _row("S5", "control", replicate="R5"),
    ]
    _write_case(
        out,
        "sample_extra_metadata",
        extra_rows,
        counts_order=["S1", "S2", "S3", "S4"],
    )

    # Metadata lacks one sample that is present in the count matrix.
    missing_rows = order_rows[:3]
    _write_case(
        out,
        "sample_missing_metadata",
        missing_rows,
        counts_order=["S1", "S2", "S3", "S4"],
    )

    # Near-boundary rank decision: primary rank 3, rank drops at looser tol.
    unstable_rows = [
        _row(
            "S1",
            "control",
            replicate="R1",
            batch="batch1",
            extra={"dose": "1"},
        ),
        _row(
            "S2",
            "treated",
            replicate="R2",
            batch="batch1",
            extra={"dose": "1.0000002"},
        ),
        _row(
            "S3",
            "control",
            replicate="R3",
            batch="batch1",
            extra={"dose": "1.0000004"},
        ),
        _row(
            "S4",
            "treated",
            replicate="R4",
            batch="batch2",
            extra={"dose": "0"},
        ),
    ]
    _write_case(
        out,
        "unstable_rank",
        unstable_rows,
        columns=BASE_COLUMNS + ("dose",),
    )

    # Processed limma input for the no-formula hold case.
    processed_rows = [
        _row("P1", "control", replicate="PR1", extra={"dose": "1"}),
        _row("P2", "control", replicate="PR2", extra={"dose": "2"}),
        _row("P3", "treated", replicate="PR3", extra={"dose": "1"}),
        _row("P4", "treated", replicate="PR4", extra={"dose": "2"}),
    ]
    _write_case(
        out,
        "processed_limma",
        processed_rows,
        columns=BASE_COLUMNS + ("dose",),
        processed=True,
    )

    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    generate_v13_step2_fixtures(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
