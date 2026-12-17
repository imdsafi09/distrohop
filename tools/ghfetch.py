"""Fetch raw files from GitHub with the gh CLI, in parallel. Input lines: owner/repo ref path [outfile]."""
import subprocess, sys, pathlib, concurrent.futures as cf
GH = r"C:\Users\imads\AppData\Local\Programs\gh-cli\Program Files\GitHub CLI\gh.exe"
def get(repo, ref, path):
    r = subprocess.run([GH, "api", f"repos/{repo}/contents/{path}?ref={ref}", "-H", "Accept: application/vnd.github.raw"],
                       capture_output=True, stdin=subprocess.DEVNULL)
    return r.stdout if r.returncode == 0 else None
def main(listfile, outdir):
    out = pathlib.Path(outdir); out.mkdir(parents=True, exist_ok=True)
    jobs = []
    for line in open(listfile):
        parts = line.split()
        if len(parts) < 3: continue
        repo, ref, path = parts[:3]
        name = parts[3] if len(parts) > 3 else f"{repo.replace('/','_')}@{ref}@{path.replace('/','_')}"
        if (out / name).exists() and (out / name).stat().st_size: continue
        jobs.append((repo, ref, path, name))
    with cf.ThreadPoolExecutor(10) as ex:
        futs = {ex.submit(get, r, b, p): n for r, b, p, n in jobs}
        miss = 0
        for f in cf.as_completed(futs):
            data = f.result()
            if data: (out / futs[f]).write_bytes(data)
            else: miss += 1
    print(f"fetched {len(jobs)-miss}/{len(jobs)}")
if __name__ == "__main__": main(*sys.argv[1:3])
