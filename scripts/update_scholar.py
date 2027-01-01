#!/usr/bin/env python3
"""Refresh the Google Scholar numbers and newest papers in professor.html.

Makes one request to the public profile page and rewrites only the text between
the <!-- scholar:NAME --> ... <!-- /scholar:NAME --> markers. If Scholar blocks
the request or the page looks wrong, professor.html is left untouched and the
script exits with an error.

Usage: update_scholar.py [saved_profile_page.html]
"""
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from html.parser import HTMLParser
from pathlib import Path

USER = "NFs0EPsAAAAJ"
MAX_PAPERS = 8
BASE = "https://scholar.google.com/citations"
URL = f"{BASE}?user={USER}&hl=en&sortby=pubdate"
PAGE = Path(__file__).resolve().parent.parent / "professor.html"


class Profile(HTMLParser):
    """Collects the metrics table and the paper rows from a profile page."""

    def __init__(self):
        super().__init__()
        self.name, self.stats, self.papers = "", [], []
        self._into = None  # (tag, depth, callback, buffer)

    def _capture(self, tag, callback):
        self._into = [tag, 1, callback, []]

    def handle_starttag(self, tag, attrs):
        if self._into:
            if tag == self._into[0]:
                self._into[1] += 1
            return
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        if a.get("id") == "gsc_prf_in":
            self._capture(tag, lambda t: setattr(self, "name", t))
        elif "gsc_rsb_std" in cls:
            self._capture(tag, self.stats.append)
        elif tag == "tr" and "gsc_a_tr" in cls:
            self.papers.append({"title": "", "id": "", "gray": [], "year": ""})
        elif self.papers:
            p = self.papers[-1]
            if "gsc_a_at" in cls:
                m = re.search(r"citation_for_view=[\w-]+:([\w-]+)", a.get("href") or "")
                p["id"] = m.group(1) if m else ""
                self._capture(tag, lambda t: p.update(title=t))
            elif "gs_gray" in cls:
                self._capture(tag, p["gray"].append)
            elif "gsc_a_h" in cls and tag == "span":
                self._capture(tag, lambda t: p.update(year=t))

    def handle_endtag(self, tag):
        if self._into and tag == self._into[0]:
            self._into[1] -= 1
            if self._into[1] == 0:
                _, _, callback, buf = self._into
                self._into = None
                callback(" ".join("".join(buf).split()))

    def handle_data(self, data):
        if self._into:
            self._into[3].append(data)


def fetch():
    req = urllib.request.Request(
        URL, headers={"User-Agent": "aim3lab-site-updater (+https://aim3lab.github.io)"}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")


def paper_html(p):
    authors = p["gray"][0] if p["gray"] else ""
    venue = p["gray"][1] if len(p["gray"]) > 1 else ""
    if p["year"]:
        venue = re.sub(rf",\s*{re.escape(p['year'])}$", "", venue)
    link = f"{BASE}?view_op=view_citation&hl=en&user={USER}&citation_for_view={USER}:{p['id']}"
    meta = " &middot; ".join(escape(x) for x in (venue, p["year"]) if x)
    return (
        '                        <li class="scholar-paper">\n'
        f'                            <a href="{escape(link)}" target="_blank" rel="noopener">{escape(p["title"])}</a>\n'
        f'                            <span class="scholar-authors">{escape(authors)}</span>\n'
        f'                            <span class="scholar-venue">{meta}</span>\n'
        "                        </li>"
    )


def replace(html, name, value):
    pattern = re.compile(rf"(<!-- scholar:{name} -->).*?(<!-- /scholar:{name} -->)", re.S)
    html, n = pattern.subn(lambda m: m.group(1) + value + m.group(2), html)
    if n != 1:
        raise SystemExit(f"professor.html: expected one '{name}' marker, found {n}")
    return html


def main():
    source = Path(sys.argv[1]).read_text("utf-8") if len(sys.argv) > 1 else fetch()
    prof = Profile()
    prof.feed(source)

    # Table order: citations, h-index, i10-index; each as (all time, recent).
    stats = [s.replace(",", "") for s in prof.stats]
    papers = [p for p in prof.papers if p["title"] and p["id"]][:MAX_PAPERS]
    if len(stats) != 6 or not all(s.isdigit() for s in stats) or not papers:
        raise SystemExit("Scholar did not return a normal profile page (probably "
                         "blocked this request). The website was not changed.")

    old = PAGE.read_text("utf-8")
    html = replace(old, "citations", f"{int(stats[0]):,}")
    html = replace(html, "hindex", stats[2])
    html = replace(html, "i10index", stats[4])
    html = replace(html, "papers", "\n" + "\n".join(map(paper_html, papers)) + "\n                        ")
    if html == old:
        print("Already up to date.")
        return
    today = datetime.now(timezone(timedelta(hours=9)))  # Seoul
    html = replace(html, "updated", f"{today:%B} {today.day}, {today.year}")
    PAGE.write_text(html, "utf-8")
    print(f"Updated: {stats[0]} citations, h-index {stats[2]}, {len(papers)} papers.")


if __name__ == "__main__":
    main()
