"""A small CMake command reader and the two CMake fixers.

Only what the fixers need: find `name(...)` calls with their exact span, split their
arguments, and resolve plain `set(VAR a b c)` lists from the same file.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

ROS_NAME = re.compile(r"^[a-z][a-z0-9_]*$")

# Non-ROS CMake packages: what to link instead of ament_target_dependencies' guesswork.
# A value of None means "no modern target: keep the old include/library variables".
SYSTEM_PACKAGES = {
    "Eigen3": "Eigen3::Eigen",
    "OpenCV": "${OpenCV_LIBS}",
    "Threads": "Threads::Threads",
    "OpenMP": "OpenMP::OpenMP_CXX",
    "yaml-cpp": "${YAML_CPP_LIBRARIES}",
    "yaml_cpp_vendor": "${YAML_CPP_LIBRARIES}",
    "fmt": "fmt::fmt",
    "spdlog": "spdlog::spdlog",
    "TBB": "TBB::tbb",
    "Ceres": "Ceres::ceres",
    "GTSAM": "gtsam",
    "Sophus": "Sophus::Sophus",
    "nlohmann_json": "nlohmann_json::nlohmann_json",
}


@dataclass
class Call:
    name: str
    start: int      # offset of the command name
    end: int        # offset just after ')'
    args: list      # [(text, start, end)]
    indent: str


def _skip_quoted(text, i):
    j = i + 1
    while j < len(text) and text[j] != '"':
        j += 2 if text[j] == "\\" else 1
    return j + 1


def calls(masked: str, name: str | None = None):
    """Yield Call objects for every command (or only `name`) in the masked CMake text."""
    pat = re.compile(r"(?m)^([ \t]*)([A-Za-z_][A-Za-z0-9_]*)[ \t]*\(") if name is None else \
        re.compile(r"(?mi)^([ \t]*)(" + re.escape(name) + r")[ \t]*\(")
    for m in pat.finditer(masked):
        i, depth = m.end(), 1
        args, cur, cur_start = [], [], None
        while i < len(masked) and depth:
            c = masked[i]
            if c == '"':
                j = _skip_quoted(masked, i)
                if cur_start is None:
                    cur_start = i
                cur.append(masked[i:j]); i = j
                continue
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            if c.isspace() and depth == 1:
                if cur:
                    args.append(("".join(cur), cur_start, i)); cur, cur_start = [], None
            else:
                if cur_start is None:
                    cur_start = i
                cur.append(c)
            i += 1
        if cur:
            args.append(("".join(cur), cur_start, i))
        if depth == 0:
            yield Call(m.group(2), m.start(2), i + 1, args, m.group(1))


def simple_sets(masked: str) -> dict:
    """VAR -> list of values for plain set(VAR a b c) calls (last one wins; no CACHE/PARENT_SCOPE)."""
    out = {}
    for c in calls(masked, "set"):
        vals = [a[0] for a in c.args]
        if not vals:
            continue
        var, rest = vals[0], vals[1:]
        if any(v in {"CACHE", "PARENT_SCOPE"} for v in rest):
            continue
        out[var] = rest
    return out


def expand(values, sets, depth=0):
    """Expand ${VAR} items from simple sets. Returns None if something can't be resolved."""
    out = []
    for v in values:
        m = re.fullmatch(r"\$\{([A-Za-z0-9_]+)\}", v)
        if m:
            if m.group(1) not in sets or depth > 5:
                return None
            sub = expand(sets[m.group(1)], sets, depth + 1)
            if sub is None:
                return None
            out += sub
        elif "${" in v:
            return None
        else:
            out.append(v.strip('"'))
    return out


def link_keyword(masked: str, target: str, call_start: int) -> str | None:
    """Pick the target_link_libraries signature that won't clash with other calls on the target.

    CMake refuses to mix the keyword (PUBLIC/PRIVATE/INTERFACE) and plain signatures on one
    target. ament_target_dependencies() without a keyword used the plain one, so that is the
    default; if another call already uses keywords, use PUBLIC.
    """
    for c in calls(masked, "target_link_libraries"):
        if c.start == call_start or not c.args or c.args[0][0] != target:
            continue
        if any(a[0] in {"PUBLIC", "PRIVATE", "INTERFACE", "LINK_PUBLIC", "LINK_PRIVATE"} for a in c.args[1:]):
            return "PUBLIC"
    return None


def _format_tll(indent, target, keyword, items):
    head = f"target_link_libraries({target}" + (f" {keyword}" if keyword else "")
    if len(items) <= 1 and len(head) + sum(len(i) + 1 for i in items) < 90:
        return head + "".join(" " + i for i in items) + ")"
    inner = indent + "  "
    return head + "\n" + "".join(f"{inner}{i}\n" for i in items) + f"{indent})"


def fix_ament_target_dependencies(masked: str, call: Call):
    """Return (replacement_text, note) or (None, reason)."""
    raw = [a[0] for a in call.args]
    if not raw:
        return None, "empty call"
    target, rest = raw[0], raw[1:]
    system = False
    keyword = None
    if rest and rest[0] == "SYSTEM":
        system, rest = True, rest[1:]
    if rest and rest[0] in {"PUBLIC", "INTERFACE"}:
        keyword, rest = rest[0], rest[1:]
    pkgs = expand(rest, simple_sets(masked))
    if pkgs is None:
        return None, "a package list variable could not be resolved in this file"
    if keyword is None:
        keyword = link_keyword(masked, target, call.start)
    items, legacy = [], []
    for p in dict.fromkeys(pkgs):
        if p in SYSTEM_PACKAGES:
            items.append(SYSTEM_PACKAGES[p])
        elif ROS_NAME.match(p):
            items.append("${" + p + "_TARGETS}")
        else:
            legacy.append(p)
    text = _format_tll(call.indent, target, keyword, items) if items else ""
    for p in legacy:
        kw = keyword or "PUBLIC"
        inc = f"target_include_directories({target}{' SYSTEM' if system else ''} {kw} ${{{p}_INCLUDE_DIRS}})"
        lib = f"target_link_libraries({target}{' ' + keyword if keyword else ''} ${{{p}_LIBRARIES}})"
        text += ("\n" + call.indent if text else "") + inc + "\n" + call.indent + lib
    note = None
    if legacy:
        note = ("no CMake target known for " + ", ".join(legacy)
                + "; kept its _INCLUDE_DIRS/_LIBRARIES variables - check them")
    return text, note


def fix_rosidl_target_interfaces(masked: str, call: Call):
    raw = [a[0] for a in call.args]
    if len(raw) < 3:
        return None, "unexpected arguments"
    target, pkg, ts = raw[0], raw[1], raw[2].strip('"')
    var = "cpp_typesupport_target" if ts == "rosidl_typesupport_cpp" else re.sub(r"\W", "_", ts) + "_target"
    keyword = link_keyword(masked, target, call.start)
    ind = call.indent
    text = (f"rosidl_get_typesupport_target({var} {pkg} {ts})\n"
            f"{ind}target_link_libraries({target}{' ' + keyword if keyword else ''} \"${{{var}}}\")")
    return text, None
