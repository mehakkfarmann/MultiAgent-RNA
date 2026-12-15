"""Deterministic fault injectors for a clean Agent 2 base dataset.

Every injector copies the clean base to ``out_dir`` and changes only the
file content named in its docstring.  The ``seed`` argument is explicit so
the caller controls any pseudo-random choices; no injector reads an ambient
seed or the clock.  Faults with a magnitude accept ``size='small'`` or
``size='large'``; the other faults use ``size='all'``.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd


def _read_metadata(path: Path) -> pd.DataFrame:
    return pd.read_csv(
        path, sep="\t", dtype=str, keep_default_na=False, encoding="utf-8"
    )


def _read_counts(path: Path) -> pd.DataFrame:
    return pd.read_csv(
        path, sep="\t", dtype=str, keep_default_na=False, encoding="utf-8"
    )


def _write_metadata(metadata: pd.DataFrame, path: Path) -> None:
    metadata.to_csv(
        path,
        sep="\t",
        index=False,
        lineterminator="\n",
        encoding="utf-8",
    )


def _write_counts(counts: pd.DataFrame, path: Path) -> None:
    counts.to_csv(
        path,
        sep="\t",
        index=False,
        lineterminator="\n",
        encoding="utf-8",
    )


def _copy_base(base_dir: Path, out_dir: Path) -> None:
    base = Path(base_dir)
    out = Path(out_dir)
    required = ("metadata.tsv", "counts.tsv", "config.yaml")
    missing = [name for name in required if not (base / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"Base dataset '{base}' is missing: {', '.join(missing)}"
        )
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(base, out)


def _unique_subjects(metadata: pd.DataFrame) -> list[str]:
    subjects: list[str] = []
    for subject in metadata["subject_id"].astype(str):
        if subject not in subjects:
            subjects.append(subject)
    return subjects


def _flip_sex(value: str) -> str:
    current = value.strip().casefold()
    if current == "male":
        return "female"
    if current == "female":
        return "male"
    raise ValueError("Fault requires male or female sex labels on selected samples")


def f1_swapped_labels(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "small"
) -> None:
    """Swap or rotate condition labels on seed-selected samples.

    ``size='small'`` swaps the condition labels of one pair (two samples) from
    different subjects and different conditions. ``size='large'`` selects one
    sample from each of ``max(2, round(n_samples / 3))`` distinct subjects and
    swaps that sample's label to the other condition (four samples on the
    12-sample base, three on the 8-sample base). Every selected row gets a
    different condition value, and every selected subject loses one of its two
    condition levels. Only the ``condition`` values of the selected rows
    change; every other metadata value, every count value, and the config are
    unchanged.
    """
    if size not in {"small", "large"}:
        raise ValueError("F1 size must be 'small' or 'large'")
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    if "condition" not in metadata.columns or "subject_id" not in metadata.columns:
        raise ValueError("F1 requires condition and subject_id columns")

    rng = np.random.default_rng(seed)

    if size == "small":
        # Task 1.1 magnitude: small is one pair.
        n_pairs = 1
        if n_pairs * 2 > len(metadata):
            raise ValueError("F1 size is larger than the metadata table")

        available = list(range(len(metadata)))
        rng.shuffle(available)
        used: set[int] = set()
        pairs: list[tuple[int, int]] = []
        for first_index in available:
            if len(pairs) >= n_pairs:
                break
            if first_index in used:
                continue
            for second_index in available:
                if second_index == first_index or second_index in used:
                    continue
                first = metadata.iloc[first_index]
                second = metadata.iloc[second_index]
                if (
                    first["condition"] != second["condition"]
                    and first["subject_id"] != second["subject_id"]
                ):
                    pairs.append((first_index, second_index))
                    used.update({first_index, second_index})
                    break

        if len(pairs) < n_pairs:
            raise ValueError(
                "F1 requires enough samples from different conditions and subjects"
            )

        for first_index, second_index in pairs:
            first_value = metadata.loc[first_index, "condition"]
            second_value = metadata.loc[second_index, "condition"]
            metadata.loc[first_index, "condition"] = second_value
            metadata.loc[second_index, "condition"] = first_value
        _write_metadata(metadata, Path(out_dir) / "metadata.tsv")
        return

    # Task 1.1 magnitude: large is about one third of samples.  Take one
    # sample from each of n_swap distinct subjects and swap its label to the
    # other condition, so every selected subject's pair becomes incomplete.
    n_swap = max(2, int(round(len(metadata) / 3)))
    if n_swap > len(metadata):
        raise ValueError("F1 size is larger than the metadata table")

    levels = sorted(
        {value.strip() for value in metadata["condition"].astype(str) if value.strip()}
    )
    if len(levels) != 2:
        raise ValueError("F1 large requires exactly two condition levels")
    subjects = _unique_subjects(metadata)
    if len(subjects) < n_swap:
        raise ValueError("F1 large requires at least n_swap distinct subjects")

    selected_subjects = [
        str(subject)
        for subject in rng.choice(subjects, size=n_swap, replace=False).tolist()
    ]
    targets = [levels[0]] * (n_swap // 2) + [levels[1]] * (n_swap - n_swap // 2)
    rng.shuffle(targets)
    for subject, target in zip(selected_subjects, targets):
        rows = metadata.index[
            (metadata["subject_id"].astype(str) == subject)
            & (metadata["condition"].astype(str).str.strip() == target)
        ].tolist()
        if not rows:
            raise ValueError(
                f"F1 large selected subject {subject} without condition {target}"
            )
        index = rows[0]
        metadata.loc[index, "condition"] = (
            levels[1] if target == levels[0] else levels[0]
        )
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")


def f1b_swap_within_subject(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Swap condition labels between two samples of one seed-selected subject.

    The subject keeps the same set of condition levels and both samples stay
    in the same subject, so the paired design remains complete. Only the
    ``condition`` values of those two rows change; every other metadata value,
    every count value, and the config are unchanged.
    """
    del size
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    if "condition" not in metadata.columns or "subject_id" not in metadata.columns:
        raise ValueError("F1b requires condition and subject_id columns")

    subjects = _unique_subjects(metadata)
    rng = np.random.default_rng(seed)
    rng.shuffle(subjects)
    for subject in subjects:
        rows = metadata.index[metadata["subject_id"].astype(str) == subject].tolist()
        by_condition: dict[str, list[int]] = {}
        for index in rows:
            by_condition.setdefault(str(metadata.loc[index, "condition"]), []).append(
                index
            )
        conditions = sorted(by_condition)
        if len(conditions) < 2:
            continue
        first_index = by_condition[conditions[0]][0]
        second_index = by_condition[conditions[1]][0]
        first_value = metadata.loc[first_index, "condition"]
        second_value = metadata.loc[second_index, "condition"]
        metadata.loc[first_index, "condition"] = second_value
        metadata.loc[second_index, "condition"] = first_value
        _write_metadata(metadata, Path(out_dir) / "metadata.tsv")
        return

    raise ValueError("F1b requires a subject with at least two condition levels")


