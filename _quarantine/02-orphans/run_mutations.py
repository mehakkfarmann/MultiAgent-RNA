import json, subprocess, sys, shutil
from pathlib import Path
import pandas as pd

SRC_M = Path("data/example_clean/metadata.tsv")
SRC_C = Path("data/example_clean/counts.tsv")
CFG = Path("data/example_config.yaml")
WORK = Path("scratch")
shutil.rmtree(WORK, ignore_errors=True)
WORK.mkdir()

def rd(p): return pd.read_csv(p, sep="\t", dtype=str, keep_default_na=False)
def wr(df, p): df.to_csv(p, sep="\t", index=False)

def first(m): return m["sample_id"].iloc[0]

def dup_id(m, c): m.loc[1, "sample_id"] = m.loc[0, "sample_id"]; return m, c
def drop_org(m, c): return m.drop(columns=["organism"]), c
def space_cond(m, c): m.loc[0, "condition"] += " "; return m, c
def one_level(m, c): m["condition"] = "control"; return m, c
def bad_layout(m, c): m.loc[0, "library_layout"] = "triple"; return m, c
def rename_sample(m, c): return m, c.rename(columns={first(m): "WRONG_ID"})
def decimal(m, c): c.loc[0, first(m)] = "10.5"; return m, c
def negative(m, c): c.loc[0, first(m)] = "-5"; return m, c
def text(m, c): c.loc[0, first(m)] = "abc"; return m, c
def no_gene(m, c): return m, c.rename(columns={"gene_id": "genes"})
def dup_gene(m, c): c.loc[1, "gene_id"] = c.loc[0, "gene_id"]; return m, c
def transpose(m, c):
    t = c.set_index("gene_id").T.reset_index().rename(columns={"index": "sample"})
    return m, t
def incomplete_pair(m, c): m.loc[0, "subject_id"] = "SX"; return m, c
def same(m, c): return m, c

# (name, expected_exit or None for probe, mutation, extra CLI args)
cases = [
    ("baseline", 0, same, []),
    ("dup_sample_id", 1, dup_id, []),
    ("missing_organism_col", 1, drop_org, []),
    ("whitespace_condition", 1, space_cond, []),
    ("single_condition_level", 1, one_level, []),
    ("bad_library_layout", 1, bad_layout, []),
    ("sample_id_mismatch", 1, rename_sample, []),
    ("decimal_in_raw_counts", 1, decimal, []),
    ("negative_count", 1, negative, []),
    ("text_in_counts", 1, text, []),
    ("no_gene_id_col", 1, no_gene, []),
    ("duplicate_gene", 1, dup_gene, []),
    ("transposed_matrix", 1, transpose, []),
    # probes: expected result not certain, just record
    ("PROBE_incomplete_pair", 0, incomplete_pair, []),
    ("PROBE_limma_processed_raw_counts", 1, same,
        ["--analysis-type", "limma_processed", "--input-data-type", "raw_counts",
         "--processing-description", "test"]),
    ("PROBE_typo_design_variable", 1, same,
        ["--design-variable", "condtion", "--design-variable", "batch"]),
]

rows = []
for name, exp, fn, extra in cases:
    d = WORK / name
    d.mkdir()
    m, c = fn(rd(SRC_M), rd(SRC_C))
    mp, cp, out = d / "metadata.tsv", d / "counts.tsv", d / "out"
    wr(m, mp); wr(c, cp)
    cmd = [sys.executable, "-m", "agent2", "--metadata", str(mp), "--counts", str(cp),
           "--config", str(CFG), "--out", str(out), *extra]
    r = subprocess.run(cmd, capture_output=True, text=True)
    issues, verdict = [], "-"
    try:
        a = json.loads((out / "audit.json").read_text(encoding="utf-8"))
        verdict = a.get("verdict")
        for i in a.get("issues", []):
            sev = i.get("severity") or i.get("canonical_severity")
            if sev != "PASS":
                issues.append(f'{i.get("rule_id")}:{sev}')
    except Exception as e:
        verdict = f"no audit ({type(e).__name__})"
    tb = "Traceback" in r.stderr
    ok = "probe" if exp is None else ("OK" if r.returncode == exp else "MISMATCH")
    rows.append((name, exp, r.returncode, ok, verdict, ",".join(sorted(set(issues))), tb))

print(f'{"case":36}{"exp":>5}{"got":>5}  {"result":9}{"verdict":8} traceback  issues')
for n, e, g, ok, v, iss, tb in rows:
    print(f"{n:36}{str(e):>5}{g:>5}  {ok:9}{str(v):8} {str(tb):9}  {iss}")