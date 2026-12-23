# Phase 0 answers — batch 1 (Q1–Q5)

Project: `D:\roles\agent2-metadata-validator`
Batch: Phase 0, batch 1. Task: read AGENTS.md, docs\qa\QA_RULES.md, docs\qa\QA_FINDINGS.md, docs\qa\PHASES.md and answer Q1–Q5 only; change no project files.
Scratch root: `D:\roles\qa_scratch\` (created `phase0_q2\`, `phase0_q3\`, `phase0_q4\`).
Files read in order: `AGENTS.md` (65 lines, read lines 1-65), `docs\qa\QA_RULES.md` (49 lines, read lines 1-49), `docs\qa\QA_FINDINGS.md` (79 lines, read lines 1-79), `docs\qa\PHASES.md` (88 lines, read lines 1-88).
Changed/created files: `docs\qa\PHASE0_ANSWERS.md` only (allowed by QA_RULES.md:19-21). No project source, data, report or test file edited.

---

## Q1. Where is the final verdict computed? What makes it FAIL, PASS or ERROR? Which severities change the verdict or exit code?

Answer:
- The verdict string is computed in `build_audit` (`agent2\report.py:53-113`), lines 67-70:
  - `errors` = checks with `outcome == "ERROR"` (`report.py:67`);
  - `blocking` = number of issues with `severity == "BLOCK"` (`report.py:68`);
  - `verdict = "ERROR" if errors else ("FAIL" if blocking else "PASS")` when no explicit verdict is passed (`report.py:69-70`).
  - The only explicit override is `verdict="ERROR"` from `_write_error` (`agent2\cli.py:175-183`).
- The process exit code and console verdict are decided in `_run` (`agent2\cli.py:992-1015`):
  - if `result.errors` is non-empty: print `ERROR: ...`, return **2** (`cli.py:992-997`); this happens before `metadata_clean.tsv` is written;
  - elif `result.approved`: write `data_dictionary.md` and `metadata_clean.tsv`, print `PASS: no blocking issues.`, return **0** (`cli.py:999-1009`);
  - else: print `FAIL: {len(result.blocking)} blocking issue(s).`, return **1** (`cli.py:1011-1015`).
- `result.approved` is `not self.blocking and not self.errors` (`agent2\checks.py:374-376`).
  - `result.blocking` filters issues on `legacy_severity == "blocking"` (`checks.py:358-360`).
  - `result.errors` filters checks on `outcome == "ERROR"` (`checks.py:354-356`).
- Other exit-2 paths:
  - cannot create `--out` or remove stale outputs -> return 2 (`cli.py:211-223`);
  - `ConfigError` from config resolution/validation -> `_write_error` writes audit/report with verdict `ERROR`, adds a legacy-`blocking` `CHECK_ERROR` issue, returns 2 (`cli.py:255-263`, `cli.py:142-193`);
  - any exception escaping `_run` -> `_write_error`, returns 2 (`cli.py:265-275`);
  - if `_write_error` itself cannot write audit/report -> returns 2 (`cli.py:184-189`).
- Per-check exceptions: `_run_rule` (`cli.py:81-96`) and `_guard_direct` (`cli.py:100-117`) catch and call `result.check_error` (`checks.py:316-352`), which appends a check with `outcome="ERROR"` and (unless `add_issue=False`) adds a legacy-`blocking` `CHECK_ERROR` issue. After all checks, `cli.py:953-959` adds an `A2-020` ERROR check when `result.errors` is non-empty, and `cli.py:992-997` returns 2.
- Severity mapping: `AuditResult.add` maps legacy `blocking`->`BLOCK`, `warning`->`WARNING`, `info`->`REVIEW` (`agent2\rules.py:15-22`, `checks.py:222`), except codes in `INFORMATIONAL_PASS_CODES = {"BATCH_DESIGN", "SUMMARY", "DESIGN-REP-003"}` which are forced to canonical `PASS` (`rules.py:24-25`, `checks.py:223-224`). Each issue stores both `severity` and `legacy_severity` (`checks.py:145,154,230,239`).
- Which severities change verdict/exit code:
  - **BLOCK** (legacy `blocking`) issue -> verdict FAIL, exit 1.
  - **check outcome ERROR** (or config/runtime error path) -> verdict ERROR, exit 2; normally also emits a `CHECK_ERROR` blocking issue.
  - **WARNING**, **REVIEW** (legacy `warning`/`info`) and **PASS** informational issues -> do **not** change verdict or exit code; a run with warnings/reviews only is PASS, exit 0.
  - **NOT_PERFORMED** check outcome -> does **not** change verdict or exit code (not in `errors`, adds no issue). Confirmed by scratch runs: Q3 fastq run was PASS exit 0 with 11 and 12 checks NOT_PERFORMED; Q4 baseline airway was PASS exit 0 with 2 WARNING + 1 REVIEW.
- Code-reading note (INFERRED risk, not triggered by current code): two parallel tests exist — `report.py:68` counts `issue.severity == "BLOCK"` while `checks.py:376` uses `legacy_severity == "blocking"`. For a code in `INFORMATIONAL_PASS_CODES` added with legacy `blocking`, audit verdict would be PASS while CLI exits 1; currently `BATCH_DESIGN`, `SUMMARY`, `DESIGN-REP-003` are only added with legacy `info` (`checks.py:1256-1261`, `1938-1952`, `992-1004`).

Evidence: `agent2\report.py:53-113` (67-70 verdict, 72-83 summary), `agent2\cli.py:81-117` (check exception handling), `142-193` (`_write_error`), `211-223` (out-dir/stale cleanup, return 2), `255-275` (config/unhandled exceptions), `786-822` (NOT_PERFORMED branch), `953-966` (A2-020), `992-1015` (exit codes); `agent2\checks.py:209-242` (`add`), `316-352` (`check_error`), `354-376` (`errors`/`blocking`/`approved`); `agent2\rules.py:14-25` (severities, legacy map, informational pass codes). Observed behavior in Q3/Q4 scratch runs below (PASS exit 0 with WARNING/REVIEW/NOT_PERFORMED; FAIL exit 1 when only blocking issue was META-INPUT-001 in the Q3 provenance probe).

Label: OBSERVED (code read and scratch runs); the INFORMATIONAL_PASS_CODES mismatch consequence is INFERRED and not observed.

---

## Q2. Where is metadata_clean.tsv written, with what encoding and line terminator? Does the code transform any value in it?

Answer:
- **Where written:** `agent2\cli.py:1001-1003`, inside `_run`, only in the `if result.approved:` branch (i.e. PASS branch):
  `clean_path = out / "metadata_clean.tsv"` then `md.to_csv(clean_path, sep="\t", index=False)`.
  A stale `metadata_clean.tsv` (and `data_dictionary.md`) in `--out` is deleted at the start of `run()` (`cli.py:214-217`). No `metadata_clean.tsv` is written on FAIL or ERROR.
- **Encoding:** no `encoding=` argument is passed at `cli.py:1003`. pandas `DataFrame.to_csv` default encoding is UTF-8; scratch pandas test wrote `café` as bytes `b'a\r\ncaf\xc3\xa9\r\n'` (valid UTF-8, no BOM); scratch validator output also has no BOM (`has BOM out False`). So: UTF-8 without BOM.
- **Line terminator:** no `lineterminator=` argument is passed at `cli.py:1003`. `inspect.signature(pd.DataFrame.to_csv)` on this host reports `lineterminator=None` and `os.linesep = '\r\n'`; pandas uses the OS line separator when writing to a file path, so the output uses **CRLF**. Scratch run on `data\example_clean`:
  - input `data\example_clean\metadata.tsv`: 684 bytes, **CR=0, LF=9**, CRLF=0, SHA-256 `d73c2148f07fb292fcaab7b8b5ca0d2c63ea4d7ad1f789a20acbfa326f944a6a`;
  - output `D:\roles\qa_scratch\phase0_q2\out\metadata_clean.tsv`: 693 bytes, **CR=9, LF=9**, CRLF=9, SHA-256 `dcc1a85f3dc5884491f934abfe52a327ddebdb231489192b510c42c6d927c359`;
  - 693 - 684 = 9 bytes = 9 CRs added; input LF -> output CRLF (LF line terminator is **not** preserved).
- **Does the code transform any value?**
  - The write statement `md.to_csv(clean_path, sep="\t", index=False)` (`cli.py:1003`) performs no value edit, fill, strip, rename or row drop. `md` comes from `load_metadata` (`agent2\loaders.py:8-12`), which reads with `sep="\t", dtype=str, keep_default_na=False` and strips **column names** (`df.columns = [str(c).strip() for c in df.columns]`, `loaders.py:11`). Cell values are not modified by code.
  - Observed on `example_clean`: input vs output lines are identical after normalizing line endings (`lines equal after newline normalization True`, 10 split elements each = header + 8 rows + trailing newline); the only byte difference is the 9 added CRs.
  - Caveat: round-tripping through pandas CSV parser/writer can normalize quoting and header whitespace in general; only newline change was tested in this batch (see NOT VERIFIED).

Evidence:
Command (workdir `D:\roles\agent2-metadata-validator`):
```
python -m agent2 --metadata data\example_clean\metadata.tsv --counts data\example_clean\counts.tsv --config data\example_config.yaml --out D:\roles\qa_scratch\phase0_q2\out
```
Raw output:
```
PASS: no blocking issues.
Report:     D:\roles\qa_scratch\phase0_q2\out\audit_report.md
Audit:      D:\roles\qa_scratch\phase0_q2\out\audit.json
Clean file: D:\roles\qa_scratch\phase0_q2\out\metadata_clean.tsv
Dictionary: D:\roles\qa_scratch\phase0_q2\out\data_dictionary.md
EXIT=0
```
Command (byte counts):
```
python -c "from pathlib import Path; import hashlib; a=Path(r'D:\roles\agent2-metadata-validator\data\example_clean\metadata.tsv').read_bytes(); b=Path(r'D:\roles\qa_scratch\phase0_q2\out\metadata_clean.tsv').read_bytes(); print('input  bytes', len(a), 'CR', a.count(b'\r'), 'LF', a.count(b'\n'), 'CRLF', a.count(b'\r\n'), 'SHA256', hashlib.sha256(a).hexdigest()); print('output bytes', len(b), 'CR', b.count(b'\r'), 'LF', b.count(b'\n'), 'CRLF', b.count(b'\r\n'), 'SHA256', hashlib.sha256(b).hexdigest()); print('identical', a==b); print('first120 out', repr(b[:120])); print('has BOM out', b[:3]==b'\xef\xbb\xbf')"
```
Raw output:
```
input  bytes 684 CR 0 LF 9 CRLF 0 SHA256 d73c2148f07fb292fcaab7b8b5ca0d2c63ea4d7ad1f789a20acbfa326f944a6a
output bytes 693 CR 9 LF 9 CRLF 9 SHA256 dcc1a85f3dc5884491f934abfe52a327ddebdb231489192b510c42c6d927c359
identical False
first120 out b'sample_id\tcondition\tbiological_replicate_id\tsubject_id\torganism\tgenome\tlibrary_layout\tstrandedness\tbatch\ttissue\tsex\r\nD1_'
has BOM out False
```
Command (line equality and pandas defaults):
```
python -c "from pathlib import Path; import os, inspect, pandas as pd; a=Path(r'D:\roles\agent2-metadata-validator\data\example_clean\metadata.tsv').read_bytes().decode('utf-8').split('\n'); b=Path(r'D:\roles\qa_scratch\phase0_q2\out\metadata_clean.tsv').read_bytes().decode('utf-8').split('\r\n'); print('input lines', len(a), 'output lines', len(b)); print('lines equal after newline normalization', a==b); print('os.linesep', repr(os.linesep)); sig=inspect.signature(pd.DataFrame.to_csv); print('to_csv defaults: encoding=', sig.parameters['encoding'].default, 'lineterminator=', sig.parameters['lineterminator'].default)"
```
Raw output:
```
input lines 10 output lines 10
lines equal after newline normalization True
os.linesep '\r\n'
to_csv defaults: encoding= None lineterminator= None
```
Command (pandas default encoding test, file written under scratch `phase0_q2\pandas_encoding_test.tsv`):
```
python -c "from pathlib import Path; import pandas as pd, os; p=Path(r'D:\roles\qa_scratch\phase0_q2\pandas_encoding_test.tsv'); pd.DataFrame({'a':['caf\u00e9']}).to_csv(p, sep='\t', index=False); b=p.read_bytes(); print(repr(b)); print('decodes as utf-8:', b.decode('utf-8') is not None)"
```
Raw output:
```
b'a\r\ncaf\xc3\xa9\r\n'
decodes as utf-8: True
```
Code references: `agent2\cli.py:214-217`, `cli.py:1001-1003`; `agent2\loaders.py:8-12`.

Label: OBSERVED.

---

## Q3. Which code branches on input_data_type == "fastq"? What happens with a count matrix?

Answer:
- Exact `input_data_type == "fastq"` branches in `agent2\`:
  1. `agent2\checks.py:437` in `check_input_provenance` (checks.py:421-469): `if config.input_data_type == "fastq":` -> if any of `genome`, `library_layout`, `strandedness` is missing or blank, adds legacy `blocking` `META-INPUT-001` ("these fields are required for FASTQ input", checks.py:438-451); for any other input type the same condition adds legacy `info` `META-INPUT-001` (checks.py:453-469).
  2. `agent2\cli.py:786` in `_run`: `if config.input_data_type == "fastq":` -> records `DATA-INPUT-001` `NOT_PERFORMED` with reason "Declared input is FASTQ; the count-matrix value comparison is not applicable in count-matrix v1." (cli.py:786-794); otherwise calls `check_data_input` (cli.py:795-822).
  3. `agent2\checks.py:1721-1722` in `check_data_input`: `if config.input_data_type == "fastq": return False` (defensive; via CLI this function is only called in the non-fastq branch at cli.py:796-804, so the CLI does not reach it today).
- Related but not `== "fastq"` branches: `"fastq"` is an allowed member of `INPUT_DATA_TYPES` (`agent2\config.py:25`); `validate_config` only checks membership (`config.py:112-118`) and does not check `analysis_type`/`input_data_type` compatibility. Rule `A2-021` "FASTQ inventory and R1/R2 pairing" is registered (`agent2\rules.py:395-402`, check name `fastq_inventory`) but no function of that name exists; `A2-021` is always recorded `NOT_PERFORMED` for count-matrix v1 (`cli.py:287-294` and `cli.py:163-167`); those messages mention FASTQ but do not branch on `input_data_type`. Other FASTQ wording in `cli.py:165,290-292,301`.
- **What happens with a count matrix** (scratch copies of `example_clean` and airway, `analysis_type: deseq2`, `input_data_type: fastq`, `design_type: paired`, `pairing_variable: subject_id`):
  - Both exit **0**, verdict **PASS**, 0 blocking issues; no error or warning about `fastq` + count matrix mismatch. `metadata_clean.tsv` is written (PASS branch).
  - `DATA-INPUT-001` is `NOT_PERFORMED` (cli.py:786-794). `DATA-INT-001`, `DATA-RAW-001`, `DATA-LIBSIZE-001`, `DATA-SIZEFACTOR-001` are `NOT_PERFORMED` ("Not applicable: ... input_data_type is fastq ..."), `DATA-DIST-001`, `DATA-MISS-001`, `PROCESSING-001` are `NOT_PERFORMED` (not processed), `META-INPUT-001` is `PASS` when provenance is present. example_clean had 11 NOT_PERFORMED checks; airway had 12 (airway also has no `batch`, so A2-013 NOT_PERFORMED) plus warnings A2-008 and A2-010.
  - The only fastq-specific difference observed is when provenance fields are missing: probe on copy of example_clean metadata with columns `genome` and `strandedness` dropped -> `fastq` gives exit **1**, verdict **FAIL**, `META-INPUT-001` severity **BLOCK** legacy **blocking** ("Missing value(s) for genome, strandedness; these fields are required for FASTQ input."); same file with `raw_counts` gives exit **0**, verdict **PASS**, `META-INPUT-001` severity **REVIEW** legacy **info**.
- This touches owner decision D3 in PHASES.md:83 ("input_data_type=fastq with a count matrix: exit 2 with a clear message, or FAIL"); not decided here.

Evidence:
Code: `agent2\checks.py:421-469` (fastq branch at 437-451), `agent2\checks.py:1713-1722` (return False at 1721-1722), `agent2\cli.py:786-822`, `agent2\config.py:17-26,101-118`, `agent2\rules.py:395-402`, `agent2\cli.py:287-294`.

Scratch commands (workdir `D:\roles\agent2-metadata-validator`) and raw output:
```
python -m agent2 --metadata D:\roles\qa_scratch\phase0_q3\example\metadata.tsv --counts D:\roles\qa_scratch\phase0_q3\example\counts.tsv --config D:\roles\qa_scratch\phase0_q3\example\config_fastq.yaml --out D:\roles\qa_scratch\phase0_q3\example\out
```
```
PASS: no blocking issues.
Report:     D:\roles\qa_scratch\phase0_q3\example\out\audit_report.md
Audit:      D:\roles\qa_scratch\phase0_q3\example\out\audit.json
Clean file: D:\roles\qa_scratch\phase0_q3\example\out\metadata_clean.tsv
Dictionary: D:\roles\qa_scratch\phase0_q3\example\out\data_dictionary.md
EXIT=0
```
```
python -m agent2 --metadata D:\roles\qa_scratch\phase0_q3\airway\metadata.tsv --counts D:\roles\qa_scratch\phase0_q3\airway\counts.tsv --config D:\roles\qa_scratch\phase0_q3\airway\config_fastq.yaml --out D:\roles\qa_scratch\phase0_q3\airway\out
```
```
PASS: no blocking issues.
Report:     D:\roles\qa_scratch\phase0_q3\airway\out\audit_report.md
Audit:      D:\roles\qa_scratch\phase0_q3\airway\out\audit.json
Clean file: D:\roles\qa_scratch\phase0_q3\airway\out\metadata_clean.tsv
Dictionary: D:\roles\qa_scratch\phase0_q3\airway\out\data_dictionary.md
EXIT=0
```
Audit inspection command and raw output:
```
python -c "import json; from pathlib import Path
for name in ('example','airway'):
    a=json.loads(Path(fr'D:\roles\qa_scratch\phase0_q3\{name}\out\audit.json').read_text(encoding='utf-8'))
    print('===', name, 'verdict', a['verdict'], 'summary', a['summary'])
    for i in a['issues']:
        if i['severity']!='PASS': print('  ISSUE', i['rule_id'], i['code'], i['severity'], i['legacy_severity'], i['message'][:160])
    for c in a['checks']:
        if c['rule_id'] in ('DATA-INPUT-001','DATA-INT-001','DATA-RAW-001','DATA-LIBSIZE-001','DATA-SIZEFACTOR-001','PROCESSING-001','META-INPUT-001') or c['outcome']=='NOT_PERFORMED':
            print('  CHECK', c['rule_id'], c['outcome'], '|', c['observed'][:130])
