"""Generate deterministic fixtures for V13 Step 3b (contrast estimability).

Every fixture is generated from explicit rows below; no file in data/ is
edited by hand. Files are UTF-8 without BOM with LF line endings for
byte-identical regeneration. The Step 3b tests reuse
data/v13_step3a_contrast_fixtures/two_groups read-only as the good case
(full-rank design, estimable contrast); this generator adds the one case
two_groups cannot express: a perfectly confounded design in which the
declared contrast vector is not estimable.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "v13_step3b_estimability_fixtures"

GENE_IDS = tuple(
    f"ENSG{40000000000 + index:011d}.1" for index in range(4)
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
) -> dict[str, str]:
    return {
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


def generate_v13_step3b_estimability_fixtures(out_dir: Path = DEFAULT_OUT) -> Path:
    """Write all V13 Step 3b fixture cases."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # confounded_batch: 6 rows where condition and batch are perfectly
    # confounded: drug D1-D3 are all batch2 and vehicle V1-V3 are all
    # batch1. With the declared contrast "condition=drug/vehicle" the
    # denominator vehicle is the reference level, so for the formula
    # "~ condition + batch" the design matrix columns are:
    # - (Intercept): 1 for every row,
    # - conditiondrug: 1 on D1-D3, 0 on V1-V3,
    # - batchb2: 1 on D1-D3, 0 on V1-V3 (identical to conditiondrug).
    #
    # Rank math (n=6, qr LAPACK=FALSE, tol=1e-7):
    # - full "~ condition + batch": p=3, rank=2 -> the existing
    #   DESIGN_MATRIX_RANK_DEFICIENT finding under DESIGN-MODEL-004 also
    #   fires; that is expected and is not a Step 3b code.
    # - the numerator indicator (condition == "drug") value-matches both
    #   conditiondrug and batchb2; the first match in R term order is
    #   conditiondrug, so c = e_conditiondrug = (0, 1, 0).
    # - rank(rbind(X, c)) = 3 > rank(X) = 2, so c is not in the row space
    #   of X and the contrast is not estimable -> CONTRAST_NOT_ESTIMABLE
    #   under DESIGN-CONTRAST-002 holds differential_expression.
    rows = [
        _row("D1", "drug", replicate="R1", subject="S1", batch="batch2"),
        _row("D2", "drug", replicate="R2", subject="S2", batch="batch2"),
        _row("D3", "drug", replicate="R3", subject="S3", batch="batch2"),
        _row("V1", "vehicle", replicate="R4", subject="S4", batch="batch1"),
        _row("V2", "vehicle", replicate="R5", subject="S5", batch="batch1"),
        _row("V3", "vehicle", replicate="R6", subject="S6", batch="batch1"),
    ]
    case_dir = out / "confounded_batch"
    case_dir.mkdir(parents=True, exist_ok=True)
    columns = BASE_COLUMNS
    metadata_rows = [list(columns)]
    for row in rows:
        metadata_rows.append([row[column] for column in columns])
    _write_tsv(case_dir / "metadata.tsv", metadata_rows)

    order = [row["sample_id"] for row in rows]
    counts_rows = [["gene_id", *order]]
    for gene_index, gene_id in enumerate(GENE_IDS):
        values = [str(40 + 13 * sample_index + 29 * gene_index)
                  for sample_index in range(len(order))]
        counts_rows.append([gene_id, *values])
    _write_tsv(case_dir / "counts.tsv", counts_rows)

    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    generate_v13_step3b_estimability_fixtures(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())