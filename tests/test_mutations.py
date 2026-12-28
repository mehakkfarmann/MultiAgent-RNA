"""Mutation tests for Agent 2 (Metadata Validator).

Each case injects one fault and checks the expected blocking code.
"""

import re
from pathlib import Path

import pandas as pd
import pytest

from agent2.cli import run
from agent2.config import AuditConfig
from tests._identity_fixture import write_identity_manifest

DONORS = ["D1", "D2", "D3", "D4"]
CONFIG = AuditConfig(
    analysis_type="deseq2",
    input_data_type="raw_counts",
    design_variables=("condition", "batch"),
    pairing_variable="subject_id",
    design_type="paired",
)


# ------------------------------------------------------------------ fixtures
def clean_metadata() -> pd.DataFrame:
    rows = []
    for i, d in enumerate(DONORS):
        for cond in ("control", "treated"):
            rows.append({
                "sample_id": f"{d}_{cond}",
                "condition": cond,
                "biological_replicate_id": d,
                "subject_id": d,
                "organism": "human",
                "genome": "GRCh38",
                "library_layout": "paired",
                "strandedness": "reverse",
                "batch": "b1" if i < 2 else "b2",   # crossed with condition
                "tissue": "lung",
                "sex": "female" if i % 2 == 0 else "male",
            })
    return pd.DataFrame(rows)


def clean_counts(md: pd.DataFrame) -> pd.DataFrame:
    data = {"gene_id": [f"ENSG0000000{i}.1" for i in range(5)]}
    for k, sid in enumerate(md["sample_id"]):
        data[sid] = [str(100 + 10 * k + g) for g in range(5)]
    return pd.DataFrame(data)