"
```
```
=== example verdict PASS summary {'checks_total': 39, 'checks_performed': 28, 'checks_passed': 27, 'issues_total': 5, 'blocking': 0, 'warnings': 0, 'reviews': 1, 'info': 4, 'not_performed': 11, 'errors': 0}
  ISSUE DATA-GENEID-001 GENE_ID_VERSION REVIEW info 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 
  CHECK A2-021 NOT_PERFORMED | No FASTQ files are supplied with the count-matrix v1 input; FASTQ inventory and R1/R2 pairing are deferred to Phase 3.
  CHECK A2-022 NOT_PERFORMED | No repository accession or network lookup is configured in this deterministic v1 run.
  CHECK META-INPUT-001 PASS | Provenance fields are complete when required.
  CHECK PROCESSING-001 NOT_PERFORMED | Skipped because the declared input is not processed; a processing description is not required.
  CHECK DATA-INPUT-001 NOT_PERFORMED | Declared input is FASTQ; the count-matrix value comparison is not applicable in count-matrix v1.
  CHECK DATA-INT-001 NOT_PERFORMED | Not applicable: the integer check applies only to raw_counts; estimated_counts may be fractional.
  CHECK DATA-RAW-001 NOT_PERFORMED | Not applicable: input_data_type is fastq; the raw-count check applies only to count-like input.
  CHECK DATA-LIBSIZE-001 NOT_PERFORMED | Not applicable: input_data_type is fastq; the library-size check applies only to count-like input.
  CHECK DATA-SIZEFACTOR-001 NOT_PERFORMED | Not applicable: input_data_type is fastq; the size-factor check applies only to count-like input.
  CHECK DATA-DIST-001 NOT_PERFORMED | Skipped because the input is not processed; the per-sample MAD distribution check applies to processed input.
  CHECK DATA-MISS-001 NOT_PERFORMED | Skipped because the input is not processed; missing-expression review applies to processed input.
  CHECK DATA-TMM-001 NOT_PERFORMED | Not performed in count-matrix v1: TMM is an edgeR-specific normalization diagnostic delegated to the analysis engine.
=== airway verdict PASS summary {'checks_total': 39, 'checks_performed': 27, 'checks_passed': 25, 'issues_total': 5, 'blocking': 0, 'warnings': 2, 'reviews': 0, 'info': 3, 'not_performed': 12, 'errors': 0}
  ISSUE A2-008 RECOMMENDED_MISSING WARNING warning Recommended column 'batch' is missing.
  ISSUE A2-010 STRANDEDNESS_UNKNOWN WARNING warning Strandedness is 'unknown' for 8 sample(s).
  CHECK A2-021 NOT_PERFORMED | No FASTQ files are supplied with the count-matrix v1 input; FASTQ inventory and R1/R2 pairing are deferred to Phase 3.
  CHECK A2-022 NOT_PERFORMED | No repository accession or network lookup is configured in this deterministic v1 run.
  CHECK META-INPUT-001 PASS | Provenance fields are complete when required.
  CHECK A2-013 NOT_PERFORMED | Skipped because batch or condition is missing.
  CHECK PROCESSING-001 NOT_PERFORMED | Skipped because the declared input is not processed; a processing description is not required.
  CHECK DATA-INPUT-001 NOT_PERFORMED | Declared input is FASTQ; the count-matrix value comparison is not applicable in count-matrix v1.
  CHECK DATA-INT-001 NOT_PERFORMED | Not applicable: the integer check applies only to raw_counts; estimated_counts may be fractional.
  CHECK DATA-RAW-001 NOT_PERFORMED | Not applicable: input_data_type is fastq; the raw-count check applies only to count-like input.
  CHECK DATA-LIBSIZE-001 NOT_PERFORMED | Not applicable: input_data_type is fastq; the library-size check applies only to count-like input.
  CHECK DATA-SIZEFACTOR-001 NOT_PERFORMED | Not applicable: input_data_type is fastq; the size-factor check applies only to count-like input.
  CHECK DATA-DIST-001 NOT_PERFORMED | Skipped because the input is not processed; the per-sample MAD distribution check applies to processed input.
  CHECK DATA-MISS-001 NOT_PERFORMED | Skipped because the input is not processed; missing-expression review applies to processed input.
  CHECK DATA-TMM-001 NOT_PERFORMED | Not performed in count-matrix v1: TMM is an edgeR-specific normalization diagnostic delegated to the analysis engine.
```
Provenance probe script `D:\roles\qa_scratch\phase0_q3\fastq_provenance_probe.py` raw output:
```
=== input_data_type=fastq: exit=1 verdict=FAIL
STDOUT line1: FAIL: 1 blocking issue(s).
  ISSUE META-INPUT-001 META-INPUT-001 severity=BLOCK legacy=blocking | Missing value(s) for genome, strandedness; these fields are required for FASTQ input.
  CHECK META-INPUT-001 outcome=BLOCK | 1 finding(s): META-INPUT-001
  CHECK DATA-INPUT-001 outcome=NOT_PERFORMED | Declared input is FASTQ; the count-matrix value comparison is not applicable in count-matrix v1.
=== input_data_type=raw_counts: exit=0 verdict=PASS
STDOUT line1: PASS: no blocking issues.
  ISSUE META-INPUT-001 META-INPUT-001 severity=REVIEW legacy=info | Missing value(s) for genome, strandedness; input_data_type is 'raw_counts', so these fields are provenance-only for this analysis.
  ISSUE DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  CHECK META-INPUT-001 outcome=REVIEW | 1 finding(s): META-INPUT-001
  CHECK DATA-INPUT-001 outcome=REVIEW | 1 finding(s): DATA-INPUT-001
EXIT=0
```

Label: OBSERVED.

---

## Q4. Trace each false clearance in QA_FINDINGS.md: which checks fired, with which severities, and why none produced a BLOCK.

Answer:
I reproduced the four cases plus baseline in `D:\roles\qa_scratch\phase0_q4\` with script `repro_q4.py` (fault functions copied from `D:\roles\qa_real\run_airway_faults.py`; source airway fixture `data\eval_base\airway` read read-only; all metadata/counts/config/out written under `qa_scratch\phase0_q4`). Scratch baseline matched QA_FINDINGS.md's real-data baseline: exit 0, verdict PASS, issues A2-008 WARNING, A2-010 WARNING, DATA-INPUT-001 REVIEW (6 total issues: 2 warnings, 1 review, 3 info; 0 blocking). All four faults gave exit 0, verdict PASS, 0 blocking issues.

**Trace of why none produced BLOCK — common mechanism:** `AuditResult.approved` (`agent2\checks.py:374-376`) only goes false for issues whose **legacy** severity is `"blocking"` (`checks.py:358-360`) or check outcome `"ERROR"` (`checks.py:354-356`). WARNING (`warning`) and REVIEW (`info`) issues are not in `result.blocking`, and `build_audit` counts only issues with canonical severity `BLOCK` (`agent2\report.py:68-70`). Therefore any case where all fired issues are added with legacy `"warning"` or `"info"` is PASS exit 0.

1. **swap_labels_across_subjects**
   - Scratch result: exit=0, verdict=PASS, summary `{'blocking': 0, 'warnings': 6, 'reviews': 2, 'info': 1, ...}`; new findings:
     - `DESIGN-PAIR-001` severity **REVIEW** legacy `info` status CONFIRMED: "2 paired subject(s) are incomplete across condition levels ['control', 'treated']; examples (sorted): ['N052611', 'N61311']." (check outcome REVIEW)
     - `DESIGN-PAIR-001` severity **WARNING** legacy `warning` status POTENTIAL: "2 complete pairs found for design_type 'paired'; power is low." (check outcome WARNING)
     - `DESIGN-REP-002` severity **WARNING** legacy `warning` status POTENTIAL ×2: "Condition 'treated' has 2 independent units based on complete pairs in 'subject_id'; power is low." and same for `control`
     - `DESIGN-REP-004` severity **WARNING** legacy `warning` status CONFIRMED: "2 subject-condition group(s) contain the same subject_id in more than one sample row: condition 'control' / subject 'N052611' (2 rows); condition 'treated' / subject 'N61311' (2 rows)..."
   - Why no BLOCK:
     - `check_design_pairs` (`checks.py:1145-1216`): incomplete subjects emit legacy `"info"` -> canonical `REVIEW` (`checks.py:1164-1184`); `n_complete == 2` emits legacy `"warning"` -> `WARNING` (`checks.py:1203-1215`); a BLOCK (`checks.py:1186-1202`) is only emitted when `n_complete <= 1`. After the swap subjects N080611 and N061011 are still complete pairs, so `n_complete = 2` and the block branch is not taken.
     - `check_design_replicates` in paired mode (`checks.py:924-1005`): `complete_pairs` from `_paired_completeness` (`checks.py:892-921`) has 2 subjects, so each condition level has `n_units = 2` -> legacy `"warning"` `DESIGN-REP-002` (`checks.py:977-990`). BLOCK `DESIGN-REP-001` requires `n_units <= 1` (`checks.py:960-976`). Rule defaults: DESIGN-REP-001 BLOCK, DESIGN-REP-002 WARNING (`rules.py:361-376`).
     - `check_design_subject_reuse` (`checks.py:1008-1115`): repeated subject within a condition -> legacy `"warning"` `DESIGN-REP-004` (message built `1085-1096`, added `1098-1114`). Rule default WARNING (`rules.py:385-392`).
     - Other checks did not block: A2-011 group sizes 4/4 pass, A2-012 distinct biological_replicate_id values 4/4 pass (`checks.py:862-877`); no issue with legacy `blocking` was added.

2. **normalized_then_rounded**
   - Scratch result: exit=0, verdict=PASS, summary `{'blocking': 0, 'warnings': 2, 'reviews': 1, 'info': 3, ...}`; non-PASS issues identical to baseline (A2-008 WARNING, A2-010 WARNING, DATA-INPUT-001 REVIEW); **no new finding at all**. Checks: DATA-INPUT-001 outcome REVIEW, DATA-INT-001 PASS, DATA-RAW-001 PASS, DATA-LIBSIZE-001 PASS, DATA-SIZEFACTOR-001 PASS.
   - Why no BLOCK:
     - `check_data_input` (`checks.py:1713-1835`): computes `all_integer = (numeric % 1 == 0).all().all()` (`checks.py:1735`); in the `input_type == "raw_counts"` branch, if `all_integer` it adds legacy `"info"` `DATA-INPUT-001` ("All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.", status UNVERIFIED) (`checks.py:1758-1778`, add at `1761-1777`) -> canonical `REVIEW` only. Although `rules.py:265-272` gives DATA-INPUT-001 default severity BLOCK, this code path hardcodes `"info"`, so no block.
     - `check_integer_counts` (`checks.py:1483-1508`) only tests the fractional part `numeric[column] % 1 == 0` (`checks.py:1492-1496`); rounded integers pass.
     - `check_raw_counts` (`checks.py:1511-1534`) only tests `< 0`; `check_library_sizes` (`checks.py:1537-1559`) only tests totals `<= 0`; `check_size_factors` (`checks.py:1562-1585`) only tests existence of an all-positive gene (`checks.py:1571`). All pass on the rounded matrix.
     - There is no check anywhere in `checks.py` that compares counts against size factors or detects normalized-then-rounded counts (the only normalization-related code is the all-positive-gene check above; processed-only `DATA-DIST-001` at `checks.py:1629-1668` is NOT_PERFORMED because `is_processed_input(config)` is False for deseq2/raw_counts, `checks.py:65-70`, `cli.py:837-845`). No BLOCK-capable check exists on this path.

3. **sex_conflict_within_subject**
   - Scratch result: exit=0, verdict=PASS, summary `{'blocking': 0, 'warnings': 3, 'reviews': 1, 'info': 3, ...}`; new finding: `META-SEX-001` code `SUBJECT_SEX_CONFLICT` severity **WARNING** legacy `warning` status CONFIRMED: "1 subject_id value(s) have conflicting sex values; first 5: 'N61311' -> ['female', 'male']." Check META-SEX-001 outcome WARNING; all design checks PASS.
   - Why no BLOCK: `check_subject_sex_consistency` (`checks.py:716-818`) groups by subject_id and detects more than one distinct casefolded sex value (`checks.py:792-798`); on conflict it calls `result.add("warning", "SUBJECT_SEX_CONFLICT", ...)` (`checks.py:805-817`). Rule META-SEX-001 default severity is WARNING (`rules.py:257-264`). Legacy `"warning"` is not counted in `AuditResult.blocking` (`checks.py:358-360`), so `approved` stays True (`checks.py:374-376`) and `build_audit` sees 0 `BLOCK` issues (`report.py:68-70`) -> PASS exit 0. The check only compares the metadata `sex` string across rows of one `subject_id` (`checks.py:740-798`); it is not an expression-based sex check.

4. **uncollapsed_technical_replicate**
   - Scratch result: exit=0, verdict=PASS, summary `{'blocking': 0, 'warnings': 3, 'reviews': 1, 'info': 3, ...}`; new finding: `DESIGN-REP-004` severity **WARNING** legacy `warning` status CONFIRMED: "1 subject-condition group(s) contain the same subject_id in more than one sample row: condition 'control' / subject 'N61311' (2 rows). Per condition: 'control' 5 sample(s) / 4 unique subject(s); 'treated' 4 sample(s) / 4 unique subject(s)." (check outcome WARNING). A2-010 WARNING now says strandedness unknown for 9 sample(s) (extra row); DESIGN-PAIR-001 PASS, DESIGN-REP-003 info, A2-012 PASS, DATA-INT-001/DATA-RAW-001/DATA-LIBSIZE-001/DATA-SIZEFACTOR-001 PASS.
   - Why no BLOCK: `check_design_subject_reuse` (`checks.py:1008-1115`) adds legacy `"warning"` `DESIGN-REP-004` on repeated subject-condition groups (`checks.py:1098-1114`); rule default severity WARNING (`rules.py:385-392`). Other checks stay non-blocking: `check_replicates` A2-012 (`checks.py:862-877`) counts distinct `biological_replicate_id` per condition — the copied row keeps `biological_replicate_id = N61311`, so each condition still has 4 distinct values -> pass; `check_design_replicates` paired (`checks.py:924-1005`) finds 4 complete pairs -> emits informational DESIGN-REP-003 only (`checks.py:991-1004`); `check_design_pairs` (`checks.py:1145-1216`) finds 4 complete pairs -> no issue; `check_condition` A2-011 (`checks.py:824-859`) sees sizes 5 and 4 -> pass; count-data checks pass on the duplicated integer column. No legacy `blocking` issue added -> `approved` True -> PASS exit 0.

Evidence:
Reproduction script: `D:\roles\qa_scratch\phase0_q4\repro_q4.py`; per-case audit files under `D:\roles\qa_scratch\phase0_q4\out\<case>\audit.json`.
Code: `agent2\checks.py:65-70` (`is_processed_input`), `358-376` (`blocking`, `approved`), `716-818` (`check_subject_sex_consistency`, conflict add 805-817), `824-859` (`check_condition`), `862-877` (`check_replicates`), `892-921` (`_paired_completeness`), `924-1005` (`check_design_replicates`), `1008-1115` (`check_design_subject_reuse`), `1145-1216` (`check_design_pairs`), `1483-1585` (`check_integer_counts`/`check_raw_counts`/`check_library_sizes`/`check_size_factors`), `1629-1668` (`check_processed_distribution`), `1713-1835` (`check_data_input`, raw_counts branch 1758-1778); `agent2\rules.py:257-272,361-392`; `agent2\report.py:67-70`; `agent2\cli.py:837-845`.

Command (workdir `D:\roles\agent2-metadata-validator`):
```
python D:\roles\qa_scratch\phase0_q4\repro_q4.py 2>&1; "EXIT=$LASTEXITCODE"
```
Raw output:
```
==============================================================================
CASE baseline: exit=0 verdict=PASS summary={'checks_total': 39, 'checks_performed': 32, 'checks_passed': 29, 'issues_total': 6, 'blocking': 0, 'warnings': 2, 'reviews': 1, 'info': 3, 'not_performed': 7, 'errors': 0}
STDOUT: PASS: no blocking issues.
Non-PASS issues:
  A2-008 RECOMMENDED_MISSING severity=WARNING legacy=warning status=CONFIRMED | Recommended column 'batch' is missing.
  A2-010 STRANDEDNESS_UNKNOWN severity=WARNING legacy=warning status=UNKNOWN | Strandedness is 'unknown' for 8 sample(s).
  DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info status=UNVERIFIED | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
