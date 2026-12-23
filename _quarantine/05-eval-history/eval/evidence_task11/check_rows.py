"""Check that results.csv contains every fault x base x seed x size row."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval.run_eval import DATASETS, RESULTS_CSV, SEEDS  # noqa: E402
from faults.inject import FAULTS  # noqa: E402


def main() -> int:
    expected = {
        (fault.fault_id, dataset, seed, size)
        for fault in FAULTS
        for dataset in DATASETS
        for seed in SEEDS
        for size in fault.sizes
    }
    with RESULTS_CSV.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    actual = [
        (row["fault"], row["dataset"], int(row["seed"]), row["size"])
        for row in rows
    ]
    actual_set = set(actual)
    missing = sorted(expected - actual_set)
    extra = sorted(actual_set - expected)
    duplicates = sorted({item for item in actual if actual.count(item) > 1})

    print(f"expected rows: {len(expected)}")
    print(f"actual rows: {len(rows)}")
    print(f"unique actual rows: {len(actual_set)}")
    print(f"missing rows: {len(missing)}")
    for item in missing:
        print(f"MISSING {item}")
    print(f"extra rows: {len(extra)}")
    for item in extra:
        print(f"EXTRA {item}")
    print(f"duplicate rows: {len(duplicates)}")
    for item in duplicates:
        print(f"DUPLICATE {item}")
    ok = (
        len(expected) == len(rows) == len(actual_set)
        and not missing
        and not extra
        and not duplicates
    )
    print(f"row count check: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
