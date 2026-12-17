"""Run the rules over a workspace and collect findings (with fixes where one is safe)."""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from . import cmake, distros
from .rules import Rule, load_rules
from .sources import Source, load

SEVERITY_ORDER = {"error": 0, "warning": 1, "note": 2}


@dataclass
class Edit:
    start: int
    end: int
    text: str


@dataclass
class Finding:
    rule: Rule
    source: Source
    line: int
    column: int
    severity: str
    snippet: str
    edits: list = field(default_factory=list)   # [Edit] - empty if no automatic fix
    fix_note: str | None = None                 # why there is no fix, or what to check

    @property
    def fixable(self) -> bool:
        return bool(self.edits)


def _include_edit(src: Source, m: re.Match, new_header: str) -> Edit:
    old = m.group(0)
    open_ch = "<" if "<" in old else '"'
    close_ch = ">" if open_ch == "<" else '"'
    head = old[: old.index(open_ch)]
    return Edit(m.start(), m.end(), f"{head}{open_ch}{new_header}{close_ch}")


def _simple_edits(rule: Rule, src: Source, m: re.Match):
    fix = rule.fix or {}
    text = src.text[m.start():m.end()]
    if "include" in fix:
        return [_include_edit(src, m, fix["include"])], None
    if "replace" in fix:
        return [Edit(m.start(), m.end(), fix["replace"])], None
    if "replace_map" in fix:
        new = text
        for k, v in fix["replace_map"].items():
            new = new.replace(k, v)
        return ([Edit(m.start(), m.end(), new)] if new != text else []), None
    if "replace_regex" in fix:
        pairs = fix["replace_regex"]
        if pairs and isinstance(pairs[0], str):
            pairs = [pairs]
        new = text
        for pat, repl in pairs:
            new = re.sub(pat, repl, new)
        if fix.get("unless") and re.search(fix["unless"], new):
            return [], "not fixed automatically: check the value by hand"
        return ([Edit(m.start(), m.end(), new)] if new != text else []), None
    return [], None


def _cmake_fix(rule: Rule, src: Source, m: re.Match):
    name = "ament_target_dependencies" if rule.fix["fixer"] == "ament_target_dependencies" \
        else "rosidl_target_interfaces"
    for call in cmake.calls(src.masked, name):
        if call.start == m.start():
            fn = cmake.fix_ament_target_dependencies if name.startswith("ament") \
                else cmake.fix_rosidl_target_interfaces
            text, note = fn(src.masked, call)
            if text is None:
                return [], f"not fixed automatically: {note}"
            return [Edit(call.start, call.end, text)], note
    return [], "not fixed automatically: could not read the call"


# rclcpp::QoS classes built from exactly these rmw profiles (rclcpp/qos.hpp)
RMW_TO_RCLCPP = {
    "rmw_qos_profile_sensor_data": "rclcpp::SensorDataQoS()",
    "rmw_qos_profile_parameters": "rclcpp::ParametersQoS()",
    "rmw_qos_profile_services_default": "rclcpp::ServicesQoS()",
    "rmw_qos_profile_parameter_events": "rclcpp::ParameterEventsQoS()",
    "rmw_qos_profile_system_default": "rclcpp::SystemDefaultsQoS()",
    "rmw_qos_profile_default": "rclcpp::QoS(10)",
}


def _rmw_qos_fix(src: Source, m: re.Match):
    edits = []
    for t in re.finditer(r"\brmw_qos_profile_\w+\b", src.masked[m.start():m.end()]):
        name = t.group(0)
        a, b = m.start() + t.start(), m.start() + t.end()
        if name in RMW_TO_RCLCPP:
            edits.append(Edit(a, b, RMW_TO_RCLCPP[name]))
        else:
            return [], f"not fixed automatically: {name} is not a standard profile"
    return edits, None


# ------------------------------------------------------------ shared_ptr subscription callbacks

_SP = r"(?:const\s+)?(?P<type>(?:[A-Za-z_]\w*::)+[A-Za-z_]\w*)::SharedPtr|std::shared_ptr\s*<\s*(?P<stype>(?!const\b)[\w:]+)\s*>"
_LAMBDA_PARAM = re.compile(r"\[[^\]]*\]\s*\(\s*(?P<param>(?:" + _SP + r")(?:\s*&)?)\s+\w+\s*(?:,\s*const\s+rclcpp::MessageInfo\s*&\s*\w*\s*)?\)")
_BIND = re.compile(r"&\s*(?:[A-Za-z_]\w*::)+(?P<method>[A-Za-z_]\w*)")
_MUTATES = re.compile(r"\b(?P<var>\w+)->[\w.\[\]>-]*\s*(?:[-+*/|&^]?=(?!=)|\+\+|--)|std::move\s*\(\s*\w+\s*\)")


def _subscription_calls(masked: str):
    for m in re.finditer(r"\bcreate_subscription\s*<", masked):
        # find the argument list: skip template args, then match parentheses
        i = m.end()
        depth = 1
        while i < len(masked) and depth:
            depth += {"<": 1, ">": -1}.get(masked[i], 0)
            i += 1
        while i < len(masked) and masked[i].isspace():
            i += 1
        if i >= len(masked) or masked[i] != "(":
            continue
        j, depth = i + 1, 1
        while j < len(masked) and depth:
            depth += {"(": 1, ")": -1}.get(masked[j], 0)
            j += 1
        yield i, j


