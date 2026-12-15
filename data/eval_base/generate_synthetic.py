"""Generate the deterministic synthetic evaluation base dataset.

The output is a genes-by-samples raw-count matrix with a paired design, a
balanced batch variable, subject_id, sex, and human Ensembl gene IDs.  The
negative-binomial draws use only the explicitly supplied seed.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "data" / "eval_base" / "synthetic"
DEFAULT_SEED = 20261213


def generate(out_dir: Path, *, seed: int, n_genes: int = 2500, n_subjects: int = 6) -> None:
    if n_genes < 2000:
        raise ValueError("n_genes must be at least 2000")
    if n_subjects < 6:
        raise ValueError("n_subjects must be at least 6")

    rng = np.random.default_rng(seed)
    conditions = ("control", "treated")
    batches = ("batch1", "batch2")

    metadata_rows: list[dict[str, str]] = []
    sample_order: list[str] = []
    sample_conditions: list[str] = []
    sample_batches: list[str] = []
    sample_size_factors: list[float] = []

    for subject_index in range(n_subjects):
        subject = f"S{subject_index + 1:02d}"
        batch = batches[subject_index % 2]
        sex = "male" if subject_index % 2 == 0 else "female"
        for condition in conditions:
            sample_id = f"{subject}_{condition}"
            metadata_rows.append(
                {
                    "sample_id": sample_id,
                    "condition": condition,
                    "biological_replicate_id": subject,
                    "subject_id": subject,
                    "organism": "human",
                    "genome": "GRCh38",
                    "library_layout": "paired",
                    "strandedness": "reverse",
                    "batch": batch,
                    "tissue": "lung",
                    "sex": sex,
                }
            )
            sample_order.append(sample_id)
            sample_conditions.append(condition)
            sample_batches.append(batch)

    metadata = pd.DataFrame(metadata_rows)

    gene_ids = [f"ENSG{index:011d}" for index in range(1, n_genes + 1)]
    base_mean = rng.lognormal(mean=4.2, sigma=1.0, size=n_genes)
    dispersion = rng.uniform(0.05, 0.30, size=n_genes)

    condition_effect = np.ones((n_genes, 2), dtype=float)
    changed = rng.choice(n_genes, size=max(1, n_genes // 7), replace=False)
    condition_effect[changed, 1] = rng.choice(
        [0.5, 2.0], size=len(changed), replace=True
    )

    batch_effect = np.ones((n_genes, 2), dtype=float)
    changed = rng.choice(n_genes, size=max(1, n_genes // 10), replace=False)
    batch_effect[changed, 1] = rng.choice(
        [0.7, 1.4], size=len(changed), replace=True
    )

    sample_size_factors = rng.lognormal(mean=0.0, sigma=0.15, size=len(sample_order))
    counts = np.zeros((n_genes, len(sample_order)), dtype=np.int64)
    for sample_index, (condition, batch) in enumerate(
        zip(sample_conditions, sample_batches)
    ):
        condition_index = conditions.index(condition)
        batch_index = batches.index(batch)
        mu = (
            base_mean
            * sample_size_factors[sample_index]
            * condition_effect[:, condition_index]
            * batch_effect[:, batch_index]
        )
        n = 1.0 / dispersion
        p = 1.0 / (1.0 + mu * dispersion)
        counts[:, sample_index] = rng.negative_binomial(n=n, p=p)

    if not bool((counts > 0).all(axis=1).any()):
        raise RuntimeError("Synthetic matrix has no all-positive gene")
    if bool((counts.sum(axis=0) <= 0).any()):
        raise RuntimeError("Synthetic matrix has a non-positive library size")

    counts_frame = pd.DataFrame(counts, columns=sample_order)
    counts_frame.insert(0, "gene_id", gene_ids)
    metadata = metadata[list(metadata_rows[0].keys())]

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    metadata.to_csv(
        out / "metadata.tsv",
        sep="\t",
        index=False,
        lineterminator="\n",
        encoding="utf-8",
    )
    counts_frame.to_csv(
        out / "counts.tsv",
        sep="\t",
        index=False,
        lineterminator="\n",
        encoding="utf-8",
    )
    config = {
        "analysis_type": "deseq2",
        "input_data_type": "raw_counts",
        "design_type": "paired",
        "design_variables": ["condition", "batch"],
        "pairing_variable": "subject_id",
    }
    (out / "config.yaml").write_text(
        yaml.safe_dump(config, sort_keys=False), encoding="utf-8"
    )
    (out / "contrast.txt").write_text(
        "contrast: treated_vs_control\n"
        "reference: control\n"
        "target: treated\n",
        encoding="utf-8",
    )
    provenance = {
        "dataset": "synthetic",
        "generator": "data/eval_base/generate_synthetic.py",
        "seed": seed,
        "genes": n_genes,
        "samples": len(sample_order),
        "subjects": n_subjects,
        "conditions": list(conditions),
        "batches": list(batches),
        "count_model": (
            "negative binomial with gene-specific mean and dispersion, "
            "sample size factors, condition effects, and batch effects"
        ),
    }
    (out / "provenance.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    print(f"seed: {seed}")
    print(f"genes: {n_genes}")
    print(f"samples: {len(sample_order)}")
    print(f"subjects: {n_subjects}")
    print(f"conditions: {', '.join(conditions)}")
    print(f"batches: {', '.join(batches)}")
    print(f"output: {out}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--genes", type=int, default=2500)
    parser.add_argument("--subjects", type=int, default=6)
    args = parser.parse_args(argv)
    generate(
        args.out,
        seed=args.seed,
        n_genes=args.genes,
        n_subjects=args.subjects,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
