"""Run the test-suite and build the requirement -> test -> result matrix.

    python scripts/gen_traceability.py        (writes docs/evidence/traceability_matrix.md and test_results.txt)

Tests declare what they cover in their names: test_fr03_..., test_nfr07_..., test_fr01_fr02_...
"""
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "docs/evidence"
xml = EV / "junit.xml"
r = subprocess.run([sys.executable, "-m", "pytest", "-q", f"--junitxml={xml}", "-p", "no:cacheprovider", "-s"], cwd=ROOT, capture_output=True, text=True)
(EV / "test_results.txt").write_text(r.stdout[-6000:])
cov = defaultdict(lambda: [0, 0, []])
for tc in ET.parse(xml).getroot().iter("testcase"):
    name = tc.get("name")
    failed = tc.find("failure") is not None or tc.find("error") is not None
    base = name.split("[")[0]
    for kind, num in re.findall(r"(?<![a-z])(n?fr)(\d\d)", base):
        key = f"{'NFR' if kind == 'nfr' else 'FR'}-{num}"
        cov[key][0] += 1
        cov[key][1] += 0 if failed else 1
        if base not in cov[key][2]:
            cov[key][2].append(base)
rows = ["| Requirement | Tests | Passing | Test functions |", "|---|---|---|---|"]
for k in sorted(cov, key=lambda x: (x.startswith("NFR"), x)):
    n, p, names = cov[k]
    rows.append(f"| {k} | {n} | {p} | {', '.join(f'`{x}`' for x in names)} |")
out = "\n".join(rows)
(EV / "traceability_matrix.md").write_text("# Requirement-to-test matrix (generated)\n\n" + out + "\n")
print(out)
print(r.stdout.strip().splitlines()[-1])
