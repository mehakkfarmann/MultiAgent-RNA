"""Generate deterministic fixtures for V13 Step 4c (reduced-formula holds).

Every fixture is generated from explicit rows below; no file in data/ is
edited by hand. Files are UTF-8 without BOM with LF line endings for
byte-identical regeneration. The Step 4c tests reuse
data/v13_step3a_contrast_fixtures/two_groups read-only; this generator
adds the one case that two_groups cannot express: a rank-deficient pair
(full model and reduced model both built from the same rows, with a
constant numeric column and a varying numeric column).
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "v13_step4c_hold_fixtures"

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
    replicate: str,
    subject: str,
    batch: str,
    dose: str,
    score: str,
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
        "dose": dose,
        "score": score,
    }


def generate_v13_step4c_fixtures(out_dir: Path = DEFAULT_OUT) -> Path:
    """Write all V13 Step 4c fixture cases."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # rank_deficient_pair: 6 rows mirroring two_groups (drug D1-D3 on
    # batch1/batch2/batch1, vehicle V1-V3 on batch2/batch1/batch2) plus
    # two numeric columns:
    # - dose: 1, 2, 3, 1, 2, 3 (varying, not collinear with condition or
    #   batch, because each batch and each condition spans multiple dose
    #   values),
    # - score: 7 for every row (constant, exactly collinear with the
    #   intercept).
    #
    # Rank math (n=6, qr LAPACK=FALSE, declared numeric columns):
    # - full "~ condition + batch + dose": p=4, rank=4, residual_df=2
    #   (DESIGN-MODEL-004 PASS).
    # - reduced "~ condition + batch + score": p=4, rank=3 (the score
    #   column equals 7 * the intercept column), nested=True because the
    #   reduced column space lies inside the full column space,
    #   rank_difference=1 -> REDUCED_RANK_DEFICIENT is the only Step 4c
    #   finding.
    # - full "~ condition + batch + score": p=4, rank=3 -> the existing
    #   DESIGN_MATRIX_RANK_DEFICIENT holds the full model; with reduced
    #   "~ condition" (p=2, rank=2, nested=True, rank_difference=1) no
    #   Step 4c finding fires.
    rows = [
        _row("D1", "drug", replicate="R1", subject="S1",
             batch="batch1", dose="1", score="7"),
        _row("D2", "drug", replicate="R2", subject="S2",
             batch="batch2", dose="2", score="7"),
        _row("D3", "drug", replicate="R3", subject="S3",
             batch="batch1", dose="3", score="7"),
        _row("V1", "vehicle", replicate="R4", subject="S4",
             batch="batch2", dose="1", score="7"),
        _row("V2", "vehicle", replicate="R5", subject="S5",
             batch="batch1", dose="2", score="7"),
        _row("V3", "vehicle", replicate="R6", subject="S6",
             batch="batch2", dose="3", score="7"),
    ]
    case_dir = out / "rank_deficient_pair"
    case_dir.mkdir(parents=True, exist_ok=True)
    columns = BASE_COLUMNS + ("dose", "score")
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
    generate_v13_step4c_fixtures(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())