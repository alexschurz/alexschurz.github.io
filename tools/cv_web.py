#!/usr/bin/env python3
"""Render the web versions of the CV (no phone number) from sczx-personal/CV.

    python3 tools/cv_web.py [path/to/sczx-personal/CV]

Writes shared/CV_Alexander_Schurz.pdf (English) and shared/CV_Alexander_Schurz_de.pdf,
without phone number and without the ZHAW logo in the header.
Run locally after a CV update in sczx-personal, then commit the PDFs.
Needs Quarto with TinyTeX (xelatex).
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "sczx-personal" / "CV"
JOBS = {"CV_Schurz_eng.qmd": "CV_Alexander_Schurz.pdf", "CV_Schurz_de.qmd": "CV_Alexander_Schurz_de.pdf",
        "CV_Schurz_kompakt_eng.qmd": "CV_Alexander_Schurz_short.pdf", "CV_Schurz_kompakt_de.qmd": "CV_Alexander_Schurz_kurz_de.pdf"}
# Safety net after removal: a hit stops the build (no phone, address or birth date online).
FORBIDDEN = [
    re.compile(r"\+41[\s\d]{9,}|\b0\d{2}[ ]\d{3}[ ]\d{2}[ ]\d{2}\b"),                 # phone numbers
    re.compile(r"\b\w+(strasse|gasse|weg|platz)\s+\d+", re.I),                        # street + number
    re.compile(r"\bPostfach\b|\bCH-\d{4}\b|\b\d{4}\s+(Winterthur|Bern|Zürich|Muri)\b", re.I),  # postcode
    re.compile(r"geboren|date of birth|Geburtsdatum:", re.I),
]
PRIVATE = [re.compile(r"^\s*T(\.\\ | )\+41[\d ]+\\\\\s*$")]  # phone line in the header (EN «T +41», DE «T.\ +41»)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "CV"
        shutil.copytree(SRC, work, ignore=shutil.ignore_patterns("*.pdf"))
        # web version without the ZHAW logo in the header (sczx, 29.11.2026); the CV for proposals keeps it
        pre = work / "_tools" / "cv-preamble.tex"
        t = pre.read_text()
        logo = "\\includegraphics[height=1.05cm]{_tools/logo_zhaw_wig.png}"
        if logo not in t:
            sys.exit("Stop: ZHAW logo line not found in cv-preamble.tex; check tools/cv_web.py.")
        pre.write_text(t.replace(logo, ""))
        for qmd, out in JOBS.items():
            f = work / qmd
            lines = f.read_text().splitlines()
            kept = [l for l in lines if not any(p.match(l) for p in PRIVATE)]
            if len(kept) == len(lines) and "kompakt" not in qmd:
                print(f"Warning: no phone line found in {qmd}; check the header.")
            body = "\n".join(kept)
            hits = [m.group(0) for p in FORBIDDEN for m in p.finditer(body)]
            if hits:
                sys.exit(f"Stop: private details in {qmd}: {hits[:5]}. "
                         "No phone numbers, addresses or birth dates on the public website.")
            f.write_text(body + "\n")
            subprocess.run(["quarto", "render", qmd, "--to", "pdf"], cwd=work, check=True)
            pdf = next(work.glob(qmd.replace(".qmd", ".pdf")))
            shutil.copy(pdf, ROOT / "shared" / out)
            print(f"written: shared/{out}")


if __name__ == "__main__":
    main()
