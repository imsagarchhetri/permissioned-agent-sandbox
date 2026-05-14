"""File reader/searcher constrained to a sandbox directory (no path escape)."""
from __future__ import annotations

from pathlib import Path

from ..config import get_settings
from ..schemas import FileSearchInput


def run_file_search(inp: FileSearchInput) -> str:
    root = Path(get_settings().sandbox_dir).resolve()
    files = [root / inp.filename] if inp.filename else sorted(root.glob("*"))
    hits = []
    for f in files:
        rf = f.resolve()
        if root not in rf.parents and rf != root and rf.parent != root:
            continue  # refuse anything outside the sandbox
        if not rf.is_file():
            continue
        for i, line in enumerate(rf.read_text(errors="ignore").splitlines(), 1):
            if inp.query.lower() in line.lower():
                hits.append(f"{rf.name}:{i}: {line.strip()}")
    return "\n".join(hits[:20]) or "no matches in sandbox"
