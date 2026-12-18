"""Assemble release/ for a public repo: code, prompts, saved outputs, results, paper. No raw listings,
no personal notes. Scans the copied files for leftover phone numbers and emails and refuses if any are found.
Does not run git and publishes nothing."""
import re, shutil, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "release"
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir()
for d in ("scripts", "prompts", "tests", "outputs", "results"):
    shutil.copytree(ROOT / d, OUT / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "make_walkthrough_docx.py", "statuses.json", "claims.json"))
(OUT / "paper").mkdir()
for f in ("main.tex", "main.pdf", "references.bib", "macros.tex", "sec_intro.tex", "sec_related.tex",
          "sec_data.tex", "sec_method.tex", "sec_results.tex", "results_prose.tex", "sec_discussion.tex", "sec_ai.tex",
          "sec_limits.tex", "sec_conclusion.tex", "abstract.tex", "planted_prose.tex", "review_prose.tex", "review_method.tex",
          "review_limit.tex"):
    shutil.copy(ROOT / "paper" / f, OUT / "paper" / f)
for d in ("figures", "tables"):
    shutil.copytree(ROOT / "paper" / d, OUT / "paper" / d)
shutil.copy(ROOT / "REPO_README.md", OUT / "README.md")
shutil.copy(ROOT / "AI_TOOLS_NOTE.md", OUT / "AI_TOOLS.md")
(OUT / ".gitignore").write_text("data/\n__pycache__/\n*.pyc\n.env\n")
(OUT / "LICENSE").write_text("MIT License\n\nCopyright (c) 2026 Joeb Rahman\n\nPermission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the \"Software\"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:\n\nThe above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.\n\nTHE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.\n")

PHONE = re.compile(r"(?<!\d)\(?\d{3}\)?[\s.\-]\d{3}[\s.\-]\d{4}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", re.I)
VIN = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")
# redact identifiers that can survive inside saved quotes (source files and LaTeX are left alone)
for f in list((OUT / "outputs").rglob("*")) + list((OUT / "results").rglob("*")):
    if f.is_file() and f.suffix in (".jsonl", ".json"):
        s = f.read_text(errors="replace")
        s = VIN.sub("[vin]", PHONE.sub("[phone]", EMAIL.sub("[email]", s)))
        f.write_text(s)

(OUT / 'labels').mkdir(exist_ok=True)
for n in ('labels.json', 'review_labels.json'):
    shutil.copy(ROOT / 'data' / n, OUT / 'labels' / n)

bad = []
for f in OUT.rglob("*"):
    if f.is_file() and "tests" not in f.relative_to(OUT).parts and f.suffix in (".jsonl", ".json", ".txt", ".md", ".tex", ".py", ".csv"):
        t = f.read_text(errors="replace")
        for name, rx in (("phone", PHONE), ("email", EMAIL), ("vin", VIN)):
            for m in rx.finditer(t):
                if name == "email" and m[0].endswith((".tex", ".py")):
                    continue
                bad.append((f.relative_to(OUT), name, m[0][:30]))
for b in bad[:40]:
    print("FOUND", b)
print("files:", sum(1 for f in OUT.rglob("*") if f.is_file()), "| leftovers:", len(bad))
if bad:
    sys.exit(1)

# submission zip: what the assignment asks for plus what is needed to rerun it (the report PDF is uploaded separately)
SKIP = {"LICENSE", ".gitignore", "paper/main.pdf", "scripts/profile_data.py", "scripts/check_claims_keywords.py",
        "scripts/review_dev.py", "scripts/export_release.py"}
with zipfile.ZipFile(ROOT / "Rahman_B365_makeup_code.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(OUT.rglob("*")):
        if f.is_file() and str(f.relative_to(OUT)) not in SKIP:
            z.write(f, f.relative_to(OUT))