def _param_edit(src: Source, start: int, param: str):
    if "::SharedPtr" in param:
        new = param.replace("::SharedPtr", "::ConstSharedPtr")
    else:
        new = re.sub(r"std::shared_ptr\s*<\s*", "std::shared_ptr<const ", param, count=1)
    return Edit(start, start + len(param), new)


def _body_after(masked: str, pos: int) -> str:
    """The {...} body that follows pos (for a lambda or a function definition), or ''."""
    k = masked.find("{", pos)
    semi = masked.find(";", pos)
    if k < 0 or (0 <= semi < k):
        return ""
    depth, j = 0, k
    while j < len(masked):
        depth += {"{": 1, "}": -1}.get(masked[j], 0)
        j += 1
        if depth == 0:
            break
    return masked[k:j]


def sharedptr_callbacks(rule: Rule, sources: list[Source], severity: str):
    """Subscription callbacks that take a non-const shared_ptr to the message."""
    findings = []
    by_pkg = defaultdict(list)
    for s in sources:
        if "cpp" in s.kinds:
            by_pkg[s.package].append(s)
    for pkg_sources in by_pkg.values():
        methods = set()
        for src in pkg_sources:
            for a, b in _subscription_calls(src.masked):
                call = src.masked[a:b]
                for m in _LAMBDA_PARAM.finditer(call):
                    start = a + m.start("param")
                    body = _body_after(src.masked, a + m.end())
                    findings.append(_cb_finding(rule, src, start, m.group("param"), body, severity))
                for m in _BIND.finditer(call):
                    methods.add(m.group("method"))
        if not methods:
            continue
        decl = re.compile(r"\b(?P<name>" + "|".join(map(re.escape, sorted(methods))) +
                          r")\s*\(\s*(?P<param>(?:" + _SP + r"))\s*\w*\s*(?:,\s*const\s+rclcpp::MessageInfo\s*&\s*\w*\s*)?\)")
        # a declaration and its definition must change together, so decide per method name
        occ = defaultdict(list)
        for src in pkg_sources:
            for m in decl.finditer(src.masked):
                body = _body_after(src.masked, m.end())
                occ[m.group("name")].append((src, m.start("param"), m.group("param"), body))
        for name, items in occ.items():
            mutates = any(body and _MUTATES.search(body) for _, _, _, body in items)
            for src, start, param, body in items:
                findings.append(_cb_finding(rule, src, start, param, "x->y = 1;" if mutates else "", severity))
    return findings


def _cb_finding(rule, src, start, param, body, severity):
    line = src.line_of(start)
    f = Finding(rule, src, line, start - src.text.rfind("\n", 0, start), severity, src.line_text(line).strip())
    if body and _MUTATES.search(body):
        f.fix_note = "not fixed automatically: the callback seems to change or move the message"
    else:
        f.edits = [_param_edit(src, start, param)]
    return f


# ------------------------------------------------------------ main entry

def scan(paths, start: str, target: str, only=None, ahead: bool = False, sources=None):
    distros.index(start), distros.index(target)
    if distros.index(start) >= distros.index(target):
        raise ValueError("--to must be a later ROS 2 version than --from")
    rules = load_rules()
    if only:
        rules = [r for r in rules if r.id in only or any(r.id.startswith(o.rstrip("*")) for o in only if o.endswith("*"))]
    if sources is None:
        sources = load(paths)
    findings = []
    for rule in rules:
        sev = rule.severity(start, target)
        if sev is None and ahead:
            later = [v for v in (rule.deprecated, rule.removed) if v and distros.index(v) > distros.index(target)]
            if later:
                sev = "note"
        if sev is None:
            continue
        if rule.fixer_check == "sharedptr_callback":
            findings += sharedptr_callbacks(rule, sources, sev)
            continue
        for src in sources:
            if not (src.kinds & set(rule.files)):
                continue
            if rule.file_requires and not re.search(rule.file_requires, src.masked):
                continue
            for m in rule.regex.finditer(src.masked):
                line = src.line_of(m.start())
                text = src.line_text(line)
                f = Finding(rule, src, line, m.start() - src.text.rfind("\n", 0, m.start()), sev, text.strip())
                if rule.fix:
                    if rule.fix.get("fixer") == "rmw_qos":
                        f.edits, f.fix_note = _rmw_qos_fix(src, m)
                    elif "fixer" in rule.fix:
                        f.edits, f.fix_note = _cmake_fix(rule, src, m)
                    else:
                        f.edits, f.fix_note = _simple_edits(rule, src, m)
                findings.append(f)
    # a hand-written rule beats a generated header rule on the same line
    hand = {(f.source.rel, f.line) for f in findings if not f.rule.header}
    findings = [f for f in findings if not (f.rule.header and (f.source.rel, f.line) in hand)]
    findings.sort(key=lambda f: (f.source.rel, f.line, SEVERITY_ORDER[f.severity], f.rule.id))
    return findings, sources
