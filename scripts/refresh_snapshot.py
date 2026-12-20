#!/usr/bin/env python3
"""Refresh snapshot.json for sources whose sites don't let a browser read them directly.

Runs daily from .github/workflows/refresh-snapshot.yml. Standard library only.
A source that fails or comes back empty keeps its previous rows, so one bad
day never wipes it. Frieze refuses automated requests, so it is never fetched
here; its rows stay as they were last captured by hand.
"""
import datetime as dt, html, json, re, sys, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

PATH = "snapshot.json"
UA = "CarouselSnapshot/1.0 (+https://sattimoh12.github.io/Carousel/)"

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def strip(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()

def hyperallergic():
    root = ET.fromstring(get("https://hyperallergic.com/rss/"))
    out = []
    for it in root.iter("item"):
        title, link = it.findtext("title"), it.findtext("link")
        try: day = parsedate_to_datetime(it.findtext("pubDate")).strftime("%Y-%m-%d")
        except Exception: day = ""
        img = None
        for tag in ("{http://search.yahoo.com/mrss/}content", "{http://search.yahoo.com/mrss/}thumbnail", "enclosure"):
            e = it.find(tag)
            if e is not None and e.get("url"): img = e.get("url"); break
        if not img:
            body = (it.findtext("description") or "") + (it.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or "")
            m = re.search(r'<img[^>]+src="([^"]+)"', body); img = m and m.group(1)
        if title and link and img:
            out.append([strip(title), link, img, day])
    return out

def anothermag():
    page = get("https://www.anothermag.com/art-photography")
    out = []
    for blk in re.split(r'(?=<div class="article-list-item list-item")', page)[1:]:
        blk = blk[:6000]
        day = re.search(r'data-publishdate="(\d{4}-\d\d-\d\d)', blk)
        link = re.search(r'href="(/art-photography/\d+/[^"]+)"', blk)
        img = re.search(r'data-src="([^"]+)"', blk)
        title = re.search(r'class="title"\s*>(.*?)</a>', blk, re.S)
        if not (day and link and img and title): continue
        im = re.sub(r"anothermag\.com/\d+/", "anothermag.com/1050/", img.group(1))
        out.append([strip(title.group(1)), "https://www.anothermag.com" + link.group(1), im, day.group(1)])
    return out

FETCHERS = {"hyperallergic": hyperallergic, "anothermag": anothermag}

def main():
    snap = json.load(open(PATH, encoding="utf-8"))
    today = dt.date.today().isoformat()
    changed = False
    for key, fetch in FETCHERS.items():
        src = snap["sources"][key]
        try:
            rows = fetch()
        except Exception as e:
            print(f"{key}: failed ({e}); keeping {len(src['rows'])} old rows", file=sys.stderr); continue
        if not rows:
            print(f"{key}: came back empty; keeping old rows", file=sys.stderr); continue
        if rows != src["rows"]:
            src["rows"], src["captured"], changed = rows, today, True
        print(f"{key}: {len(rows)} rows")
    if changed:
        with open(PATH, "w", encoding="utf-8") as f:
            json.dump(snap, f, ensure_ascii=False, indent=1); f.write("\n")
    print("changed" if changed else "no change")

if __name__ == "__main__":
    main()
