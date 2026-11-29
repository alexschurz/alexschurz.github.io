#!/usr/bin/env python3
"""Fetch publications of Alexander Philipp Schurz from PubMed and write data/pubmed.json.

Runs weekly in GitHub Actions (.github/workflows/publish.yml) and locally:
    python3 tools/pubmed_update.py
If PubMed is unreachable, the existing data/pubmed.json stays untouched.
Errata, retractions notices and comments are skipped. Entries in EXCLUDE_PMIDS
(e.g. a namesake) are dropped.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

QUERY = "Schurz AP[au]"
EXCLUDE_PMIDS = {"32370922", "26814317", "26725178"}  # namesake (dentistry, Schürz A)
SKIP_TYPES = {"Published Erratum", "Retraction of Publication", "Comment", "Editorial"}
BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
OUT = Path(__file__).resolve().parents[1] / "data" / "pubmed.json"
MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def get(endpoint, **params):
    params.update(tool="alexschurz-website", db="pubmed")
    url = BASE + endpoint + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "academic-website-pubmed-sync"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read()
    except urllib.error.URLError:
        # local Python without system certificates (e.g. macOS + proxy): use curl
        import subprocess
        return subprocess.run(["curl", "-sfL", "--max-time", "30", "-A", "academic-website-pubmed-sync", url],
                              capture_output=True, check=True).stdout


def text(el, path, default=""):
    x = el.find(path)
    return "".join(x.itertext()).strip() if x is not None else default


def parse(article):
    med = article.find("MedlineCitation")
    art = med.find("Article")
    pmid = text(med, "PMID")
    types = {t.text for t in art.findall("PublicationTypeList/PublicationType")}
    if types & SKIP_TYPES and "Journal Article" not in types:
        return None
    authors = []
    for a in art.findall("AuthorList/Author"):
        if a.find("CollectiveName") is not None:
            authors.append(text(a, "CollectiveName"))
            continue
        last, ini = text(a, "LastName"), text(a, "Initials")
        authors.append(f"{last} {ini}".strip())
    j = art.find("Journal")
    issue = j.find("JournalIssue")
    year = text(issue, "PubDate/Year") or text(issue, "PubDate/MedlineDate")[:4]
    month = MONTHS.get(text(issue, "PubDate/Month")[:3], 0)
    # electronic date first, when present (online-first articles)
    edate = art.find("ArticleDate")
    if edate is not None and text(edate, "Year"):
        year, month = text(edate, "Year"), int(text(edate, "Month") or 0)
    doi = ""
    for aid in article.findall("PubmedData/ArticleIdList/ArticleId"):
        if aid.get("IdType") == "doi":
            doi = (aid.text or "").strip()
    for eid in art.findall("ELocationID"):
        if eid.get("EIdType") == "doi" and not doi:
            doi = (eid.text or "").strip()
    pmc = ""
    for aid in article.findall("PubmedData/ArticleIdList/ArticleId"):
        if aid.get("IdType") == "pmc":
            pmc = (aid.text or "").strip()
    return {
        "pmid": pmid,
        "title": text(art, "ArticleTitle").rstrip("."),
        "authors": authors,
        "journal": text(j, "ISOAbbreviation") or text(j, "Title"),
        "journal_full": text(j, "Title"),
        "year": year,
        "month": month,
        "volume": text(issue, "Volume"),
        "issue": text(issue, "Issue"),
        "pages": text(art, "Pagination/MedlinePgn"),
        "doi": doi,
        "pmc": pmc,
        "types": sorted(types),
    }


def main():
    try:
        ids = json.loads(get("esearch.fcgi", term=QUERY, retmax=500, retmode="json"))["esearchresult"]["idlist"]
        time.sleep(0.4)
        xml = get("efetch.fcgi", id=",".join(ids), retmode="xml") if ids else b"<PubmedArticleSet/>"
    except Exception as e:  # keep the last good file
        print(f"PubMed not reachable ({e}); data/pubmed.json unchanged.", file=sys.stderr)
        return 0
    pubs = []
    for art in ET.fromstring(xml).findall("PubmedArticle"):
        p = parse(art)
        if p and p["pmid"] not in EXCLUDE_PMIDS:
            pubs.append(p)
    pubs.sort(key=lambda p: (p["year"], p["month"], p["pmid"]), reverse=True)
    OUT.parent.mkdir(exist_ok=True)
    (OUT.parent / "pubmed_checked.txt").write_text(__import__("datetime").date.today().isoformat() + "\n")
    new = json.dumps(pubs, ensure_ascii=False, indent=1)
    if OUT.exists() and OUT.read_text() == new:
        print(f"PubMed: {len(pubs)} articles, no change.")
    else:
        OUT.write_text(new)
        print(f"PubMed: {len(pubs)} articles written to {OUT.name}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