def f2_missing_condition(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Delete the condition column from metadata.

    No other metadata column, no count value, and no config setting is
    changed.
    """
    del seed, size
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    if "condition" not in metadata.columns:
        raise ValueError("F2 requires a condition column")
    metadata = metadata.drop(columns=["condition"])
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")


def f3_batch_confounded(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Set (or add) batch so every batch contains exactly one condition.

    Existing batch values are overwritten.  When the base has no batch
    column, a batch column is added.  No other metadata column, no count
    value, and no config setting is changed.
    """
    del seed, size
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    if "condition" not in metadata.columns:
        raise ValueError("F3 requires a condition column")

    levels = sorted(
        {value for value in metadata["condition"].astype(str).str.strip() if value}
    )
    if len(levels) < 2:
        raise ValueError("F3 requires at least two condition levels")
    mapping = {level: f"batch_{index + 1}" for index, level in enumerate(levels)}
    metadata["batch"] = metadata["condition"].astype(str).str.strip().map(mapping)
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")


def f4_reversed_contrast(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Write a reversed contrast to contrast.txt.

    Metadata, the count matrix, and the config are unchanged.  The validator
    does not read contrast.txt, so this fault is not detectable from the
    current metadata-only checks.
    """
    del seed, size
    _copy_base(base_dir, out_dir)
    path = Path(out_dir) / "contrast.txt"
    lines = []
    if path.is_file():
        lines = path.read_text(encoding="utf-8").splitlines()

    parsed: dict[str, str] = {}
    extras: list[str] = []
    for line in lines:
        if ":" in line:
            key, value = line.split(":", 1)
            parsed[key.strip()] = value.strip()
        elif line.strip():
            extras.append(line)

    contrast = parsed.get("contrast", "treated_vs_control")
    if "_vs_" in contrast:
        left, right = contrast.split("_vs_", 1)
        reversed_contrast = f"{right}_vs_{left}"
    else:
        reversed_contrast = f"reversed_{contrast}"

    reference = parsed.get("reference", "control")
    target = parsed.get("target", "treated")
    output = [
        f"contrast: {reversed_contrast}",
        f"reference: {target}",
        f"target: {reference}",
        "note: reversed contrast; needs contrasts export and question card, not implemented",
    ]
    output.extend(extras)
    path.write_text("\n".join(output) + "\n", encoding="utf-8")


def f5_wrong_gene_id(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Append '.5' to every gene_id in the count matrix.

    Sample count values, metadata, and the config are unchanged.
    """
    del seed, size
    _copy_base(base_dir, out_dir)
    counts = _read_counts(Path(out_dir) / "counts.tsv")
    if "gene_id" not in counts.columns:
        raise ValueError("F5 requires a gene_id column")
    counts["gene_id"] = counts["gene_id"].astype(str) + ".5"
    _write_counts(counts, Path(out_dir) / "counts.tsv")


def f5b_mixed_gene_id_versions(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Mix versioned and unversioned gene IDs for about half of the rows.

    A seed-selected half of the ``gene_id`` values get a ``.5`` suffix; the
    other half stay exactly as they were.  Sample count values, metadata, and
    the config are unchanged.
    """
    del size
    _copy_base(base_dir, out_dir)
    counts = _read_counts(Path(out_dir) / "counts.tsv")
    if "gene_id" not in counts.columns:
        raise ValueError("F5b requires a gene_id column")
    if len(counts) < 2:
        raise ValueError("F5b requires at least two gene rows")

    rng = np.random.default_rng(seed)
    n_versioned = max(1, len(counts) // 2)
    # Task 1.1: mix about half, with at least one of each version state.
    mask = np.zeros(len(counts), dtype=bool)
    mask[rng.choice(len(counts), size=n_versioned, replace=False)] = True
    counts.loc[mask, "gene_id"] = counts.loc[mask, "gene_id"].astype(str) + ".5"

    ids = counts["gene_id"].astype(str)
    if not ids.str.endswith(".5").any() or ids.str.endswith(".5").all():
        raise ValueError("F5b requires a mix of versioned and unversioned gene IDs")
    if not ids.is_unique:
        raise ValueError("F5b produced duplicate gene IDs")
    _write_counts(counts, Path(out_dir) / "counts.tsv")


def f6_uncollapsed_tech_reps(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "small"
) -> None:
    """Duplicate seed-selected samples as uncollapsed technical replicates.

    ``size='small'`` duplicates one sample; ``size='large'`` duplicates
    ``max(2, round(n_samples / 3))`` samples (four on synthetic, three on
    airway).  Each new sample ID is ``<source_id>_tech1``.  Its metadata row
    keeps the source subject_id and condition, gets a new
    ``biological_replicate_id``, and is appended to metadata.  Its count
    column is a near-identical, seed-jittered copy of the source column and is
    appended to the matrix.  Existing metadata rows, existing count columns,
    and the config are unchanged.
    """
    if size not in {"small", "large"}:
        raise ValueError("F6 size must be 'small' or 'large'")
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    counts = _read_counts(Path(out_dir) / "counts.tsv")
    if "sample_id" not in metadata.columns:
        raise ValueError("F6 requires a sample_id column")
    if "biological_replicate_id" not in metadata.columns:
        raise ValueError("F6 requires a biological_replicate_id column")

    n_duplicate = (
        1 if size == "small" else max(2, int(round(len(metadata) / 3)))
    )
    # Task 1.1 magnitude: small is one sample; large is about one third,
    # with at least two samples so the large case is distinct on airway.
    n_duplicate = min(n_duplicate, len(metadata))
    rng = np.random.default_rng(seed)
    indices = sorted(
        rng.choice(len(metadata), size=n_duplicate, replace=False).tolist()
    )

    new_rows: list[dict[str, str]] = []
    new_columns: dict[str, list[str]] = {}
    existing_ids = set(metadata["sample_id"].astype(str))
    existing_replicates = set(metadata["biological_replicate_id"].astype(str))
    for position, index in enumerate(indices):
        source = metadata.iloc[index].to_dict()
        source_id = str(source["sample_id"])
        new_id = f"{source_id}_tech1"
        if new_id in existing_ids or new_id in new_columns:
            raise ValueError(f"F6 generated an existing sample_id: {new_id}")
        if source_id not in counts.columns:
            raise ValueError(f"F6 source sample is absent from counts: {source_id}")

        new_replicate = f"{source['biological_replicate_id']}_tech{position + 1}"
        if new_replicate in existing_replicates or new_replicate in {
            row["biological_replicate_id"] for row in new_rows
        }:
            raise ValueError(
                f"F6 generated an existing biological_replicate_id: {new_replicate}"
            )

        row = dict(source)
        row["sample_id"] = new_id
        row["biological_replicate_id"] = new_replicate
        new_rows.append(row)

        values = counts[source_id].astype(int).to_numpy()
        factor = float(rng.uniform(0.995, 1.005))
        jittered = np.maximum(0, np.rint(values * factor)).astype(int)
        new_columns[new_id] = [str(value) for value in jittered]

    metadata = pd.concat(
        [metadata, pd.DataFrame(new_rows, columns=metadata.columns)],
        ignore_index=True,
    )
    for new_id, values in new_columns.items():
        counts[new_id] = values
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")
    _write_counts(counts, Path(out_dir) / "counts.tsv")


def f7_mislabeled_sex(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "small"
) -> None:
    """Flip sex (male<->female) for seed-selected samples.

    ``size='small'`` flips one sample; ``size='large'`` flips
    ``max(1, round(n_samples / 3))`` samples (four on synthetic, three on
    airway).  Only the ``sex`` values of those rows are changed; every other
    metadata value, every count value, and the config are unchanged.
    """
    if size not in {"small", "large"}:
        raise ValueError("F7 size must be 'small' or 'large'")
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    if "sex" not in metadata.columns:
        raise ValueError("F7 requires a sex column")

    n_flip = 1 if size == "small" else max(1, int(round(len(metadata) / 3)))
    # Task 1.1 magnitude: small is one sample; large is about one third.
    rng = np.random.default_rng(seed)
    indices = sorted(
        rng.choice(len(metadata), size=min(n_flip, len(metadata)), replace=False).tolist()
    )
    for index in indices:
        metadata.loc[index, "sex"] = _flip_sex(str(metadata.loc[index, "sex"]))
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")


def f7b_consistent_subject_sex_flip(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Flip sex for every sample of one seed-selected subject consistently.

    All rows belonging to the selected subject receive the opposite sex
    label.  No other metadata value, no count value, and no config setting is
    changed.
    """
    del size
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    for column in ("sex", "subject_id"):
        if column not in metadata.columns:
            raise ValueError(f"F7b requires a {column} column")

    subjects = _unique_subjects(metadata)
    eligible = [
        subject
        for subject in subjects
        if int((metadata["subject_id"].astype(str) == subject).sum()) >= 2
    ]
    if not eligible:
        raise ValueError("F7b requires a subject with at least two samples")

    rng = np.random.default_rng(seed)
    subject = eligible[int(rng.integers(0, len(eligible)))]
    rows = metadata.index[metadata["subject_id"].astype(str) == subject]
    for index in rows:
        metadata.loc[index, "sex"] = _flip_sex(str(metadata.loc[index, "sex"]))
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")


def f8_normalized_as_raw(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Replace counts with CPM-like normalized values under raw_counts.

    Every sample column is replaced by count / library size * 1e6, written
    with six decimal places.  Metadata and the config still declare
    raw_counts; they are unchanged.
    """
    del seed, size
    _copy_base(base_dir, out_dir)
    counts = _read_counts(Path(out_dir) / "counts.tsv")
    if "gene_id" not in counts.columns:
        raise ValueError("F8 requires a gene_id column")
    sample_columns = [column for column in counts.columns if column != "gene_id"]
    if not sample_columns:
        raise ValueError("F8 requires at least one sample column")

    numeric = counts[sample_columns].apply(pd.to_numeric, errors="raise")
    totals = numeric.sum(axis=0)
    if bool((totals <= 0).any()):
        raise ValueError("F8 requires positive library sizes in every sample")
    normalized = numeric.div(totals, axis=1) * 1_000_000
    for column in sample_columns:
        counts[column] = [
            f"{float(value):.6f}" for value in normalized[column].to_numpy()
        ]
    _write_counts(counts, Path(out_dir) / "counts.tsv")


def f8b_normalized_rounded(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Replace counts with CPM-like normalized values rounded to integers.

    Every sample value is count / library size * 1e6 rounded to the nearest
    integer.  The file still declares raw_counts, and metadata and the config
    are unchanged.  The values are integer-valued, so the integer contract
    alone cannot see the normalization.
    """
    del seed, size
    _copy_base(base_dir, out_dir)
    counts = _read_counts(Path(out_dir) / "counts.tsv")
    if "gene_id" not in counts.columns:
        raise ValueError("F8b requires a gene_id column")
    sample_columns = [column for column in counts.columns if column != "gene_id"]
    if not sample_columns:
        raise ValueError("F8b requires at least one sample column")

    numeric = counts[sample_columns].apply(pd.to_numeric, errors="raise")
    totals = numeric.sum(axis=0)
    if bool((totals <= 0).any()):
        raise ValueError("F8b requires positive library sizes in every sample")
    normalized = numeric.div(totals, axis=1) * 1_000_000
    for column in sample_columns:
        rounded = np.rint(normalized[column].to_numpy(dtype=float)).astype(int)
        counts[column] = [str(int(value)) for value in rounded]
    _write_counts(counts, Path(out_dir) / "counts.tsv")


def r1_duplicate_sample_id(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Append an exact copy of one seed-selected metadata row.

    The copied row keeps the same ``sample_id``, so that ID appears twice.
    Count values and the config are unchanged; metadata gains one row.
    """
    del size
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    if "sample_id" not in metadata.columns:
        raise ValueError("R1 requires a sample_id column")
    rng = np.random.default_rng(seed)
    index = int(rng.integers(0, len(metadata)))
    duplicate = metadata.iloc[[index]].copy()
    metadata = pd.concat([metadata, duplicate], ignore_index=True)
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")


def r2_case_only_id_mismatch(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Change the letter case of one seed-selected metadata sample_id.

    The new value differs from the count-matrix column only by letter case.
    Only that ``sample_id`` value changes; every other metadata value, every
    count value, and the config are unchanged.
    """
    del size
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    if "sample_id" not in metadata.columns:
        raise ValueError("R2 requires a sample_id column")
    rng = np.random.default_rng(seed)
    index = int(rng.integers(0, len(metadata)))
    old_value = str(metadata.loc[index, "sample_id"])
    new_value = old_value.swapcase()
    if new_value == old_value:
        raise ValueError("R2 selected a sample_id with no letters to change")
    if new_value in set(metadata["sample_id"].astype(str)):
        raise ValueError("R2 produced an existing sample_id")
    metadata.loc[index, "sample_id"] = new_value
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")


def r3_trailing_space_condition(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Add one trailing space to a seed-selected condition value.

    Only that ``condition`` value changes; every other metadata value, every
    count value, and the config are unchanged.
    """
    del size
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    if "condition" not in metadata.columns:
        raise ValueError("R3 requires a condition column")
    rng = np.random.default_rng(seed)
    index = int(rng.integers(0, len(metadata)))
    metadata.loc[index, "condition"] = (
        str(metadata.loc[index, "condition"]) + " "
    )
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")


def r4_transposed_matrix(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Transpose the count matrix so samples are rows and genes are columns.

    The transposed file's first column is named ``sample_id`` and there is no
    ``gene_id`` column.  Metadata and the config are unchanged.
    """
    del seed, size
    _copy_base(base_dir, out_dir)
    counts = _read_counts(Path(out_dir) / "counts.tsv")
    if "gene_id" not in counts.columns:
        raise ValueError("R4 requires a gene_id column")
    transposed = counts.set_index("gene_id").T
    transposed.index.name = "sample_id"
    transposed.reset_index().to_csv(
        Path(out_dir) / "counts.tsv",
        sep="\t",
        index=False,
        lineterminator="\n",
        encoding="utf-8",
    )


def r5_negative_count(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Replace one seed-selected count cell with -1.

    Only that cell changes; metadata and the config are unchanged.
    """
    del size
    _copy_base(base_dir, out_dir)
    counts = _read_counts(Path(out_dir) / "counts.tsv")
    sample_columns = [column for column in counts.columns if column != "gene_id"]
    if not sample_columns:
        raise ValueError("R5 requires at least one sample column")
    rng = np.random.default_rng(seed)
    row = int(rng.integers(0, len(counts)))
    column = sample_columns[int(rng.integers(0, len(sample_columns)))]
    counts.loc[row, column] = "-1"
    _write_counts(counts, Path(out_dir) / "counts.tsv")


def r6_zero_library_sample(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Set every value of one seed-selected sample column to 0.

    Only that sample column changes; metadata and the config are unchanged.
    """
    del size
    _copy_base(base_dir, out_dir)
    counts = _read_counts(Path(out_dir) / "counts.tsv")
    sample_columns = [column for column in counts.columns if column != "gene_id"]
    if not sample_columns:
        raise ValueError("R6 requires at least one sample column")
    rng = np.random.default_rng(seed)
    column = sample_columns[int(rng.integers(0, len(sample_columns)))]
    counts[column] = "0"
    _write_counts(counts, Path(out_dir) / "counts.tsv")


def r7_single_sample_condition(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Leave one seed-selected condition group with only one sample.

    One condition level is selected.  One sample from that level is kept; all
    other rows in that level are recoded to another existing condition level.
    Only ``condition`` values change; counts and the config are unchanged.
    """
    del size
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    if "condition" not in metadata.columns:
        raise ValueError("R7 requires a condition column")
    levels = sorted(
        {value for value in metadata["condition"].astype(str) if value != ""}
    )
    if len(levels) < 2:
        raise ValueError("R7 requires at least two condition levels")

    rng = np.random.default_rng(seed)
    target = levels[int(rng.integers(0, len(levels)))]
    replacement = next(level for level in levels if level != target)
    target_indices = metadata.index[
        metadata["condition"].astype(str) == target
    ].tolist()
    if len(target_indices) < 2:
        raise ValueError("R7 requires at least two samples in the target condition")
    keep = target_indices[int(rng.integers(0, len(target_indices)))]
    for index in target_indices:
        if index != keep:
            metadata.loc[index, "condition"] = replacement
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")


def r8_blank_batch(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Add or overwrite the batch column so every row has a blank value.

    If the base has no batch column, one is added.  No other metadata column,
    no count value, and no config setting is changed.
    """
    del seed, size
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    metadata["batch"] = ""
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")


def _r9_strandedness(
    base_dir: Path, out_dir: Path, *, seed: int, value: str
) -> None:
    del seed
    _copy_base(base_dir, out_dir)
    metadata = _read_metadata(Path(out_dir) / "metadata.tsv")
    if "strandedness" not in metadata.columns:
        raise ValueError("R9 requires a strandedness column")
    # Task 1.1: replace every value so the blank-versus-unknown comparison is
    # not diluted by other rows that already say "unknown".
    metadata["strandedness"] = value
    _write_metadata(metadata, Path(out_dir) / "metadata.tsv")


def r9_strandedness_blank(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Replace every strandedness value with an empty string.

    This is the comparison partner for ``r9_strandedness_unknown``.  Only the
    ``strandedness`` column changes; every other metadata value, every count
    value, and the config are unchanged.
    """
    del size
    _r9_strandedness(base_dir, out_dir, seed=seed, value="")


def r9_strandedness_unknown(
    base_dir: Path, out_dir: Path, *, seed: int, size: str = "all"
) -> None:
    """Replace every strandedness value with 'unknown'.

    This is the comparison partner for ``r9_strandedness_blank``.  Only the
    ``strandedness`` column changes; every other metadata value, every count
    value, and the config are unchanged.
    """
    del size
    _r9_strandedness(base_dir, out_dir, seed=seed, value="unknown")


@dataclass(frozen=True)
class Fault:
    """One injectable fault and whether the current validator can see it."""

    fault_id: str
    func: Callable[..., None]
    expected_detectable: bool
    reason: str = ""
    sizes: tuple[str, ...] = ("all",)


FAULTS: tuple[Fault, ...] = (
    Fault("F1_swapped_labels", f1_swapped_labels, True, sizes=("small", "large")),
    Fault(
        "F1b_swap_within_subject",
        f1b_swap_within_subject,
        False,
        "undetectable from metadata alone",
    ),
    Fault("F2_missing_condition", f2_missing_condition, True),
    Fault("F3_batch_confounded", f3_batch_confounded, True),
    Fault(
        "F4_reversed_contrast",
        f4_reversed_contrast,
        False,
        "needs contrasts export and question card, not implemented",
    ),
    Fault("F5_wrong_gene_id", f5_wrong_gene_id, True),
    Fault("F5b_mixed_gene_id_versions", f5b_mixed_gene_id_versions, True),
    Fault(
        "F6_uncollapsed_tech_reps",
        f6_uncollapsed_tech_reps,
        True,
        sizes=("small", "large"),
    ),
    Fault(
        "F7_mislabeled_sex",
        f7_mislabeled_sex,
        True,
        sizes=("small", "large"),
    ),
    Fault(
        "F7b_consistent_subject_sex_flip",
        f7b_consistent_subject_sex_flip,
        False,
        "needs expression-based sex check",
    ),
    Fault("F8_normalized_as_raw", f8_normalized_as_raw, True),
    Fault("F8b_normalized_rounded", f8b_normalized_rounded, True),
    Fault("R1_duplicate_sample_id", r1_duplicate_sample_id, True),
    Fault("R2_case_only_id_mismatch", r2_case_only_id_mismatch, True),
    Fault("R3_trailing_space_condition", r3_trailing_space_condition, True),
    Fault("R4_transposed_matrix", r4_transposed_matrix, True),
    Fault("R5_negative_count", r5_negative_count, True),
    Fault("R6_zero_library_sample", r6_zero_library_sample, True),
    Fault("R7_single_sample_condition", r7_single_sample_condition, True),
    Fault("R8_blank_batch", r8_blank_batch, True),
    Fault("R9_blank_strandedness", r9_strandedness_blank, True),
)

FAULTS_BY_ID: dict[str, Fault] = {fault.fault_id: fault for fault in FAULTS}


def inject_fault(
    fault_id: str,
    base_dir: Path,
    out_dir: Path,
    *,
    seed: int,
    size: str = "all",
) -> None:
    """Copy ``base_dir`` to ``out_dir`` and apply one named fault."""
    if fault_id not in FAULTS_BY_ID:
        raise KeyError(f"Unknown fault: {fault_id}")
    fault = FAULTS_BY_ID[fault_id]
    if size not in fault.sizes:
        raise ValueError(
            f"Fault {fault_id} does not support size '{size}'; "
            f"expected one of {fault.sizes}"
        )
    fault.func(Path(base_dir), Path(out_dir), seed=seed, size=size)