Selected checks:
  META-SEX-001 outcome=PASS codes=[] | Sex values are consistent within each subject.
  A2-011 outcome=PASS codes=[] | Condition levels and group sizes are usable.
  A2-012 outcome=PASS codes=[] | Each condition has at least two biological replicates.
  DESIGN-PAIR-002 outcome=PASS codes=[] | Pairing declaration is consistent with design_type.
  DESIGN-REP-003 outcome=PASS codes=['DESIGN-REP-003', 'DESIGN-REP-003'] | Informational note(s): DESIGN-REP-003, DESIGN-REP-003.
  DESIGN-REP-004 outcome=PASS codes=[] | Subject reuse was counted within each condition.
  DESIGN-PAIR-001 outcome=PASS codes=[] | Complete pairs were counted across condition levels.
  DATA-INPUT-001 outcome=REVIEW codes=['DATA-INPUT-001'] | 1 finding(s): DATA-INPUT-001
  DATA-INT-001 outcome=PASS codes=[] | integer check completed.
  DATA-RAW-001 outcome=PASS codes=[] | raw-count check completed.
  DATA-LIBSIZE-001 outcome=PASS codes=[] | library-size check completed.
  DATA-SIZEFACTOR-001 outcome=PASS codes=[] | size-factor check completed.
==============================================================================
CASE swap_labels_across_subjects: exit=0 verdict=PASS summary={'checks_total': 39, 'checks_performed': 32, 'checks_passed': 26, 'issues_total': 9, 'blocking': 0, 'warnings': 6, 'reviews': 2, 'info': 1, 'not_performed': 7, 'errors': 0}
STDOUT: PASS: no blocking issues.
Non-PASS issues:
  A2-008 RECOMMENDED_MISSING severity=WARNING legacy=warning status=CONFIRMED | Recommended column 'batch' is missing.
  A2-010 STRANDEDNESS_UNKNOWN severity=WARNING legacy=warning status=UNKNOWN | Strandedness is 'unknown' for 8 sample(s).
  DESIGN-REP-002 DESIGN-REP-002 severity=WARNING legacy=warning status=POTENTIAL | Condition 'treated' has 2 independent units based on complete pairs in 'subject_id'; power is low.
  DESIGN-REP-002 DESIGN-REP-002 severity=WARNING legacy=warning status=POTENTIAL | Condition 'control' has 2 independent units based on complete pairs in 'subject_id'; power is low.
  DESIGN-REP-004 DESIGN-REP-004 severity=WARNING legacy=warning status=CONFIRMED | 2 subject-condition group(s) contain the same subject_id in more than one sample row: condition 'control' / subject 'N052611' (2 rows); condition 'treated' / subject 'N61311' (2 rows). Per condition: 'control' 4 sample(s
  DESIGN-PAIR-001 DESIGN-PAIR-001 severity=REVIEW legacy=info status=CONFIRMED | 2 paired subject(s) are incomplete across condition levels ['control', 'treated']; examples (sorted): ['N052611', 'N61311'].
  DESIGN-PAIR-001 DESIGN-PAIR-001 severity=WARNING legacy=warning status=POTENTIAL | 2 complete pairs found for design_type 'paired'; power is low.
  DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info status=UNVERIFIED | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
Selected checks:
  META-SEX-001 outcome=PASS codes=[] | Sex values are consistent within each subject.
  A2-011 outcome=PASS codes=[] | Condition levels and group sizes are usable.
  A2-012 outcome=PASS codes=[] | Each condition has at least two biological replicates.
  DESIGN-PAIR-002 outcome=PASS codes=[] | Pairing declaration is consistent with design_type.
  DESIGN-REP-002 outcome=WARNING codes=['DESIGN-REP-002', 'DESIGN-REP-002'] | 2 finding(s): DESIGN-REP-002, DESIGN-REP-002
  DESIGN-REP-004 outcome=WARNING codes=['DESIGN-REP-004'] | 1 finding(s): DESIGN-REP-004
  DESIGN-PAIR-001 outcome=WARNING codes=['DESIGN-PAIR-001', 'DESIGN-PAIR-001'] | 2 finding(s): DESIGN-PAIR-001, DESIGN-PAIR-001
  DATA-INPUT-001 outcome=REVIEW codes=['DATA-INPUT-001'] | 1 finding(s): DATA-INPUT-001
  DATA-INT-001 outcome=PASS codes=[] | integer check completed.
  DATA-RAW-001 outcome=PASS codes=[] | raw-count check completed.
  DATA-LIBSIZE-001 outcome=PASS codes=[] | library-size check completed.
  DATA-SIZEFACTOR-001 outcome=PASS codes=[] | size-factor check completed.
==============================================================================
CASE normalized_then_rounded: exit=0 verdict=PASS summary={'checks_total': 39, 'checks_performed': 32, 'checks_passed': 29, 'issues_total': 6, 'blocking': 0, 'warnings': 2, 'reviews': 1, 'info': 3, 'not_performed': 7, 'errors': 0}
STDOUT: PASS: no blocking issues.
Non-PASS issues:
  A2-008 RECOMMENDED_MISSING severity=WARNING legacy=warning status=CONFIRMED | Recommended column 'batch' is missing.
  A2-010 STRANDEDNESS_UNKNOWN severity=WARNING legacy=warning status=UNKNOWN | Strandedness is 'unknown' for 8 sample(s).
  DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info status=UNVERIFIED | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
Selected checks:
  META-SEX-001 outcome=PASS codes=[] | Sex values are consistent within each subject.
  A2-011 outcome=PASS codes=[] | Condition levels and group sizes are usable.
  A2-012 outcome=PASS codes=[] | Each condition has at least two biological replicates.
  DESIGN-PAIR-002 outcome=PASS codes=[] | Pairing declaration is consistent with design_type.
  DESIGN-REP-003 outcome=PASS codes=['DESIGN-REP-003', 'DESIGN-REP-003'] | Informational note(s): DESIGN-REP-003, DESIGN-REP-003.
  DESIGN-REP-004 outcome=PASS codes=[] | Subject reuse was counted within each condition.
  DESIGN-PAIR-001 outcome=PASS codes=[] | Complete pairs were counted across condition levels.
  DATA-INPUT-001 outcome=REVIEW codes=['DATA-INPUT-001'] | 1 finding(s): DATA-INPUT-001
  DATA-INT-001 outcome=PASS codes=[] | integer check completed.
  DATA-RAW-001 outcome=PASS codes=[] | raw-count check completed.
  DATA-LIBSIZE-001 outcome=PASS codes=[] | library-size check completed.
  DATA-SIZEFACTOR-001 outcome=PASS codes=[] | size-factor check completed.
==============================================================================
CASE sex_conflict_within_subject: exit=0 verdict=PASS summary={'checks_total': 39, 'checks_performed': 32, 'checks_passed': 28, 'issues_total': 7, 'blocking': 0, 'warnings': 3, 'reviews': 1, 'info': 3, 'not_performed': 7, 'errors': 0}
STDOUT: PASS: no blocking issues.
Non-PASS issues:
  META-SEX-001 SUBJECT_SEX_CONFLICT severity=WARNING legacy=warning status=CONFIRMED | 1 subject_id value(s) have conflicting sex values; first 5: 'N61311' -> ['female', 'male'].
  A2-008 RECOMMENDED_MISSING severity=WARNING legacy=warning status=CONFIRMED | Recommended column 'batch' is missing.
  A2-010 STRANDEDNESS_UNKNOWN severity=WARNING legacy=warning status=UNKNOWN | Strandedness is 'unknown' for 8 sample(s).
  DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info status=UNVERIFIED | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
Selected checks:
  META-SEX-001 outcome=WARNING codes=['SUBJECT_SEX_CONFLICT'] | 1 finding(s): SUBJECT_SEX_CONFLICT
  A2-011 outcome=PASS codes=[] | Condition levels and group sizes are usable.
  A2-012 outcome=PASS codes=[] | Each condition has at least two biological replicates.
  DESIGN-PAIR-002 outcome=PASS codes=[] | Pairing declaration is consistent with design_type.
  DESIGN-REP-003 outcome=PASS codes=['DESIGN-REP-003', 'DESIGN-REP-003'] | Informational note(s): DESIGN-REP-003, DESIGN-REP-003.
  DESIGN-REP-004 outcome=PASS codes=[] | Subject reuse was counted within each condition.
  DESIGN-PAIR-001 outcome=PASS codes=[] | Complete pairs were counted across condition levels.
  DATA-INPUT-001 outcome=REVIEW codes=['DATA-INPUT-001'] | 1 finding(s): DATA-INPUT-001
  DATA-INT-001 outcome=PASS codes=[] | integer check completed.
  DATA-RAW-001 outcome=PASS codes=[] | raw-count check completed.
  DATA-LIBSIZE-001 outcome=PASS codes=[] | library-size check completed.
  DATA-SIZEFACTOR-001 outcome=PASS codes=[] | size-factor check completed.
==============================================================================
CASE uncollapsed_technical_replicate: exit=0 verdict=PASS summary={'checks_total': 39, 'checks_performed': 32, 'checks_passed': 28, 'issues_total': 7, 'blocking': 0, 'warnings': 3, 'reviews': 1, 'info': 3, 'not_performed': 7, 'errors': 0}
STDOUT: PASS: no blocking issues.
Non-PASS issues:
  A2-008 RECOMMENDED_MISSING severity=WARNING legacy=warning status=CONFIRMED | Recommended column 'batch' is missing.
  A2-010 STRANDEDNESS_UNKNOWN severity=WARNING legacy=warning status=UNKNOWN | Strandedness is 'unknown' for 9 sample(s).
  DESIGN-REP-004 DESIGN-REP-004 severity=WARNING legacy=warning status=CONFIRMED | 1 subject-condition group(s) contain the same subject_id in more than one sample row: condition 'control' / subject 'N61311' (2 rows). Per condition: 'control' 5 sample(s) / 4 unique subject(s); 'treated' 4 sample(s) / 4
  DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info status=UNVERIFIED | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
Selected checks:
  META-SEX-001 outcome=PASS codes=[] | Sex values are consistent within each subject.
  A2-011 outcome=PASS codes=[] | Condition levels and group sizes are usable.
  A2-012 outcome=PASS codes=[] | Each condition has at least two biological replicates.
  DESIGN-PAIR-002 outcome=PASS codes=[] | Pairing declaration is consistent with design_type.
  DESIGN-REP-003 outcome=PASS codes=['DESIGN-REP-003', 'DESIGN-REP-003'] | Informational note(s): DESIGN-REP-003, DESIGN-REP-003.
  DESIGN-REP-004 outcome=WARNING codes=['DESIGN-REP-004'] | 1 finding(s): DESIGN-REP-004
  DESIGN-PAIR-001 outcome=PASS codes=[] | Complete pairs were counted across condition levels.
  DATA-INPUT-001 outcome=REVIEW codes=['DATA-INPUT-001'] | 1 finding(s): DATA-INPUT-001
  DATA-INT-001 outcome=PASS codes=[] | integer check completed.
  DATA-RAW-001 outcome=PASS codes=[] | raw-count check completed.
  DATA-LIBSIZE-001 outcome=PASS codes=[] | library-size check completed.
  DATA-SIZEFACTOR-001 outcome=PASS codes=[] | size-factor check completed.
EXIT=0
```

Label: OBSERVED.

---

## Q5. Run python -m pytest -q and paste the raw output.

Answer: Command `python -m pytest -q` in `D:\roles\agent2-metadata-validator` exited 0; pytest reported `172 passed in 30.11s`. (A passing suite only proves these tests pass, not that the validator is correct.)

Evidence:
Command (workdir `D:\roles\agent2-metadata-validator`):
```
python -m pytest -q 2>&1; "EXIT=$LASTEXITCODE"
```
Raw output:
```
........................................................................ [ 41%]
........................................................................ [ 83%]
............................                                             [100%]
172 passed in 30.11s
EXIT=0
```

Label: OBSERVED.

---

## NOT VERIFIED (batch 1)

- Q2 quoting/header-whitespace round-trip: I did not test metadata containing quoted fields, embedded tabs/newlines, or leading/trailing spaces in column names; whether `metadata_clean.tsv` bytes/values change in those cases is not tested (only `example_clean` LF->CRLF change was tested).
- Q2 non-ASCII metadata through the full validator: UTF-8 default of `to_csv` was confirmed by a direct pandas test under `qa_scratch\phase0_q2`, not by a validator run on non-ASCII metadata.
- Q3 other `analysis_type` values with `input_data_type=fastq` (edger, limma_voom, limma_processed) were not run; only deseq2 was run.
- Q3 direct call of `check_data_input` with fastq (checks.py:1721-1722) was not executed; its unreachability via the CLI is inferred from cli.py:786-804.
- Q4: I reproduced the 4 false-clearance faults with copies of the tester's fault functions on the airway fixture; I did not re-run the tester's full 15-fault or 19-case scripts (would write outside `qa_scratch`), and I did not inspect the tester's existing outputs under `D:\roles\qa_real\out`.
- Q1: I did not construct an actual run that triggers a check-error (exit 2) or the hypothetical INFORMATIONAL_PASS_CODES mismatch; those behaviors are read from code only. The Q3 provenance probe triggered FAIL exit 1, and Q3/Q4 runs showed PASS exit 0 with warnings/reviews/NOT_PERFORMED; no scratch run produced exit 2 in this batch.
- Q5: only the `-q` summary was captured; no per-test list or coverage measurement was produced, and tests were not run on a clean copy outside the project (pytest may have updated `.pytest_cache`).

## Noticed but not done (not acted on)

- `input_data_type: fastq` with a count matrix and all provenance fields present yields PASS, exit 0, with `DATA-INPUT-001` NOT_PERFORMED (scratch Q3 runs); this is the subject of pending decision D3 in `docs\qa\PHASES.md:83` — left for the owner.
- `metadata_clean.tsv` rewrites LF to CRLF on Windows (`cli.py:1003` has no explicit encoding/lineterminator) even when no value changed; PHASES.md Phase 3 item 5 mentions "explicit LF and UTF-8; metadata_clean.tsv byte-identical to the input when nothing changed" — not fixed in Phase 0.
- `load_metadata` strips metadata column header names (`loaders.py:11`), which can change headers with surrounding whitespace; not tested or changed here.
- `DESIGN-PAIR-001` incomplete-subject finding is emitted with legacy `info` (canonical REVIEW) and only blocks when `n_complete <= 1`; related to pending decision D1 (`PHASES.md:81`) — not changed.
- `docs\spec\` directory in the project is empty (no `final_report.md` present at `D:\roles\agent2-metadata-validator\docs\spec`), so the QA_RULES.md:9-11 reference to `docs\spec\final_report.md` could not be read in this batch; grading of Hold classes was taken from QA_FINDINGS.md and PHASES.md only.
- `D:\roles\AGENTS.md` does not exist at the working-directory root; the project `AGENTS.md` read is `D:\roles\agent2-metadata-validator\AGENTS.md` (found via glob among project/backup folders).

---

# Batch 2 (Q6, Q7, Q8, Q9, Q10, Q12)

Scope: Phase 0, batch 2. Same rules as batch 1 (QA_RULES.md): change no project files, scratch runs only under `D:\roles\qa_scratch\`. Batch 1 section above is untouched. Scratch runs for this batch: `D:\roles\qa_scratch\phase0_b2\q7\`, `phase0_b2\q8\`, `phase0_b2\q9\`.

Pre-check requested by the owner: `docs\spec` now holds `final_report.md` (177,511 bytes) and `RNA-seq_Agent_Build_Plan_for_a_Bulk_RNA-seq_Multi-Agent_System (1).md` (32,105 bytes).
Command (workdir `D:\roles`):
```
Get-ChildItem -Path D:\roles\agent2-metadata-validator\docs\spec -Force | Select-Object Name,Length,LastWriteTime | Format-Table -AutoSize
```
Raw output:
```
Name                                                                  Length LastWriteTime          
----                                                                  ------ -------------          
final_report.md                                                       177511 12/16/2026 10:40:24 AM
RNA-seq_Agent_Build_Plan_for_a_Bulk_RNA-seq_Multi-Agent_System (1).md  32105 12/16/2026 10:43:02 AM
```

---

## Q6.

Answer: covered by Q4.
Label: OBSERVED (see Batch 1 Q4).

---

## Q7. For input types cpm, tpm, fpkm, log2_expression and vst_rlog: is there any check of scale or value range (for example column sums near 1e6 for CPM/TPM)? What does DATA-DIST-001 compare, and what would it miss?

Answer:
- **No scale or value-range check exists for any of the five processed input types.** `PROCESSED_INPUT_TYPES = ("cpm", "fpkm", "tpm", "log2_expression", "vst_rlog")` (`agent2\checks.py:47-53`) and `is_processed_input` (`checks.py:65-70`) only route these types into the processed path. Nothing computes column sums, value ranges, min/max, negative-value bounds for processed data, log-scale limits, or compares values to 1e6/1e9/TPM/CPM/FPKM expectations; searching `checks.py` for sum/mean/median/scale/range logic found only the median-of-medians check and the size-factor all-positive-gene check (both unrelated to processed scale).
- What actually runs for these five types (processed = True):
  - `A2-017 check_counts_values` (`checks.py:1423-1481`): processed branch (`checks.py:1441-1465`) requires numeric and finite values; blank/placeholder strings are tolerated as missing, literal `nan` and `inf` are non-finite; negative values are allowed; no range or scale test.
  - `PROCESSING-001 check_processing_description` (`checks.py:1671-1709`): BLOCK if `processing_description` is missing (`1678-1695`); if present, adds legacy `info` -> canonical REVIEW "Processing description provided: ..." with status UNVERIFIED (`1696-1708`); the text is not compared with the matrix values.
  - `DATA-INPUT-001 check_data_input` (`checks.py:1713-1835`): processed input type plus `analysis_type in {"deseq2", "edger", "limma_voom"}` -> legacy `blocking` -> BLOCK (`1800-1817`); with `analysis_type == "limma_processed"` -> only legacy `info` -> REVIEW "confirm the pre-processing and scale before modeling" (`1818-1834`). The processed branch performs no numeric comparison.
  - `DATA-INT-001`, `DATA-RAW-001`, `DATA-LIBSIZE-001`, `DATA-SIZEFACTOR-001`: recorded NOT_PERFORMED because `processed` is True (`cli.py:646-653`, reason built `cli.py:635-644`).
  - `DATA-DIST-001 check_processed_distribution` (`checks.py:1629-1668`): the only numeric check for processed input.
  - `DATA-MISS-001 check_missing_expression` (`checks.py:1588-1626`): counts blank/placeholder cells, adds legacy `info` -> REVIEW if any (`1609-1625`).
  - `DATA-TMM-001`: always NOT_PERFORMED (`cli.py:924-941`).
- **What DATA-DIST-001 compares** (`checks.py:1629-1668`):
  1. `_numeric_matrix(counts)` (`checks.py:1405-1420`) converts sample columns to numeric with `pd.to_numeric`; if any value is non-numeric/NaN/Inf it returns `None` and the check is NOT_PERFORMED.
  2. `medians = numeric.median(axis=0)` (per-sample median, `checks.py:1636`).
  3. `center = medians.median()` (median of the sample medians, `1637`).
  4. `mad = (medians - center).abs().median()` (median absolute deviation of sample medians, `1638`).
  5. If `mad > 0`: samples with `|median - center| / mad > config.outlier_mad` are flagged (`1639-1642`); default `outlier_mad = 3.0` (`config.py:47`, `config.py:211-215`), printed as "proposed default: 3.0" (`report.py:193-195`). If `mad == 0`: every sample whose median differs from `center` is flagged (`1643-1644`).
  6. Flagged samples -> legacy `info` -> canonical REVIEW `DATA-DIST-001` ("N sample median(s) are more than X MADs from the median of sample medians: ...") with status POTENTIAL; only first 5 examples shown (`1646-1667`).
  In short: it compares each sample's **median** against the other samples' medians, using their MAD as a relative outlier yardstick. It says nothing about the absolute scale or range of the values.
- **What it would miss:**
  - Any uniform scale error across all samples: raw counts declared TPM/CPM/FPKM (observed below), TPM sums nowhere near 1e6, FPKM vs TPM units, linear values in a log2_expression declaration, or a constant factor applied to every sample. Every sample median shifts by the same factor, `center` shifts with them, so no sample is an outlier.
  - Column sums or any absolute scale check (it never computes sums).
  - Value-range checks: negative values in cpm/tpm/fpkm, values > 1 in log2_expression, constant additive offsets, zeros, skew, variance or distribution shape; only the median is inspected.
  - Differences that cancel in medians (e.g., reciprocal scaling that keeps medians equal), or MAD == 0 with all medians equal (no outliers emitted).
  - Differentially scaled samples whose scaled medians still fall within the MAD threshold.
- **Scratch test (requested):** airway `counts.tsv` + `metadata.tsv` copied to `D:\roles\qa_scratch\phase0_b2\q7\work`, config `analysis_type: limma_processed`, `input_data_type: tpm`, `processing_description: "TPM values; declared for scratch Q7 test"`, `design_type: paired`, `design_variables: [condition]`, `pairing_variable: subject_id`. Result:
  - **exit code 0, verdict PASS**; summary `{'checks_total': 39, 'checks_performed': 31, 'checks_passed': 27, 'issues_total': 7, 'blocking': 0, 'warnings': 2, 'reviews': 2, 'info': 3, 'not_performed': 8, 'errors': 0}`.
  - Airway count column sums are 15,163,415 to 30,818,215 (not near 1e6 for TPM), yet no scale finding was produced.
  - **Every non-PASS finding** (severity != PASS; 4 findings):
    1. `A2-008` / `RECOMMENDED_MISSING` severity **WARNING** legacy `warning` status CONFIRMED: "Recommended column 'batch' is missing."
    2. `A2-010` / `STRANDEDNESS_UNKNOWN` severity **WARNING** legacy `warning` status UNKNOWN: "Strandedness is 'unknown' for 8 sample(s)."
    3. `PROCESSING-001` / `PROCESSING-001` severity **REVIEW** legacy `info` status UNVERIFIED: "Processing description provided: TPM values; declared for scratch Q7 test"
    4. `DATA-INPUT-001` / `DATA-INPUT-001` severity **REVIEW** legacy `info` status POTENTIAL: "input_data_type is tpm with limma_processed; confirm the pre-processing and scale before modeling."
  - Check outcomes observed: DATA-DIST-001 `PASS` ("Per-sample medians were compared with the median of sample medians."), DATA-MISS-001 `PASS`, A2-017 `PASS`, DATA-INT-001 / DATA-RAW-001 / DATA-LIBSIZE-001 / DATA-SIZEFACTOR-001 `NOT_PERFORMED` ("Not applicable: analysis_type is limma_processed; the <label> check is skipped for processed input."), PROCESSING-001 `REVIEW`, DATA-TMM-001 `NOT_PERFORMED`.

Evidence:
Code: `agent2\checks.py:47-53` (processed types), `65-70` (`is_processed_input`), `1405-1420` (`_numeric_matrix`), `1423-1481` (A2-017 processed branch 1441-1465), `1588-1626` (DATA-MISS-001), `1629-1668` (DATA-DIST-001), `1671-1709` (PROCESSING-001), `1713-1835` (DATA-INPUT-001 processed branches 1800-1834); `agent2\cli.py:635-653` (processed skip), `924-941` (DATA-TMM-001); `agent2\config.py:47,211-215` (`outlier_mad` default/merge); `agent2\report.py:193-195`.

Commands (workdir `D:\roles\agent2-metadata-validator`):
```
python D:\roles\qa_scratch\phase0_b2\q7\run_q7.py 2>&1; "EXIT=$LASTEXITCODE"
```
Raw output:
```
CMD: C:\Users\2022ag7805\AppData\Local\miniconda3\python.exe -m agent2 --metadata D:\roles\qa_scratch\phase0_b2\q7\work\metadata.tsv --counts D:\roles\qa_scratch\phase0_b2\q7\work\counts.tsv --config D:\roles\qa_scratch\phase0_b2\q7\work\config.yaml --out D:\roles\qa_scratch\phase0_b2\q7\out
EXIT: 0
STDOUT:
PASS: no blocking issues.
Report:     D:\roles\qa_scratch\phase0_b2\q7\out\audit_report.md
Audit:      D:\roles\qa_scratch\phase0_b2\q7\out\audit.json
Clean file: D:\roles\qa_scratch\phase0_b2\q7\out\metadata_clean.tsv
Dictionary: D:\roles\qa_scratch\phase0_b2\q7\out\data_dictionary.md

STDERR: ''
VERDICT: PASS
SUMMARY: {'checks_total': 39, 'checks_performed': 31, 'checks_passed': 27, 'issues_total': 7, 'blocking': 0, 'warnings': 2, 'reviews': 2, 'info': 3, 'not_performed': 8, 'errors': 0}
CONFIG: {"analysis_type": "limma_processed", "input_data_type": "tpm", "design_variables": ["condition"], "design_type": "paired", "pairing_variable": "subject_id", "processing_description": "TPM values; declared for scratch Q7 test", "outlier_mad": 3.0}
ALL ISSUES (severity != PASS):
  rule_id=A2-008 code=RECOMMENDED_MISSING severity=WARNING legacy=warning status=CONFIRMED
    message: Recommended column 'batch' is missing.
    suggestion: Add it if the information exists. Batch and subject/donor affect the design.
  rule_id=A2-010 code=STRANDEDNESS_UNKNOWN severity=WARNING legacy=warning status=UNKNOWN
    message: Strandedness is 'unknown' for 8 sample(s).
    suggestion: Acceptable for count-matrix input; resolve it before FASTQ alignment.
  rule_id=PROCESSING-001 code=PROCESSING-001 severity=REVIEW legacy=info status=UNVERIFIED
    message: Processing description provided: TPM values; declared for scratch Q7 test
    suggestion: Confirm this description matches the matrix scale and transformation. Processed input is never auto-approved.
  rule_id=DATA-INPUT-001 code=DATA-INPUT-001 severity=REVIEW legacy=info status=POTENTIAL
    message: input_data_type is tpm with limma_processed; confirm the pre-processing and scale before modeling.
    suggestion: Document the normalization/transformation and verify the design matrix is appropriate for processed values.
SELECTED CHECKS:
  PROCESSING-001 outcome=REVIEW codes=['PROCESSING-001'] | 1 finding(s): PROCESSING-001
  A2-017 outcome=PASS codes=[] | Count values are numeric and finite.
  DATA-INPUT-001 outcome=REVIEW codes=['DATA-INPUT-001'] | 1 finding(s): DATA-INPUT-001
  DATA-INT-001 outcome=NOT_PERFORMED codes=[] | Not applicable: analysis_type is limma_processed; the integer check is skipped for processed input.
  DATA-RAW-001 outcome=NOT_PERFORMED codes=[] | Not applicable: analysis_type is limma_processed; the raw-count check is skipped for processed input.
  DATA-LIBSIZE-001 outcome=NOT_PERFORMED codes=[] | Not applicable: analysis_type is limma_processed; the library-size check is skipped for processed input.
  DATA-SIZEFACTOR-001 outcome=NOT_PERFORMED codes=[] | Not applicable: analysis_type is limma_processed; the size-factor check is skipped for processed input.
  DATA-DIST-001 outcome=PASS codes=[] | Per-sample medians were compared with the median of sample medians.
  DATA-MISS-001 outcome=PASS codes=[] | Missing expression cells were counted for the processed matrix.
  A2-018 outcome=PASS codes=[] | Gene IDs are unique.
  DATA-TMM-001 outcome=NOT_PERFORMED codes=[] | Not applicable: TMM normalization is not run for processed input; the values are already normalized or transformed.
  A2-019 outcome=PASS codes=['SUMMARY'] | Informational note(s): SUMMARY.
EXIT=0
```
Column-sum command:
```
python -c "import pandas as pd; c=pd.read_csv(r'D:\roles\agent2-metadata-validator\data\eval_base\airway\counts.tsv', sep='\t'); s=c.drop(columns='gene_id').sum(); print('airway column sums min', int(s.min()), 'max', int(s.max())); print(s.to_string())"
```
Raw output:
```
airway column sums min 15163415 max 30818215
SRR1039508    20637971
SRR1039509    18809481
SRR1039512    25348649
SRR1039513    15163415
SRR1039516    24448408
SRR1039517    30818215
SRR1039520    19126151
SRR1039521    21164133
```

Label: OBSERVED.

---

## Q8. How are the delimiter, the gene_id column and the file encoding detected in the count loader and metadata loader? Scratch tests on example_clean: (a)–(e).

Answer:
- **Delimiter: not detected; tab is hardcoded.**
  - `load_metadata` (`agent2\loaders.py:8-12`): `pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)` (`loaders.py:10`).
  - `load_counts` (`agent2\loaders.py:15-17`): `pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)` (`loaders.py:17`).
  - `read_header` (`agent2\loaders.py:20-24`): `open(encoding="utf-8")`, `readline().rstrip("\r\n")`, `line.split("\t")` (`loaders.py:22-24`), also tab-hardcoded. No `sep=None`, no `csv.Sniffer`, no delimiter argument anywhere in `agent2\`.
- **Encoding: not detected; pandas default (UTF-8) for the loaders, explicit UTF-8 for `read_header`.**
  - `load_metadata` and `load_counts` pass no `encoding=` argument (`loaders.py:10`, `loaders.py:17`); installed pandas 3.1.2 `read_csv` default `encoding=None` resolves to UTF-8 (confirmed by the Latin-1 tests crashing with `'utf-8' codec can't decode byte 0xe9`). A UTF-8 BOM is stripped from the first header name by pandas' C parser (observed: loaded columns first name `'sample_id'` / `'gene_id'`), so BOM cases pass.
  - `read_header` explicitly opens `encoding="utf-8"` (`loaders.py:22`) and does not strip a BOM (`rstrip("\r\n")` only): on the metadata-BOM copy `read_header` first token is `'\ufeffsample_id'`; on the counts-BOM copy it is `'\ufeffgene_id'`. `read_header` is only used for duplicate-column detection (`cli.py:304-321`), so the BOM token causes no finding. No BOM diagnostic is emitted anywhere.
  - Latin-1 / non-UTF-8 input is not detected or diagnosed as an encoding problem: the exception hits the catch-all in `run()` (`cli.py:265-275`) -> `_write_error` ("The validator could not complete", `cli.py:142-193`), exit 2, verdict ERROR.
