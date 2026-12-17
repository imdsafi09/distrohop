"""Load the rule data and decide how serious each rule is for a given upgrade."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from importlib import resources
from typing import Optional

import yaml

from . import distros

FILE_KINDS = {"cpp", "python", "cmake", "package_xml", "launch", "env", "urdf", "params"}


@dataclass
class Rule:
    id: str
    files: list
    message: str
    pattern: Optional[str] = None
    multiline: bool = False
    file_requires: Optional[str] = None  # regex that must appear somewhere in the file
    fixer_check: Optional[str] = None
    deprecated: Optional[str] = None
    removed: Optional[str] = None
    changed: Optional[str] = None
    impact: str = "note"  # severity of a behaviour change
    max_severity: Optional[str] = None  # cap, for things that only matter in some setups
    fix: Optional[dict] = None
    evidence: list = field(default_factory=list)
    header: Optional[str] = None  # set for generated header rules
    regex: Optional[re.Pattern] = None

    def severity(self, start: str, target: str) -> Optional[str]:
        sev = self._severity(start, target)
        order = ["error", "warning", "note"]
        if sev and self.max_severity and order.index(sev) < order.index(self.max_severity):
            return self.max_severity
        return sev

    def _severity(self, start: str, target: str) -> Optional[str]:
        """'error', 'warning', 'note' or None (does not apply to this upgrade).

        error   - removed between start (exclusive) and target (inclusive): will not build/run.
        note    - behaviour changes in that range: builds, but does something else.
        warning - deprecated at or before target and still present there,
                  or removed only after the target (will break on a later upgrade).
        """
        if distros.between(self.removed, start, target):
            return "error"
        if self.changed and distros.between(self.changed, start, target):
            return self.impact
        if self.removed and distros.at_or_before(self.removed, start):
            return None  # already gone before the start: the code cannot be using it
        if distros.at_or_before(self.deprecated, target):
            return "warning"
        return None

    def when(self) -> str:
        parts = []
        if self.deprecated:
            parts.append(f"deprecated in {self.deprecated}")
        if self.changed:
            parts.append(f"behaviour changed in {self.changed}")
        if self.removed:
            parts.append(f"removed in {self.removed}")
        return ", ".join(parts)


def _load_yaml(name: str):
    text = resources.files("distrohop").joinpath("data", name).read_text(encoding="utf-8")
    return yaml.safe_load(text)


def _header_rule(h: dict) -> Rule:
    old = h["header"]
    new = h.get("replacement")
    if new:
        msg = f"<{old}> was replaced by <{new}>."
    else:
        msg = f"<{old}> no longer exists in {h['package']}; there is no direct replacement header."
    rx = re.compile(r'#\s*include\s*[<"]' + re.escape(old) + r'[>"]')
    fix = {"include": new} if new else None
    rid = "header:" + old
    return Rule(id=rid, files=["cpp"], message=msg, deprecated=h.get("deprecated"),
                removed=h.get("removed"), fix=fix, evidence=[h["evidence"]], header=old, regex=rx)


def load_rules() -> list[Rule]:
    rules = []
    for d in _load_yaml("rules.yaml"):
        r = Rule(**d)
        bad = set(r.files) - FILE_KINDS
        if bad:
            raise ValueError(f"rule {r.id}: unknown file kinds {bad}")
        for v in (r.deprecated, r.removed, r.changed):
            if v is not None:
                distros.index(v)
        if r.pattern:
            flags = re.MULTILINE | (re.DOTALL if r.multiline else 0)
            r.regex = re.compile(r.pattern, flags)
        elif not r.fixer_check:
            raise ValueError(f"rule {r.id}: needs a pattern or a fixer_check")
        rules.append(r)
    ids = [r.id for r in rules]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        raise ValueError(f"duplicate rule ids: {dup}")
    rules += [_header_rule(h) for h in _load_yaml("headers.yaml")]
    return rules
