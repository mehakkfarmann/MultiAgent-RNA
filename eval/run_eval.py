"""Evaluate the current Agent 2 validator against injected faults.

This is the Task 1.1 harness.  It always exits 0, writes
``eval/results.csv`` and ``eval/results.md``, and prints the summary to the
terminal.  It never imports validator internals for check logic: every
dataset is passed through the real CLI in a subprocess.
"""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from faults.inject import (  # noqa: E402
    FAULTS,
    FAULTS_BY_ID,
    inject_fault,
    r9_strandedness_unknown,
)

BASE_DIR = ROOT / "data" / "eval_base"
WORK_DIR = ROOT / "eval" / f"_work_{os.getpid()}"
LOCK_PATH = ROOT / "eval" / "run_eval.lock"
RESULTS_CSV = ROOT / "eval" / "results.csv"
RESULTS_MD = ROOT / "eval" / "results.md"
STALE_CSV = ROOT / "eval" / "results.csv.stale"
SEEDS = (20261213, 20261214, 20261215, 20261216, 20261217)
DATASETS = ("synthetic", "airway")
EXIT_OK = 0
VALIDATOR_TIMEOUT_SECONDS = 600
# Arbitrary default, needs review: 10 minutes per validator subprocess.
MAX_WORKERS = 4
# Local runtime setting, not a validation threshold.

# Task-supplied expected-code table.  Do not edit these values after the
# evaluation starts; an empty tuple means no expected code exists yet.
EXPECTED_CODE_TABLE: dict[str, tuple[str, ...]] = {
    "F1_swapped_labels": ("DESIGN-PAIR-001",),
    "F1b_swap_within_subject": (),
    "F2_missing_condition": ("A2-002",),
    "F3_batch_confounded": ("A2-013",),
    "F4_reversed_contrast": (),
    "F5_wrong_gene_id": ("DATA-GENEID-001",),
    "F5b_mixed_gene_id_versions": ("DATA-GENEID-001",),
    "F6_uncollapsed_tech_reps": ("DESIGN-REP-004",),
    "F7_mislabeled_sex": ("META-SEX-001",),
    "F7b_consistent_subject_sex_flip": (),
    "F8_normalized_as_raw": ("DATA-INT-001",),
    "F8b_normalized_rounded": ("DATA-INT-001",),
    "R1_duplicate_sample_id": ("A2-004",),
    "R2_case_only_id_mismatch": ("A2-016",),
    "R3_trailing_space_condition": ("A2-005",),
    "R4_transposed_matrix": ("A2-015",),
    "R5_negative_count": ("DATA-RAW-001",),
    "R6_zero_library_sample": ("DATA-LIBSIZE-001",),
    "R7_single_sample_condition": ("A2-012", "A2-011"),
    "R8_blank_batch": ("A2-013",),
    "R9_blank_strandedness": ("A2-010",),
}

SPECIAL_EXPECTATIONS: dict[str, str] = {
    "R8_blank_batch": (
        "expected NOT_PERFORMED or REVIEW on the batch rule (A2-013), "
        "never PASS"
    ),
    "R9_blank_strandedness": (
        "blank and 'unknown' strandedness must give the same severity"
    ),
}

# Manual assessment for every non-PASS finding on a clean base.  The column
# asks whether the data really has the condition, not whether the validator
# was wrong to raise the finding.
CLEAN_FINDING_REASONS: dict[tuple[str, str, str, str], str] = {
    (
        "synthetic",
        "DATA-INPUT-001",
        "DATA-INPUT-001",
        "REVIEW",
    ): (
        "no - counts were generated as raw negative-binomial integers; the "
        "review is the validator's caveat that integers alone do not prove an "
        "unnormalized matrix"
    ),
    (
        "airway",
        "A2-008",
        "RECOMMENDED_MISSING",
        "WARNING",
    ): "yes - the Bioconductor airway colData has no batch column",
    (
        "airway",
        "A2-010",
        "STRANDEDNESS_UNKNOWN",
        "WARNING",
    ): "yes - strandedness is not stated in the source; the base uses 'unknown'",
    (
        "airway",
        "DATA-INPUT-001",
        "DATA-INPUT-001",
        "REVIEW",
    ): (
        "no - airway supplies raw read counts; the review is the validator's "
        "caveat that integers alone do not prove an unnormalized matrix"
    ),
}

CSV_FIELDS = [
    "dataset",
    "fault",
    "seed",
    "size",
    "expected_detectable",
    "outcome",
    "detected",
    "exit_code",
    "verdict",
    "new_rule_codes",
    "new_findings",
    "expected_rule_codes",
    "correct_code",
    "expected_behavior_met",
    "expected_behavior",
    "notes",
]

_SEVERITY_ORDER = {"PASS": 0, "REVIEW": 1, "WARNING": 2, "BLOCK": 3}


@dataclass(frozen=True)
class Task:
    fault_id: str
    dataset: str
    seed: int
    size: str


def _non_pass_issues(audit: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not audit:
        return []
    issues = [
        issue
        for issue in audit.get("issues", [])
        if issue.get("severity") in {"BLOCK", "WARNING", "REVIEW"}
    ]
    return sorted(
        issues,
        key=lambda issue: (
            str(issue.get("rule_id", "")),
            str(issue.get("code", "")),
            str(issue.get("severity", "")),
            str(issue.get("message", "")),
        ),
    )


def _finding_keys(issues: list[dict[str, Any]]) -> set[tuple[str, str, str]]:
    return {
        (
            str(issue.get("rule_id", "")),
            str(issue.get("code", "")),
            str(issue.get("severity", "")),
        )
        for issue in issues
    }


def _new_findings(
    audit: dict[str, Any] | None, clean_keys: set[tuple[str, str, str]]
) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str]] = set()
    new: list[dict[str, Any]] = []
    for issue in _non_pass_issues(audit):
        key = (
            str(issue.get("rule_id", "")),
            str(issue.get("code", "")),
            str(issue.get("severity", "")),
        )
        if key in clean_keys or key in seen:
            continue
        seen.add(key)
        new.append(issue)
    return new