- **`gene_id` column: exact, case-sensitive membership test in the loaded counts columns; no auto-detection or rename.**
  - `has_gene_id = "gene_id" in counts.columns` (`cli.py:327`); `check_gene_column` emits blocking `GENE_COLUMN` when `"gene_id" not in counts.columns` with "Count matrix must have a 'gene_id' column." (`checks.py:1277-1284`).
  - Other checks short-circuit on the same exact name: `checks.py:1427-1428`, `1334-1335`, `1845-1846`; `matrix_sample_ids` treats exact `"gene_id"` and names in `ANNOTATION_COLUMNS` (`schema.py:65-80`) as non-sample columns (`checks.py:1267-1274`).
  - Counts headers are not stripped in `load_counts` (only `load_metadata` strips metadata headers, `loaders.py:11`); duplicate counts headers are auto-mangled by pandas (comment `checks.py:383`), while `check_raw_header_duplicates` reads the raw header through `read_header` (`checks.py:382-392`).
  - Required metadata columns use exact membership in `check_required_columns` (`checks.py:395-418`) after `load_metadata` has stripped header whitespace (`loaders.py:11`).
- **Scratch tests on copies of `data\example_clean`** (`D:\roles\qa_scratch\phase0_b2\q8\work\<case>`, script `run_q8.py`, config `data\example_config.yaml` unchanged, outputs under `phase0_b2\q8\out\<case>`):
  - **(a) counts file comma-separated** (`gene_id,D1_control,...`): exit **1**, verdict **FAIL**; exact blocking message: **"Count matrix must have a 'gene_id' column."** (`A2-014 GENE_COLUMN`, severity BLOCK, legacy blocking); summary `'blocking': 1, 'not_performed': 15, 'errors': 0`; stderr empty. No delimiter diagnostic; the whole comma line is read as one tab-column, so `gene_id` is not a column name.
  - **(b) counts file semicolon-separated** (`gene_id;D1_control;...`): exit **1**, verdict **FAIL**; exact blocking message: **"Count matrix must have a 'gene_id' column."** (`A2-014 GENE_COLUMN`, BLOCK); same summary as (a).
  - **(c) UTF-8 BOM at start of metadata.tsv** (`b'\xef\xbb\xbfsample_id\t...'`): exit **0**, verdict **PASS**; stdout first line `PASS: no blocking issues.`; no BOM-specific message or finding; non-PASS findings are identical to the normal baseline: `DATA-INPUT-001` REVIEW "All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized." and `DATA-GENEID-001` REVIEW (code `GENE_ID_VERSION`) "6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently." Output `metadata_clean.tsv` starts `b'sample_id\tco'` (BOM removed by read/write round-trip).
  - **(d) UTF-8 BOM at start of counts.tsv** (`b'\xef\xbb\xbfgene_id\t...'`): exit **0**, verdict **PASS**; stdout first line `PASS: no blocking issues.`; no BOM-specific message or finding; the same two REVIEW findings as (c)/baseline; `metadata_clean.tsv` written.
  - **(e) Latin-1 encoded file with one accented character** (byte `0xE9`):
    - metadata.tsv (`tissue` value `lungé`, encoded latin-1; byte 0xE9 at file offset 180): exit **2**, verdict **ERROR**; exact stdout message:
      `ERROR: The validator could not complete: 'utf-8' codec can't decode byte 0xe9 in position 4: unexpected end of data`
      exact audit issue message (`A2-020 CHECK_ERROR`, BLOCK, legacy blocking):
      `The validator could not complete: UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 4: unexpected end of data`
      audit summary `{'checks_total': 3, 'checks_performed': 1, 'checks_passed': 0, 'issues_total': 1, 'blocking': 1, 'warnings': 0, 'reviews': 0, 'info': 0, 'not_performed': 2, 'errors': 0}`; no `metadata_clean.tsv` written.
    - counts.tsv (`gene_id` value `ENSG00000141510é`, encoded latin-1): exit **2**, verdict **ERROR**; exact stdout message:
      `ERROR: The validator could not complete: 'utf-8' codec can't decode byte 0xe9 in position 15: unexpected end of data`
      exact audit issue message (`A2-020 CHECK_ERROR`, BLOCK):
      `The validator could not complete: UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 15: unexpected end of data`
      no `metadata_clean.tsv` written.

