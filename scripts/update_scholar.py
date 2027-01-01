#!/usr/bin/env python3
"""Add Prof. Shah's new Q1 papers to the website.

data/publications.json was filled from his Google Scholar profile. Scholar
blocks automated requests, so new papers come from OpenAlex (openalex.org),
matched by his ORCID. A new paper is added only if its journal is listed under
"q1_journals" in that file: edit that list when journal rankings change.

The newest papers are also written into professor.html. Citation counts there
are typed in by hand from Google Scholar.

Usage: update_scholar.py [saved_openalex_works.json]
"""
import difflib
import json
import re
import sys
import unicodedata
import urllib.request
from datetime import date, timedelta
from html import escape
from pathlib import Path

ORCID = "0000-0002-1949-5643"
SCHOLAR_USER = "NFs0EPsAAAAJ"
ON_PROFESSOR_PAGE = 8
NEW_WITHIN_DAYS = 180
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "publications.json"
PAGE = ROOT / "professor.html"
API = (f"https://api.openalex.org/works?filter=author.orcid:{ORCID}&per-page=100"
       "&select=title,type,doi,publication_date,publication_year,primary_location,authorships")
NOT_A_PAPER = re.compile(r"(author correction|correction|corrigendum|erratum|retract)", re.I)


def key(text):
    text = unicodedata.normalize("NFKD", text.lower().replace("&", "and"))
    return re.sub(r"[^a-z0-9]", "", text)


def fetch():
    works, cursor = [], "*"
    while cursor:
        req = urllib.request.Request(f"{API}&cursor={cursor}",
                                     headers={"User-Agent": "aim3lab.github.io updater"})
        with urllib.request.urlopen(req, timeout=60) as r:
            page = json.load(r)
        works += page["results"]
        cursor = page["meta"].get("next_cursor") if page["results"] else None
    return works


def short_name(name):
    *first, last = name.split()
    initials = "".join(part[0] for word in first for part in word.split("-") if part)
    return f"{initials} {last}".strip()


def same_paper(a, b):
    a, b = key(a), key(b)
    n = min(len(a), len(b))
    if n > 40 and a[:n] == b[:n]:  # Scholar shortens long titles
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() > 0.9


def merge(data, works):
    q1 = {key(j) for j in data["q1_journals"]}
    papers = data["papers"]
    by_title = {key(p["title"]): p for p in papers}
    since = str(date.today() - timedelta(days=NEW_WITHIN_DAYS))
    added = []
    for w in works:
        title = " ".join(re.sub(r"<[^>]+>", "", w.get("title") or "").split())
        if not title or w["type"] not in ("article", "review") or NOT_A_PAPER.match(title):
            continue
        known = by_title.get(key(title))
        if known:
            if w.get("doi"):
                known.setdefault("doi", w["doi"])
            continue
        journal = ((w.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
        if key(journal) not in q1 or not w.get("doi") or w["publication_date"] < since:
            continue
        if any(same_paper(title, p["title"]) for p in papers):
            continue
        paper = {"title": title,
                 "authors": ", ".join(short_name(a["author"]["display_name"]) for a in w["authorships"]),
                 "venue": journal, "year": w["publication_year"], "doi": w["doi"]}
        papers.append(paper)
        added.append((w["publication_date"], paper))
    # Newest year first; within a year, new additions go above the older entries.
    new = [p for _, p in sorted(added, key=lambda x: x[0], reverse=True)]
    old = [p for p in papers if not any(p is n for n in new)]
    data["papers"] = sorted(new + old, key=lambda p: -p["year"])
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
    works = json.loads(Path(sys.argv[1]).read_text("utf-8")) if len(sys.argv) > 1 else fetch()
    if not works:
        raise SystemExit("OpenAlex returned no papers. The website was not changed.")
    added = merge(data, works)

    lines = lambda items: ",\n".join(json.dumps(i, ensure_ascii=False) for i in items)
    DATA.write_text('{\n"q1_journals": [\n' + lines(data["q1_journals"])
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
