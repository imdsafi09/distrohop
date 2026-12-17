"""Turn findings into text, Markdown, JSON or SARIF (for GitHub code scanning)."""
from __future__ import annotations

import json
from collections import Counter, defaultdict

from . import __version__

ICON = {"error": "error", "warning": "warning", "note": "note"}


def summary_counts(findings):
    c = Counter(f.severity for f in findings)
    return {k: c.get(k, 0) for k in ("error", "warning", "note")}


def _sum_line(findings, start, target):
    c = summary_counts(findings)
    fixable = sum(1 for f in findings if f.fixable)
    files = len({f.source.rel for f in findings})
    return (f"{start} -> {target}: {c['error']} errors, {c['warning']} warnings, {c['note']} notes "
            f"in {files} files; {fixable} can be fixed with `distrohop fix`.")


def text(findings, start, target, color=False):
    def paint(s, code):
        return f"\033[{code}m{s}\033[0m" if color else s
    colors = {"error": "31;1", "warning": "33;1", "note": "36"}
    out = []
    by_file = defaultdict(list)
    for f in findings:
        by_file[f.source.rel].append(f)
    for rel, fs in by_file.items():
        out.append(paint(rel, "1"))
        for f in fs:
            fixed = " [fixable]" if f.fixable else ""
            out.append(f"  {f.line}:{f.column} {paint(f.severity, colors[f.severity])} "
                       f"{f.rule.message}{fixed}")
            out.append(f"      {f.snippet[:120]}")
            meta = f"      ({f.rule.when()}; rule {f.rule.id})"
            out.append(paint(meta, "2"))
            if f.fix_note:
                out.append(f"      note: {f.fix_note}")
        out.append("")
    out.append(_sum_line(findings, start, target) if findings else f"{start} -> {target}: nothing found.")
    return "\n".join(out) + "\n"


def markdown(findings, start, target):
    out = [f"# ROS 2 upgrade check: {start} → {target}", "", _sum_line(findings, start, target), ""]
    if not findings:
        return "\n".join(out) + "\n"
    out += ["| Severity | File | Line | Problem | Fix |", "|---|---|---|---|---|"]
    for f in findings:
        msg = f.rule.message.replace("|", "\\|")
        ev = f.rule.evidence[0] if f.rule.evidence else ""
        out.append(f"| {f.severity} | `{f.source.rel}` | {f.line} | {msg} ([source]({ev}); {f.rule.when()}) "
                   f"| {'auto' if f.fixable else (f.fix_note or 'by hand')} |")
    return "\n".join(out) + "\n"


def as_json(findings, start, target):
    return json.dumps({
        "tool": "distrohop", "version": __version__, "from": start, "to": target,
        "summary": summary_counts(findings),
        "findings": [{
            "rule": f.rule.id, "severity": f.severity, "file": f.source.rel, "line": f.line,
            "column": f.column, "message": f.rule.message, "snippet": f.snippet,
            "deprecated": f.rule.deprecated, "removed": f.rule.removed, "changed": f.rule.changed,
            "fixable": f.fixable, "fix_note": f.fix_note, "evidence": f.rule.evidence,
        } for f in findings],
    }, indent=2) + "\n"


def sarif(findings, start, target):
    level = {"error": "error", "warning": "warning", "note": "note"}
    rules = {}
    for f in findings:
        r = f.rule
        rules.setdefault(r.id, {
            "id": r.id, "shortDescription": {"text": r.message[:200]},
            "fullDescription": {"text": r.message},
            "helpUri": r.evidence[0] if r.evidence else "https://github.com/imdsafi09/distrohop",
            "properties": {"deprecated": r.deprecated, "removed": r.removed, "changed": r.changed},
        })
    doc = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {"name": "distrohop", "version": __version__,
                                "informationUri": "https://github.com/imdsafi09/distrohop",
                                "rules": list(rules.values())}},
            "results": [{
                "ruleId": f.rule.id, "level": level[f.severity],
                "message": {"text": f"{f.rule.message} ({start} -> {target}: {f.rule.when()})"},
                "locations": [{"physicalLocation": {
                    "artifactLocation": {"uri": f.source.rel},
                    "region": {"startLine": f.line, "startColumn": max(f.column, 1)}}}],
            } for f in findings],
        }],
    }
    return json.dumps(doc, indent=2) + "\n"