Evidence:
Code: `agent2\loaders.py:8-24`; `agent2\cli.py:265-275`, `304-321`, `327`; `agent2\checks.py:395-418`, `1267-1284`, `1334-1335`, `1427-1428`, `1845-1846`; `agent2\schema.py:65-80`.
Pandas defaults:
```
python -c "import inspect, pandas as pd; print('read_csv encoding default:', inspect.signature(pd.read_csv).parameters['encoding'].default); print('to_csv encoding default:', inspect.signature(pd.DataFrame.to_csv).parameters['encoding'].default); import yaml; print('pyyaml', yaml.__version__)"
```
```
read_csv encoding default: None
to_csv encoding default: None
pyyaml 6.0.4
```
Loader probe on BOM copies:
```
python -c "
import json, sys
from pathlib import Path
sys.path.insert(0, r'D:\roles\agent2-metadata-validator')
from agent2.loaders import load_metadata, load_counts, read_header
base=Path(r'D:\roles\qa_scratch\phase0_b2\q8\work')
a=json.loads(Path(r'D:\roles\qa_scratch\phase0_b2\q8\out\normal_baseline\audit.json').read_text(encoding='utf-8'))
print('normal_baseline verdict', a['verdict'], 'summary', a['summary'])
print('normal non-PASS:', [(i['rule_id'], i['code'], i['severity']) for i in a['issues'] if i['severity']!='PASS'])
for case in ('c_metadata_bom','d_counts_bom'):
    print('---', case)
    md=load_metadata(base/case/'metadata.tsv'); ct=load_counts(base/case/'counts.tsv')
    print(' md cols first:', repr(md.columns[0]), '| has sample_id:', 'sample_id' in md.columns)
    print(' ct cols first:', repr(ct.columns[0]), '| has gene_id:', 'gene_id' in ct.columns)
    print(' read_header(md)[0]:', repr(read_header(base/case/'metadata.tsv')[0]))
    print(' read_header(ct)[0]:', repr(read_header(base/case/'counts.tsv')[0]))
clean=(Path(r'D:\roles\qa_scratch\phase0_b2\q8\out\c_metadata_bom\metadata_clean.tsv').read_bytes()[:12])
print('case c metadata_clean first bytes:', repr(clean))
lt=Path(r'D:\roles\qa_scratch\phase0_b2\q8\work\e_metadata_latin1\metadata.tsv').read_bytes()
i=lt.find(b'\xe9'); print('latin1 byte 0xe9 at', i, 'context', repr(lt[max(0,i-12):i+4]))
"
```
Raw output:
```
normal_baseline verdict PASS summary {'checks_total': 39, 'checks_performed': 33, 'checks_passed': 31, 'issues_total': 6, 'blocking': 0, 'warnings': 0, 'reviews': 2, 'info': 4, 'not_performed': 6, 'errors': 0}
normal non-PASS: [('DATA-INPUT-001', 'DATA-INPUT-001', 'REVIEW'), ('DATA-GENEID-001', 'GENE_ID_VERSION', 'REVIEW')]
--- c_metadata_bom
 md cols first: 'sample_id' | has sample_id: True
 ct cols first: 'gene_id' | has gene_id: True
 read_header(md)[0]: '\ufeffsample_id'
 read_header(ct)[0]: 'gene_id'
--- d_counts_bom
 md cols first: 'sample_id' | has sample_id: True
 ct cols first: 'gene_id' | has gene_id: True
 read_header(md)[0]: 'sample_id'
 read_header(ct)[0]: '\ufeffgene_id'
case c metadata_clean first bytes: b'sample_id\tco'
latin1 byte 0xe9 at 180 context b'\tbatch1\tlung\xe9\tfe'
```
Scratch test command and full raw output:
```
python D:\roles\qa_scratch\phase0_b2\q8\run_q8.py 2>&1; "EXIT=$LASTEXITCODE"
```
```
==============================================================================
CASE a_counts_comma: exit=1
STDOUT:
FAIL: 1 blocking issue(s).
Report: D:\roles\qa_scratch\phase0_b2\q8\out\a_counts_comma\audit_report.md
Audit:  D:\roles\qa_scratch\phase0_b2\q8\out\a_counts_comma\audit.json
Dictionary: D:\roles\qa_scratch\phase0_b2\q8\out\a_counts_comma\data_dictionary.md
VERDICT: FAIL | summary: {'checks_total': 39, 'checks_performed': 24, 'checks_passed': 23, 'issues_total': 5, 'blocking': 1, 'warnings': 0, 'reviews': 0, 'info': 4, 'not_performed': 15, 'errors': 0}
NON-PASS ISSUES:
  A2-014 GENE_COLUMN severity=BLOCK legacy=blocking | Count matrix must have a 'gene_id' column.
first bytes metadata: b'sample_id\tcondition\tbiological_replicate'
first bytes counts:   b'gene_id,D1_control,D1_treated,D2_control,D2_treated,D3_contr'
==============================================================================
CASE b_counts_semicolon: exit=1
STDOUT:
FAIL: 1 blocking issue(s).
Report: D:\roles\qa_scratch\phase0_b2\q8\out\b_counts_semicolon\audit_report.md
Audit:  D:\roles\qa_scratch\phase0_b2\q8\out\b_counts_semicolon\audit.json
Dictionary: D:\roles\qa_scratch\phase0_b2\q8\out\b_counts_semicolon\data_dictionary.md
VERDICT: FAIL | summary: {'checks_total': 39, 'checks_performed': 24, 'checks_passed': 23, 'issues_total': 5, 'blocking': 1, 'warnings': 0, 'reviews': 0, 'info': 4, 'not_performed': 15, 'errors': 0}
NON-PASS ISSUES:
  A2-014 GENE_COLUMN severity=BLOCK legacy=blocking | Count matrix must have a 'gene_id' column.
first bytes metadata: b'sample_id\tcondition\tbiological_replicate'
first bytes counts:   b'gene_id;D1_control;D1_treated;D2_control;D2_treated;D3_contr'
==============================================================================
CASE c_metadata_bom: exit=0
STDOUT:
PASS: no blocking issues.
Report:     D:\roles\qa_scratch\phase0_b2\q8\out\c_metadata_bom\audit_report.md
Audit:      D:\roles\qa_scratch\phase0_b2\q8\out\c_metadata_bom\audit.json
Clean file: D:\roles\qa_scratch\phase0_b2\q8\out\c_metadata_bom\metadata_clean.tsv
Dictionary: D:\roles\qa_scratch\phase0_b2\q8\out\c_metadata_bom\data_dictionary.md
VERDICT: PASS | summary: {'checks_total': 39, 'checks_performed': 33, 'checks_passed': 31, 'issues_total': 6, 'blocking': 0, 'warnings': 0, 'reviews': 2, 'info': 4, 'not_performed': 6, 'errors': 0}
NON-PASS ISSUES:
  DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  DATA-GENEID-001 GENE_ID_VERSION severity=REVIEW legacy=info | 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
first bytes metadata: b'\xef\xbb\xbfsample_id\tcondition\tbiological_replic'
first bytes counts:   b'gene_id\tD1_control\tD1_treated\tD2_control\tD2_treated\tD3_contr'
==============================================================================
CASE d_counts_bom: exit=0
STDOUT:
PASS: no blocking issues.
Report:     D:\roles\qa_scratch\phase0_b2\q8\out\d_counts_bom\audit_report.md
Audit:      D:\roles\qa_scratch\phase0_b2\q8\out\d_counts_bom\audit.json
Clean file: D:\roles\qa_scratch\phase0_b2\q8\out\d_counts_bom\metadata_clean.tsv
Dictionary: D:\roles\qa_scratch\phase0_b2\q8\out\d_counts_bom\data_dictionary.md
VERDICT: PASS | summary: {'checks_total': 39, 'checks_performed': 33, 'checks_passed': 31, 'issues_total': 6, 'blocking': 0, 'warnings': 0, 'reviews': 2, 'info': 4, 'not_performed': 6, 'errors': 0}
NON-PASS ISSUES:
  DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  DATA-GENEID-001 GENE_ID_VERSION severity=REVIEW legacy=info | 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
first bytes metadata: b'sample_id\tcondition\tbiological_replicate'
first bytes counts:   b'\xef\xbb\xbfgene_id\tD1_control\tD1_treated\tD2_control\tD2_treated\tD3_co'
==============================================================================
CASE e_metadata_latin1: exit=2
STDOUT:
ERROR: The validator could not complete: 'utf-8' codec can't decode byte 0xe9 in position 4: unexpected end of data
Report: D:\roles\qa_scratch\phase0_b2\q8\out\e_metadata_latin1\audit_report.md
Audit:  D:\roles\qa_scratch\phase0_b2\q8\out\e_metadata_latin1\audit.json
VERDICT: ERROR | summary: {'checks_total': 3, 'checks_performed': 1, 'checks_passed': 0, 'issues_total': 1, 'blocking': 1, 'warnings': 0, 'reviews': 0, 'info': 0, 'not_performed': 2, 'errors': 0}
NON-PASS ISSUES:
  A2-020 CHECK_ERROR severity=BLOCK legacy=blocking | The validator could not complete: UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 4: unexpected end of data
first bytes metadata: b'sample_id\tcondition\tbiological_replicate'
first bytes counts:   b'gene_id\tD1_control\tD1_treated\tD2_control\tD2_treated\tD3_contr'
==============================================================================
CASE e_counts_latin1: exit=2
STDOUT:
ERROR: The validator could not complete: 'utf-8' codec can't decode byte 0xe9 in position 15: unexpected end of data
Report: D:\roles\qa_scratch\phase0_b2\q8\out\e_counts_latin1\audit_report.md
Audit:  D:\roles\qa_scratch\phase0_b2\q8\out\e_counts_latin1\audit.json
VERDICT: ERROR | summary: {'checks_total': 3, 'checks_performed': 1, 'checks_passed': 0, 'issues_total': 1, 'blocking': 1, 'warnings': 0, 'reviews': 0, 'info': 0, 'not_performed': 2, 'errors': 0}
NON-PASS ISSUES:
  A2-020 CHECK_ERROR severity=BLOCK legacy=blocking | The validator could not complete: UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 15: unexpected end of data
first bytes metadata: b'sample_id\tcondition\tbiological_replicate'
first bytes counts:   b'gene_id\tD1_control\tD1_treated\tD2_control\tD2_treated\tD3_contr'
EXIT=0
```
Normal baseline command/output (workdir `D:\roles\agent2-metadata-validator`):
```
python -m agent2 --metadata D:\roles\agent2-metadata-validator\data\example_clean\metadata.tsv --counts D:\roles\agent2-metadata-validator\data\example_clean\counts.tsv --config D:\roles\agent2-metadata-validator\data\example_config.yaml --out D:\roles\qa_scratch\phase0_b2\q8\out\normal_baseline; "EXIT=$LASTEXITCODE"
```
```
PASS: no blocking issues.
Report:     D:\roles\qa_scratch\phase0_b2\q8\out\normal_baseline\audit_report.md
Audit:      D:\roles\qa_scratch\phase0_b2\q8\out\normal_baseline\audit.json
Clean file: D:\roles\qa_scratch\phase0_b2\q8\out\normal_baseline\metadata_clean.tsv
Dictionary: D:\roles\qa_scratch\phase0_b2\q8\out\normal_baseline\data_dictionary.md
EXIT=0
```

Label: OBSERVED.

---

## Q9. Config precedence when YAML and CLI options both set a value. Are unknown YAML keys rejected or ignored? Duplicate YAML keys? Scratch tests: unknown key, duplicate design variable, design variable not in metadata, outlier_mad 0 and -1.

Answer:
- **Precedence: CLI wins over YAML, per key, with whole-value replacement.** `resolve_config` (`agent2\config.py:161-283`) reads the YAML mapping (`config.py:177-179`) and selects each key as `CLI if CLI is not None else file_values.get(...)`: `analysis_type` (`181-185`), `input_data_type` (`186-190`), `design_variables` (`191-195`), `pairing_variable` (`196-200`), `design_type` (`201-205`), `processing_description` (`206-210`), `outlier_mad` (`211-215`). There is no merging of list values: one or more `--design-variable` flags (`argparse action="append"`, `cli.py:1043-1049`) replace the entire YAML `design_variables` list. `outlier_mad` defaults to 3.0 when neither source sets it (`config.py:211-215`). Observed in `precedence_cli_over_yaml`: YAML set `deseq2` / `raw_counts` / `[condition, batch]` / pairing `batch` / `outlier_mad 5.0`; CLI flags `--analysis-type limma_processed --input-data-type tpm --design-variable condition --pairing-variable subject_id --processing-description "CLI override description" --outlier-mad 2.5` produced audit config `{"analysis_type": "limma_processed", "input_data_type": "tpm", "design_variables": ["condition"], "design_type": "paired", "pairing_variable": "subject_id", "processing_description": "CLI override description", "outlier_mad": 2.5}` (report: "Design variables: condition", "Outlier threshold: 2.5 MADs"); the YAML-only control run kept YAML values (pairing `batch`, outlier 5.0, design variables condition, batch).
- **Unknown YAML keys: ignored silently.** `_read_yaml` (`config.py:67-81`) only requires a mapping; `resolve_config` reads only the known keys (`config.py:181-215`). No validation, error, warning or finding for unknown keys. Observed: config with `unknown_key: hello` and `another_unknown: [1, 2]` -> exit 0, verdict PASS, audit config contains only the known keys (unknown keys absent), same 2 REVIEW findings as baseline.
- **Duplicate YAML keys: accepted silently; last value wins** (PyYAML 6.0.4 `yaml.safe_load`, `config.py:69`). Observed:
  - `design_variables` present twice (`[condition]` then `[condition, batch]`): audit config `["condition", "batch"]`, exit 0, verdict PASS.
  - `analysis_type` present twice (`limma_processed` then `deseq2`): audit config `deseq2`, exit 0, verdict PASS.
- **Duplicate design variable entries: accepted silently and preserved as duplicates (no dedup, no warning).**
  - YAML list `["condition", "batch", "condition"]`: exit 0, verdict PASS, audit config `design_variables: ["condition", "batch", "condition"]`; report line `- Design variables: condition, batch, condition`.
  - CLI `--design-variable condition --design-variable batch --design-variable condition`: exit 0, verdict PASS, audit config `["condition", "batch", "condition"]`.
  - Code: `_normalize_design_variables` strips each item and appends without dedup (`config.py:84-98`); `validate_config` has no uniqueness check (`config.py:101-158`); `check_required_columns` appends a design variable only if `not in required` (`checks.py:399-404`) so duplicates do not cause duplicate missing-column messages.
- **Design variable not in metadata:** YAML `design_variables: [condition, genotype]` -> exit **1**, verdict **FAIL**; single blocking issue `A2-002` / `MISSING_COLUMNS` severity **BLOCK** legacy blocking: **"Required column(s) missing: genotype."** (plus baseline-review findings `DATA-INPUT-001` REVIEW and `DATA-GENEID-001` REVIEW). Code: design variables appended to required list (`checks.py:402-404`), missing list produced and blocking issue added (`checks.py:409-418`).
- **`outlier_mad` of 0 and -1:** rejected by `validate_config` (`config.py:152-158`: rejects bool/non-number, then `<= 0` raises `ConfigError("outlier_mad must be greater than zero.")`, `config.py:156-157`). For YAML `outlier_mad: 0`, YAML `outlier_mad: -1`, and CLI `--outlier-mad 0`, all three gave: exit **2**, verdict **ERROR**, stdout line **`ERROR: Invalid analysis configuration: outlier_mad must be greater than zero.`**, audit issue `A2-020` / `CHECK_ERROR` severity **BLOCK** legacy blocking message **`Invalid analysis configuration: ConfigError: outlier_mad must be greater than zero.`**, audit `config: null`, no `metadata_clean.tsv`. Path: `ConfigError` caught in `run()` (`cli.py:255-263`) -> `_write_error` (`cli.py:142-193`), which writes audit/report with explicit verdict `"ERROR"` (`cli.py:182`) and returns 2 (`cli.py:193`).