def _rule_ids(issues: list[dict[str, Any]]) -> set[str]:
    return {str(issue.get("rule_id", "")) for issue in issues}


def _load_audit(out_dir: Path) -> dict[str, Any] | None:
    path = Path(out_dir) / "audit.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _run_cli(base_dir: Path, out_dir: Path) -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable,
        "-m",
        "agent2",
        "--metadata",
        str(Path(base_dir) / "metadata.tsv"),
        "--counts",
        str(Path(base_dir) / "counts.tsv"),
        "--config",
        str(Path(base_dir) / "config.yaml"),
        "--out",
        str(Path(out_dir)),
    ]
    environment = os.environ.copy()
    existing = environment.get("PYTHONPATH", "")
    environment["PYTHONPATH"] = (
        str(ROOT) + (os.pathsep + existing if existing else "")
    )
    return subprocess.run(
        command,
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=VALIDATOR_TIMEOUT_SECONDS,
        check=False,
    )


def _normalized_audit(audit: dict[str, Any]) -> str:
    normalized = copy.deepcopy(audit)
    normalized["generated_at"] = "<timestamp>"
    return json.dumps(
        normalized, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )


def _normalized_report(text: str) -> str:
    return re.sub(
        r"(?m)^- (Generated|Validation date): .*$",
        r"- \1: <timestamp>",
        text,
    )


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _report_error(message: str) -> None:
    """Print one caught error to both terminal streams."""
    print(message, flush=True)
    print(message, file=sys.stderr, flush=True)


def _pid_is_running(pid: int) -> bool:
    """Return True when pid is a live process (used only for the run lock)."""
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        process_query_limited_information = 0x1000
        still_active = 259
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = (
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        )
        kernel32.GetExitCodeProcess.argtypes = (
            wintypes.HANDLE,
            ctypes.POINTER(wintypes.DWORD),
        )
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = kernel32.OpenProcess(
            process_query_limited_information, False, pid
        )
        if not handle:
            return False
        try:
            exit_code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(
                handle, ctypes.byref(exit_code)
            ):
                return False
            return exit_code.value == still_active
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _read_lock_pid(lock_path: Path) -> int | None:
    try:
        text = lock_path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _acquire_run_lock(lock_path: Path) -> bool:
    """Create the PID lock, or return False when a live run owns it."""
    for _ in range(2):
        try:
            descriptor = os.open(
                str(lock_path),
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            )
        except FileExistsError:
            other_pid = _read_lock_pid(lock_path)
            if other_pid is not None and _pid_is_running(other_pid):
                return False
            try:
                lock_path.unlink()
            except FileNotFoundError:
                pass
            continue
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(str(os.getpid()))
        return True
    return False


def _release_run_lock(lock_path: Path) -> None:
    if _read_lock_pid(lock_path) != os.getpid():
        return
    try:
        lock_path.unlink()
    except FileNotFoundError:
        pass


def _remove_own_work_dir() -> None:
    """Remove only this process's work folder, never a sibling run folder."""
    expected_name = f"_work_{os.getpid()}"
    if WORK_DIR.name != expected_name:
        raise RuntimeError(
            f"Refusing to remove work folder named {WORK_DIR.name!r}; "
            f"expected {expected_name!r}"
        )
    shutil.rmtree(WORK_DIR, ignore_errors=True)


def _run_clean(dataset: str) -> dict[str, Any]:
    base = BASE_DIR / dataset
    runs: list[dict[str, Any]] = []
    for index in (1, 2, 3):
        out_dir = WORK_DIR / dataset / f"clean_run{index}"
        process = _run_cli(base, out_dir)
        audit = _load_audit(out_dir)
        report_path = out_dir / "audit_report.md"
        report = (
            report_path.read_text(encoding="utf-8")
            if report_path.is_file()
            else ""
        )
        other_hashes = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(out_dir.iterdir())
            if path.is_file()
            and path.name not in {"audit.json", "audit_report.md"}
        }
        runs.append(
            {
                "run": index,
                "exit_code": process.returncode,
                "audit": audit,
                "report": report,
                "other_hashes": other_hashes,
                "stdout": process.stdout,
                "stderr": process.stderr,
            }
        )

    baseline = runs[0]
    baseline_issues = _non_pass_issues(baseline["audit"])
    baseline_keys = _finding_keys(baseline_issues)
    for run in runs:
        run["new_findings_vs_run1"] = sorted(
            _finding_keys(_non_pass_issues(run["audit"])) - baseline_keys
        )

    normalized_audits = []
    normalized_reports = []
    for run in runs:
        if run["audit"] is None:
            normalized_audits.append("")
        else:
            normalized_audits.append(_normalized_audit(run["audit"]))
        normalized_reports.append(_normalized_report(run["report"]))

    audit_hashes = [_sha256_text(value) for value in normalized_audits]
    report_hashes = [_sha256_text(value) for value in normalized_reports]
    other_hash_sets = [
        tuple(sorted(run["other_hashes"].items())) for run in runs
    ]
    determinism_ok = (
        len(set(audit_hashes)) == 1
        and len(set(report_hashes)) == 1
        and len(set(other_hash_sets)) == 1
        and normalized_audits[0] != ""
    )

    summary = (baseline["audit"] or {}).get("summary", {})
    return {
        "dataset": dataset,
        "runs": runs,
        "baseline_audit": baseline["audit"],
        "baseline_issues": baseline_issues,
        "baseline_finding_keys": baseline_keys,
        "baseline_rule_ids": _rule_ids(baseline_issues),
        "baseline_verdict": (baseline["audit"] or {}).get("verdict", "NO_AUDIT"),
        "baseline_blocking": int(summary.get("blocking", 0) or 0),
        "baseline_warnings": int(summary.get("warnings", 0) or 0),
        "baseline_reviews": int(summary.get("reviews", 0) or 0),
        "determinism_ok": determinism_ok,
        "audit_hash": audit_hashes[0][:16],
        "report_hash": report_hashes[0][:16],
        "other_hash": _sha256_text(
            json.dumps(runs[0]["other_hashes"], sort_keys=True)
        )[:16],
    }


