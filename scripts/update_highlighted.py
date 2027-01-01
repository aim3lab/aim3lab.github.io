#!/usr/bin/env python3
"""Add links and front-page pictures to data/highlighted.json.

The list itself is copied by hand from Google Scholar. For each paper this finds
the DOI (Crossref) and, only when the paper has a Creative Commons licence that
allows it, downloads the PDF and saves a picture of page 1. Papers without a
picture get a title card on the website.
"""
import json
import re
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

from update_scholar import ROOT, same_paper

DATA = ROOT / "data" / "highlighted.json"
PUBLICATIONS = ROOT / "data" / "publications.json"
COVERS = ROOT / "storage" / "papers" / "highlighted"
# The book already has a cover picture, and the menu's "Books" link points to it
BOOK = {"doi": "https://doi.org/10.1201/9781003217374", "anchor": "books",
        "image": "storage/papers/WzoJtLqX5jRRaZG9NAuDdzO41zpteAmeRNEdV555.jpg"}


def get(url):
    time.sleep(0.5)
    req = urllib.request.Request(url, headers={"User-Agent": "aim3lab.github.io updater"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def crossref(path):
    return json.loads(get("https://api.crossref.org/works" + path))["message"]


def find_doi(p):
    query = urllib.parse.urlencode({"query.bibliographic": p["title"], "query.author": "Shah", "rows": 5})
    for item in crossref("?" + query)["items"]:
        names = [f"{a.get('given', '')} {a.get('family', '')}".lower() for a in item.get("author", [])]
        if item.get("title") and same_paper(item["title"][0], p["title"]) and any("shah" in n for n in names):
            return "https://doi.org/" + item["DOI"]
    return None


def may_show(licence):
    """CC BY, BY-SA and BY-NC pages may be reproduced here; "no derivatives" ones are left out."""
    licence = licence.lower().replace(" ", "-")
    return bool(re.search(r"creativecommons\.org/licenses/by(-sa|-nc|-nc-sa)?/|^cc-by(-sa|-nc|-nc-sa)?$", licence))


def pdf_links(doi):
    links, allowed = [], False
    record = crossref("/" + urllib.parse.quote(doi))
    if any(may_show(x["URL"]) for x in record.get("license", [])):
        allowed = True
    query = urllib.parse.urlencode({"query": f'DOI:"{doi}"', "resultType": "core", "format": "json"})
    found = json.loads(get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + query))
    for hit in found["resultList"]["result"][:1]:
        allowed = allowed or may_show(hit.get("license", ""))
        if hit.get("pmcid"):
            links.append(f"https://europepmc.org/articles/{hit['pmcid']}?pdf=render")
    if doi.startswith(("10.1007/", "10.1140/", "10.1186/")):
        links.append(f"https://link.springer.com/content/pdf/{doi}.pdf")
    if doi.startswith("10.1038/"):
        links.append(f"https://www.nature.com/articles/{doi.split('/')[1]}.pdf")
    links += [x["URL"] for x in record.get("link", []) if "pdf" in x["content-type"] + x["URL"]]
    return links if allowed else None


def save_cover(p, doi):
    links = pdf_links(doi)
    if links is None:
        return "no licence to show the page"
    for link in links:
        try:
            pdf = get(link)
        except OSError:
            continue
        if pdf[:5] != b"%PDF-":
            continue
        COVERS.mkdir(parents=True, exist_ok=True)
        name = COVERS / re.sub(r"[^\w.-]", "_", doi)
        Path("/tmp/paper.pdf").write_bytes(pdf)
        subprocess.run(["pdftoppm", "-f", "1", "-l", "1", "-singlefile", "-jpeg", "-scale-to-x", "480",
                        "-scale-to-y", "-1", "/tmp/paper.pdf", str(name)], check=True)
        p["image"] = f"{name.relative_to(ROOT).as_posix()}.jpg"
        return "front page saved"
    return "open access, but the PDF could not be downloaded"


def main():
    papers = json.loads(DATA.read_text("utf-8"))
    known = {q.get("id"): q.get("doi") for q in json.loads(PUBLICATIONS.read_text("utf-8"))["papers"]}
    for p in papers:
        if p["venue"] == "CRC Press":
            p.update(BOOK)
        try:
            doi = p.get("doi") or known.get(p["id"]) or find_doi(p)
            if doi:
                p["doi"] = doi
            result = "ok" if p.get("image") else save_cover(p, doi[16:]) if doi else "no DOI found"
        except (OSError, KeyError, ValueError) as error:
            result = f"error: {error}"
        print(f"{result:50} {p['title'][:70]}")
    DATA.write_text("[\n" + ",\n".join(json.dumps(p, ensure_ascii=False) for p in papers) + "\n]\n", "utf-8")
    print(sum("image" in p for p in papers), "pictures,", sum("doi" in p for p in papers), "links,", len(papers), "papers")


if __name__ == "__main__":
    main()