Evidence:
Code: `agent2\config.py:67-81` (`_read_yaml`), `84-98` (`_normalize_design_variables`), `101-158` (`validate_config`, outlier_mad 152-158), `161-283` (`resolve_config`, merge 177-215, strips 256-281); `agent2\cli.py:142-193`, `255-263`, `1043-1049`; `agent2\checks.py:395-418`.
Commands (workdir `D:\roles\agent2-metadata-validator`):
```
python D:\roles\qa_scratch\phase0_b2\q9\run_q9.py 2>&1; "EXIT=$LASTEXITCODE"
```
Raw output:
```
==============================================================================
CASE unknown_key: exit=0 cli_extra=[]
STDOUT: PASS: no blocking issues. || Report:     D:\roles\qa_scratch\phase0_b2\q9\out\unknown_key\audit_report.md || Audit:      D:\roles\qa_scratch\phase0_b2\q9\out\unknown_key\audit.json || Clean file: D:\roles\qa_scratch\phase0_b2\q9\out\unknown_key\metadata_clean.tsv || Dictionary: D:\roles\qa_scratch\phase0_b2\q9\out\unknown_key\data_dictionary.md
VERDICT: PASS | config: {"analysis_type": "deseq2", "input_data_type": "raw_counts", "design_variables": ["condition", "batch"], "design_type": "paired", "pairing_variable": "subject_id", "processing_description": null, "outlier_mad": 3.0} | summary: {'checks_total': 39, 'checks_performed': 33, 'checks_passed': 31, 'issues_total': 6, 'blocking': 0, 'warnings': 0, 'reviews': 2, 'info': 4, 'not_performed': 6, 'errors': 0}
  ISSUE DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  ISSUE DATA-GENEID-001 GENE_ID_VERSION severity=REVIEW legacy=info | 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
==============================================================================
CASE duplicate_design_variable_yaml_list: exit=0 cli_extra=[]
STDOUT: PASS: no blocking issues. || Report:     D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_design_variable_yaml_list\audit_report.md || Audit:      D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_design_variable_yaml_list\audit.json || Clean file: D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_design_variable_yaml_list\metadata_clean.tsv || Dictionary: D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_design_variable_yaml_list\data_dictionary.md
VERDICT: PASS | config: {"analysis_type": "deseq2", "input_data_type": "raw_counts", "design_variables": ["condition", "batch", "condition"], "design_type": "paired", "pairing_variable": "subject_id", "processing_description": null, "outlier_mad": 3.0} | summary: {'checks_total': 39, 'checks_performed': 33, 'checks_passed': 31, 'issues_total': 6, 'blocking': 0, 'warnings': 0, 'reviews': 2, 'info': 4, 'not_performed': 6, 'errors': 0}
  ISSUE DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  ISSUE DATA-GENEID-001 GENE_ID_VERSION severity=REVIEW legacy=info | 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
==============================================================================
CASE duplicate_yaml_key: exit=0 cli_extra=[]
STDOUT: PASS: no blocking issues. || Report:     D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_yaml_key\audit_report.md || Audit:      D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_yaml_key\audit.json || Clean file: D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_yaml_key\metadata_clean.tsv || Dictionary: D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_yaml_key\data_dictionary.md
VERDICT: PASS | config: {"analysis_type": "deseq2", "input_data_type": "raw_counts", "design_variables": ["condition", "batch"], "design_type": "paired", "pairing_variable": "subject_id", "processing_description": null, "outlier_mad": 3.0} | summary: {'checks_total': 39, 'checks_performed': 33, 'checks_passed': 31, 'issues_total': 6, 'blocking': 0, 'warnings': 0, 'reviews': 2, 'info': 4, 'not_performed': 6, 'errors': 0}
  ISSUE DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  ISSUE DATA-GENEID-001 GENE_ID_VERSION severity=REVIEW legacy=info | 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
==============================================================================
CASE duplicate_design_variable_cli: exit=0 cli_extra=['--design-variable', 'condition', '--design-variable', 'batch', '--design-variable', 'condition']
STDOUT: PASS: no blocking issues. || Report:     D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_design_variable_cli\audit_report.md || Audit:      D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_design_variable_cli\audit.json || Clean file: D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_design_variable_cli\metadata_clean.tsv || Dictionary: D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_design_variable_cli\data_dictionary.md
VERDICT: PASS | config: {"analysis_type": "deseq2", "input_data_type": "raw_counts", "design_variables": ["condition", "batch", "condition"], "design_type": "paired", "pairing_variable": "subject_id", "processing_description": null, "outlier_mad": 3.0} | summary: {'checks_total': 39, 'checks_performed': 33, 'checks_passed': 31, 'issues_total': 6, 'blocking': 0, 'warnings': 0, 'reviews': 2, 'info': 4, 'not_performed': 6, 'errors': 0}
  ISSUE DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  ISSUE DATA-GENEID-001 GENE_ID_VERSION severity=REVIEW legacy=info | 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
==============================================================================
CASE design_variable_not_in_metadata: exit=1 cli_extra=[]
STDOUT: FAIL: 1 blocking issue(s). || Report: D:\roles\qa_scratch\phase0_b2\q9\out\design_variable_not_in_metadata\audit_report.md || Audit:  D:\roles\qa_scratch\phase0_b2\q9\out\design_variable_not_in_metadata\audit.json || Dictionary: D:\roles\qa_scratch\phase0_b2\q9\out\design_variable_not_in_metadata\data_dictionary.md
VERDICT: FAIL | config: {"analysis_type": "deseq2", "input_data_type": "raw_counts", "design_variables": ["condition", "genotype"], "design_type": "paired", "pairing_variable": "subject_id", "processing_description": null, "outlier_mad": 3.0} | summary: {'checks_total': 39, 'checks_performed': 33, 'checks_passed': 30, 'issues_total': 7, 'blocking': 1, 'warnings': 0, 'reviews': 2, 'info': 4, 'not_performed': 6, 'errors': 0}
  ISSUE A2-002 MISSING_COLUMNS severity=BLOCK legacy=blocking | Required column(s) missing: genotype.
  ISSUE DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  ISSUE DATA-GENEID-001 GENE_ID_VERSION severity=REVIEW legacy=info | 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
==============================================================================
CASE outlier_mad_zero_yaml: exit=2 cli_extra=[]
STDOUT: ERROR: Invalid analysis configuration: outlier_mad must be greater than zero. || Report: D:\roles\qa_scratch\phase0_b2\q9\out\outlier_mad_zero_yaml\audit_report.md || Audit:  D:\roles\qa_scratch\phase0_b2\q9\out\outlier_mad_zero_yaml\audit.json
VERDICT: ERROR | config: null | summary: {'checks_total': 3, 'checks_performed': 1, 'checks_passed': 0, 'issues_total': 1, 'blocking': 1, 'warnings': 0, 'reviews': 0, 'info': 0, 'not_performed': 2, 'errors': 0}
  ISSUE A2-020 CHECK_ERROR severity=BLOCK legacy=blocking | Invalid analysis configuration: ConfigError: outlier_mad must be greater than zero.
==============================================================================
CASE outlier_mad_minus1_yaml: exit=2 cli_extra=[]
STDOUT: ERROR: Invalid analysis configuration: outlier_mad must be greater than zero. || Report: D:\roles\qa_scratch\phase0_b2\q9\out\outlier_mad_minus1_yaml\audit_report.md || Audit:  D:\roles\qa_scratch\phase0_b2\q9\out\outlier_mad_minus1_yaml\audit.json
VERDICT: ERROR | config: null | summary: {'checks_total': 3, 'checks_performed': 1, 'checks_passed': 0, 'issues_total': 1, 'blocking': 1, 'warnings': 0, 'reviews': 0, 'info': 0, 'not_performed': 2, 'errors': 0}
  ISSUE A2-020 CHECK_ERROR severity=BLOCK legacy=blocking | Invalid analysis configuration: ConfigError: outlier_mad must be greater than zero.
==============================================================================
CASE outlier_mad_zero_cli: exit=2 cli_extra=['--outlier-mad', '0']
STDOUT: ERROR: Invalid analysis configuration: outlier_mad must be greater than zero. || Report: D:\roles\qa_scratch\phase0_b2\q9\out\outlier_mad_zero_cli\audit_report.md || Audit:  D:\roles\qa_scratch\phase0_b2\q9\out\outlier_mad_zero_cli\audit.json
VERDICT: ERROR | config: null | summary: {'checks_total': 3, 'checks_performed': 1, 'checks_passed': 0, 'issues_total': 1, 'blocking': 1, 'warnings': 0, 'reviews': 0, 'info': 0, 'not_performed': 2, 'errors': 0}
  ISSUE A2-020 CHECK_ERROR severity=BLOCK legacy=blocking | Invalid analysis configuration: ConfigError: outlier_mad must be greater than zero.
==============================================================================
CASE precedence_cli_over_yaml: exit=0 cli_extra=['--analysis-type', 'limma_processed', '--input-data-type', 'tpm', '--design-variable', 'condition', '--pairing-variable', 'subject_id', '--processing-description', 'CLI override description', '--outlier-mad', '2.5']
STDOUT: PASS: no blocking issues. || Report:     D:\roles\qa_scratch\phase0_b2\q9\out\precedence_cli_over_yaml\audit_report.md || Audit:      D:\roles\qa_scratch\phase0_b2\q9\out\precedence_cli_over_yaml\audit.json || Clean file: D:\roles\qa_scratch\phase0_b2\q9\out\precedence_cli_over_yaml\metadata_clean.tsv || Dictionary: D:\roles\qa_scratch\phase0_b2\q9\out\precedence_cli_over_yaml\data_dictionary.md
VERDICT: PASS | config: {"analysis_type": "limma_processed", "input_data_type": "tpm", "design_variables": ["condition"], "design_type": "paired", "pairing_variable": "subject_id", "processing_description": "CLI override description", "outlier_mad": 2.5} | summary: {'checks_total': 39, 'checks_performed': 32, 'checks_passed': 29, 'issues_total': 7, 'blocking': 0, 'warnings': 0, 'reviews': 3, 'info': 4, 'not_performed': 7, 'errors': 0}
  ISSUE PROCESSING-001 PROCESSING-001 severity=REVIEW legacy=info | Processing description provided: CLI override description
  ISSUE DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info | input_data_type is tpm with limma_processed; confirm the pre-processing and scale before modeling.
  ISSUE DATA-GENEID-001 GENE_ID_VERSION severity=REVIEW legacy=info | 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
==============================================================================
CASE yaml_only_control: exit=0 cli_extra=[]
STDOUT: PASS: no blocking issues. || Report:     D:\roles\qa_scratch\phase0_b2\q9\out\yaml_only_control\audit_report.md || Audit:      D:\roles\qa_scratch\phase0_b2\q9\out\yaml_only_control\audit.json || Clean file: D:\roles\qa_scratch\phase0_b2\q9\out\yaml_only_control\metadata_clean.tsv || Dictionary: D:\roles\qa_scratch\phase0_b2\q9\out\yaml_only_control\data_dictionary.md
VERDICT: PASS | config: {"analysis_type": "deseq2", "input_data_type": "raw_counts", "design_variables": ["condition", "batch"], "design_type": "paired", "pairing_variable": "batch", "processing_description": null, "outlier_mad": 5.0} | summary: {'checks_total': 39, 'checks_performed': 33, 'checks_passed': 29, 'issues_total': 7, 'blocking': 0, 'warnings': 3, 'reviews': 2, 'info': 2, 'not_performed': 6, 'errors': 0}
  ISSUE DESIGN-REP-002 DESIGN-REP-002 severity=WARNING legacy=warning | Condition 'control' has 2 independent units based on complete pairs in 'batch'; power is low.
  ISSUE DESIGN-REP-002 DESIGN-REP-002 severity=WARNING legacy=warning | Condition 'treated' has 2 independent units based on complete pairs in 'batch'; power is low.
  ISSUE DESIGN-PAIR-001 DESIGN-PAIR-001 severity=WARNING legacy=warning | 2 complete pairs found for design_type 'paired'; power is low.
  ISSUE DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  ISSUE DATA-GENEID-001 GENE_ID_VERSION severity=REVIEW legacy=info | 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
==============================================================================
CASE duplicate_yaml_key_scalar: exit=0 cli_extra=[]
STDOUT: PASS: no blocking issues. || Report:     D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_yaml_key_scalar\audit_report.md || Audit:      D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_yaml_key_scalar\audit.json || Clean file: D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_yaml_key_scalar\metadata_clean.tsv || Dictionary: D:\roles\qa_scratch\phase0_b2\q9\out\duplicate_yaml_key_scalar\data_dictionary.md
VERDICT: PASS | config: {"analysis_type": "deseq2", "input_data_type": "raw_counts", "design_variables": ["condition"], "design_type": "paired", "pairing_variable": "subject_id", "processing_description": null, "outlier_mad": 3.0} | summary: {'checks_total': 39, 'checks_performed': 33, 'checks_passed': 31, 'issues_total': 6, 'blocking': 0, 'warnings': 0, 'reviews': 2, 'info': 4, 'not_performed': 6, 'errors': 0}
  ISSUE DATA-INPUT-001 DATA-INPUT-001 severity=REVIEW legacy=info | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.
  ISSUE DATA-GENEID-001 GENE_ID_VERSION severity=REVIEW legacy=info | 6 versioned and 0 unversioned Ensembl-style gene_id value(s); first 5: ['ENSG00000141510.12', 'ENSG00000146648.18', 'ENSG00000136997.15', 'ENSG00000012048.20', 'ENSG00000075624.14']. Version suffixes must match the annotation used later, or be stripped consistently.
EXIT=0
```
Report excerpts (from `audit_report.md` of three cases):
```
--- duplicate_design_variable_yaml_list
  - Verdict: **PASS**
  - Analysis type: deseq2
  - Input data type: raw_counts
  - Design variables: condition, batch, condition
  - Pairing variable: subject_id
  - Processing description: none
  - Outlier threshold: 3 MADs (proposed default: 3.0). Override with `outlier_mad`.
--- precedence_cli_over_yaml
  - Verdict: **PASS**
  - Analysis type: limma_processed
  - Input data type: tpm
  - Design variables: condition
  - Pairing variable: subject_id
  - Processing description: CLI override description
  - Outlier threshold: 2.5 MADs (proposed default: 3.0). Override with `outlier_mad`.
--- yaml_only_control
  - Verdict: **PASS**
  - Analysis type: deseq2
  - Input data type: raw_counts
  - Design variables: condition, batch
  - Pairing variable: batch
  - Processing description: none
  - Outlier threshold: 5 MADs (proposed default: 3.0). Override with `outlier_mad`.
```

Label: OBSERVED.

---

## Q10. List every rule in rules.py, where its severity is set (the registry default or an override at the call site in checks.py), and any rule that is defined but never emitted. Table: rule_id, registry default, severity actually emitted (with file:line), emitted or never.

Answer:
- Canonicalization: `AuditResult.add` maps legacy `"blocking"`->`BLOCK`, `"warning"`->`WARNING`, `"info"`->`REVIEW` (`agent2\rules.py:18-22`, `agent2\checks.py:222`), except codes in `INFORMATIONAL_PASS_CODES = {"BATCH_DESIGN", "SUMMARY", "DESIGN-REP-003"}` forced to canonical `PASS` (`rules.py:24-25`, `checks.py:223-224`). The "actually emitted" column below is the canonical severity produced after that mapping.
- Complete table of the 40 rules registered in `RULES` (`agent2\rules.py:59-410`; registry default line numbers are given in the second column):

