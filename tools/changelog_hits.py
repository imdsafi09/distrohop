"""Pull deprecate/remove/rename entries per package out of ROS 2 complete changelogs."""
import re, pathlib, sys
for d in ["Iron-Irwini", "Jazzy-Jalisco", "Kilted-Kaiju", "Lyrical-Luth"]:
    t = pathlib.Path(f"research/changelogs/{d}.rst").read_text(encoding="utf8")
    pkg, hits, seen = None, [], set()
    for line in t.splitlines():
        m = re.match(r"^`([A-Za-z0-9_]+) <https?://[^>]+>`__\s*$", line)
        if m: pkg = m.group(1); continue
        mm = re.match(r"^\*\s+(.*)", line)
        if mm and pkg and re.search(r"\b(deprecat|remov|renam|drop|delet)", mm.group(1), re.I):
            txt = re.sub(r"\s*\(`#\d+.*$", "", mm.group(1))
            key = (pkg, txt)
            if key not in seen:
                seen.add(key); hits.append(f"{pkg}\t{txt}")
    pathlib.Path(f"research/changelogs/{d}.hits.txt").write_text("\n".join(hits), encoding="utf8")
    print(d, len(hits))
