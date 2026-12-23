# Handoff - release-decision patch review

## What I checked
- Read `agent2/decisions.py`, `agent2/cli.py`, `agent2/report.py`, `tests/test_release_decisions.py`, and `docs/qa/SEVERITY_MAPPING.md`.
- Ran `python -m pytest -q`: `195 passed in 20.66s`.
- Compared every emitted `(code, legacy_severity)` pair in `agent2/checks.py` and `agent2/cli.py` against `_SEVERITY_MAP`: all current pairs are mapped.
- Ran temp-folder CLI probes for clean input, empty metadata, header-only metadata, missing matrix sample, missing design column, and all-blank batch.

## Bugs found
1. Global export gate blocks an independent task: `agent2/decisions.py:1132` and `agent2/cli.py:1002-1007` suppress `metadata_clean.tsv` whenever either task is HOLD, even when `metadata_export` is PROCEED. Observed in the missing-matrix-sample probe: `metadata_export=PROCEED`, `differential_expression=HOLD`, exit 1, no `metadata_clean.tsv`. This conflicts with the per-task decisions and section 11.2's "keep independent work available".
2. Human report is not capped at five offending items: `agent2/report.py:354-361` renders every issue in each severity section instead of first 5 plus count (AGENTS.md rule 4; full list belongs in `audit.json`).
3. Severity mapping fails closed into a generic error: `agent2/decisions.py:578-593` raises `ValueError` for an unmapped `(code, legacy_severity)` pair, and `agent2/report.py:87` calls it inside `build_audit`; any new/unmapped finding changes the run into an ERROR path instead of reporting the finding. Current pairs are mapped, so this is a latent bug.

## Next step
- Confirm whether the release gate should allow `metadata_clean.tsv` when only `differential_expression` is held; if yes, patch the gate and add a regression test for `metadata_export=PROCEED`.
- Add the 5-item truncation to the human report and add a regression test for an unmapped issue pair or a defensive fallback.
- Re-run `python -m pytest -q` and the temp CLI probes.