| rule_id | registry default (rules.py line) | severity actually emitted (file:line) | emitted or never |
|---|---|---|---|
| A2-001 | BLOCK (rules.py:84) | BLOCK: `checks.py:387-392` (`"blocking"`, DUPLICATE_COLUMNS) | emitted |
| A2-002 | BLOCK (rules.py:92) | BLOCK: `checks.py:411-417` (`"blocking"`, MISSING_COLUMNS) | emitted |
| A2-003 | BLOCK (rules.py:100) | BLOCK: `checks.py:500-505` (`"blocking"`, INVALID_ROW) | emitted |
| A2-004 | BLOCK (rules.py:108) | BLOCK: `checks.py:529-534` (`"blocking"`, DUPLICATE_SAMPLE_ID) | emitted |
| A2-005 | BLOCK (rules.py:116) | override at call site: BLOCK if column in `BLOCKING_WHITESPACE_FIELDS` else WARNING (`checks.py:543-549`, `severity` chosen line 543) | emitted (BLOCK or WARNING) |
| A2-007 | BLOCK (rules.py:124) | BLOCK: `checks.py:641-646` (`"blocking"`, NEAR_DUPLICATE_LEVELS) | emitted |
| A2-008 | WARNING (rules.py:132) | WARNING: `checks.py:662-667` (RECOMMENDED_MISSING), `checks.py:672-677` (RECOMMENDED_EMPTY), both `"warning"` | emitted |
| A2-009 | WARNING (rules.py:140) | WARNING: `checks.py:686-691` (`"warning"`, ORGANISM_SUPPORT) | emitted |
| A2-010 | WARNING (rules.py:148) | WARNING: `checks.py:700-705`, `checks.py:708-713` (`"warning"`, STRANDEDNESS_UNKNOWN) | emitted |
| A2-011 | BLOCK (rules.py:158) | override at call sites: BLOCK `checks.py:830-836` (`"blocking"`, CONDITION_LEVELS), BLOCK `checks.py:847-852` (`"blocking"`, GROUP_SIZE), REVIEW `checks.py:838-843` (`"info"`, CONDITION_LEVELS >2 levels), WARNING `checks.py:854-859` (`"warning"`, GROUP_SIZE smallest<3) | emitted (BLOCK, REVIEW or WARNING) |
| A2-012 | BLOCK (rules.py:166) | BLOCK: `checks.py:872-877` (`"blocking"`, REPLICATES) | emitted |
| A2-013 | BLOCK (rules.py:174) | override at call sites: BLOCK `checks.py:1242-1247` (`"blocking"`, BATCH_CONFOUNDING), WARNING `checks.py:1249-1254` (`"warning"`, BATCH_CONFOUNDING), PASS forced for BATCH_DESIGN `checks.py:1256-1261` (`"info"` -> forced PASS by rules.py:25/checks.py:223-224) | emitted (BLOCK, WARNING or PASS) |
| A2-014 | BLOCK (rules.py:184) | BLOCK: `checks.py:1279-1284` (`"blocking"`, GENE_COLUMN) | emitted |
| A2-015 | BLOCK (rules.py:192) | BLOCK: `checks.py:1314-1324` (`"blocking"`, TRANSPOSED_MATRIX) | emitted |
| A2-016 | BLOCK (rules.py:200) | BLOCK: `checks.py:1373-1379`, `checks.py:1382-1387` (both `"blocking"` via `_report_mismatches`, codes SAMPLE_MISSING_IN_MATRIX / SAMPLE_MISSING_IN_METADATA) | emitted |
| A2-017 | BLOCK (rules.py:208) | BLOCK: `checks.py:1431-1437` (MATRIX_EMPTY), `checks.py:1468-1473` (NON_NUMERIC_COUNTS), `checks.py:1475-1480` (NON_FINITE_COUNTS), all `"blocking"` | emitted |
| A2-018 | BLOCK (rules.py:216) | BLOCK: `checks.py:1923-1928` (`"blocking"`, DUPLICATE_GENE_ID) | emitted |
| A2-019 | PASS (rules.py:226) | PASS forced for SUMMARY from legacy `"info"`: `checks.py:1939-1944`, `checks.py:1947-1952` (rules.py:25, checks.py:223-224) | emitted |
| A2-020 | BLOCK (rules.py:234) | BLOCK as issue CHECK_ERROR on error paths: `checks.py:344-352` (`self.add("blocking", "CHECK_ERROR", ...)`; CODE_TO_RULE["CHECK_ERROR"]="A2-020" at rules.py:438) and `cli.py:151-156`; normal runs emit no issue, only check record PASS at `cli.py:961-966` | emitted as issue only on error paths; check record every run |
| META-INPUT-001 | REVIEW (rules.py:244) | override at call sites: BLOCK `checks.py:438-451` (`"blocking"` when `input_data_type == "fastq"`), REVIEW `checks.py:453-469` (`"info"` otherwise) | emitted (BLOCK or REVIEW) |
| META-NA-001 | BLOCK (rules.py:252) | override at call sites: severity variable `"blocking"` if column in critical fields else `"info"` (`checks.py:556-558`, `577-593`) -> BLOCK or REVIEW; plus REVIEW `checks.py:604-622` (`"info"`, condition-concentrated missingness) | emitted (BLOCK or REVIEW) |
| META-SEX-001 | WARNING (rules.py:260) | WARNING: `checks.py:805-817` (`"warning"`, SUBJECT_SEX_CONFLICT, add starts line 805) | emitted |
| DATA-INPUT-001 | BLOCK (rules.py:268) | override at call sites: BLOCK `checks.py:1740-1755` (`"blocking"`, limma_processed with count-like type), BLOCK `checks.py:1802-1817` (`"blocking"`, processed type with deseq2/edger/limma_voom); REVIEW `checks.py:1762-1777` (`"info"`, raw_counts all integers), REVIEW `checks.py:1781-1797` (`"info"`, estimated_counts with deseq2), REVIEW `checks.py:1819-1834` (`"info"`, processed type with limma_processed) | emitted (BLOCK or REVIEW) |
| DATA-INT-001 | BLOCK (rules.py:276) | BLOCK: `checks.py:1498-1507` (`"blocking"`, NON_INTEGER_COUNTS) | emitted |
| DATA-GENEID-001 | WARNING (rules.py:284) | override at call sites: WARNING `checks.py:1882-1895` (`"warning"`, GENE_ID_VERSION mixed), REVIEW `checks.py:1897-1912` (`"info"`, GENE_ID_VERSION all versioned) | emitted (WARNING or REVIEW) |
| DATA-RAW-001 | BLOCK (rules.py:292) | BLOCK: `checks.py:1524-1533` (`"blocking"`, NEGATIVE_COUNTS) | emitted |
| DATA-LIBSIZE-001 | BLOCK (rules.py:300) | BLOCK: `checks.py:1549-1558` (`"blocking"`, LIBRARY_SIZE) | emitted |
| DATA-SIZEFACTOR-001 | WARNING (rules.py:308) | WARNING: `checks.py:1572-1584` (`"warning"`, SIZE_FACTOR_ESTIMABILITY) | emitted |
| DATA-TMM-001 | WARNING (rules.py:316) | no emission anywhere; check name `tmm_normalization` does not exist in code; CODE_TO_RULE code TMM_NORMALIZATION (rules.py:449) never passed to `add`; only NOT_PERFORMED check record at `cli.py:924-941` | **never emitted** (NOT_PERFORMED record only) |
| DATA-DIST-001 | REVIEW (rules.py:324) | REVIEW: `checks.py:1648-1667` (`"info"`, adds at 1648) | emitted |
| DATA-MISS-001 | REVIEW (rules.py:332) | REVIEW: `checks.py:1609-1625` (`"info"`, MISSING_EXPRESSION, adds at 1609) | emitted |
| PROCESSING-001 | BLOCK (rules.py:340) | override at call sites: BLOCK `checks.py:1679-1695` (`"blocking"`, description missing), REVIEW `checks.py:1696-1708` (`"info"`, description provided) | emitted (BLOCK or REVIEW) |
| DESIGN-PAIR-001 | BLOCK (rules.py:348) | override at call sites: REVIEW `checks.py:1166-1184` (`"info"`, incomplete subjects), BLOCK `checks.py:1187-1202` (`"blocking"`, `n_complete <= 1`), WARNING `checks.py:1204-1215` (`"warning"`, `n_complete == 2`); add calls start 1166, 1187, 1204 | emitted (BLOCK, WARNING or REVIEW) |
| DESIGN-PAIR-002 | REVIEW (rules.py:356) | REVIEW: `checks.py:1123-1142` (`"info"`, adds at 1123) | emitted |
| DESIGN-REP-001 | BLOCK (rules.py:364) | BLOCK: `checks.py:961-976` (`"blocking"`, adds at 961) | emitted |
| DESIGN-REP-002 | WARNING (rules.py:372) | WARNING: `checks.py:978-990` (`"warning"`, adds at 978) | emitted |
| DESIGN-REP-003 | PASS (rules.py:380) | PASS forced for DESIGN-REP-003 from legacy `"info"`: `checks.py:992-1004` (`"info"` -> forced PASS by rules.py:25/checks.py:223-224) | emitted |
| DESIGN-REP-004 | WARNING (rules.py:388) | WARNING: `checks.py:1098-1114` (`"warning"`, adds at 1098) | emitted |
| A2-021 | REVIEW (rules.py:398) | no emission anywhere; no entry in CODE_TO_RULE; check name `fastq_inventory` does not exist; only NOT_PERFORMED check record at `cli.py:287-294` and `cli.py:163-167` | **never emitted** (NOT_PERFORMED record only) |
| A2-022 | REVIEW (rules.py:406) | no emission anywhere; no entry in CODE_TO_RULE; check name `repository_lookup` does not exist; only NOT_PERFORMED check record at `cli.py:295-302` and `cli.py:168-172` | **never emitted** (NOT_PERFORMED record only) |

- Summary: **defined but never emitted as an issue: DATA-TMM-001, A2-021, A2-022** (all three appear only as NOT_PERFORMED check records). A2-020 is emitted as a blocking CHECK_ERROR issue only on error paths; every normal run records it as a PASS check record (`cli.py:961-966`).
- Note: `CODE_TO_RULE` maps `"DATA-GENEID-001"` (`rules.py:444`) and `"GENE_ID_VERSION"` (`rules.py:445`) to rule DATA-GENEID-001, but `check_gene_id_versions` only ever passes `"GENE_ID_VERSION"` (`checks.py:1882-1912`); the code string `"DATA-GENEID-001"` itself is unused. All other CODE_TO_RULE codes map to emitted rules except `TMM_NORMALIZATION` (above).
- Note: there is no rule ID `A2-006` in `RULES` (numbering jumps from A2-005 to A2-007, `rules.py:113-128`).

Evidence: `agent2\rules.py:15-25` (severity vocabulary, legacy mapping, INFORMATIONAL_PASS_CODES), `rules.py:59-410` (registry definitions and default severities, line numbers listed per row above), `rules.py:413-459` (CODE_TO_RULE); `agent2\checks.py:209-242` (`add` canonicalization 222-224), `244-297` (`record_check`), `316-352` (`check_error` adds blocking CHECK_ERROR), all `result.add` call sites lines listed in table (enumerated by script over `agent2\checks.py` and `agent2\cli.py`); `agent2\cli.py:151-156` (blocking CHECK_ERROR in `_write_error`), `163-173`, `287-302`, `924-941` (NOT_PERFORMED for A2-021/A2-022/DATA-TMM-001), `961-966` (A2-020 PASS check record).
Enumerating command (workdir `D:\roles\agent2-metadata-validator`):
```
python -c "
import sys
sys.path.insert(0, r'D:\roles\agent2-metadata-validator')
from agent2.rules import RULES, CODE_TO_RULE
from collections import defaultdict
code_to_rules=defaultdict(list)
for c,r in CODE_TO_RULE.items(): code_to_rules[r].append(c)
for rid, rule in RULES.items():
    print(rid, '|', rule.default_severity, '|', rule.check, '|', ','.join(code_to_rules.get(rid, [])) or 'NO CODE')
"
```
Raw output:
```
A2-001 | BLOCK | check_raw_header_duplicates | DUPLICATE_COLUMNS
A2-002 | BLOCK | check_required_columns | MISSING_COLUMNS
A2-003 | BLOCK | check_rows | INVALID_ROW
A2-004 | BLOCK | check_duplicate_sample_ids | DUPLICATE_SAMPLE_ID
A2-005 | BLOCK | check_whitespace | WHITESPACE
A2-007 | BLOCK | check_near_duplicate_levels | NEAR_DUPLICATE_LEVELS
A2-008 | WARNING | check_recommended | RECOMMENDED_MISSING,RECOMMENDED_EMPTY
A2-009 | WARNING | check_organism | ORGANISM_SUPPORT
A2-010 | WARNING | check_strandedness | STRANDEDNESS_UNKNOWN
A2-011 | BLOCK | check_condition | CONDITION_LEVELS,GROUP_SIZE
A2-012 | BLOCK | check_replicates | REPLICATES
A2-013 | BLOCK | check_batch | BATCH_CONFOUNDING,BATCH_DESIGN
A2-014 | BLOCK | check_gene_column | GENE_COLUMN
A2-015 | BLOCK | check_transposed_matrix | TRANSPOSED_MATRIX
A2-016 | BLOCK | check_id_matching | SAMPLE_MISSING_IN_MATRIX,SAMPLE_MISSING_IN_METADATA
A2-017 | BLOCK | check_counts_values | MATRIX_EMPTY,NON_NUMERIC_COUNTS,NON_FINITE_COUNTS
A2-018 | BLOCK | check_duplicate_genes | DUPLICATE_GENE_ID
A2-019 | PASS | add_summary | SUMMARY
A2-020 | BLOCK | run | CHECK_ERROR
META-INPUT-001 | REVIEW | check_input_provenance | META-INPUT-001
META-NA-001 | BLOCK | check_placeholders | META-NA-001
META-SEX-001 | WARNING | check_subject_sex_consistency | SUBJECT_SEX_CONFLICT
DATA-INPUT-001 | BLOCK | check_data_input | DATA-INPUT-001
DATA-INT-001 | BLOCK | check_integer_counts | NON_INTEGER_COUNTS
DATA-GENEID-001 | WARNING | check_gene_id_versions | DATA-GENEID-001,GENE_ID_VERSION
DATA-RAW-001 | BLOCK | check_raw_counts | NEGATIVE_COUNTS
DATA-LIBSIZE-001 | BLOCK | check_library_sizes | LIBRARY_SIZE
DATA-SIZEFACTOR-001 | WARNING | check_size_factors | SIZE_FACTOR_ESTIMABILITY
DATA-TMM-001 | WARNING | tmm_normalization | TMM_NORMALIZATION
DATA-DIST-001 | REVIEW | check_processed_distribution | DATA-DIST-001
DATA-MISS-001 | REVIEW | check_missing_expression | MISSING_EXPRESSION
PROCESSING-001 | BLOCK | check_processing_description | PROCESSING-001
DESIGN-PAIR-001 | BLOCK | check_design_pairs | DESIGN-PAIR-001
DESIGN-PAIR-002 | REVIEW | check_pairing_declaration | DESIGN-PAIR-002
DESIGN-REP-001 | BLOCK | check_design_replicates | DESIGN-REP-001
DESIGN-REP-002 | WARNING | check_design_replicates | DESIGN-REP-002
DESIGN-REP-003 | PASS | check_design_replicates | DESIGN-REP-003
DESIGN-REP-004 | WARNING | check_design_subject_reuse | DESIGN-REP-004
A2-021 | REVIEW | fastq_inventory | NO CODE
A2-022 | REVIEW | repository_lookup | NO CODE
```
Call-site enumeration command and raw output:
```
python -c "
from pathlib import Path
for fname in ('checks.py','cli.py'):
    p=Path(r'D:\roles\agent2-metadata-validator\agent2')/fname
    lines=p.read_text(encoding='utf-8').splitlines()
    for i,l in enumerate(lines,1):
        if ('result.add(' in l) or ('self.add(' in l):
            snippet=' '.join(x.strip() for x in lines[i-1:i+2])
            print(f'{fname}:{i}: {snippet[:150]}')
"
```
```
checks.py:344: self.add( "blocking", "CHECK_ERROR",
checks.py:387: result.add( "blocking", "DUPLICATE_COLUMNS",
checks.py:411: result.add( "blocking", "MISSING_COLUMNS",
checks.py:438: result.add( "blocking", "META-INPUT-001",
checks.py:453: result.add( "info", "META-INPUT-001",
checks.py:500: result.add( "blocking", "INVALID_ROW",
checks.py:529: result.add( "blocking", "DUPLICATE_SAMPLE_ID",
checks.py:544: result.add( severity, "WHITESPACE",
checks.py:578: result.add( severity, "META-NA-001",
checks.py:604: result.add( "info", "META-NA-001",
checks.py:641: result.add( "blocking", "NEAR_DUPLICATE_LEVELS",
checks.py:662: result.add( "warning", "RECOMMENDED_MISSING",
checks.py:672: result.add( "warning", "RECOMMENDED_EMPTY",
checks.py:686: result.add( "warning", "ORGANISM_SUPPORT",
checks.py:700: result.add( "warning", "STRANDEDNESS_UNKNOWN",
checks.py:708: result.add( "warning", "STRANDEDNESS_UNKNOWN",
checks.py:805: result.add( "warning", "SUBJECT_SEX_CONFLICT",
checks.py:830: result.add( "blocking", "CONDITION_LEVELS",
checks.py:838: result.add( "info", "CONDITION_LEVELS",
checks.py:847: result.add( "blocking", "GROUP_SIZE",
checks.py:854: result.add( "warning", "GROUP_SIZE",
checks.py:872: result.add( "blocking", "REPLICATES",
checks.py:961: result.add( "blocking", "DESIGN-REP-001",
checks.py:978: result.add( "warning", "DESIGN-REP-002",
checks.py:992: result.add( "info", "DESIGN-REP-003",
checks.py:1098: result.add( "warning", "DESIGN-REP-004",
checks.py:1123: result.add( "info", "DESIGN-PAIR-002",
checks.py:1166: result.add( "info", "DESIGN-PAIR-001",
checks.py:1187: result.add( "blocking", "DESIGN-PAIR-001",
checks.py:1204: result.add( "warning", "DESIGN-PAIR-001",
checks.py:1242: result.add( "blocking", "BATCH_CONFOUNDING",
checks.py:1249: result.add( "warning", "BATCH_CONFOUNDING",
checks.py:1256: result.add( "info", "BATCH_DESIGN",
checks.py:1279: result.add( "blocking", "GENE_COLUMN",
checks.py:1314: result.add( "blocking", "TRANSPOSED_MATRIX",
checks.py:1373: result.add( "blocking", code,
checks.py:1382: result.add( "blocking", code,
checks.py:1431: result.add( "blocking", "MATRIX_EMPTY",
checks.py:1468: result.add( "blocking", "NON_NUMERIC_COUNTS",
checks.py:1475: result.add( "blocking", "NON_FINITE_COUNTS",
checks.py:1498: result.add( "blocking", "NON_INTEGER_COUNTS",
checks.py:1524: result.add( "blocking", "NEGATIVE_COUNTS",
checks.py:1549: result.add( "blocking", "LIBRARY_SIZE",
checks.py:1572: result.add( "warning", "SIZE_FACTOR_ESTIMABILITY",
checks.py:1609: result.add( "info", "MISSING_EXPRESSION",
checks.py:1648: result.add( "info", "DATA-DIST-001",
checks.py:1679: result.add( "blocking", "PROCESSING-001",
checks.py:1696: result.add( "info", "PROCESSING-001",
checks.py:1740: result.add( "blocking", "DATA-INPUT-001",
checks.py:1762: result.add( "info", "DATA-INPUT-001",
checks.py:1781: result.add( "info", "DATA-INPUT-001",
checks.py:1802: result.add( "blocking", "DATA-INPUT-001",
checks.py:1819: result.add( "info", "DATA-INPUT-001",
checks.py:1882: result.add( "warning", "GENE_ID_VERSION",
checks.py:1897: result.add( "info", "GENE_ID_VERSION",
checks.py:1923: result.add( "blocking", "DUPLICATE_GENE_ID",
checks.py:1939: result.add( "info", "SUMMARY",
checks.py:1947: result.add( "info", "SUMMARY",
cli.py:151: result.add( "blocking", "CHECK_ERROR",
```
Registry default line numbers command/output:
```
python D:\roles\qa_scratch\phase0_b2\rule_lines.py
```
```
A2-001 start 82 sev_line 84 sev BLOCK
A2-002 start 90 sev_line 92 sev BLOCK
A2-003 start 98 sev_line 100 sev BLOCK
A2-004 start 106 sev_line 108 sev BLOCK
A2-005 start 114 sev_line 116 sev BLOCK
A2-007 start 122 sev_line 124 sev BLOCK
A2-008 start 130 sev_line 132 sev WARNING
A2-009 start 138 sev_line 140 sev WARNING
A2-010 start 146 sev_line 148 sev WARNING
A2-011 start 156 sev_line 158 sev BLOCK
A2-012 start 164 sev_line 166 sev BLOCK
A2-013 start 172 sev_line 174 sev BLOCK
A2-014 start 182 sev_line 184 sev BLOCK
A2-015 start 190 sev_line 192 sev BLOCK
A2-016 start 198 sev_line 200 sev BLOCK
A2-017 start 206 sev_line 208 sev BLOCK
A2-018 start 214 sev_line 216 sev BLOCK
A2-019 start 224 sev_line 226 sev PASS
A2-020 start 232 sev_line 234 sev BLOCK
META-INPUT-001 start 242 sev_line 244 sev REVIEW
META-NA-001 start 250 sev_line 252 sev BLOCK
META-SEX-001 start 258 sev_line 260 sev WARNING
DATA-INPUT-001 start 266 sev_line 268 sev BLOCK
DATA-INT-001 start 274 sev_line 276 sev BLOCK
DATA-GENEID-001 start 282 sev_line 284 sev WARNING
DATA-RAW-001 start 290 sev_line 292 sev BLOCK
DATA-LIBSIZE-001 start 298 sev_line 300 sev BLOCK
DATA-SIZEFACTOR-001 start 306 sev_line 308 sev WARNING
DATA-TMM-001 start 314 sev_line 316 sev WARNING
DATA-DIST-001 start 322 sev_line 324 sev REVIEW
DATA-MISS-001 start 330 sev_line 332 sev REVIEW
PROCESSING-001 start 338 sev_line 340 sev BLOCK
DESIGN-PAIR-001 start 346 sev_line 348 sev BLOCK
DESIGN-PAIR-002 start 354 sev_line 356 sev REVIEW
DESIGN-REP-001 start 362 sev_line 364 sev BLOCK
DESIGN-REP-002 start 370 sev_line 372 sev WARNING
DESIGN-REP-003 start 378 sev_line 380 sev PASS
DESIGN-REP-004 start 386 sev_line 388 sev WARNING
A2-021 start 396 sev_line 398 sev REVIEW
A2-022 start 404 sev_line 406 sev REVIEW
```
Grep showing A2-021/A2-022/TMM_NORMALIZATION references (no emission):
```
grep -n "TMM_NORMALIZATION|A2-021|A2-022" agent2\checks.py agent2\cli.py agent2\rules.py
```
Raw matches observed: `rules.py:449: "TMM_NORMALIZATION": "DATA-TMM-001",`, `cli.py:164/169/288/296` only `not_performed` calls for A2-021/A2-022, `rules.py:396/404` only rule definitions; no `result.add` call for these codes (confirmed by the two enumerations above).

