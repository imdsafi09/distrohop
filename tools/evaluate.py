"""Check distrohop against what real projects changed between their Humble and newest branches.

For each project:
  * errors on the NEW branch (which builds on Lyrical/Rolling) are false alarms, unless the file
    is not built (we report them for a human to look at);
  * errors on the HUMBLE branch whose exact line is gone from the same file on the new branch
    were confirmed by the maintainers' own change; lines still present are listed.
Usage: python tools/evaluate.py research/eval <repo>@<old> <repo>@<new> [...pairs]

The README table came from these pairs, each downloaded with
`gh api repos/<owner>/<repo>/tarball/<branch>` into research/eval/<owner>_<repo>@<branch>:
  ros2/demos humble, lyrical                 ros2/examples humble, lyrical
  ros-perception/pointcloud_to_laserscan humble, rolling
  ros-perception/image_pipeline humble, rolling
  cra-ros-pkg/robot_localization humble-devel, ros2
"""
import sys
from collections import Counter
from pathlib import Path

from distrohop.scan import scan


def norm(s):
    return " ".join(s.split())


def main(root, *dirs):
    root = Path(root)
    pairs = list(zip(dirs[0::2], dirs[1::2]))
    totals = Counter()
    for old, new in pairs:
        fo, _ = scan([root / old], "humble", "lyrical")
        fn, _ = scan([root / new], "humble", "lyrical")
        eo = [f for f in fo if f.severity == "error"]
        en = [f for f in fn if f.severity == "error"]
        confirmed, kept, missing_file = [], [], []
        for f in eo:
            p = root / new / f.source.rel
            if not p.exists():
                missing_file.append(f)
                continue
            lines = {norm(l) for l in p.read_text(errors="replace").splitlines()}
            (kept if norm(f.snippet) in lines else confirmed).append(f)
        print(f"== {old} -> {new}")
        print(f"   humble branch: {len(eo)} errors, {len(fo) - len(eo)} warnings/notes")
        print(f"     changed by maintainers in {new.split('@')[1]}: {len(confirmed)}; "
              f"file gone: {len(missing_file)}; line still there: {len(kept)}")
        for f in kept:
            print(f"       STILL THERE {f.source.rel}:{f.line} [{f.rule.id}] {f.snippet[:90]}")
        print(f"   new branch: {len(en)} errors (possible false alarms), {len(fn) - len(en)} warnings")
        for f in en:
            print(f"       NEW-BRANCH ERROR {f.source.rel}:{f.line} [{f.rule.id}] {f.snippet[:90]}")
        by_rule = Counter(f.rule.id.split(':')[0] if f.rule.header else f.rule.id for f in confirmed)
        print("   confirmed by rule:", dict(by_rule))
        totals.update(old_errors=len(eo), confirmed=len(confirmed), kept=len(kept),
                      gone=len(missing_file), new_errors=len(en))
    print("TOTAL", dict(totals))


if __name__ == "__main__":
    main(*sys.argv[1:])
