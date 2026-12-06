"""Print the R packages referenced by R/*.R (library(), require(), requireNamespace(), pkg::fn).

Used by post-create.sh so the container installs whatever the repo's R scripts need,
without keeping a hand-maintained package list in sync.
"""
import pathlib
import re
import sys

BASE = {"base", "stats", "utils", "methods", "graphics", "grDevices", "datasets",
        "tools", "parallel", "grid", "splines", "stats4", "tcltk", "compiler"}

CALL = re.compile(r"\b(?:library|require|requireNamespace)\s*\(\s*[\"']?([A-Za-z][A-Za-z0-9.]*)")
NS = re.compile(r"\b([A-Za-z][A-Za-z0-9.]*):::?")

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "R")
pkgs = set()
for f in sorted(root.rglob("*.[Rr]")):
    for line in f.read_text(errors="ignore").splitlines():
        code = line.split("#", 1)[0]
        pkgs.update(CALL.findall(code))
        pkgs.update(NS.findall(code))
for p in sorted(pkgs - BASE):
    print(p)