Label: OBSERVED (table from code; the statement that a rule is "never emitted" is from complete enumeration of `result.add`/`self.add` call sites in `agent2\checks.py` and `agent2\cli.py`, not from a run of every possible input).

---

## Q12. List every place the code writes, fills, trims, renames or otherwise transforms user data or headers, including loaders.py, checks.py and cli.py. For each: file:line, what changes, whether it is logged with old value, new value and reason. Does any path invent or infer a value?

Answer:
- **No transformation of user data or headers is logged anywhere.** No old-value/new-value/reason log mechanism exists in `agent2\` (grep for old/new/reason/change found no change-log code; `reason` fields exist only on CheckResult for NOT_PERFORMED/ERROR messages, `checks.py:186,200,300-312,319-340`, not for data edits). No input file (`metadata_path`, `counts_path`) is ever opened for writing; the only writes to disk are `out\metadata_clean.tsv` (`cli.py:1002-1003`), `out\audit.json` (`report.py:116-123`), `out\audit_report.md` (`report.py:275-280`), `out\data_dictionary.md` (`report.py:283-305`), and removal of stale `out\metadata_clean.tsv` / `out\data_dictionary.md` (`cli.py:214-217`).
- **Every place that writes, fills, trims, renames or transforms user data/headers:**
  1. `agent2\loaders.py:10` (`load_metadata`): `pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)` — parses TSV into strings, removes CSV quoting, keeps blanks/NA tokens as literal strings (no NA coercion). Not logged.
  2. `agent2\loaders.py:11` (`load_metadata`): `df.columns = [str(c).strip() for c in df.columns]` — **trims leading/trailing whitespace from every metadata column header** and coerces header labels to `str`; this header change persists into `metadata_clean.tsv` because `md` is written from this DataFrame. Not logged (no old/new/reason). Counts headers are not trimmed.
  3. `agent2\loaders.py:17` (`load_counts`): `pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)` — same string parse for the count matrix; CSV quoting removed. Not logged.
  4. `agent2\loaders.py:17` via pandas duplicate-header handling: pandas auto-renames duplicate column labels (documented in `checks.py:383`: "Duplicate headers are renamed by pandas, so inspect the raw line"); the rename is detected/reported by `check_raw_header_duplicates` (`checks.py:382-392`) but the rename itself is not logged with old/new/reason and would be persisted if the run passed those checks.
  5. `agent2\loaders.py:22-24` (`read_header`): opens raw text `encoding="utf-8"`, reads first line, `rstrip("\r\n")`, `split("\t")` — strips the line terminator from the raw header line (A UTF-8 BOM is not stripped: `\ufeffsample_id` observed in Q8); used read-only for duplicate-column detection at `cli.py:304-321`; does not write user data.
  6. `agent2\cli.py:1001-1003` (`_run`, PASS branch only): `md.to_csv(clean_path, sep="\t", index=False)` writes `out\metadata_clean.tsv`. Observed side effects: line terminator LF -> CRLF on Windows (batch 1 Q2: input CR=0/LF=9, output CR=9/LF=9); pandas may normalize CSV quoting; header trim from `loaders.py:11` is carried over; no cell values are edited by code. Not logged (no old/new/reason).
  7. `agent2\cli.py:214-217` (`run`): unlinks existing `out\metadata_clean.tsv` and `out\data_dictionary.md` at the start of a run (stale-output deletion). Deletes prior output files only, never inputs; not logged.
  8. `agent2\config.py:84-98` (`_normalize_design_variables`): strips whitespace from each design-variable name (`config.py:97`). Transforms configuration input, not metadata/count cells; resolved value is stored in `audit.json` config (`report.py:95`) but no old/new/reason change log.
  9. `agent2\config.py:256-260`, `267-271`, `275-281` (`resolve_config`): strips whitespace from `pairing_variable`, `processing_description`, `analysis_type`, `input_data_type`, `design_type`; empty `pairing_variable`/`processing_description` become `None` (`config.py:256-260`, `267-271`); `outlier_mad` default `3.0` is filled when absent (`config.py:211-215`, dataclass default `config.py:47`). Configuration values only, shown in audit config; no old/new/reason log.
  10. `agent2\checks.py`: **no writes, assignments or renames to `md` or `counts`** (assignment search over `agent2\` matched only `loaders.py:11`). Checks only build temporary normalized Series for comparison, never written back or persisted:
      - `astype(str).str.strip()` temporary copies at e.g. `checks.py:83-84`, `430`, `540`, `561`, `567`, `599`, `630`, `670`, `683`, `697`, `740-741`, `827`, `865-866`, `882`, `889`, `898-899`, `934-935`, `1032-1033`, `1223`, `1231`, `1304`, `1309`, `1392-1393`, `1412`, `1444`, `1600`, `1677`, `1850`, `1919`;
      - `.str.casefold()` / `.lower()` temporary comparisons at `checks.py:568`, `600`, `636`, `683`, `744-750`, `777`, `884`, `903`, `1034-1037`, `1273`, `1392`, `1446-1451`, `1601-1603`;
      - `pd.to_numeric(..., errors="coerce")` temporary conversion at `checks.py:1410-1414`, `1445`, `1729-1731`;
      - `matrix_sample_ids` (`checks.py:1267-1274`) treats exact column `"gene_id"` and names in `ANNOTATION_COLUMNS` (`schema.py:65-80`) as non-sample columns; `str(column).strip().lower()` used only to classify columns.
      None of these modify user data files or `metadata_clean.tsv`, so there is nothing logged.
  11. `agent2\report.py:45-50`, `96-106`, `116-123`, `126-133`, `275-280`, `283-305`: writes generated report artifacts in `out` (`audit.json` UTF-8 + `"\n"`, `audit_report.md` UTF-8, `data_dictionary.md` UTF-8); report-only display substitutions `_short_hash` -> `"unavailable"` when sha is falsey (`report.py:126-129`) and `_dataset_value` -> `"unknown"` when a dataset value is None (`report.py:132-133`); hashes input files read-only (`report.py:33-42`). No user data file is modified.
- **Does any path invent or infer a value?**
  - **No path invents, fills, imputes or infers a value in user data.** `metadata_clean.tsv` is a direct `to_csv` reserialization of the loaded metadata (`cli.py:1003`) and is written only in the PASS branch (`cli.py:1001`); missing/placeholder cells are reported, not replaced (hints explicitly say never infer/replace: `checks.py:586-588`, `1102-1106`; processed input "never auto-approved", `checks.py:1696-1703`). No check writes into `md` or `counts`; no input file is written at all.
  - Things that are derived/inferred exist only in configuration resolution and generated report fields, not in user data rows: config stripping and `None` normalization (`config.py:256-281`) and `outlier_mad` default 3.0 (`config.py:47,211-215`); status labels derived by `_status_for` (`checks.py:87-129`); `affected` parsed from messages by `_affected_for` (`checks.py:132-138`); `expected`/`title` copied from the rule registry in `AuditResult.add` (`checks.py:221-241`); report placeholders `"unknown"` / `"unavailable"` (`report.py:126-133`); audit metadata `generated_at`, environment versions, input SHA-256 (`report.py:45-50`, `91-106`). None of these alter `metadata_clean.tsv` or any user data value.
  - In short: the silent user-facing changes are (a) metadata column-header whitespace trim (`loaders.py:11`), (b) pandas duplicate-header auto-rename (`checks.py:383` comment; loaders.py:10/17), and (c) serialization changes when writing `metadata_clean.tsv` (`cli.py:1003`: LF -> CRLF observed, quoting normalized by pandas), plus config-string stripping/defaulting (`config.py`). None is logged with old value, new value and reason.

Evidence: `agent2\loaders.py:8-24`; `agent2\cli.py:214-217`, `1001-1003`; `agent2\config.py:47`, `84-98`, `211-215`, `256-281`; `agent2\checks.py:83-84`, `132-138`, `221-241`, `382-392`, `430`, `540-603`, `630-636`, `670-683`, `697`, `740-750`, `777`, `827`, `865-866`, `882-903`, `934-935`, `1032-1037`, `1102-1106`, `1223-1231`, `1267-1274`, `1304-1309`, `1392-1393`, `1410-1414`, `1444-1451`, `1600-1603`, `1677`, `1696-1703`, `1729-1731`, `1850`, `1919`; `agent2\report.py:33-50`, `91-106`, `116-133`, `193-195`, `275-305`; `agent2\schema.py:65-80`.
Assignment search command (workdir `D:\roles\agent2-metadata-validator`):
```
grep -n "\b(md|counts)\s*\[[^]]*\]\s*=|\.columns\s*=|\.name\s*=|\bset_index\b|inplace\s*=" agent2
```
Raw result (only match):
```
D:\roles\agent2-metadata-validator\agent2\loaders.py:
  Line 11:     df.columns = [str(c).strip() for c in df.columns]
```
Batch 1 Q2 observation (same code path): input `data\example_clean\metadata.tsv` 684 bytes, CR=0, LF=9; output `phase0_q2\out\metadata_clean.tsv` 693 bytes, CR=9, LF=9; lines equal after newline normalization `True`.

Label: OBSERVED (code search + scratch evidence); the absence of a change log is from grep of all `agent2\*.py` files; the duplicate-header rename behavior is INFERRED from the comment `checks.py:383` and pandas behavior, not reproduced in this batch.

---

## NOT VERIFIED (batch 2)

- Q7: only `tpm` + `limma_processed` was run on airway; the identical processed code path for `cpm`, `fpkm`, `log2_expression`, `vst_rlog` is read from `checks.py:47-53,65-70,1800-1834`, not run separately. Also `DATA-DIST-001` firing behavior (with an actual median outlier) and a non-TPM matrix with a deliberate uniform scale error were not run in batch 2 (code trace only).
- Q8: only `sep=","` and `sep=";"` counts and UTF-8 BOM/Latin-1 encodings were tested; tab-separated metadata with alternate delimiters, UTF-16, embedded newlines/quotes, and accented characters in headers were not tested. The Latin-1 test used one accented character each in metadata `tissue` and counts `gene_id`.
- Q9: CLI-vs-YAML precedence tested with one combined CLI-override run and one YAML-only control; not every key was tested in isolation. Duplicate YAML keys tested with PyYAML 6.0.4 only. Invalid YAML syntax and unknown keys inside nested structures were not tested. Also `outlier_mad` values like `true`, strings, NaN, and extremely large numbers were not tested.
- Q10: rule emission classification is from static enumeration of `result.add`/`self.add` call sites and code flow; not every rule was exercised in a scratch run in this batch. Whether a rule can actually fire under every input path (e.g., A2-020 CHECK_ERROR paths) was not triggered in batch 2 scratch runs.
- Q12: duplicate-header auto-renaming by pandas (`loaders.py:10,17`) was not reproduced in a scratch run in this batch; the statement relies on the code comment `checks.py:383` and pandas behavior. Quoting-normalization by `to_csv` was not tested; only LF->CRLF from batch 1 is observed. I did not inspect `docs\spec\final_report.md` or the build plan contents in batch 2 (only listed their names/sizes), so any spec requirement bearing on Q7/Q10/Q12 was not cross-checked here.

## Noticed but not done (not acted on)

- `metadata_clean.tsv` can differ byte-for-byte from input on PASS (LF->CRLF, metadata header whitespace trimmed, duplicate headers auto-renamed by pandas); no change log exists for these edits (Q12).
- `DATA-TMM-001`, `A2-021`, `A2-022` are registered rules with no emission path (only NOT_PERFORMED check records); `A2-006` does not exist in `RULES`.
- Unknown YAML keys and duplicate YAML keys are accepted silently; duplicate design variables are preserved without dedup (`config.py:67-98`).
- `_write_error` runs (`outlier_mad` 0/-1, Latin-1 files) write audit `verdict: "ERROR"` with `summary['errors'] == 0` because `_write_error` does not record a CheckResult with `outcome="ERROR"` (cli.py:142-193); a file/count reader of audit.json could rely on either field.
- Processed input types (cpm/tpm/fpkm/log2_expression/vst_rlog) have no scale/range check; raw airway counts declared `tpm` with `limma_processed` gave PASS exit 0 with only REVIEW findings (related to pending decision D4 in PHASES.md:84 — left to the owner).
- `input_data_type=fastq` with a count matrix and provenance present still passes (batch 1 finding, D3).
- `docs\spec\final_report.md` and the build plan are now present (sizes listed above); their contents were not reviewed in this batch.
