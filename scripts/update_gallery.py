#!/usr/bin/env python3
"""Put the files in storage/gallery/images and storage/gallery/videos on gallery.html.

File names become titles, unless titles.txt in the same folder gives another one.
YouTube videos are listed in videos/youtube.txt.
The newest files come first.
"""
import re
import subprocess
from html import escape
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "gallery.html"
GALLERY = ROOT / "storage" / "gallery"
IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}
VIDEOS = {".mp4", ".webm", ".mov", ".m4v"}


def added(path):
    out = subprocess.run(["git", "log", "-1", "--format=%ct", "--", str(path)],
                         cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return int(out or 0)


def files(folder, types):
    found = [f for f in (GALLERY / folder).iterdir() if f.suffix.lower() in types]
    return sorted(found, key=lambda f: (-added(f), f.name))


def card(media, title):
    return f"""                <div class="gallery-card">
                    {media}
                    <div class="text-box"><h3 class="img-title">{escape(title)}</h3></div>
                </div>
"""


def title_and_url(f):
    title = re.sub(r"[_\s]+", " ", f.stem).strip()
    titles = f.parent / "titles.txt"
    for line in titles.read_text("utf-8").splitlines() if titles.exists() else []:
        name, _, text = line.partition("|")
        if name.strip() == f.name and text.strip():
            title = text.strip()
    return title, quote(f.relative_to(ROOT).as_posix())


def image_card(f):
    title, url = title_and_url(f)
    return card(f'<a class="image-box" href="{url}" target="_blank"><img src="{url}" alt="{escape(title)}" loading="lazy">'
                '<span class="hover-overlay"><i class="ri-zoom-in-line"></i></span></a>', title)


def video_card(f):
    title, url = title_and_url(f)
    return card(f'<video class="video-box" src="{url}#t=0.1" controls preload="metadata" aria-label="{escape(title)}"></video>', title)


def youtube_cards():
    source = GALLERY / "videos" / "youtube.txt"
    cards = []
    for line in source.read_text("utf-8").splitlines() if source.exists() else []:
        link, _, title = (part.strip() for part in line.partition("|"))
        m = re.search(r"(?:youtu\.be/|[?&]v=|/shorts/|/embed/|/live/)([\w-]{11})", link)
        if line.startswith("#") or not m:
            continue
        title = title or "Video"
        cards.append(card(f'<iframe class="video-box" src="https://www.youtube-nocookie.com/embed/{m[1]}" title="{escape(title)}"'
                          ' loading="lazy" allowfullscreen></iframe>', title))
    return cards


def fill(html, name, cards, empty=""):
    html, n = re.subn(rf"(<!-- gallery:{name} -->).*?(<!-- /gallery:{name} -->)",
                      lambda m: f"{m[1]}\n{''.join(cards) or empty}                {m[2]}", html, flags=re.S)
    if n != 1:
        raise SystemExit(f"gallery.html: the gallery:{name} markers are missing")
    return html


def main():
    images = [image_card(f) for f in files("images", IMAGES)]
    videos = [video_card(f) for f in files("videos", VIDEOS)] + youtube_cards()
    html = fill(PAGE.read_text("utf-8"), "images", images)
    html = fill(html, "videos", videos, '                <p class="gallery-empty">Videos are coming soon.</p>\n')
    PAGE.write_text(html, "utf-8")
    print(f"{len(images)} uploaded images, {len(videos)} videos.")


if __name__ == "__main__":
    main()
