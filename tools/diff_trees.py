"""Compare file lists of ROS 2 repos across distros: which public headers / python modules vanish."""
import sys, re, collections, pathlib, json
ORDER = ["humble", "jazzy", "kilted", "lyrical", "master", "rolling"]
d = pathlib.Path(sys.argv[1])
by_repo = collections.defaultdict(dict)
for f in d.glob("*.txt"):
    repo, br = f.stem.split("@")
    by_repo[repo][br] = set(f.read_text().split())

def headers(paths):
    out = {}
    for p in paths:
        m = re.search(r"(?:^|/)include/(.+\.(?:h|hpp))$", p)
        if m:
            inc = m.group(1)
            # ROS 2 packages often use include/<pkg>/<pkg>/x.hpp (humble+ layout)
            out.setdefault(inc, p)
    return out

def pymods(paths):
    out = {}
    for p in paths:
        if p.endswith(".py") and "/include/" not in p and "setup.py" not in p and "/launch/" not in p.split("/",1)[-1][:0]:
            parts = p[:-3].split("/")
            # module path = from first dir that is a python package name equal to parent pkg dir
            if len(parts) >= 3 and parts[1] == parts[0]:
                mod = ".".join(parts[1:])
            elif len(parts) >= 2:
                mod = ".".join(parts[1:]) if parts[0] != parts[1] else ".".join(parts)
            else:
                continue
            out[mod.replace(".__init__", "")] = p
    return out

result = []
for repo, brs in sorted(by_repo.items()):
    seq = [b for b in ORDER if b in brs]
    if "lyrical" in seq and "master" in seq: seq.remove("master")
    if "rolling" in seq: seq.remove("rolling")  # rolling = next distro, not lyrical
    for kind, fn in (("header", headers), ("python", pymods)):
        sets = {b: fn(brs[b]) for b in seq}
        base = sets[seq[0]]
        for name in sorted(base):
            for prev, b in zip(seq, seq[1:]):
                if name in sets[prev] and name not in sets[b]:
                    alt = None
                    if kind == "header" and name.endswith(".h") and name[:-2] + ".hpp" in sets[b]:
                        alt = name[:-2] + ".hpp"
                    result.append(dict(repo=repo, kind=kind, name=name, gone_in=b, last=prev, replacement=alt, path=base[name]))
                    break
json.dump(result, open(sys.argv[2], "w"), indent=1)
c = collections.Counter((r["repo"], r["kind"], r["gone_in"]) for r in result)
for k, v in sorted(c.items()): print(*k, v)
