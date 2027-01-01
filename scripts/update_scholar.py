#!/usr/bin/env python3
"""Add Prof. Shah's new Q1 papers to the website.

data/publications.json was filled from his Google Scholar profile. Scholar
blocks automated requests, so new papers come from Crossref (crossref.org),
matched by his full name. A new paper is added only if its journal is listed
under "q1_journals" in that file: edit that list when journal rankings change.
"top10_journals" (JIF percentile 90 or more in JCR) feeds the Highlighted page.

The newest papers are also written into professor.html. Citation counts there
are typed in by hand from Google Scholar.
"""
import difflib
import json
import re
import unicodedata
import urllib.request
from datetime import date, timedelta
from html import escape, unescape
from pathlib import Path

NAME = "nehad ali shah"
SCHOLAR_USER = "NFs0EPsAAAAJ"
ON_PROFESSOR_PAGE = 8
NEW_WITHIN_DAYS = 180
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "publications.json"
PAGE = ROOT / "professor.html"
API = ("https://api.crossref.org/works?query.author=Nehad%20Ali%20Shah"
       "&select=DOI,title,published,container-title,author&rows=1000&filter=type:journal-article")
NOT_A_PAPER = re.compile(r"(author correction|correction|corrigendum|erratum|retract)", re.I)


def key(text):
    text = unicodedata.normalize("NFKD", text.lower().replace("&", "and"))
    return re.sub(r"[^a-z0-9]", "", text)


def clean(values):
    return " ".join(re.sub(r"<[^>]+>", "", unescape((values or [""])[0])).split())


def search(extra=""):
    """His papers in the search results, as entries for publications.json."""
    req = urllib.request.Request(API + extra, headers={"User-Agent": "aim3lab.github.io updater"})
    with urllib.request.urlopen(req, timeout=90) as r:
        items = json.load(r)["message"]["items"]
    return [p for p in map(to_paper, items) if p]


def to_paper(item):
    names = [(a.get("given", ""), a.get("family", "")) for a in item.get("author", [])]
    if NAME not in (f"{given} {family}".lower().strip() for given, family in names):
        return None
    title = clean(item.get("title"))
    if not title or NOT_A_PAPER.match(title) or not item.get("published"):
        return None
    if title.isupper():
        title = title.capitalize()
    return {"title": title,
            "authors": ", ".join(short_name(given, family) for given, family in names),
            "venue": clean(item.get("container-title")),
            "year": item["published"]["date-parts"][0][0],
            "doi": "https://doi.org/" + item["DOI"]}


def short_name(given, family):
    initials = "".join(part[0] for part in re.split(r"[\s.-]+", given) if part)
    return f"{initials.upper()} {family}".strip()


def same_paper(a, b):
    a, b = key(a), key(b)
    n = min(len(a), len(b))
    if n > 40 and a[:n] == b[:n]:  # Scholar shortens long titles
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() > 0.9


def merge(data, recent, everything):
    q1 = {key(j) for j in data["q1_journals"]}
    links = {key(p["title"]): p["doi"] for p in everything + recent}
    for p in data["papers"]:
        if key(p["title"]) in links:
            p.setdefault("doi", links[key(p["title"])])
    new = []
    for p in recent:
        if key(p["venue"]) in q1 and not any(same_paper(p["title"], o["title"]) for o in data["papers"] + new):
            new.append(p)
    # Newest year first; within a year, new additions go above the older entries.
    data["papers"] = sorted(new + data["papers"], key=lambda p: -p["year"])
    return len(new)


def paper_html(p):
    link = p.get("doi") or ("https://scholar.google.com/citations?view_op=view_citation&hl=en"
                            f"&user={SCHOLAR_USER}&citation_for_view={SCHOLAR_USER}:{p['id']}")
    return (
        '                        <li class="scholar-paper">\n'
        f'                            <a href="{escape(link)}" target="_blank" rel="noopener">{escape(p["title"])}</a>\n'
        f'                            <span class="scholar-authors">{escape(p["authors"])}</span>\n'
        f'                            <span class="scholar-venue">{escape(p["venue"])} &middot; {p["year"]}</span>\n'
        "                        </li>"
    )


def main():
    data = json.loads(DATA.read_text("utf-8"))
    everything = search()
    if not everything:
        raise SystemExit("Crossref returned no papers. The website was not changed.")
    recent = search(f",from-pub-date:{date.today() - timedelta(days=NEW_WITHIN_DAYS)}")
    added = merge(data, recent, everything)

    lines = lambda items: ",\n".join(json.dumps(i, ensure_ascii=False) for i in items)
    DATA.write_text('{\n"q1_journals": [\n' + lines(data["q1_journals"])
                    + '\n],\n"top10_journals": [\n' + lines(data["top10_journals"])
                    + '\n],\n"papers": [\n' + lines(data["papers"]) + "\n]\n}\n", "utf-8")

    block = "\n".join(map(paper_html, data["papers"][:ON_PROFESSOR_PAGE]))
    html, n = re.subn(r"(<!-- scholar:papers -->).*?(<!-- /scholar:papers -->)",
                      lambda m: f"{m[1]}\n{block}\n                        {m[2]}",
                      PAGE.read_text("utf-8"), flags=re.S)
    if n != 1:
        raise SystemExit("professor.html: the scholar:papers markers are missing")
    PAGE.write_text(html, "utf-8")
    with_doi = sum("doi" in p for p in data["papers"])
    print(f"{added} new Q1 papers; {len(data['papers'])} in total, {with_doi} with a direct link.")


if __name__ == "__main__":
    main()
