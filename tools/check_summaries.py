#!/usr/bin/env python3
"""List PubMed articles without a short summary in data/summaries.json.

    python3 tools/check_summaries.py            prints missing PMIDs (exit 0)
    python3 tools/check_summaries.py --issue    writes issue.md (title, PubMed link, abstract) for the workflow

An entry with value null means: intentionally no summary.
"""
import json
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pubmed_update import get  # noqa: E402  (same fetch helper incl. curl fallback)

ROOT = Path(__file__).resolve().parents[1]


def main():
    pubs = json.loads((ROOT / "data" / "pubmed.json").read_text())
    summaries = json.loads((ROOT / "data" / "summaries.json").read_text())
    missing = [p for p in pubs if p["pmid"] not in summaries]
    if not missing:
        print("All PubMed articles have a short summary.")
        return 0
    for p in missing:
        print(f"missing: PMID {p['pmid']} {p['title'][:80]}")
    if "--issue" in sys.argv:
        import xml.etree.ElementTree as ET
        xml = get("efetch.fcgi", id=",".join(p["pmid"] for p in missing), retmode="xml")
        abstracts = {}
        for art in ET.fromstring(xml).findall("PubmedArticle"):
            pmid = art.findtext("MedlineCitation/PMID")
            abstracts[pmid] = "\n".join("".join(x.itertext()) for x in art.findall(".//Abstract/AbstractText"))
        lines = ["New PubMed article(s) without a short summary («In brief» / «In Kürze»).",
                 "Please add an entry per PMID to `data/summaries.json`: aim, primary outcome and main result, each in EN and DE (style sczx, 95% CI where reported).", ""]
        for p in missing:
            lines += [f"### PMID {p['pmid']}: {p['title']}",
                      f"https://pubmed.ncbi.nlm.nih.gov/{p['pmid']}/", "",
                      abstracts.get(p["pmid"], "(no abstract)"), ""]
        (ROOT / "issue.md").write_text("\n".join(lines))
        (ROOT / "issue_title.txt").write_text("Short summary missing: PMID " + ", ".join(p["pmid"] for p in missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
