"""Generate deterministic fixtures for V13 Step 1a (R bridge/formula checks).

The fixture is deliberately small and clean so that Step 1a tests can isolate
the R bridge and formula restriction from unrelated metadata findings. Files
are UTF-8 without BOM with LF line endings for byte-identical regeneration.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "v13_step1a_fixtures"

GENE_IDS = tuple(
    f"ENSG{20000000000 + index:011d}.1" for index in range(6)
)

COLUMNS = (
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
    "group",
    "ind",
    "time_point",
    "dose",
)

# sample_id, condition, replicate, subject, batch, sex, group, ind, time, dose
SAMPLES = (
    ("G1S1_control", "control", "G1S1", "G1S1", "batch1", "female", "G1", "1", "t1", "1"),
    ("G1S1_treated", "treated", "G1S1", "G1S1", "batch1", "female", "G1", "1", "t2", "2"),
    ("G1S2_control", "control", "G1S2", "G1S2", "batch2", "male", "G1", "2", "t1", "1"),
    ("G1S2_treated", "treated", "G1S2", "G1S2", "batch2", "male", "G1", "2", "t2", "2"),
    ("G2S1_control", "control", "G2S1", "G2S1", "batch1", "male", "G2", "1", "t1", "1"),
    ("G2S1_treated", "treated", "G2S1", "G2S1", "batch1", "male", "G2", "1", "t2", "2"),
    ("G2S2_control", "control", "G2S2", "G2S2", "batch2", "female", "G2", "2", "t1", "1"),
    ("G2S2_treated", "treated", "G2S2", "G2S2", "batch2", "female", "G2", "2", "t2", "2"),
)

CONFIG_TEXT = """analysis_type: deseq2
input_data_type: raw_counts
design_variables:
  - condition
  - batch
design_type: paired
pairing_variable: subject_id
"""


def _write_tsv(path: Path, rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerows(rows)


def generate_v13_step1a_fixtures(out_dir: Path = DEFAULT_OUT) -> Path:
    """Write the V13 Step 1a metadata, counts and config fixtures."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    metadata_rows = [list(COLUMNS)]
    for row in SAMPLES:
        (
            sample_id,
            condition,
            replicate,
            subject,
            batch,
            sex,
            group,
            ind,
            time_point,
            dose,
        ) = row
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
                group,
                ind,
                time_point,
                dose,
            ]
        )
    _write_tsv(out / "metadata.tsv", metadata_rows)

    counts_rows = [["gene_id"] + [row[0] for row in SAMPLES]]
    for gene_index, gene_id in enumerate(GENE_IDS):
        values = [
            str(40 + 13 * sample_index + 29 * gene_index)
            for sample_index in range(len(SAMPLES))
        ]
        counts_rows.append([gene_id] + values)
    _write_tsv(out / "counts.tsv", counts_rows)
    (out / "config.yaml").write_text(CONFIG_TEXT, encoding="utf-8", newline="\n")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    generate_v13_step1a_fixtures(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
