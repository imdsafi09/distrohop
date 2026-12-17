"""Apply the automatic fixes: show them as a diff, or write them to disk."""
from __future__ import annotations

import difflib
from collections import defaultdict


def plan(findings):
    """file -> (source, sorted non-overlapping edits)."""
    per = defaultdict(list)
    src_of = {}
    for f in findings:
        for e in f.edits:
            per[f.source.rel].append(e)
            src_of[f.source.rel] = f.source
    out = {}
    for rel, edits in per.items():
        edits = sorted({(e.start, e.end, e.text) for e in edits})
        kept, last_end = [], -1
        for s, e, t in edits:
            if s < last_end:
                continue  # overlapping: keep the first, the next run will catch the rest
            kept.append((s, e, t))
            last_end = e
        out[rel] = (src_of[rel], kept)
    return out


def apply_text(text, edits):
    parts, pos = [], 0
    for s, e, t in edits:
        parts.append(text[pos:s])
        parts.append(t)
        pos = e
    parts.append(text[pos:])
    return "".join(parts)


def diff(findings) -> str:
    chunks = []
    for rel, (src, edits) in sorted(plan(findings).items()):
        new = apply_text(src.text, edits)
        chunks.append("".join(difflib.unified_diff(
            src.text.splitlines(keepends=True), new.splitlines(keepends=True),
            fromfile=f"a/{rel}", tofile=f"b/{rel}")))
    return "".join(chunks)


def write(findings) -> list:
    changed = []
    for rel, (src, edits) in sorted(plan(findings).items()):
        new = apply_text(src.text, edits)
        if new != src.text:
            # keep the file's own line endings: read/write bytes with newline=''
            with open(src.path, "w", encoding="utf-8", newline="") as fh:
                fh.write(new)
            changed.append(rel)
    return changed
