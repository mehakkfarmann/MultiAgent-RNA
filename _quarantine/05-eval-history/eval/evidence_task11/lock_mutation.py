"""Mutation check for the Task 1.1 run lock."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "eval" / "run_eval.py"
BACKUP = TARGET.with_name(TARGET.name + ".bak")
TEST = "tests/test_eval_logic.py::test_lock_refuses_live_pid_and_takes_over_stale_pid"
OLD = (
    "            if other_pid is not None and _pid_is_running(other_pid):\n"
    "                return False"
)
NEW = (
    "            if other_pid is not None and False:\n"
    "                return False"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    before = sha256(TARGET)
    shutil.copy2(TARGET, BACKUP)
    if sha256(BACKUP) != before:
        print("backup hash mismatch")
        return 1

    text = TARGET.read_text(encoding="utf-8")
    if OLD not in text:
        print("mutation target not found")
        shutil.copy2(BACKUP, TARGET)
        return 1
    TARGET.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
    mutated = sha256(TARGET)

    print("lock mutation: disable the live-PID refusal")
    print(f"file: {TARGET}")
    print(f"before_sha256: {before}")
    print(f"mutated_sha256: {mutated}")
    print(f"test: python -m pytest -q {TEST}")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", TEST],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        print(f"exit_code: {result.returncode}")
        print(result.stdout.rstrip())
        if result.stderr.strip():
            print(result.stderr.rstrip())
    finally:
        shutil.copy2(BACKUP, TARGET)
        restored = sha256(TARGET)
        status = "MATCH" if restored == before else "CHANGED"
        print(f"restored_sha256: {restored}")
        print(f"restore_status: {status}")
        BACKUP.unlink()

    if result.returncode == 0:
        print("RESULT: mutation did NOT fail the test")
        return 1
    if status != "MATCH":
        print("RESULT: restore hash did not match")
        return 1
    print("RESULT: test failed under mutation; file restored")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
