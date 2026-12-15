from pathlib import Path
import pandas as pd
from pydeseq2.datasets import load_example_data

c = load_example_data(modality="raw_counts")
m = load_example_data(modality="metadata")

print("counts shape:", c.shape, " metadata shape:", m.shape)
print(c.iloc[:3, :4])
print(m.head())
print(m["condition"].value_counts())
assert list(c.index) == list(m.index), "sample names do not match"

out = Path("data/pydeseq2")
out.mkdir(parents=True, exist_ok=True)

# This dataset has samples as rows. The validator wants genes as rows.
counts = c.T
counts.index.name = "gene_id"
counts.reset_index().to_csv(out / "counts.tsv", sep="\t", index=False)

md = pd.DataFrame({
    "sample_id": m.index,
    "condition": m["condition"].values,
    "biological_replicate_id": m.index,      # each sample treated as independent
    "subject_id": "",
    "organism": "human",                     # placeholder: synthetic data has none
    "genome": "GRCh38",                      # placeholder
    "library_layout": "paired",              # placeholder
    "strandedness": "unstranded",            # placeholder
    "batch": m["group"].values,
    "tissue": "",
    "sex": "",
})
md.to_csv(out / "metadata.tsv", sep="\t", index=False)
print("written to", out)