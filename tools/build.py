#!/usr/bin/env python3
"""Build the bilingual website into _site/ (English) and _site/de/ (German).

    python3 tools/build.py            render everything
    python3 tools/build.py --prepare  only copy assets and write the generated partials

Steps: copy shared/ into en/assets and de/assets, write the contact buttons
(_links.html) and the publication list (_publications.html) for each language
from data/*.json, render both Quarto projects and merge them into _site/.
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGS = ("en", "de")
ME = re.compile(r"^Schurz A(P)?$")

T = {
    "en": {
        "peer": "Peer-reviewed journal articles",
        "notpeer": "Non-peer-reviewed publications", "thesis": "PhD thesis", "reports": "Reports",
        "stats": "{n} peer-reviewed articles, {f} as first author",
        "updated": "Updated automatically from PubMed, last check {d}.",
        "full": "Full text (PMC)",
        "tags": {"Systematic Review": "Systematic review", "Meta-Analysis": "Meta-analysis",
                 "Clinical Trial Protocol": "Protocol", "dce": "Discrete choice experiment"},
        "mail_work": "ZHAW e-mail", "mail_private": "Personal e-mail", "zhaw": "ZHAW profile",
        "open": "Open",
    },
    "de": {
        "peer": "Peer-reviewte Zeitschriftenartikel",
        "notpeer": "Publikationen ohne Peer-Review", "thesis": "Dissertation", "reports": "Berichte",
        "stats": "{n} peer-reviewte Artikel, davon {f} als Erstautor",
        "updated": "Automatisch aus PubMed aktualisiert, zuletzt geprüft am {d}.",
        "full": "Volltext (PMC)",
        "tags": {"Systematic Review": "Systematische Übersicht", "Meta-Analysis": "Metaanalyse",
                 "Clinical Trial Protocol": "Protokoll", "dce": "Discrete-Choice-Experiment"},
        "mail_work": "E-Mail ZHAW", "mail_private": "E-Mail privat", "zhaw": "Profil ZHAW",
        "open": "Öffnen",
    },
}

ORCID_SVG = ('<svg class="icon-svg" viewBox="0 0 256 256" aria-hidden="true"><path fill="currentColor" d="M128 0C57.3 0 0 57.3 0 128s57.3 128 128 128 128-57.3 128-128S198.7 0 128 0zM86.3 186.2H70.9V79.1h15.4v107.1zM78.6 66.9c-5.6 0-10.2-4.6-10.2-10.2s4.6-10.2 10.2-10.2 10.2 4.6 10.2 10.2-4.6 10.2-10.2 10.2zm109.7 66.5c0 30.5-21.9 52.8-55.5 52.8h-41.7V79.1h41.7c33.8 0 55.5 23.9 55.5 54.3zm-15.9 0c0-21.7-13.2-40.4-41.4-40.4h-24.5v80.9h24.4c27.5 0 41.5-18.7 41.5-40.5z"/></svg>')


def esc(s):
    return html.escape(s or "", quote=True)


def authors_html(authors):
    out = []
    for a in authors:
        out.append(f"<strong class=\"me\">{esc(a)}</strong>" if ME.match(a) else esc(a))
    return ", ".join(out)


def venue_pubmed(p):
    s = f"<em>{esc(p['journal'])}</em> {esc(p['year'])}"
    if p.get("volume"):
        s += f";{esc(p['volume'])}"
        if p.get("issue"):
            s += f"({esc(p['issue'])})"
    if p.get("pages"):
        s += f":{esc(p['pages'])}"
    return s


def pill(href, label, cls=""):
    return f'<a class="pub-pill {cls}" href="{esc(href)}" target="_blank" rel="noopener">{esc(label)}</a>'


def tags_html(tags, lang):
    names = [T[lang]["tags"][t] for t in tags if t in T[lang]["tags"]]
    return "".join(f'<span class="pub-tag">{esc(n)}</span>' for n in names)


def brief(entry, lang):
    """Box under a publication: aim, primary outcome, main result (data/summaries.json)."""
    if not entry or not entry.get(lang):
        return ""
    lab = {"en": ("Aim", "Primary outcome", "In brief"), "de": ("Ziel", "Hauptzielgrösse", "In Kürze")}[lang]
    rows = [(lab[0], entry.get(f"aim_{lang}")), (lab[1], entry.get(f"outcome_{lang}")), (lab[2], entry[lang])]
    inner = "".join(f'<div class="pub-brief-row"><span class="pub-brief-lab">{esc(a)}</span> {esc(t)}</div>' for a, t in rows if t)
    return f'<div class="pub-brief">{inner}</div>'


def publications(lang):
    t = T[lang]
    pubmed = json.loads((ROOT / "data" / "pubmed.json").read_text())
    manual = json.loads((ROOT / "data" / "manual.json").read_text())
    titles = " | ".join(p["title"].lower() for p in pubmed)
    extra = [m for m in manual["peer_reviewed"] if m["match"].lower() not in titles]

    sumfile = ROOT / "data" / "summaries.json"
    summaries = json.loads(sumfile.read_text()) if sumfile.exists() else {}
    entries = []  # (year, sortkey, html)
    for m in extra:
        body = (f'<div class="pub-title">{esc(m["title"])}</div>'
                f'<div class="pub-authors">{authors_html(m["authors"])}</div>'
                f'<div class="pub-venue"><em>{esc(m["journal"])}</em> {esc(m["year"])}'
                f' <span class="pub-status">{esc(m["status"][lang])}</span></div>'
                f'<div class="pub-meta">{tags_html(m.get("tags", []), lang)}</div>')
        entries.append((m["year"], (99, ""), body))
    for p in pubmed:
        link = f"https://doi.org/{p['doi']}" if p["doi"] else f"https://pubmed.ncbi.nlm.nih.gov/{p['pmid']}/"
        links = []
        if p["doi"]:
            links.append(pill(f"https://doi.org/{p['doi']}", "DOI"))
        links.append(pill(f"https://pubmed.ncbi.nlm.nih.gov/{p['pmid']}/", "PubMed"))
        if p.get("pmc"):
            links.append(pill(f"https://pmc.ncbi.nlm.nih.gov/articles/{p['pmc']}/", t["full"], "pill-open"))
        body = (f'<div class="pub-title"><a href="{esc(link)}" target="_blank" rel="noopener">{esc(p["title"])}</a></div>'
                f'<div class="pub-authors">{authors_html(p["authors"])}</div>'
                f'<div class="pub-venue">{venue_pubmed(p)}</div>'
                f'{brief(summaries.get(p["pmid"]), lang)}'
                f'<div class="pub-meta">{tags_html(p["types"], lang)}{"".join(links)}</div>')
        entries.append((p["year"], (p["month"], p["pmid"]), body))
    entries.sort(key=lambda e: (e[0], e[1]), reverse=True)

    first = sum(1 for p in pubmed if p["authors"] and ME.match(p["authors"][0]))
    first += sum(1 for m in extra if ME.match(m["authors"][0]))
    stamp = (ROOT / "data" / "pubmed_checked.txt")
    checked = stamp.read_text().strip() if stamp.exists() else date.today().isoformat()
    d = date.fromisoformat(checked)
    dtxt = d.strftime("%d.%m.%Y") if lang == "de" else f"{d.day} {d.strftime('%B %Y')}"

    out = [f'<div class="pub-summary"><span class="pub-count">{t["stats"].format(n=len(pubmed) + len(extra), f=first)}</span>'
           f'<span class="pub-updated">{esc(t["updated"].format(d=dtxt))}</span></div>',
           f'<h2 id="peer">{esc(t["peer"])}</h2>']
    year = None
    for y, _, body in entries:
        if y != year:
            if year is not None:
                out.append("</div></section>")
            out.append(f'<section class="pub-year-group"><h3 class="pub-year">{esc(y)}</h3><div class="pub-list">')
            year = y
        out.append(f'<article class="pub">{body}</article>')
    if year is not None:
        out.append("</div></section>")

    out.append(f'<h2 id="not-peer">{esc(t["notpeer"])}</h2>')
    for kind, label in (("thesis", t["thesis"]), ("report", t["reports"])):
        items = sorted((m for m in manual["not_peer_reviewed"] if m["kind"] == kind), key=lambda m: m["year"], reverse=True)
        if not items:
            continue
        out.append(f'<h3 class="pub-subhead">{esc(label)}</h3><div class="pub-list">')
        for m in items:
            title = esc(m["title"])
            if m.get("url"):
                title = f'<a href="{esc(m["url"])}" target="_blank" rel="noopener">{title}</a>'
            sub = f' <span class="pub-sub">{esc(m["subtitle"][lang])}</span>' if m.get("subtitle") else ""
            pdf = (f'<div class="pub-meta">{pill(m["url"], "PDF")}</div>' if m.get("url", "").endswith(".pdf") else "")
            out.append(f'<article class="pub pub-grey"><div class="pub-title">{title}</div>'
                       f'<div class="pub-authors">{authors_html(m["authors"])}</div>'
                       f'<div class="pub-venue">{esc(m["venue"][lang])}, {esc(m["year"])}.{sub}</div>{pdf}</article>')
        out.append("</div>")
    return "\n".join(out)


def links(lang):
    t = T[lang]
    p = json.loads((ROOT / "data" / "profile.json").read_text())
    # e-mail addresses never in the public repo: GitHub secrets (build) or local file (preview)
    local = ROOT / "data" / "profile.local.json"
    if local.exists():
        p.update({k: v for k, v in json.loads(local.read_text()).items() if v})
    for key, env in (("email_work", "EMAIL_WORK"), ("email_private", "EMAIL_PRIVATE")):
        if os.environ.get(env):
            p[key] = os.environ[env].strip()
    b = []

    def mail(addr, label, icon):
        u, d = addr.split("@")
        return (f'<a class="hero-btn hero-icon" data-u="{esc(u)}" data-d="{esc(d)}" href="#" '
                f'title="{esc(label)}" aria-label="{esc(label)}"><i class="bi {icon}"></i></a>')

    if p.get("email_work"):
        b.append(mail(p["email_work"], t["mail_work"], "bi-briefcase"))
    if p.get("email_private"):
        b.append(mail(p["email_private"], t["mail_private"], "bi-envelope"))
    if p.get("orcid"):
        b.append(f'<a class="hero-btn" href="https://orcid.org/{esc(p["orcid"])}" target="_blank" rel="noopener">{ORCID_SVG}<span>ORCID</span></a>')
    if p.get("linkedin"):
        b.append(f'<a class="hero-btn" href="{esc(p["linkedin"])}" target="_blank" rel="noopener"><i class="bi bi-linkedin"></i><span>LinkedIn</span></a>')
    if p.get("github"):
        b.append(f'<a class="hero-btn" href="{esc(p["github"])}" target="_blank" rel="noopener"><i class="bi bi-github"></i><span>GitHub</span></a>')
    if p.get("scholar"):
        b.append(f'<a class="hero-btn" href="{esc(p["scholar"])}" target="_blank" rel="noopener"><i class="bi bi-mortarboard"></i><span>Google Scholar</span></a>')
    if p.get("zhaw"):
        b.append(f'<a class="hero-btn" href="{esc(p["zhaw"])}" target="_blank" rel="noopener"><i class="bi bi-building"></i><span>{esc(t["zhaw"])}</span></a>')
    return '<div class="hero-links">' + "".join(b) + "</div>"


def metrics(lang):
    """Key figures under the header; article counts come from PubMed and update themselves."""
    pubmed = json.loads((ROOT / "data" / "pubmed.json").read_text())
    n = len(pubmed)
    f = sum(1 for p in pubmed if p["authors"] and ME.match(p["authors"][0]))
    items = {
        "en": [("NP-QuePT", "Focus: national quality programme and health economic evaluations"),
               ("CHF 3m", "project budget\nresponsibility (approx.)"),
               (str(n), f"peer-reviewed publications\n({f} as first author)"),
               ("7", "Master's thesis supervisions\n(3 ongoing, 4 completed)")],
        "de": [("NP-QuePT", "Schwerpunkt: nationales Qualitätsprogramm und gesundheitsökonomische Evaluationen"),
               ("CHF 3 Mio.", "Budgetverantwortung\nim Projekt (rund)"),
               (str(n), f"peer-reviewte Publikationen\n({f} als Erstautor)"),
               ("7", "Betreuungen von Masterarbeiten\n(3 laufend, 4 abgeschlossen)")],
    }[lang]
    cells = "".join(f'<div class="metric"><span class="metric-num">{esc(a)}</span><span class="metric-lab">{esc(b).replace(chr(10), "<br>")}</span></div>' for a, b in items)
    return f'<div class="metrics">{cells}</div>'


def prepare():
    for lang in LANGS:
        proj = ROOT / lang
        assets = proj / "assets"
        if assets.exists():
            shutil.rmtree(assets)
        shutil.copytree(ROOT / "shared", assets)
        (proj / "_links.html").write_text(f"```{{=html}}\n{links(lang)}\n```\n")
        (proj / "_publications.html").write_text(f"```{{=html}}\n{publications(lang)}\n```\n")
        (proj / "_metrics.html").write_text(f"```{{=html}}\n{metrics(lang)}\n```\n")
        # Work in progress: a card disappears as soon as PubMed lists the article (data/manual.json, wip_until_pubmed)
        titles = " | ".join(p["title"].lower() for p in json.loads((ROOT / "data" / "pubmed.json").read_text()))
        for w in json.loads((ROOT / "data" / "manual.json").read_text()).get("wip_until_pubmed", []):
            card = (ROOT / "cards" / lang / f"{w['card']}.html").read_text()
            shown = w["match"].lower() not in titles
            (proj / f"_wip_{w['card']}.html").write_text(f"```{{=html}}\n{card}```\n" if shown else "")


def render():
    site = ROOT / "_site"
    if site.exists():
        shutil.rmtree(site)
    for lang in LANGS:
        subprocess.run(["quarto", "render"], cwd=ROOT / lang, check=True)
    shutil.copytree(ROOT / "en" / "_site", site)
    shutil.copytree(ROOT / "de" / "_site", site / "de")
    (site / ".nojekyll").write_text("")
    seo(site)
    print(f"Website built: {site}")


BASE = "https://alexschurz.github.io/"


def seo(site):
    """Search engines: one robots.txt for both languages, hreflang links between EN and DE pages."""
    (site / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\nSitemap: {BASE}de/sitemap.xml\n")
    for page in (site).glob("*.html"):
        de = site / "de" / page.name
        if not de.exists():
            continue
        name = "" if page.name == "index.html" else page.name
        links = (f'<link rel="alternate" hreflang="en" href="{BASE}{name}">'
                 f'<link rel="alternate" hreflang="de" href="{BASE}de/{name}">'
                 f'<link rel="alternate" hreflang="x-default" href="{BASE}{name}">')
        for f, canon in ((page, f"{BASE}{name}"), (de, f"{BASE}de/{name}")):
            h = f.read_text()
            if '<link rel="alternate" hreflang=' not in h:
                h = h.replace("</head>", f'{links}<link rel="canonical" href="{canon}"></head>', 1)
                f.write_text(h)


if __name__ == "__main__":
    prepare()
    if "--prepare" not in sys.argv:
        render()
