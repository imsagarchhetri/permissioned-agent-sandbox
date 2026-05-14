"""Aggregate a column of the sample CSV (stdlib only)."""
from __future__ import annotations

import csv
from collections import defaultdict

from ..config import get_settings
from ..schemas import CsvQueryInput

_AGG = {
    "sum": lambda xs: sum(xs),
    "avg": lambda xs: sum(xs) / len(xs) if xs else 0,
    "count": lambda xs: len(xs),
    "max": lambda xs: max(xs) if xs else 0,
    "min": lambda xs: min(xs) if xs else 0,
}


def run_csv_query(inp: CsvQueryInput) -> str:
    if inp.op not in _AGG:
        raise ValueError(f"unsupported op: {inp.op}")
    rows = list(csv.DictReader(open(get_settings().csv_path)))
    if inp.column not in (rows[0] if rows else {}):
        raise ValueError(f"unknown column: {inp.column}")

    def num(r):
        try:
            return float(r[inp.column])
        except ValueError:
            return 0.0

    if inp.group_by:
        groups = defaultdict(list)
        for r in rows:
            groups[r[inp.group_by]].append(num(r))
        return "; ".join(f"{k}: {_AGG[inp.op](v):g}" for k, v in groups.items())
    return f"{inp.op}({inp.column}) = {_AGG[inp.op]([num(r) for r in rows]):g}"
