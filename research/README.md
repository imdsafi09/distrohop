# research

What the rules were built from. Nothing here is needed to run distrohop.

- `trees/` – file lists of 44 ROS 2 repositories at humble, iron, jazzy, kilted, lyrical and rolling.
  `tools/diff_trees.py` and `tools/build_header_rules.py` turn them into `src/distrohop/data/headers.yaml`.
- `shims/` – the old `.h` headers at each version, used to see which ones only warn and which are gone.
- `src/` – single source files read to settle a version by hand (copies of upstream files, under their
  own licenses). `fetch/` lists where each one came from.
- `changelogs/` – the complete ROS 2 changelogs and release notes, with `*.hits.txt` greps for
  "deprecat" and "remov".
- `prs/` – the upstream pull requests behind the hand-written rules.
- `eval_results.txt` – output of `tools/evaluate.py` on five real projects (see the main README).
  The project sources it ran on are not kept here; `tools/evaluate.py` lists how to get them.
