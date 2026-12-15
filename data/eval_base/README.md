# Evaluation base datasets

These are the clean bases used by `eval/run_eval.py`. They are new fixtures;
no existing fixture under `data/` was edited.

## `synthetic/`

A script-generated negative-binomial raw-count dataset with 2,500 genes and
12 samples (6 subjects x control/treated). It has a balanced `batch` variable,
`subject_id`, `sex`, and human Ensembl gene IDs. The paired design uses
`subject_id` as the pairing variable.

Regenerate with:

```powershell
python data\eval_base\generate_synthetic.py --seed 20261213
```

`provenance.json` records the seed and generator settings. Re-running the
command with the same seed produces the same matrix.

## `airway/`

The Bioconductor `airway` experiment package 1.34.0 (GSE52778 / SRP033351),
8 samples and 63,677 genes. The counts and cell-line assignments come from
`airway/data/airway.RData` in the published tarball.

- `condition`: `control` for `untrt`, `treated` for `trt`
- `biological_replicate_id` and `subject_id`: the cell line
- `sex`: `male`, from the GEO series summary ("four white male donors")
- `strandedness`: `unknown`, because the source does not state it
- `batch`: omitted, because the source dataset has no batch field

Regenerate from the cached tarball:

```powershell
python -m pip install rdata
python data\eval_base\generate_airway.py --tarball C:\path\to\airway_1.34.0.tar.gz
```

Without `--tarball`, the script downloads the fixed 1.34.0 source tarball
from Bioconductor. `provenance.json` records the source URL and SHA-256
hashes of the tarball and extracted `airway.RData`.

## Clean baseline

The current validator returns `PASS` with no blocking findings on both bases.
Synthetic has 1 review and 0 warnings; airway has 1 review and 2 warnings
(missing `batch`, unknown strandedness). Those findings are part of the clean
baseline and are not counted as injected-fault detections.
