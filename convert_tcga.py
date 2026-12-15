"""Convert the TCGA-COAD files into the format Agent 2 expects.

Run from D:\\roles\\agent2-metadata-validator after copying the files into
data/tcga_coad_raw/ :
    TCGA_COAD_sample_info.csv
    TCGA_COAD_expression.csv

Values are NOT cleaned on purpose (NA stays NA, text stays as is).
Only column NAMES are mapped.

Two metadata versions are written:
  metadata_pass1.tsv : only what is truly known. genome / library_layout /
                       strandedness are left BLANK (we do not know them).
  metadata_pass2.tsv : those three filled with PLACEHOLDERS, only to test the
                       rest of the validator logic. Never use for real analysis.
"""

from pathlib import Path

import pandas as pd

src = Path("data/tcga_coad_raw")
out = Path("data/tcga_coad")
out.mkdir(parents=True, exist_ok=True)

si = pd.read_csv(src / "TCGA_COAD_sample_info.csv", dtype=str, keep_default_na=False)
expr = pd.read_csv(src / "TCGA_COAD_expression.csv", dtype=str, keep_default_na=False)

# Counts file: the only change is naming the empty first header "gene_id".
expr = expr.rename(columns={expr.columns[0]: "gene_id"})
expr.to_csv(out / "counts.tsv", sep="\t", index=False)

matrix_ids = set(expr.columns) - {"gene_id"}
print("samples in sample_info :", len(si))
print("samples in expression  :", len(matrix_ids))
print("samples in both        :", len(set(si["sample_id"]) & matrix_ids))
print("unique patients        :", si["patient_id"].nunique())
print("\ngroup counts:")
print(si["group"].value_counts())
print("\nNA counts per column in sample_info:")
print((si == "NA").sum())

EXTRA = ["sample_type", "OS.time", "OS", "OS.time.years",
         "vital_status", "age_at_diagnosis", "gender", "tumor_stage"]


def build(genome, layout, strand):
    md = pd.DataFrame({
        "sample_id": si["sample_id"],
        "condition": si["group"],
        "biological_replicate_id": si["sample_id"],   # assumption: each sample independent
        "subject_id": si["patient_id"],
        "organism": "human",                          # TCGA-COAD is human
        "genome": genome,
        "library_layout": layout,
        "strandedness": strand,
        "batch": "",                                  # not provided
        "tissue": "colon",                            # TCGA-COAD = colon
        "sex": "",                                    # not provided (gender is mostly NA)
    })
    for col in EXTRA:                                 # original columns kept untouched
        md[col] = si[col]
    return md


build("", "", "").to_csv(out / "metadata_pass1.tsv", sep="\t", index=False)
build("GRCh38", "paired", "unknown").to_csv(out / "metadata_pass2.tsv", sep="\t", index=False)
print("\nwritten to", out)
