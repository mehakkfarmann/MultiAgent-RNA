"""Generate the Bioconductor airway evaluation base dataset.

Source: Bioconductor experiment package ``airway`` 1.34.0, dataset
``airway`` (GSE52778 / SRP033351).  The script downloads the published
source tarball, extracts ``airway/data/airway.RData``, and writes the
counts and metadata used by the evaluation harness.  No values are
invented: sex comes from the GEO series summary ("four white male
donors"), and strandedness is recorded as "unknown" because the source
does not state it.  The source has no batch field, so batch is omitted.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import tarfile
import tempfile
import urllib.request
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "data" / "eval_base" / "airway"
DEFAULT_URL = (
    "https://bioconductor.org/packages/release/data/experiment/"
    "src/contrib/airway_1.34.0.tar.gz"
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download(url: str, destination: Path) -> None:
    request = urllib.request.Request(
        url, headers={"User-Agent": "agent2-eval-airway-generator/1.0"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        with destination.open("wb") as handle:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)


def _extract_rdata(tarball: Path, destination: Path) -> None:
    with tarfile.open(tarball, "r:gz") as archive:
        member = None
        for candidate in archive.getmembers():
            if candidate.name.endswith("airway/data/airway.RData"):
                member = candidate
                break
        if member is None:
            raise FileNotFoundError("airway/data/airway.RData not found in tarball")
        source = archive.extractfile(member)
        if source is None:
            raise FileNotFoundError("Could not read airway.RData from tarball")
        destination.write_bytes(source.read())


def generate(out_dir: Path, *, tarball: Path | None = None, url: str = DEFAULT_URL) -> None:
    try:
        import rdata
    except ImportError as exc:
        raise RuntimeError(
            "The airway generator needs the 'rdata' package. "
            "Install it with: python -m pip install rdata"
        ) from exc

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="agent2_airway_") as temporary:
        temp = Path(temporary)
        source_tarball = Path(tarball) if tarball is not None else temp / "airway_1.34.0.tar.gz"
        if tarball is None:
            print(f"downloading: {url}")
            _download(url, source_tarball)
        if not source_tarball.is_file():
            raise FileNotFoundError(f"Tarball not found: {source_tarball}")

        rdata_path = temp / "airway.RData"
        _extract_rdata(source_tarball, rdata_path)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            parsed = rdata.parser.parse_file(str(rdata_path))
            converted = rdata.conversion.convert(parsed)
        experiment = converted["airway"]

        sample_ids = [str(value) for value in experiment.colData.rownames]
        col_data = experiment.colData.listData
        cells = [str(value) for value in col_data["cell"]]
        dex = [str(value) for value in col_data["dex"]]
        gene_ids = [str(value) for value in experiment.rowRanges.partitioning.NAMES]
        counts = np.asarray(experiment.assays.data.listData["counts"])

        if counts.shape != (len(gene_ids), len(sample_ids)):
            raise ValueError(
                f"Unexpected airway matrix shape: {counts.shape} vs "
                f"{len(gene_ids)} genes x {len(sample_ids)} samples"
            )
        if len(set(gene_ids)) != len(gene_ids):
            raise ValueError("Airway gene IDs are not unique")
        if not np.issubdtype(counts.dtype, np.integer):
            raise ValueError("Airway counts are not integer-valued")

        metadata = pd.DataFrame(
            {
                "sample_id": sample_ids,
                "condition": [
                    "control" if value == "untrt" else "treated" for value in dex
                ],
                "biological_replicate_id": cells,
                "subject_id": cells,
                "organism": "human",
                "genome": "GRCh37",
                "library_layout": "paired",
                "strandedness": "unknown",
                "tissue": "airway smooth muscle",
                "sex": "male",
            }
        )
        counts_frame = pd.DataFrame(counts, columns=sample_ids)
        counts_frame.insert(0, "gene_id", gene_ids)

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
            "design_variables": ["condition"],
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
            "source": "Bioconductor airway 1.34.0 (GSE52778 / SRP033351)",
            "url": url,
            "tarball_sha256": _sha256(source_tarball),
            "rdata_sha256": _sha256(rdata_path),
            "genes": len(gene_ids),
            "samples": len(sample_ids),
            "sex_source": (
                "GEO series summary GSE52778: four white male donors"
            ),
            "strandedness": (
                "unknown: the source does not state library strandedness"
            ),
            "batch": "omitted: the source dataset has no batch field",
        }
        (out / "provenance.json").write_text(
            json.dumps(provenance, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    print(f"genes: {len(gene_ids)}")
    print(f"samples: {len(sample_ids)}")
    print(f"conditions: {', '.join(sorted(set(metadata['condition'])))}")
    print(f"cells: {', '.join(sorted(set(cells)))}")
    print(f"output: {out}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--tarball", type=Path)
    parser.add_argument("--url", default=DEFAULT_URL)
    args = parser.parse_args(argv)
    generate(args.out, tarball=args.tarball, url=args.url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
