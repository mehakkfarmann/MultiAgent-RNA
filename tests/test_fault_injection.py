"""Unit tests for the deterministic fault injectors.

Each test compares the clean base files with the injected copy and asserts
only the change named in that injector's docstring.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from faults.inject import (
    FAULTS,
    FAULTS_BY_ID,
    inject_fault,
    r9_strandedness_unknown,
)

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "eval_base" / "synthetic"
AIRWAY = ROOT / "data" / "eval_base" / "airway"
SEED = 20261213


def _read_tsv(path: Path) -> pd.DataFrame:
    return pd.read_csv(
        path, sep="\t", dtype=str, keep_default_na=False, encoding="utf-8"
    )


def _inject(
    tmp_path: Path,
    fault_id: str,
    *,
    base: Path = BASE,
    seed: int = SEED,
    size: str = "all",
) -> tuple[Path, Path]:
    faulty = tmp_path / f"{fault_id}_{size}_{seed}"
    inject_fault(fault_id, base, faulty, seed=seed, size=size)
    return base, faulty


def _assert_same_bytes(left: Path, right: Path) -> None:
    assert left.read_bytes() == right.read_bytes(), f"{left} != {right}"


def _changed_rows(clean: pd.DataFrame, faulty: pd.DataFrame) -> list[int]:
    return [int(index) for index in clean.index[clean.ne(faulty).any(axis=1)]]


def _changed_columns(clean: pd.DataFrame, faulty: pd.DataFrame) -> set[str]:
    return set(clean.columns[clean.ne(faulty).any(axis=0)])


def test_f1_swapped_labels_changes_only_condition_values(tmp_path):
    for size, expected_rows in (("small", 2), ("large", 4)):
        clean_dir, faulty_dir = _inject(tmp_path, "F1_swapped_labels", size=size)
        clean = _read_tsv(clean_dir / "metadata.tsv")
        faulty = _read_tsv(faulty_dir / "metadata.tsv")

        assert list(faulty.columns) == list(clean.columns)
        assert faulty.shape == clean.shape
        changed_rows = _changed_rows(clean, faulty)
        assert len(changed_rows) == expected_rows
        assert _changed_columns(clean, faulty) == {"condition"}
        if size == "small":
            assert sorted(faulty["condition"]) == sorted(clean["condition"])
        else:
            assert int(faulty["condition"].value_counts().min()) >= 2
        for index in changed_rows:
            assert faulty.loc[index, "condition"] != clean.loc[index, "condition"]
        changed_subjects = {clean.loc[index, "subject_id"] for index in changed_rows}
        assert len(changed_subjects) == expected_rows

        _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
        _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f1_large_swaps_about_one_third_on_airway(tmp_path):
    clean_dir, faulty_dir = _inject(
        tmp_path, "F1_swapped_labels", base=AIRWAY, size="large"
    )
    clean = _read_tsv(clean_dir / "metadata.tsv")
    faulty = _read_tsv(faulty_dir / "metadata.tsv")

    assert list(faulty.columns) == list(clean.columns)
    assert faulty.shape == clean.shape
    changed_rows = _changed_rows(clean, faulty)
    assert len(changed_rows) == 3
    assert _changed_columns(clean, faulty) == {"condition"}
    assert int(faulty["condition"].value_counts().min()) >= 2
    assert len({clean.loc[index, "subject_id"] for index in changed_rows}) == 3
    for index in changed_rows:
        assert faulty.loc[index, "condition"] != clean.loc[index, "condition"]

    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f1b_swap_within_subject_keeps_subject_pairs_complete(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "F1b_swap_within_subject")
    clean = _read_tsv(clean_dir / "metadata.tsv")
    faulty = _read_tsv(faulty_dir / "metadata.tsv")

    assert list(faulty.columns) == list(clean.columns)
    assert faulty.shape == clean.shape
    changed_rows = _changed_rows(clean, faulty)
    assert len(changed_rows) == 2
    assert _changed_columns(clean, faulty) == {"condition"}

    subjects = {clean.loc[index, "subject_id"] for index in changed_rows}
    assert len(subjects) == 1

    subject = subjects.pop()
    clean_subject = clean[clean["subject_id"] == subject]
    faulty_subject = faulty[faulty["subject_id"] == subject]
    assert set(clean_subject["condition"]) == set(faulty_subject["condition"])
    assert clean_subject["condition"].tolist() != faulty_subject["condition"].tolist()

    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f2_missing_condition_drops_only_condition_column(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "F2_missing_condition")
    clean = _read_tsv(clean_dir / "metadata.tsv")
    faulty = _read_tsv(faulty_dir / "metadata.tsv")

    assert list(faulty.columns) == [
        column for column in clean.columns if column != "condition"
    ]
    pd.testing.assert_frame_equal(faulty, clean.drop(columns=["condition"]))
    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f3_batch_confounded_changes_only_batch(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "F3_batch_confounded")
    clean = _read_tsv(clean_dir / "metadata.tsv")
    faulty = _read_tsv(faulty_dir / "metadata.tsv")

    assert list(faulty.columns) == list(clean.columns)
    pd.testing.assert_frame_equal(
        faulty.drop(columns=["batch"]), clean.drop(columns=["batch"])
    )
    per_batch = faulty.groupby("batch")["condition"].nunique()
    assert len(per_batch) >= 2
    assert bool((per_batch == 1).all())
    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f3_batch_confounded_adds_batch_when_base_has_none(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "F3_batch_confounded", base=AIRWAY)
    clean = _read_tsv(clean_dir / "metadata.tsv")
    faulty = _read_tsv(faulty_dir / "metadata.tsv")

    assert "batch" not in clean.columns
    assert list(faulty.columns) == list(clean.columns) + ["batch"]
    pd.testing.assert_frame_equal(faulty[clean.columns], clean)
    per_batch = faulty.groupby("batch")["condition"].nunique()
    assert len(per_batch) >= 2
    assert bool((per_batch == 1).all())
    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f4_reversed_contrast_changes_only_contrast_file(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "F4_reversed_contrast")
    clean_contrast = (clean_dir / "contrast.txt").read_text(encoding="utf-8")
    faulty_contrast = (faulty_dir / "contrast.txt").read_text(encoding="utf-8")

    assert "contrast: treated_vs_control" in clean_contrast
    assert "contrast: control_vs_treated" in faulty_contrast
    assert "reference: treated" in faulty_contrast
    assert "target: control" in faulty_contrast
    _assert_same_bytes(clean_dir / "metadata.tsv", faulty_dir / "metadata.tsv")
    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")

    fault = FAULTS_BY_ID["F4_reversed_contrast"]
    assert fault.expected_detectable is False
    assert fault.reason == "needs contrasts export and question card, not implemented"


def test_f5_wrong_gene_id_changes_only_gene_id(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "F5_wrong_gene_id")
    clean = _read_tsv(clean_dir / "counts.tsv")
    faulty = _read_tsv(faulty_dir / "counts.tsv")

    assert list(faulty.columns) == list(clean.columns)
    assert faulty.shape == clean.shape
    assert (faulty["gene_id"] == clean["gene_id"] + ".5").all()
    assert faulty["gene_id"].is_unique
    pd.testing.assert_frame_equal(
        faulty.drop(columns=["gene_id"]), clean.drop(columns=["gene_id"])
    )
    _assert_same_bytes(clean_dir / "metadata.tsv", faulty_dir / "metadata.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f5b_mixed_gene_id_versions_changes_only_gene_id(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "F5b_mixed_gene_id_versions")
    clean = _read_tsv(clean_dir / "counts.tsv")
    faulty = _read_tsv(faulty_dir / "counts.tsv")

    assert list(faulty.columns) == list(clean.columns)
    assert faulty.shape == clean.shape
    changed = faulty["gene_id"] != clean["gene_id"]
    assert int(changed.sum()) == len(clean) // 2
    assert faulty.loc[changed, "gene_id"].str.endswith(".5").all()
    assert not faulty.loc[~changed, "gene_id"].str.endswith(".5").any()
    assert faulty["gene_id"].is_unique
    pd.testing.assert_frame_equal(
        faulty.drop(columns=["gene_id"]), clean.drop(columns=["gene_id"])
    )
    _assert_same_bytes(clean_dir / "metadata.tsv", faulty_dir / "metadata.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f6_uncollapsed_tech_reps_appends_near_identical_samples(tmp_path):
    for size, expected_new in (("small", 1), ("large", 4)):
        clean_dir, faulty_dir = _inject(
            tmp_path, "F6_uncollapsed_tech_reps", size=size
        )
        clean_meta = _read_tsv(clean_dir / "metadata.tsv")
        faulty_meta = _read_tsv(faulty_dir / "metadata.tsv")
        clean_counts = _read_tsv(clean_dir / "counts.tsv")
        faulty_counts = _read_tsv(faulty_dir / "counts.tsv")

        n_new = len(faulty_meta) - len(clean_meta)
        assert n_new == expected_new
        assert list(faulty_meta.columns) == list(clean_meta.columns)
        pd.testing.assert_frame_equal(
            faulty_meta.iloc[: len(clean_meta)].reset_index(drop=True), clean_meta
        )
        new_rows = faulty_meta.iloc[len(clean_meta) :].reset_index(drop=True)
        assert new_rows["sample_id"].str.endswith("_tech1").all()
        assert new_rows["sample_id"].is_unique
        assert set(new_rows["sample_id"]).isdisjoint(set(clean_meta["sample_id"]))

        for _, row in new_rows.iterrows():
            source_id = row["sample_id"][: -len("_tech1")]
            source = clean_meta.loc[clean_meta["sample_id"] == source_id].iloc[0]
            assert row["subject_id"] == source["subject_id"]
            assert row["condition"] == source["condition"]
            assert row["biological_replicate_id"] != source["biological_replicate_id"]
            assert "_tech" in row["biological_replicate_id"]
        assert new_rows["biological_replicate_id"].is_unique

        assert list(faulty_counts.columns[: len(clean_counts.columns)]) == list(
            clean_counts.columns
        )
        assert list(faulty_counts.columns[len(clean_counts.columns) :]) == list(
            new_rows["sample_id"]
        )
        pd.testing.assert_frame_equal(
            faulty_counts[clean_counts.columns], clean_counts
        )
        for new_id in new_rows["sample_id"]:
            source_id = new_id[: -len("_tech1")]
            source = pd.to_numeric(clean_counts[source_id]).to_numpy(dtype=float)
            copied = pd.to_numeric(faulty_counts[new_id]).to_numpy(dtype=float)
            tolerance = np.maximum(1.0, 0.01 * source)
            assert bool((np.abs(copied - source) <= tolerance).all())
            assert bool((copied >= 0).all())
        _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f7_mislabeled_sex_flips_only_selected_sex_values(tmp_path):
    for size, expected_rows in (("small", 1), ("large", 4)):
        clean_dir, faulty_dir = _inject(tmp_path, "F7_mislabeled_sex", size=size)
        clean = _read_tsv(clean_dir / "metadata.tsv")
        faulty = _read_tsv(faulty_dir / "metadata.tsv")

        assert list(faulty.columns) == list(clean.columns)
        assert faulty.shape == clean.shape
        changed_rows = _changed_rows(clean, faulty)
        assert len(changed_rows) == expected_rows
        assert _changed_columns(clean, faulty) == {"sex"}
        flip = {"male": "female", "female": "male"}
        for index in changed_rows:
            assert faulty.loc[index, "sex"] == flip[clean.loc[index, "sex"]]
        _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
        _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f7b_flips_all_samples_of_one_subject(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "F7b_consistent_subject_sex_flip")
    clean = _read_tsv(clean_dir / "metadata.tsv")
    faulty = _read_tsv(faulty_dir / "metadata.tsv")

    assert list(faulty.columns) == list(clean.columns)
    assert faulty.shape == clean.shape
    changed_rows = _changed_rows(clean, faulty)
    assert changed_rows
    assert _changed_columns(clean, faulty) == {"sex"}
    subjects = {clean.loc[index, "subject_id"] for index in changed_rows}
    assert len(subjects) == 1
    subject = subjects.pop()
    subject_rows = clean.index[clean["subject_id"] == subject].tolist()
    assert changed_rows == subject_rows
    flip = {"male": "female", "female": "male"}
    for index in subject_rows:
        assert faulty.loc[index, "sex"] == flip[clean.loc[index, "sex"]]
    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f8_normalized_as_raw_replaces_only_sample_values(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "F8_normalized_as_raw")
    clean = _read_tsv(clean_dir / "counts.tsv")
    faulty = _read_tsv(faulty_dir / "counts.tsv")

    assert list(faulty.columns) == list(clean.columns)
    assert faulty.shape == clean.shape
    pd.testing.assert_series_equal(faulty["gene_id"], clean["gene_id"])
    sample_columns = [column for column in clean.columns if column != "gene_id"]
    for column in sample_columns:
        source = pd.to_numeric(clean[column]).to_numpy(dtype=float)
        observed = pd.to_numeric(faulty[column]).to_numpy(dtype=float)
        expected = source / source.sum() * 1_000_000
        assert np.allclose(observed, expected, rtol=0, atol=1e-5)
        assert bool((observed % 1 != 0).any())
    _assert_same_bytes(clean_dir / "metadata.tsv", faulty_dir / "metadata.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_f8b_normalized_rounded_replaces_only_sample_values(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "F8b_normalized_rounded")
    clean = _read_tsv(clean_dir / "counts.tsv")
    faulty = _read_tsv(faulty_dir / "counts.tsv")

    assert list(faulty.columns) == list(clean.columns)
    assert faulty.shape == clean.shape
    pd.testing.assert_series_equal(faulty["gene_id"], clean["gene_id"])
    sample_columns = [column for column in clean.columns if column != "gene_id"]
    for column in sample_columns:
        source = pd.to_numeric(clean[column]).to_numpy(dtype=float)
        observed = pd.to_numeric(faulty[column]).to_numpy(dtype=float)
        expected = np.rint(source / source.sum() * 1_000_000).astype(int)
        assert np.array_equal(observed, expected)
        assert bool((observed % 1 == 0).all())
    _assert_same_bytes(clean_dir / "metadata.tsv", faulty_dir / "metadata.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_r1_duplicate_sample_id_appends_only_metadata_row(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "R1_duplicate_sample_id")
    clean = _read_tsv(clean_dir / "metadata.tsv")
    faulty = _read_tsv(faulty_dir / "metadata.tsv")

    assert list(faulty.columns) == list(clean.columns)
    assert len(faulty) == len(clean) + 1
    pd.testing.assert_frame_equal(faulty.iloc[: len(clean)].reset_index(drop=True), clean)
    duplicate = faulty.iloc[-1].to_dict()
    assert duplicate["sample_id"] in set(clean["sample_id"])
    assert int((faulty["sample_id"] == duplicate["sample_id"]).sum()) == 2
    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_r2_case_only_id_mismatch_changes_only_one_sample_id(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "R2_case_only_id_mismatch")
    clean = _read_tsv(clean_dir / "metadata.tsv")
    faulty = _read_tsv(faulty_dir / "metadata.tsv")

    changed_rows = _changed_rows(clean, faulty)
    assert len(changed_rows) == 1
    assert _changed_columns(clean, faulty) == {"sample_id"}
    index = changed_rows[0]
    assert faulty.loc[index, "sample_id"].casefold() == clean.loc[
        index, "sample_id"
    ].casefold()
    assert faulty.loc[index, "sample_id"] != clean.loc[index, "sample_id"]
    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_r3_trailing_space_condition_changes_only_one_condition(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "R3_trailing_space_condition")
    clean = _read_tsv(clean_dir / "metadata.tsv")
    faulty = _read_tsv(faulty_dir / "metadata.tsv")

    changed_rows = _changed_rows(clean, faulty)
    assert len(changed_rows) == 1
    assert _changed_columns(clean, faulty) == {"condition"}
    index = changed_rows[0]
    assert faulty.loc[index, "condition"] == clean.loc[index, "condition"] + " "
    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_r4_transposed_matrix_only_transposes_counts(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "R4_transposed_matrix")
    clean = _read_tsv(clean_dir / "counts.tsv")
    faulty = _read_tsv(faulty_dir / "counts.tsv")
    metadata = _read_tsv(clean_dir / "metadata.tsv")

    assert "gene_id" not in faulty.columns
    assert faulty.columns[0] == "sample_id"
    assert list(faulty["sample_id"]) == list(metadata["sample_id"])
    assert faulty.shape == (len(metadata), len(clean) + 1)
    round_trip = faulty.set_index("sample_id").T
    round_trip.index.name = "gene_id"
    round_trip.columns.name = None
    expected = clean.set_index("gene_id")
    pd.testing.assert_frame_equal(round_trip, expected[list(round_trip.columns)])
    _assert_same_bytes(clean_dir / "metadata.tsv", faulty_dir / "metadata.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_r5_negative_count_changes_only_one_cell(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "R5_negative_count")
    clean = _read_tsv(clean_dir / "counts.tsv")
    faulty = _read_tsv(faulty_dir / "counts.tsv")

    assert list(faulty.columns) == list(clean.columns)
    assert faulty.shape == clean.shape
    changed = clean.ne(faulty)
    assert int(changed.to_numpy().sum()) == 1
    row, column = changed.stack()[lambda series: series].index[0]
    assert faulty.loc[row, column] == "-1"
    _assert_same_bytes(clean_dir / "metadata.tsv", faulty_dir / "metadata.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_r6_zero_library_sample_changes_only_one_column(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "R6_zero_library_sample")
    clean = _read_tsv(clean_dir / "counts.tsv")
    faulty = _read_tsv(faulty_dir / "counts.tsv")

    assert list(faulty.columns) == list(clean.columns)
    assert faulty.shape == clean.shape
    sample_columns = [column for column in clean.columns if column != "gene_id"]
    changed_columns = [
        column for column in sample_columns if not clean[column].equals(faulty[column])
    ]
    assert len(changed_columns) == 1
    assert (faulty[changed_columns[0]] == "0").all()
    pd.testing.assert_frame_equal(
        faulty.drop(columns=changed_columns), clean.drop(columns=changed_columns)
    )
    _assert_same_bytes(clean_dir / "metadata.tsv", faulty_dir / "metadata.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_r7_single_sample_condition_changes_only_condition(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "R7_single_sample_condition")
    clean = _read_tsv(clean_dir / "metadata.tsv")
    faulty = _read_tsv(faulty_dir / "metadata.tsv")

    assert list(faulty.columns) == list(clean.columns)
    changed_columns = _changed_columns(clean, faulty)
    assert changed_columns == {"condition"}
    counts = faulty["condition"].value_counts()
    assert int(counts.min()) == 1
    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")


def test_r8_blank_batch_changes_or_adds_only_batch(tmp_path):
    clean_dir, faulty_dir = _inject(tmp_path, "R8_blank_batch")
    clean = _read_tsv(clean_dir / "metadata.tsv")
    faulty = _read_tsv(faulty_dir / "metadata.tsv")
    assert (faulty["batch"] == "").all()
    pd.testing.assert_frame_equal(faulty.drop(columns=["batch"]), clean.drop(columns=["batch"]))
    _assert_same_bytes(clean_dir / "counts.tsv", faulty_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", faulty_dir / "config.yaml")

    clean_airway_dir, faulty_airway_dir = _inject(
        tmp_path, "R8_blank_batch", base=AIRWAY
    )
    clean_airway = _read_tsv(clean_airway_dir / "metadata.tsv")
    faulty_airway = _read_tsv(faulty_airway_dir / "metadata.tsv")
    assert "batch" not in clean_airway.columns
    assert list(faulty_airway.columns) == list(clean_airway.columns) + ["batch"]
    assert (faulty_airway["batch"] == "").all()
    pd.testing.assert_frame_equal(faulty_airway[clean_airway.columns], clean_airway)
    _assert_same_bytes(
        clean_airway_dir / "counts.tsv", faulty_airway_dir / "counts.tsv"
    )
    _assert_same_bytes(
        clean_airway_dir / "config.yaml", faulty_airway_dir / "config.yaml"
    )


def test_r9_blank_and_unknown_change_the_same_strandedness_rows(tmp_path):
    clean_dir, blank_dir = _inject(tmp_path, "R9_blank_strandedness")
    unknown_dir = tmp_path / "r9_unknown"
    r9_strandedness_unknown(BASE, unknown_dir, seed=SEED, size="all")

    clean = _read_tsv(clean_dir / "metadata.tsv")
    blank = _read_tsv(blank_dir / "metadata.tsv")
    unknown = _read_tsv(unknown_dir / "metadata.tsv")

    blank_rows = _changed_rows(clean, blank)
    unknown_rows = _changed_rows(clean, unknown)
    assert len(blank_rows) == len(clean)
    assert blank_rows == unknown_rows
    assert _changed_columns(clean, blank) == {"strandedness"}
    assert _changed_columns(clean, unknown) == {"strandedness"}
    for index in blank_rows:
        assert blank.loc[index, "strandedness"] == ""
        assert unknown.loc[index, "strandedness"] == "unknown"
    _assert_same_bytes(clean_dir / "counts.tsv", blank_dir / "counts.tsv")
    _assert_same_bytes(clean_dir / "config.yaml", blank_dir / "config.yaml")


@pytest.mark.parametrize("fault", FAULTS, ids=[fault.fault_id for fault in FAULTS])
def test_fault_is_deterministic_for_the_same_seed(tmp_path, fault):
    for size in fault.sizes:
        first = tmp_path / f"{fault.fault_id}_{size}_first"
        second = tmp_path / f"{fault.fault_id}_{size}_second"
        inject_fault(fault.fault_id, BASE, first, seed=SEED, size=size)
        inject_fault(fault.fault_id, BASE, second, seed=SEED, size=size)

        first_files = {
            path.relative_to(first).as_posix(): path.read_bytes()
            for path in first.rglob("*")
            if path.is_file()
        }
        second_files = {
            path.relative_to(second).as_posix(): path.read_bytes()
            for path in second.rglob("*")
            if path.is_file()
        }
        assert first_files == second_files


def test_fault_registry_has_all_supplied_variants():
    expected_ids = {
        "F1_swapped_labels",
        "F1b_swap_within_subject",
        "F2_missing_condition",
        "F3_batch_confounded",
        "F4_reversed_contrast",
        "F5_wrong_gene_id",
        "F5b_mixed_gene_id_versions",
        "F6_uncollapsed_tech_reps",
        "F7_mislabeled_sex",
        "F7b_consistent_subject_sex_flip",
        "F8_normalized_as_raw",
        "F8b_normalized_rounded",
        "R1_duplicate_sample_id",
        "R2_case_only_id_mismatch",
        "R3_trailing_space_condition",
        "R4_transposed_matrix",
        "R5_negative_count",
        "R6_zero_library_sample",
        "R7_single_sample_condition",
        "R8_blank_batch",
        "R9_blank_strandedness",
    }
    assert set(FAULTS_BY_ID) == expected_ids
    assert FAULTS_BY_ID["F1b_swap_within_subject"].expected_detectable is False
    assert (
        FAULTS_BY_ID["F1b_swap_within_subject"].reason
        == "undetectable from metadata alone"
    )
    assert (
        FAULTS_BY_ID["F7b_consistent_subject_sex_flip"].expected_detectable is False
    )
    assert (
        FAULTS_BY_ID["F7b_consistent_subject_sex_flip"].reason
        == "needs expression-based sex check"
    )
    assert FAULTS_BY_ID["F8b_normalized_rounded"].expected_detectable is True
    assert FAULTS_BY_ID["F1_swapped_labels"].sizes == ("small", "large")
    assert FAULTS_BY_ID["F6_uncollapsed_tech_reps"].sizes == ("small", "large")
    assert FAULTS_BY_ID["F7_mislabeled_sex"].sizes == ("small", "large")


def test_inject_fault_rejects_an_unknown_size(tmp_path):
    with pytest.raises(ValueError, match="does not support size"):
        inject_fault(
            "F2_missing_condition",
            BASE,
            tmp_path / "bad_size",
            seed=SEED,
            size="large",
        )
