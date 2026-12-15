"""File loading. Kept dumb on purpose: parsing rules live in checks."""

from pathlib import Path

import pandas as pd


def load_metadata(path: Path) -> pd.DataFrame:
    """Read a TSV metadata table as strings, keeping blanks as blanks."""
    df = pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)
    df.columns = [str(c).strip() for c in df.columns]
    return df


def load_counts(path: Path) -> pd.DataFrame:
    """Read a genes-by-samples TSV as strings; numeric parsing happens in checks."""
    return pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)


def read_header(path: Path) -> list[str]:
    """Return the raw first line, before pandas renames duplicate columns."""
    with Path(path).open(encoding="utf-8") as handle:
        line = handle.readline().rstrip("\r\n")
    return line.split("\t")