def classify_outcome(
    exit_code: Any,
    verdict: str,
    new_findings: list[dict[str, Any]],
) -> str:
    """Classify one fault result as STOPPED, FLAGGED, SILENT or ERROR."""
    if str(exit_code) == "1" or verdict == "FAIL":
        return "STOPPED"
    if verdict == "ERROR" or str(exit_code) not in {"0", "1"}:
        return "ERROR"
    if any(
        issue.get("severity") in {"WARNING", "REVIEW"}
        for issue in new_findings
    ):
        return "FLAGGED"
    return "SILENT"


def _rule_outcome(audit: dict[str, Any] | None, rule_id: str) -> str:
    if not audit:
        return "ABSENT"
    checks = [
        check
        for check in audit.get("checks", [])
        if check.get("rule_id") == rule_id
    ]
    if checks:
        return str(checks[0].get("outcome", "ABSENT"))
    issues = [
        issue
        for issue in _non_pass_issues(audit)
        if issue.get("rule_id") == rule_id
    ]
    if issues:
        return max(
            (str(issue.get("severity")) for issue in issues),
            key=lambda value: _SEVERITY_ORDER.get(value, -1),
        )
    return "ABSENT"


def _rule_severity(audit: dict[str, Any] | None, rule_id: str) -> str:
    if not audit:
        return "ABSENT"
    issues = [
        issue
        for issue in _non_pass_issues(audit)
        if issue.get("rule_id") == rule_id
    ]
    if issues:
        return max(
            (str(issue.get("severity")) for issue in issues),
            key=lambda value: _SEVERITY_ORDER.get(value, -1),
        )
    return _rule_outcome(audit, rule_id)


def _expected_behavior(fault_id: str) -> str:
    if fault_id == "R8_blank_batch":
        return "batch_not_pass"
    if fault_id == "R9_blank_strandedness":
        return "same_strandedness_severity"
    fault = FAULTS_BY_ID[fault_id]
    if not fault.expected_detectable:
        return "not_counted"
    if not EXPECTED_CODE_TABLE[fault_id]:
        return "no_code"
    return "code"


def _judge(
    *,
    fault_id: str,
    expected_codes: tuple[str, ...],
    new_rule_ids: set[str],
    detected: str,
    audit: dict[str, Any] | None,
    same_strandedness_severity: bool | None,
) -> tuple[str, str, str]:
    behavior = _expected_behavior(fault_id)
    if behavior == "not_counted":
        return "NA", "NA", behavior
    if behavior == "no_code":
        met = "yes" if detected == "yes" else "no"
        return "NA", met, behavior
    if behavior == "batch_not_pass":
        outcome = _rule_outcome(audit, "A2-013")
        met = "yes" if outcome in {"NOT_PERFORMED", "REVIEW"} else "no"
        return "NA", met, behavior
    if behavior == "same_strandedness_severity":
        met = "yes" if same_strandedness_severity is True else "no"
        return "NA", met, behavior
    met = (
        "yes"
        if detected == "yes"
        and bool(set(expected_codes) & new_rule_ids)
        else "no"
    )
    return met, met, behavior


