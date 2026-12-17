"""Command line: distrohop scan | fix | rules."""
from __future__ import annotations

import argparse
import os
import sys

from . import __version__, distros, fixes, report
from .rules import load_rules
from .scan import scan

FORMATS = {"text": report.text, "md": report.markdown, "json": report.as_json, "sarif": report.sarif}


def _common(p):
    p.add_argument("paths", nargs="*", default=["."], help="workspace or package folders (default: .)")
    p.add_argument("--from", dest="start", default="humble", choices=distros.DISTROS,
                   help="ROS 2 version the code builds on now (default: humble)")
    p.add_argument("--to", dest="target", default="jazzy", choices=distros.DISTROS,
                   help="ROS 2 version to move to (default: jazzy)")
    p.add_argument("--rule", action="append", metavar="ID",
                   help="only these rules (repeatable; a trailing * matches a prefix, e.g. 'header:*')")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="distrohop",
                                 description="Find and fix what breaks when ROS 2 code moves to a newer ROS 2 version.")
    ap.add_argument("--version", action="version", version=f"distrohop {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="report what breaks or warns")
    _common(s)
    s.add_argument("--format", choices=FORMATS, default="text")
    s.add_argument("-o", "--output", help="write the report to this file")
    s.add_argument("--fail-on", choices=["error", "warning", "never"], default="error",
                   help="exit 1 if there is a finding this serious (default: error)")
    s.add_argument("--ahead", action="store_true",
                   help="also list, as notes, things that break only in versions after --to")

    f = sub.add_parser("fix", help="apply the safe automatic fixes (shows a diff unless --write)")
    _common(f)
    f.add_argument("--write", action="store_true", help="change the files (default: only print the diff)")
    f.add_argument("--warnings", action="store_true", help="also fix warnings, not only errors")

    r = sub.add_parser("rules", help="list the rules")
    r.add_argument("--from", dest="start", default=None, choices=distros.DISTROS)
    r.add_argument("--to", dest="target", default=None, choices=distros.DISTROS)

    a = ap.parse_args(argv)
    try:
        if a.cmd == "rules":
            return _rules(a)
        findings, _ = scan(a.paths, a.start, a.target, only=a.rule,
                           ahead=getattr(a, "ahead", False))
    except ValueError as e:
        ap.error(str(e))

    if a.cmd == "scan":
        if a.format == "text":
            color = not a.output and sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
            out = report.text(findings, a.start, a.target, color=color)
        else:
            out = FORMATS[a.format](findings, a.start, a.target)
        if a.output:
            with open(a.output, "w", encoding="utf-8") as fh:
                fh.write(out)
            print(report._sum_line(findings, a.start, a.target) if findings else "nothing found")
        else:
            sys.stdout.write(out)
        worst = {f.severity for f in findings}
        if a.fail_on == "error" and "error" in worst:
            return 1
        if a.fail_on == "warning" and worst & {"error", "warning"}:
            return 1
        return 0

    # fix
    chosen = [x for x in findings if x.fixable and (x.severity == "error" or a.warnings)]
    left = [x for x in findings if not x.fixable or (x.severity != "error" and not a.warnings)]
    if a.write:
        changed = fixes.write(chosen)
        print(f"fixed {len(chosen)} findings in {len(changed)} files.")
        for c in changed:
            print("  " + c)
    else:
        d = fixes.diff(chosen)
        sys.stdout.write(d if d else "no automatic fixes for these findings.\n")
        if d:
            print(f"\n# {len(chosen)} fixes shown. Run again with --write to apply them.", file=sys.stderr)
    manual = [x for x in left if x.severity == "error" or a.warnings]
    if manual:
        print(f"# {len(manual)} findings need a change by hand; run `distrohop scan` to see them.", file=sys.stderr)
    return 0


def _rules(a):
    rules = load_rules()
    rows = []
    for r in rules:
        if a.start and a.target:
            sev = r.severity(a.start, a.target)
            if sev is None:
                continue
        else:
            sev = ""
        rows.append((r.id, sev, r.when(), "yes" if r.fix or r.fixer_check else "no"))
    w = max(len(x[0]) for x in rows) if rows else 10
    print(f"{'rule':<{w}}  {'severity':<8}  {'fix':<3}  when")
    for rid, sev, when, fx in rows:
        print(f"{rid:<{w}}  {sev:<8}  {fx:<3}  {when}")
    print(f"\n{len(rows)} rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
