"""Find the files of a ROS 2 workspace, decide what kind each one is, and blank out comments.

Comments are replaced by spaces (newlines kept) so that offsets and line numbers in the
masked text match the original file exactly.
"""
from __future__ import annotations

import io
import os
import re
import tokenize
from dataclasses import dataclass, field
from pathlib import Path

SKIP_DIRS = {".git", ".hg", ".svn", "build", "install", "log", ".venv", "venv", "node_modules",
             "__pycache__", ".tox", ".mypy_cache", ".pytest_cache", ".idea", ".vscode"}

CPP_EXT = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx", ".ipp", ".tpp", ".inl"}
URDF_EXT = {".urdf", ".xacro", ".sdf", ".world", ".gazebo"}
ENV_EXT = {".sh", ".bash", ".zsh", ".env", ".service"}
MAX_BYTES = 2_000_000


@dataclass
class Source:
    path: Path
    rel: str
    kinds: set
    text: str
    masked: str = ""
    package: str | None = None  # directory of the nearest package.xml
    _lines: list = field(default_factory=list, repr=False)

    def line_of(self, offset: int) -> int:
        if not self._lines:
            starts, pos = [0], 0
            for line in self.text.splitlines(keepends=True):
                pos += len(line)
                starts.append(pos)
            self._lines = starts
        import bisect
        return bisect.bisect_right(self._lines, offset)

    def line_text(self, lineno: int) -> str:
        lines = self.text.splitlines()
        return lines[lineno - 1] if 0 < lineno <= len(lines) else ""


def classify(path: Path) -> set:
    name = path.name
    low = name.lower()
    ext = path.suffix.lower()
    parts = {p.lower() for p in path.parts[:-1]}
    kinds = set()
    if ext in CPP_EXT:
        kinds.add("cpp")
    if ext == ".py":
        kinds.add("python")
    if name == "CMakeLists.txt" or ext == ".cmake":
        kinds.add("cmake")
    if name == "package.xml":
        kinds.add("package_xml")
    if (low.endswith((".launch.py", ".launch.xml", ".launch.yaml", ".launch.yml", ".launch"))
            or ("launch" in parts and ext in {".py", ".xml", ".yaml", ".yml"})):
        kinds.add("launch")
    if (ext in ENV_EXT or low.startswith("dockerfile") or low in {".bashrc", ".profile", "makefile"}
            or low.startswith("docker-compose") or low.startswith("compose.")
            or (".github" in parts and ext in {".yml", ".yaml"})):
        kinds.add("env")
    if ext in URDF_EXT or low.endswith(".urdf.xacro"):
        kinds.add("urdf")
    return kinds


def mask(text: str, kinds: set) -> str:
    if "python" in kinds:
        return _mask_python(text)
    if "cpp" in kinds:
        return _mask_c(text)
    if kinds & {"package_xml", "urdf"} or (kinds == {"launch"} and text.lstrip().startswith("<")):
        return _mask_xml(text)
    if kinds & {"cmake", "env", "launch"}:
        return _mask_hash(text)
    return text


def _blank(s: str) -> str:
    return "".join(c if c == "\n" else " " for c in s)


def _mask_c(text: str) -> str:
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(_blank(text[i:j])); i = j
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(_blank(text[i:j])); i = j
        elif c == "R" and text.startswith('R"', i) and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")):
            m = re.match(r'R"([^(\s]{0,16})\(', text[i:])
            if m:
                end = text.find(")" + m.group(1) + '"', i)
                j = n if end < 0 else end + len(m.group(1)) + 2
                out.append(text[i:j]); i = j
            else:
                out.append(c); i += 1
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(text[i:j]); i = j
        else:
            out.append(c); i += 1
    return "".join(out)


def _mask_python(text: str) -> str:
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return _mask_hash(text)
    lines = text.splitlines(keepends=True)
    starts, pos = [0], 0
    for line in lines:
        pos += len(line)
        starts.append(pos)
    chars = list(text)
    for t in toks:
        if t.type == tokenize.COMMENT:
            a = starts[t.start[0] - 1] + t.start[1]
            b = starts[t.end[0] - 1] + t.end[1]
            for k in range(a, b):
                if chars[k] != "\n":
                    chars[k] = " "
    return "".join(chars)


def _mask_hash(text: str) -> str:
    out = []
    for line in text.splitlines(keepends=True):
        q, cut = None, None
        for k, ch in enumerate(line):
            if q:
                if ch == q:
                    q = None
            elif ch in "\"'":
                q = ch
            elif ch == "#" and (k == 0 or line[k - 1] in " \t"):
                cut = k
                break
        if cut is None:
            out.append(line)
        else:
            body = line[cut:]
            out.append(line[:cut] + _blank(body.rstrip("\n")) + ("\n" if body.endswith("\n") else ""))
    return "".join(out)


def _mask_xml(text: str) -> str:
    return re.sub(r"<!--.*?-->", lambda m: _blank(m.group(0)), text, flags=re.DOTALL)


def walk(paths, follow_symlinks=False):
    """Yield (Path, root) for candidate files under the given paths."""
    for root in paths:
        root = Path(root)
        if root.is_file():
            yield root, root.parent
            continue
        for dirpath, dirnames, filenames in os.walk(root, followlinks=follow_symlinks):
            # COLCON_IGNORE / AMENT_IGNORE mark folders colcon skips
            if "COLCON_IGNORE" in filenames or "AMENT_IGNORE" in filenames:
                dirnames[:] = []
                continue
            dirnames[:] = sorted(d for d in dirnames
                                 if d not in SKIP_DIRS and (not d.startswith(".") or d == ".github"))
            for f in sorted(filenames):
                yield Path(dirpath) / f, root


def load(paths) -> list[Source]:
    sources = []
    for p, root in walk(paths):
        kinds = classify(p)
        if not kinds:
            continue
        try:
            if p.stat().st_size > MAX_BYTES:
                continue
            raw = p.read_bytes()
        except OSError:
            continue
        if b"\0" in raw[:4096]:
            continue
        text = raw.decode("utf-8", errors="replace")
        try:
            rel = str(p.relative_to(root)) if root != p.parent or not p.is_file() else p.name
        except ValueError:
            rel = str(p)
        src = Source(path=p, rel=rel.replace("\\", "/"), kinds=kinds, text=text)
        src.masked = mask(text, kinds)
        src.package = _package_dir(p)
        sources.append(src)
    return sources


_pkg_cache: dict = {}


def _package_dir(p: Path):
    d = p.parent
    chain = []
    while True:
        if d in _pkg_cache:
            res = _pkg_cache[d]
            break
        chain.append(d)
        if (d / "package.xml").is_file():
            res = str(d)
            break
        if d.parent == d:
            res = None
            break
        d = d.parent
    for c in chain:
        _pkg_cache[c] = res
    return res