def _cleanup_input(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


def _evaluate_task(task: Task, clean_states: dict[str, dict[str, Any]]) -> dict[str, Any]:
    fault = FAULTS_BY_ID[task.fault_id]
    expected_codes = EXPECTED_CODE_TABLE[task.fault_id]
    clean = clean_states[task.dataset]
    base = BASE_DIR / task.dataset
    base_out = (
        WORK_DIR
        / task.dataset
        / task.fault_id
        / f"seed_{task.seed}"
        / task.size
    )
    faulty_dir = base_out / "input"
    out_dir = base_out / "out"
    comparison = ""
    same_strandedness_severity: bool | None = None

    try:
        inject_fault(
            task.fault_id,
            base,
            faulty_dir,
            seed=task.seed,
            size=task.size,
        )
    except Exception as exc:  # noqa: BLE001 - report, do not gate
        _report_error(
            "INJECT ERROR "
            f"{task.dataset}/{task.fault_id}/seed_{task.seed}/{task.size}: "
            f"{type(exc).__name__}: {exc}"
        )
        return _row(
            task=task,
            fault=fault,
            expected_codes=expected_codes,
            outcome="INJECT_ERROR",
            detected="NA",
            exit_code="",
            verdict="NO_AUDIT",
            new_rule_codes=[],
            new_findings=[],
            correct_code="NA",
            expected_behavior_met="NA",
            expected_behavior=_expected_behavior(task.fault_id),
            notes=f"inject error: {type(exc).__name__}: {exc}",
        )

    required_input = ("metadata.tsv", "counts.tsv", "config.yaml")
    missing_input = [
        name for name in required_input if not (faulty_dir / name).is_file()
    ]
    if missing_input:
        _report_error(
            "INJECT ERROR "
            f"{task.dataset}/{task.fault_id}/seed_{task.seed}/{task.size}: "
            "injected input missing: " + ", ".join(missing_input)
        )
        return _row(
            task=task,
            fault=fault,
            expected_codes=expected_codes,
            outcome="INJECT_ERROR",
            detected="NA",
            exit_code="",
            verdict="NO_AUDIT",
            new_rule_codes=[],
            new_findings=[],
            correct_code="NA",
            expected_behavior_met="NA",
            expected_behavior=_expected_behavior(task.fault_id),
            notes="injected input missing: " + ", ".join(missing_input),
        )

    try:
        process = _run_cli(faulty_dir, out_dir)
        audit = _load_audit(out_dir)
    except Exception as exc:  # noqa: BLE001 - report, do not gate
        _report_error(
            "RUN ERROR "
            f"{task.dataset}/{task.fault_id}/seed_{task.seed}/{task.size}: "
            f"{type(exc).__name__}: {exc}"
        )
        return _row(
            task=task,
            fault=fault,
            expected_codes=expected_codes,
            outcome="RUN_ERROR",
            detected="NA",
            exit_code="",
            verdict="NO_AUDIT",
            new_rule_codes=[],
            new_findings=[],
            correct_code="NA",
            expected_behavior_met="NA",
            expected_behavior=_expected_behavior(task.fault_id),
            notes=f"run error: {type(exc).__name__}: {exc}",
        )

    if audit is None:
        return _row(
            task=task,
            fault=fault,
            expected_codes=expected_codes,
            outcome="NO_AUDIT",
            detected="NA",
            exit_code=process.returncode,
            verdict="NO_AUDIT",
            new_rule_codes=[],
            new_findings=[],
            correct_code="NA",
            expected_behavior_met="NA",
            expected_behavior=_expected_behavior(task.fault_id),
            notes=(process.stderr or process.stdout or "no audit.json").strip()[:300],
        )

    if task.fault_id == "R9_blank_strandedness":
        companion_dir = base_out / "companion_unknown_input"
        companion_out = base_out / "companion_unknown_out"
        try:
            r9_strandedness_unknown(
                base, companion_dir, seed=task.seed, size="all"
            )
            companion_process = _run_cli(companion_dir, companion_out)
            companion_audit = _load_audit(companion_out)
            blank_severity = _rule_severity(audit, "A2-010")
            unknown_severity = _rule_severity(companion_audit, "A2-010")
            same_strandedness_severity = blank_severity == unknown_severity
            comparison = (
                f"blank A2-010={blank_severity}; "
                f"unknown A2-010={unknown_severity}; "
                f"same={'yes' if same_strandedness_severity else 'no'}"
            )
            if companion_process.returncode not in (0, 1):
                comparison += f"; companion exit={companion_process.returncode}"
            _cleanup_input(companion_dir)
        except Exception as exc:  # noqa: BLE001 - report, do not gate
            _report_error(
                "COMPANION ERROR "
                f"{task.dataset}/R9_blank_strandedness/seed_{task.seed}: "
                f"{type(exc).__name__}: {exc}"
            )
            comparison = (
                "companion unknown run failed: "
                f"{type(exc).__name__}: {exc}"
            )
    elif task.fault_id == "R8_blank_batch":
        check_outcome = _rule_outcome(audit, "A2-013")
        rows = (audit.get("dataset", {}) or {}).get("metadata_rows", "unknown")
        comparison = (
            f"A2-013 check outcome={check_outcome}; "
            f"metadata rows with all batch values blank={rows}"
        )

    new_findings = _new_findings(audit, clean["baseline_finding_keys"])
    new_rule_codes = sorted(_rule_ids(new_findings))
    detected = "yes" if new_findings else "no"
    if not fault.expected_detectable:
        detected = "NA"
    outcome = classify_outcome(process.returncode, str(audit.get("verdict", "")), new_findings)
    correct_code, expected_behavior_met, expected_behavior = _judge(
        fault_id=task.fault_id,
        expected_codes=expected_codes,
        new_rule_ids=set(new_rule_codes),
        detected=detected,
        audit=audit,
        same_strandedness_severity=same_strandedness_severity,
    )

    notes: list[str] = []
    if fault.reason:
        notes.append(fault.reason)
    if expected_behavior == "batch_not_pass":
        notes.append(comparison)
    if expected_behavior == "same_strandedness_severity":
        notes.append(comparison)
    if detected == "no" and fault.expected_detectable:
        notes.append("no new non-PASS finding versus the clean run")
    if (
        detected == "yes"
        and expected_codes
        and correct_code == "no"
        and expected_behavior == "code"
    ):
        notes.append("new rule codes did not include an expected code")
    if detected == "yes" and expected_behavior == "no_code":
        notes.append("detected but ruleset 1.2.0 has no expected code for this fault")
    if detected == "no" and expected_behavior == "no_code":
        notes.append("no expected code exists yet; SILENT")
    if comparison and expected_behavior not in {
        "batch_not_pass",
        "same_strandedness_severity",
    }:
        notes.append(comparison)

    _cleanup_input(faulty_dir)
    return _row(
        task=task,
        fault=fault,
        expected_codes=expected_codes,
        outcome=outcome,
        detected=detected,
        exit_code=process.returncode,
        verdict=str(audit.get("verdict", "UNKNOWN")),
        new_rule_codes=new_rule_codes,
        new_findings=[
            f"{issue.get('rule_id')}:{issue.get('code')}:{issue.get('severity')}"
            for issue in new_findings
        ],
        correct_code=correct_code,
        expected_behavior_met=expected_behavior_met,
        expected_behavior=expected_behavior,
        notes="; ".join(notes),
    )


def _row(
    *,
    task: Task,
    fault: Any,
    expected_codes: tuple[str, ...],
    outcome: str,
    detected: str,
    exit_code: Any,
    verdict: str,
    new_rule_codes: list[str],
    new_findings: list[str],
    correct_code: str,
    expected_behavior_met: str,
    expected_behavior: str,
    notes: str,
) -> dict[str, Any]:
    return {
        "dataset": task.dataset,
        "fault": task.fault_id,
        "seed": str(task.seed),
        "size": task.size,
        "expected_detectable": "yes" if fault.expected_detectable else "no",
        "outcome": outcome,
        "detected": detected,
        "exit_code": exit_code,
        "verdict": verdict,
        "new_rule_codes": ";".join(new_rule_codes) if new_rule_codes else "-",
        "new_findings": ";".join(new_findings) if new_findings else "-",
        "expected_rule_codes": (
            ";".join(expected_codes) if expected_codes else "-"
        ),
        "correct_code": correct_code,
        "expected_behavior_met": expected_behavior_met,
        "expected_behavior": expected_behavior,
        "notes": notes,
    }


def _write_csv(rows: list[dict[str, Any]]) -> None:
    with RESULTS_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=CSV_FIELDS, lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def _md(value: Any) -> str:
    text = str(value)
    if text == "":
        return "-"
    return text.replace("|", "\\|").replace("\n", " ")


def _clean_finding_reason(dataset: str, issue: dict[str, Any]) -> str:
    key = (
        dataset,
        str(issue.get("rule_id", "")),
        str(issue.get("code", "")),
        str(issue.get("severity", "")),
    )
    return CLEAN_FINDING_REASONS.get(
        key, "not assessed - no manual assessment recorded"
    )


def _group_rows(
    rows: list[dict[str, Any]], fault_id: str, dataset: str, size: str
) -> list[dict[str, Any]]:
    return [
        row
        for row in rows
        if row["fault"] == fault_id
        and row["dataset"] == dataset
        and row["size"] == size
    ]


def _outcome_count(group: list[dict[str, Any]], outcome: str) -> int:
    return sum(1 for row in group if row["outcome"] == outcome)


def _write_markdown(
    rows: list[dict[str, Any]], clean_states: dict[str, dict[str, Any]]
) -> None:
    expected_rows = [row for row in rows if row["expected_detectable"] == "yes"]
    stopped = sum(1 for row in expected_rows if row["outcome"] == "STOPPED")
    flagged = sum(1 for row in expected_rows if row["outcome"] == "FLAGGED")
    silent = sum(1 for row in expected_rows if row["outcome"] == "SILENT")
    error = sum(1 for row in expected_rows if row["outcome"] == "ERROR")
    other = len(expected_rows) - stopped - flagged - silent - error
    expected_code_rows = [
        row
        for row in expected_rows
        if row["expected_rule_codes"] != "-"
        and row["expected_behavior"] == "code"
    ]
    correct_rows = [
        row for row in expected_code_rows if row["correct_code"] == "yes"
    ]
    detected_rows = [row for row in expected_rows if row["detected"] == "yes"]
    determinism_ok = all(
        clean_states[dataset]["determinism_ok"] for dataset in DATASETS
    )
    r8_rows = [row for row in rows if row["fault"] == "R8_blank_batch"]
    r9_rows = [row for row in rows if row["fault"] == "R9_blank_strandedness"]
    r8_met = sum(1 for row in r8_rows if row["expected_behavior_met"] == "yes")
    r9_met = sum(1 for row in r9_rows if row["expected_behavior_met"] == "yes")

    lines = [
        "# Agent 2 fault-injection evaluation (Task 1.1)",
        "",
        "- Base datasets: synthetic, airway",
        "- Seeds: " + ", ".join(str(seed) for seed in SEEDS),
        "- Sizes: small and large for F1, F6 and F7; all otherwise",
        "- Command: `python -m eval.run_eval`",
        (
            "- Outcome rule: STOPPED means validator verdict FAIL (exit 1); "
            "FLAGGED means verdict PASS with a new WARNING or REVIEW versus "
            "the clean run for the same base; SILENT means nothing new; "
            "ERROR means verdict ERROR or an exit code other than 0 or 1, and "
            "is reported separately instead of being counted as detection."
        ),
        (
            "- Old DETECTED column: yes when any new BLOCK, WARNING or REVIEW "
            "finding appears versus the clean run; kept for comparison with "
            "Task 1."
        ),
        (
            "- Correct code: only rule IDs that are NEW versus the clean run "
            "count; expected codes come from the task-supplied table at the "
            "top of `eval/run_eval.py`."
        ),
        (
            "- R8/R9 are behavioral probes, not ordinary code-match faults. "
            "A STOPPED or FLAGGED outcome caused by another rule does not "
            "satisfy the probe; see `expected_behavior_met` and the "
            "behavioral-probes table below."
        ),
        "- No clean-data error rate is computed; all clean-data findings are listed below.",
        "",
        "## Results",
        "",
        "| Dataset | Fault | Seed | Size | Expected detectable | Outcome | Old DETECTED | Exit | Verdict | New rule codes | Correct code | Expected behavior met | Notes |",
        "|---|---|---:|---|---|---|---|---:|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            "| {dataset} | {fault} | {seed} | {size} | {expected_detectable} | "
            "{outcome} | {detected} | {exit_code} | {verdict} | "
            "{new_rule_codes} | {correct_code} | {expected_behavior_met} | "
            "{notes} |".format(
                **{key: _md(value) for key, value in row.items()}
            )
        )

    lines += [
        "",
        "## Expected-code table",
        "",
        "| Fault | Expected rule code(s) | Expected detectable | Source / note |",
        "|---|---|---|---|",
    ]
    for fault in FAULTS:
        expected = EXPECTED_CODE_TABLE[fault.fault_id]
        expected_text = ", ".join(expected) if expected else "-"
        if fault.reason:
            note = fault.reason
        elif fault.fault_id in SPECIAL_EXPECTATIONS:
            note = SPECIAL_EXPECTATIONS[fault.fault_id]
        elif expected:
            note = "task-supplied expected-code table"
        else:
            note = "no expected code yet (rule not built)"
        lines.append(
            f"| {fault.fault_id} | {_md(expected_text)} | "
            f"{'yes' if fault.expected_detectable else 'no'} | {_md(note)} |"
        )

    lines += [
        "",
        "## Clean base runs",
        "",
        "| Dataset | Run | Exit | Verdict | Blocking | Warnings | Reviews | New non-PASS findings vs run 1 |",
        "|---|---:|---:|---|---:|---:|---:|---|",
    ]
    for dataset in DATASETS:
        state = clean_states[dataset]
        for run in state["runs"]:
            audit = run["audit"] or {}
            summary = audit.get("summary", {})
            new_text = (
                ";".join(
                    f"{rule_id}:{code}:{severity}"
                    for rule_id, code, severity in run["new_findings_vs_run1"]
                )
                if run["new_findings_vs_run1"]
                else "none"
            )
            lines.append(
                f"| {dataset} | {run['run']} | {run['exit_code']} | "
                f"{audit.get('verdict', 'NO_AUDIT')} | "
                f"{summary.get('blocking', 'NA')} | "
                f"{summary.get('warnings', 'NA')} | "
                f"{summary.get('reviews', 'NA')} | {_md(new_text)} |"
            )

    lines += [
        "",
        "## Clean-data findings",
        "",
        "Every non-PASS finding on each clean base. The last column reports",
        "whether the data really has the condition named by the finding; it",
        "does not judge the finding itself.",
        "",
        "| Dataset | Rule ID | Code | Severity | Message | data_really_has_this_condition |",
        "|---|---|---|---|---|---|",
    ]
    for dataset in DATASETS:
        for issue in clean_states[dataset]["baseline_issues"]:
            lines.append(
                f"| {dataset} | {_md(issue.get('rule_id'))} | "
                f"{_md(issue.get('code'))} | {_md(issue.get('severity'))} | "
                f"{_md(issue.get('message'))} | "
                f"{_md(_clean_finding_reason(dataset, issue))} |"
            )

    lines += [
        "",
        "## Why DATA-INPUT-001 is REVIEW on both clean bases",
        "",
        (
            "- Rule text in `agent2/rules.py`: title \"Declared input type "
            "matches observed values and analysis\"; expected \"declared input "
            "type is compatible with observed values and the analysis\"; "
            "default severity BLOCK."
        ),
        (
            "- In `agent2/checks.py`, `check_data_input` takes the "
            "`input_type == \"raw_counts\"` and `all_integer` branch and calls "
            "`result.add(\"info\", \"DATA-INPUT-001\", \"All observed values "
            "are integers, but integer values do not prove raw counts. "
            "Confirm the matrix is unnormalized.\", ...)`."
        ),
        (
            "- The source comment above that branch says the integer contract "
            "is owned by DATA-INT-001 and this check only records the "
            "epistemic caveat."
        ),
        (
            "- `LEGACY_TO_SEVERITY` in `agent2/checks.py` maps `info` to "
            "`REVIEW`, and `AuditResult.add` uses that mapping. That is why "
            "the finding is REVIEW on both clean bases even though the rule's "
            "default severity is BLOCK."
        ),
        "",
        "## Summary",
        "",
        f"- expected-detectable rows: {len(expected_rows)}",
        f"- STOPPED: {stopped}",
        f"- FLAGGED: {flagged}",
        f"- SILENT: {silent}",
        f"- ERROR: {error}",
        f"- other (INJECT_ERROR/RUN_ERROR/NO_AUDIT): {other}",
        (
            f"- old DETECTED: {len(detected_rows)} / {len(expected_rows)} "
            "expected-detectable rows"
        ),
        (
            f"- correct code: {len(correct_rows)} / {len(expected_code_rows)} "
            "normal expected-code rows (R8/R9 are behavioral probes; their "
            "correct_code is NA)"
        ),
        (
            "- determinism: "
            + (
                "identical output except generated_at for both bases"
                if determinism_ok
                else "DIFFERENCES FOUND"
            )
        ),
        f"- R8 target behavior met: {r8_met} / {len(r8_rows)}",
        f"- R9 target behavior met: {r9_met} / {len(r9_rows)}",
        "",
        "## Behavioral probes",
        "",
        "| Probe | Rows | Target | Target met | Target not met (MISSED) |",
        "|---|---:|---|---:|---:|",
        (
            f"| R8_blank_batch | {len(r8_rows)} | A2-013 is NOT_PERFORMED or "
            f"REVIEW, never PASS | {r8_met} | {len(r8_rows) - r8_met} |"
        ),
        (
            f"| R9_blank_strandedness | {len(r9_rows)} | blank and 'unknown' "
            f"give the same A2-010 severity | {r9_met} | "
            f"{len(r9_rows) - r9_met} |"
        ),
        "",
        "## k/5 per fault x base x size",
        "",
        "| Dataset | Fault | Size | Seeds | STOPPED | FLAGGED | SILENT | ERROR | Old DETECTED k/5 | Correct code k/5 | Expected behavior k/5 |",
        "|---|---|---|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for fault in FAULTS:
        for dataset in DATASETS:
            for size in fault.sizes:
                group = _group_rows(rows, fault.fault_id, dataset, size)
                n = len(group)
                detected_k = (
                    sum(1 for row in group if row["detected"] == "yes")
                    if fault.expected_detectable
                    else None
                )
                expected_code_k = (
                    sum(1 for row in group if row["correct_code"] == "yes")
                    if EXPECTED_CODE_TABLE[fault.fault_id]
                    and fault.expected_detectable
                    and _expected_behavior(fault.fault_id) == "code"
                    else None
                )
                behavior_k = (
                    sum(
                        1
                        for row in group
                        if row["expected_behavior_met"] == "yes"
                    )
                    if fault.expected_detectable
                    else None
                )
                lines.append(
                    f"| {dataset} | {fault.fault_id} | {size} | {n} | "
                    f"{_outcome_count(group, 'STOPPED')} | "
                    f"{_outcome_count(group, 'FLAGGED')} | "
                    f"{_outcome_count(group, 'SILENT')} | "
                    f"{_outcome_count(group, 'ERROR')} | "
                    f"{'-' if detected_k is None else f'{detected_k}/{n}'} | "
                    f"{'-' if expected_code_k is None else f'{expected_code_k}/{n}'} | "
                    f"{'-' if behavior_k is None else f'{behavior_k}/{n}'} |"
                )

    lines += [
        "",
        "## MISSED faults and probes",
        "",
        (
            "A row is listed as missed when the old DETECTED column is no, "
            "when a non-empty expected code was not newly present, or when "
            "the special R8/R9 behavior was not met."
        ),
        "",
    ]
    any_missed = False
    for fault in FAULTS:
        if not fault.expected_detectable:
            continue
        for dataset in DATASETS:
            for size in fault.sizes:
                group = _group_rows(rows, fault.fault_id, dataset, size)
                missed = [
                    row
                    for row in group
                    if row["detected"] == "no"
                    or (
                        row["expected_behavior"] == "code"
                        and row["correct_code"] != "yes"
                    )
                    or row["expected_behavior_met"] == "no"
                ]
                if not missed:
                    continue
                any_missed = True
                seeds = ", ".join(row["seed"] for row in missed)
                outcomes = ", ".join(
                    sorted({row["outcome"] for row in missed})
                )
                lines.append(
                    f"- {fault.fault_id} ({dataset}, {size}): "
                    f"{len(missed)}/{len(group)} seeds [{seeds}]; "
                    f"outcome(s): {outcomes}"
                )
    if not any_missed:
        lines.append("- none")

    lines += [
        "",
        "## Not counted",
        "",
    ]
    not_counted = [fault for fault in FAULTS if not fault.expected_detectable]
    if not_counted:
        for fault in not_counted:
            lines.append(f"- {fault.fault_id}: {fault.reason}")
    else:
        lines.append("- none")

    lines += [
        "",
        "## Determinism",
        "",
        "| Dataset | audit.json hash (timestamp normalized) | audit_report.md hash (timestamp normalized) | Other output hash | All compared files identical across 3 runs |",
        "|---|---|---|---|---|",
    ]
    for dataset in DATASETS:
        state = clean_states[dataset]
        lines.append(
            f"| {dataset} | {state['audit_hash']} | {state['report_hash']} | "
            f"{state['other_hash']} | "
            f"{'yes' if state['determinism_ok'] else 'no'} |"
        )
    lines.append("")

    RESULTS_MD.write_text("\n".join(lines), encoding="utf-8")


def _print_summary(
    rows: list[dict[str, Any]], clean_states: dict[str, dict[str, Any]]
) -> None:
    expected_rows = [row for row in rows if row["expected_detectable"] == "yes"]
    expected_code_rows = [
        row
        for row in expected_rows
        if row["expected_rule_codes"] != "-"
        and row["expected_behavior"] == "code"
    ]
    correct_rows = [
        row for row in expected_code_rows if row["correct_code"] == "yes"
    ]
    stopped = sum(1 for row in expected_rows if row["outcome"] == "STOPPED")
    flagged = sum(1 for row in expected_rows if row["outcome"] == "FLAGGED")
    silent = sum(1 for row in expected_rows if row["outcome"] == "SILENT")
    error = sum(1 for row in expected_rows if row["outcome"] == "ERROR")
    other = len(expected_rows) - stopped - flagged - silent - error
    determinism_ok = all(
        clean_states[dataset]["determinism_ok"] for dataset in DATASETS
    )
    r8_rows = [row for row in rows if row["fault"] == "R8_blank_batch"]
    r9_rows = [row for row in rows if row["fault"] == "R9_blank_strandedness"]
    r8_met = sum(1 for row in r8_rows if row["expected_behavior_met"] == "yes")
    r9_met = sum(1 for row in r9_rows if row["expected_behavior_met"] == "yes")
    print("Fault-injection evaluation (Task 1.1)")
    print(f"expected-detectable rows: {len(expected_rows)}")
    print(f"STOPPED: {stopped}")
    print(f"FLAGGED: {flagged}")
    print(f"SILENT: {silent}")
    print(f"ERROR: {error}")
    print(f"other (INJECT_ERROR/RUN_ERROR/NO_AUDIT): {other}")
    print(
        f"correct code: {len(correct_rows)} / {len(expected_code_rows)} "
        "normal expected-code rows (R8/R9 are behavioral probes)"
    )
    print(
        "determinism: "
        + (
            "identical output except generated_at for both bases"
            if determinism_ok
            else "DIFFERENCES FOUND"
        )
    )
    print(f"R8 target behavior met: {r8_met} / {len(r8_rows)}")
    print(f"R9 target behavior met: {r9_met} / {len(r9_rows)}")
    for dataset in DATASETS:
        state = clean_states[dataset]
        print(
            f"clean {dataset}: verdict={state['baseline_verdict']} "
            f"blocking={state['baseline_blocking']} "
            f"warnings={state['baseline_warnings']} "
            f"reviews={state['baseline_reviews']} "
            f"determinism={'identical' if state['determinism_ok'] else 'differs'}"
        )
        for issue in state["baseline_issues"]:
            print(
                f"  clean finding: {issue.get('rule_id')}:"
                f"{issue.get('code')}:{issue.get('severity')} - "
                f"{issue.get('message')}"
            )

    missed: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for fault in FAULTS:
        if not fault.expected_detectable:
            continue
        for dataset in DATASETS:
            for size in fault.sizes:
                group = _group_rows(rows, fault.fault_id, dataset, size)
                bad = [
                    row
                    for row in group
                    if row["detected"] == "no"
                    or (
                        row["expected_behavior"] == "code"
                        and row["correct_code"] != "yes"
                    )
                    or row["expected_behavior_met"] == "no"
                ]
                if bad:
                    missed[(fault.fault_id, dataset, size)] = bad
    if missed:
        print("MISSED:")
        for (fault_id, dataset, size), bad in missed.items():
            print(
                f"  {fault_id} ({dataset}, {size}): "
                f"{len(bad)}/{len(_group_rows(rows, fault_id, dataset, size))} seeds"
            )
    else:
        print("MISSED: none")

    not_counted = [fault for fault in FAULTS if not fault.expected_detectable]
    if not_counted:
        print("NOT COUNTED:")
        for fault in not_counted:
            print(f"  {fault.fault_id}: {fault.reason}")


def run_evaluation() -> None:
    _remove_own_work_dir()
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    try:
        for dataset in DATASETS:
            if not (BASE_DIR / dataset / "metadata.tsv").is_file():
                raise FileNotFoundError(
                    "Missing base dataset metadata: "
                    f"{BASE_DIR / dataset / 'metadata.tsv'}"
                )

        clean_states = {dataset: _run_clean(dataset) for dataset in DATASETS}

        tasks = [
            Task(fault.fault_id, dataset, seed, size)
            for fault in FAULTS
            for dataset in DATASETS
            for seed in SEEDS
            for size in fault.sizes
        ]

        rows: list[dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            for index, row in enumerate(
                executor.map(
                    lambda task: _evaluate_task(task, clean_states), tasks
                ),
                1,
            ):
                rows.append(row)
                if index % 25 == 0 or index == len(tasks):
                    print(f"progress: {index}/{len(tasks)} rows", flush=True)

        _write_csv(rows)
        _write_markdown(rows, clean_states)
        _print_summary(rows, clean_states)
        print(f"csv: {RESULTS_CSV.relative_to(ROOT)}")
        print(f"markdown: {RESULTS_MD.relative_to(ROOT)}")
    finally:
        _remove_own_work_dir()


def _rename_stale_csv() -> None:
    if RESULTS_CSV.exists():
        os.replace(RESULTS_CSV, STALE_CSV)


def _write_failed_results_md(message: str, trace: str) -> None:
    existing = ""
    if RESULTS_MD.is_file():
        existing = RESULTS_MD.read_text(encoding="utf-8")
    body = f"RUN FAILED: {message}\n"
    if existing:
        body += "\n" + existing
    body += "\n\n## Evaluation error\n\n"
    body += f"- {message}\n\n```\n{trace}```\n"
    RESULTS_MD.write_text(body, encoding="utf-8")


def _handle_failed_run(exc: Exception) -> None:
    message = f"{type(exc).__name__}: {exc}"
    message = message.replace("\r", " ").replace("\n", " ")
    _report_error(f"RUN FAILED: {message}")
    trace = traceback.format_exc()
    print(trace, flush=True)
    print(trace, file=sys.stderr, flush=True)
    try:
        _rename_stale_csv()
    except Exception as csv_exc:  # noqa: BLE001 - still report failure
        _report_error(
            "RUN FAILED while renaming results.csv: "
            f"{type(csv_exc).__name__}: {csv_exc}"
        )
        try:
            RESULTS_CSV.write_text(
                f"RUN FAILED: {message}\n", encoding="utf-8"
            )
        except Exception as overwrite_exc:  # noqa: BLE001 - still exit 0
            _report_error(
                "RUN FAILED while overwriting results.csv: "
                f"{type(overwrite_exc).__name__}: {overwrite_exc}"
            )
    try:
        _write_failed_results_md(message, trace)
    except Exception as md_exc:  # noqa: BLE001 - still exit 0
        _report_error(
            "RUN FAILED while writing results.md: "
            f"{type(md_exc).__name__}: {md_exc}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    try:
        acquired = _acquire_run_lock(LOCK_PATH)
    except Exception as exc:  # noqa: BLE001 - reporting harness always exits 0
        _handle_failed_run(exc)
        return 0
    if not acquired:
        print("ANOTHER RUN ACTIVE", flush=True)
        return 0
    try:
        try:
            run_evaluation()
        except Exception as exc:  # noqa: BLE001 - reporting harness always exits 0
            _handle_failed_run(exc)
    finally:
        try:
            _release_run_lock(LOCK_PATH)
        except Exception as exc:  # noqa: BLE001 - still exit 0
            _report_error(
                "RUN FAILED while releasing the run lock: "
                f"{type(exc).__name__}: {exc}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