def write(md, counts, folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    m, c = folder / "metadata.tsv", folder / "counts.tsv"
    md.to_csv(m, sep="\t", index=False)
    counts.to_csv(c, sep="\t", index=False)
    return m, c


def codes_by_severity(report: str) -> dict:
    out = {"blocking": set(), "warning": set(), "review": set(), "info": set()}
    section = None
    for line in report.splitlines():
        if line.startswith("## Blocking"):
            section = "blocking"
        elif line.startswith("## Warnings"):
            section = "warning"
        elif line.startswith("## Review"):
            section = "review"
        elif line.startswith("## Info"):
            section = "info"
        elif line.startswith("- **") and section:
            out[section].add(re.match(r"- \*\*([A-Za-z0-9_-]+)\*\*", line).group(1))
    return out


def audit(md, counts, tmp_path, out_name="out"):
    m, c = write(md, counts, tmp_path / "in")
    manifest = write_identity_manifest(
        counts, tmp_path / "in" / "identity_manifest.tsv"
    )
    out = tmp_path / out_name
    code = run(m, c, out, config=CONFIG, identity_manifest=manifest)
    report = (out / "audit_report.md").read_text(encoding="utf-8")
    return code, codes_by_severity(report), out


# ------------------------------------------------------------- mutations
def m_blank_condition(md, c):
    md.loc[0, "condition"] = ""

def m_duplicate_sample(md, c):
    return pd.concat([md, md.iloc[[1]]], ignore_index=True), c

def m_drop_required_col(md, c):
    # genome is now conditional provenance (META-INPUT-001), so use a truly
    # unconditional required column for this MISSING_COLUMNS mutation.
    return md.drop(columns=["condition"]), c

def m_bad_layout(md, c):
    md.loc[2, "library_layout"] = "both"

def m_matrix_missing_col(md, c):
    return md, c.drop(columns=["D4_treated"])

def m_metadata_missing_row(md, c):
    return md[md["sample_id"] != "D4_treated"].reset_index(drop=True), c

def m_negative(md, c):
    c.loc[0, "D1_control"] = "-5"

def m_decimal(md, c):
    c.loc[0, "D1_control"] = "12.5"

def m_text_count(md, c):
    c.loc[0, "D1_control"] = "abc"

def m_one_level(md, c):
    md["condition"] = "control"

def m_group_size_one(md, c):
    md.loc[md["sample_id"].isin(["D1_treated", "D2_treated", "D3_treated"]), "condition"] = "control"

def m_perfect_confounding(md, c):
    md["batch"] = md["condition"]

def m_duplicate_header(md, c):
    md["tissue2"] = md["tissue"]
    md.columns = ["tissue" if x == "tissue2" else x for x in md.columns]

def m_space_in_sample_id(md, c):
    md.loc[0, "sample_id"] = " D1_control"

# (name, mutation, expected blocking code, allowed side-effect blocking codes)
WORKING_CASES = [
    ("blank_condition",      m_blank_condition,      "INVALID_ROW",         {"META-NA-001"}),
    ("duplicate_sample",     m_duplicate_sample,     "DUPLICATE_SAMPLE_ID", set()),
    ("missing_required_col", m_drop_required_col,    "MISSING_COLUMNS",     set()),
    ("bad_layout_value",     m_bad_layout,           "INVALID_ROW",         set()),
    ("sample_not_in_matrix", m_matrix_missing_col,   "SAMPLE_MISSING_IN_MATRIX",   set()),
    ("sample_not_in_meta",   m_metadata_missing_row, "SAMPLE_MISSING_IN_METADATA", set()),
    ("negative_count",       m_negative,             "NEGATIVE_COUNTS",     set()),
    ("decimal_count",        m_decimal,              "NON_INTEGER_COUNTS",  set()),
    ("text_in_counts",       m_text_count,           "NON_NUMERIC_COUNTS",  set()),
    ("single_condition",     m_one_level,            "CONDITION_LEVELS",    {"BATCH_CONFOUNDING"}),
    ("group_size_one",       m_group_size_one,       "GROUP_SIZE",          {"REPLICATES", "DESIGN-REP-001", "DESIGN-PAIR-001"}),
    ("perfect_confounding",  m_perfect_confounding,  "BATCH_CONFOUNDING",   set()),
    ("duplicate_header",     m_duplicate_header,     "DUPLICATE_COLUMNS",   set()),
    ("space_in_sample_id",   m_space_in_sample_id,   "WHITESPACE",
        {"SAMPLE_MISSING_IN_MATRIX", "SAMPLE_MISSING_IN_METADATA"}),
]


def apply(mutation):
    md, c = clean_metadata(), clean_counts(clean_metadata())
    res = mutation(md, c)
    return res if res is not None else (md, c)


# ------------------------------------------------------------------- tests
def test_clean_base_is_approved(tmp_path):
    """If this fails, the fixture or the tool is wrong; fix this before anything else."""
    md = clean_metadata()
    code, found, out = audit(md, clean_counts(md), tmp_path)
    # Metadata is clean, but deseq2 without design_formula holds
    # differential_expression only and withholds metadata_clean.tsv.
    assert code == 1, found
    assert found["blocking"] == set()
    assert found["warning"] == set()
    assert not (out / "metadata_clean.tsv").exists()


@pytest.mark.parametrize("name,mutation,expected,side", WORKING_CASES,
                         ids=[c[0] for c in WORKING_CASES])
def test_single_fault_is_caught(tmp_path, name, mutation, expected, side):
    md, c = apply(mutation)
    code, found, out = audit(md, c, tmp_path)
    assert code == 1
    assert expected in found["blocking"], f"{expected} not fired; got {found}"
    unexpected = found["blocking"] - {expected} - side
    assert not unexpected, f"unrelated blocking issues: {unexpected}"
    assert not (out / "metadata_clean.tsv").exists()


# ------------------------------------------- quality gaps (fixed, now regressions)
def g_trailing_space_condition(md, c):
    md.loc[1, "condition"] = "treated "

def g_na_batch(md, c):
    md["batch"] = "NA"

def g_case_variant_level(md, c):
    md.loc[0, "condition"] = "Control"


GAP_CASES = [
    ("trailing_space_condition", g_trailing_space_condition, "WHITESPACE"),
    ("na_placeholder_batch", g_na_batch, "META-NA-001"),
    ("case_variant_level", g_case_variant_level, "NEAR_DUPLICATE_LEVELS"),
]


@pytest.mark.parametrize("name,mutation,expected", GAP_CASES, ids=[g[0] for g in GAP_CASES])
def test_quality_cases_blocking(tmp_path, name, mutation, expected):
    md, c = apply(mutation)
    code, found, _ = audit(md, c, tmp_path)
    assert expected in found["blocking"], found


def test_extra_annotation_column_in_counts(tmp_path):
    md = clean_metadata()
    c = clean_counts(md)
    c.insert(1, "gene_name", ["TP53", "EGFR", "GAPDH", "ACTB", "XIST"])
    code, found, _ = audit(md, c, tmp_path)
    assert code == 1, found
    assert found["blocking"] == set()


def test_empty_metadata_does_not_crash(tmp_path):
    md = clean_metadata()
    m, c = write(md, clean_counts(md), tmp_path / "in")
    m.write_text("", encoding="utf-8")
    assert run(m, c, tmp_path / "out", config=CONFIG) == 2


def test_stale_clean_file_removed(tmp_path):
    md = clean_metadata()
    c = clean_counts(md)
    out = tmp_path / "a" / "shared_out"
    out.mkdir(parents=True)
    (out / "metadata_clean.tsv").write_text(
        "stale approved-looking export\n", encoding="utf-8"
    )
    code, _, out = audit(md, c, tmp_path / "a", out_name="shared_out")
    assert code == 1 and not (out / "metadata_clean.tsv").exists()
    # A second held run into the same output directory must also leave no file.
    (out / "metadata_clean.tsv").write_text(
        "stale approved-looking export\n", encoding="utf-8"
    )
    md2, c2 = apply(m_duplicate_sample)
    m, cc = write(md2, c2, tmp_path / "b")
    assert run(m, cc, out, config=CONFIG) == 1
    assert not (out / "metadata_clean.tsv").exists()


# ----------------------------------------------------------- metamorphic
def test_row_and_column_order_do_not_change_verdict(tmp_path):
    """Same data in a different order must give the same issue codes."""
    def faulty():
        md, c = clean_metadata(), clean_counts(clean_metadata())
        m_duplicate_sample(md, c)
        md2 = pd.concat([md, md.iloc[[1]]], ignore_index=True)
        c.loc[0, "D1_control"] = "12.5"
        return md2, c

    md, c = faulty()
    _, base, _ = audit(md, c, tmp_path / "x", out_name="o1")
    md_s = md.iloc[::-1].reset_index(drop=True)
    md_s = md_s[list(reversed(md_s.columns))]
    c_s = c[["gene_id"] + list(reversed([x for x in c.columns if x != "gene_id"]))]
    _, shuffled, _ = audit(md_s, c_s, tmp_path / "y", out_name="o2")
    assert base == shuffled


# ------------------------------------------------------------- shape checks
def test_transposed_matrix_is_one_blocking_issue(tmp_path):
    md = clean_metadata()
    counts = clean_counts(md)
    transposed = counts.set_index("gene_id").T.reset_index()

    code, found, _ = audit(md, transposed, tmp_path)

    assert code == 1
    assert found["blocking"] == {"TRANSPOSED_MATRIX"}