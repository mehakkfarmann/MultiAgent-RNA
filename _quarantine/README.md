# Quarantine — files moved out of the working tree

Date: 2026-12-20
Source: `D:\roles\agent2-metadata-validator`
Moved: **199 files, 3,101,468 bytes (~2.96 MB)** — nothing was deleted.

Every file was moved, not copied or edited. `move-log.tsv` records, for each file:

```
<group> <TAB> <original path relative to repo root> <TAB> <SHA-256 before move>
```

A post-move check re-hashed all 199 files at their destination: 0 missing,
0 hash mismatches. Every file left behind was re-hashed too: 0 missing, 0 changed.

## Why these files

They are generated artifacts, caches, byte-identical duplicates, or files that no
code, test, config or doc references. None of them is imported by `agent2/`, by
`eval/run_eval.py`, or by `tests/`. The validator and the test suite do not read
anything in this folder.

| Group | Files | Size | What it is |
|---|---:|---:|---|
| `01-caches/` | 44 | 1,014.8 KB | `__pycache__` (39 `.pyc`, including stale `cpython-315` ones; the active interpreter is Python 3.13.12) and `.pytest_cache/`. Recreated automatically on the next run. |
| `02-orphans/` | 6 | 9.7 KB | `fx/`, `fx2/` (referenced nowhere), `run_mutations.py` (older manual runner, superseded by `tests/test_mutations.py`, and it wipes `scratch/`), `eval_run_B.log` (byte-identical to `eval_run_A.log`). |
| `03-logs/` | 7 | 30.0 KB | Root `eval_*.log` run logs. `eval_task6.log` is cited in `docs/qa/QA_FINDINGS.md:47`, so it is kept here rather than deleted. |
| `04-run-outputs/` | 119 | 1,450.7 KB | `scratch/` (82 files, output of `run_mutations.py`), `out*/` (15 files), `reports/` (14 files), `tcga_check/` and `tcga_task2/` (two PASS runs on the same input, 17 minutes apart). |
| `05-eval-history/` | 23 | 523.6 KB | `eval/results_before_*.csv` snapshots, `eval/baseline_task1/`, and `eval/evidence_task11/` (the Task 11 evidence bundle; 4 of its 17 files are exact duplicates of each other). This group is evidence, not junk — restore it if you need the audit trail. |

## What was intentionally left in place

- `agent2/` — the validator package.
- `tests/` — 16 test modules.
- `faults/inject.py`, `faults/__init__.py` — imported by `eval/run_eval.py`.
- `eval/run_eval.py`, `eval/__init__.py`, `eval/results.csv`, `eval/results.md` — the current harness and its output.
- `data/` — all 31 files, including `example_clean`, `example_bad`, `example_config.yaml`, `eval_base/` (used by tests and the harness) and the real-data fixtures cited in `docs/qa/QA_FINDINGS.md` and `docs/AGENT2_RULES.md`.
- `convert_tcga.py`, `convert_pydeseq2.py` — the only record of how `data/tcga_coad/` and `data/pydeseq2/` were built.
- `docs/`, `README.md`, `AGENTS.md`, `requirements*.txt`, `pytest.ini`.

Two files that look like clutter are load-bearing and were **not** moved:
`data/eval_base/synthetic/contrast.txt` and `data/eval_base/airway/contrast.txt`
(the F4 fault writes into a copy; `tests/test_fault_injection.py:172-180` reads it).

## How to restore everything

From `D:\roles\agent2-metadata-validator` in PowerShell:

```powershell
Get-Content _quarantine\move-log.tsv | ForEach-Object {
    $group, $old, $hash = $_ -split "`t"
    $new = Join-Path '_quarantine' (Join-Path $group $old)
    $parent = Split-Path -Parent $old
    if ($parent) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    Move-Item -LiteralPath $new -Destination $old
}
```

To restore one group, run the same loop filtered on `$group -eq '05-eval-history'`.
To check a restored file, compare its hash with the third column of `move-log.tsv`.

## Side effects to know about

1. **Git.** 39 `.pyc`, 82 `scratch/` files, 8 report files, 8 TCGA output files and
   the root logs were tracked in the single `Initial commit`. Moving them makes
   `git status` report deletions. The content is not lost: it is in this folder.
   `_quarantine/` itself is untracked.
2. **Caches come back.** Running `python` or `pytest` without
   `PYTHONDONTWRITEBYTECODE=1` recreates `__pycache__` and `.pytest_cache`.
3. **`run_mutations.py` is gone from the root.** `scratch/` will not be regenerated
   unless that script is restored.
4. **`reports/latest` is gone.** It was the default `--out` and held an `ERROR`
   verdict from 2026-12-16. The next run recreates the folder.
