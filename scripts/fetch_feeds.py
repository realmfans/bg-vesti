"""Fetch headlines from the RSS feeds listed in config.json and save them to data/news.json.

Uses only the Python standard library, so nothing needs installing.
A feed that fails is skipped; the others still work.
"""
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.json"
OUT = ROOT / "data" / "news.json"
SUMMARY_LEN = 160  # keep snippets short: headline + link back to the publisher

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "rss1": "http://purl.org/rss/1.0/",
    "dc": "http://purl.org/dc/elements/1.1/",
}


def clean(text):
    """Strip HTML tags and extra spaces."""
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def short(text, n=SUMMARY_LEN):
    text = clean(text)
    if len(text) <= n:
        return text
    return text[:n].rsplit(" ", 1)[0] + "…"


def parse_date(value):
    if not value:
        return None
    value = value.strip()
    try:
        d = parsedate_to_datetime(value)  # RSS style: "Fri, 27 Nov 2026 22:22:51 +0200"
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(value.replace("Z", "+00:00"))  # Atom / ISO style
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def text_of(el, *paths):
    for p in paths:
        found = el.find(p, NS)
        if found is not None:
            if found.text and found.text.strip():
                return found.text.strip()
            if found.get("href"):
                return found.get("href")
    return ""


def parse_feed(xml_bytes):
    root = ET.fromstring(xml_bytes)
    items = []
    # RSS 2.0
    nodes = root.findall("./channel/item")
    # RSS 1.0 / RDF
    nodes += root.findall("rss1:item", NS)
    for it in nodes:
        items.append({
            "title": text_of(it, "title", "rss1:title"),
            "link": text_of(it, "link", "rss1:link"),
            "date": text_of(it, "pubDate", "dc:date"),
            "summary": text_of(it, "description", "rss1:description"),
        })
    # Atom
    for it in root.findall("atom:entry", NS):
        link = ""
        for l in it.findall("atom:link", NS):
            if l.get("rel", "alternate") == "alternate":
                link = l.get("href", "")
                break
        items.append({
            "title": text_of(it, "atom:title"),
            "link": link,
            "date": text_of(it, "atom:published", "atom:updated"),
            "summary": text_of(it, "atom:summary", "atom:content"),
        })
    return items


def fetch(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; BGNewsBot/1.0; +https://github.com)",
        "Accept": "application/rss+xml, application/xml, text/xml, */*",
    })
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()


def main():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    limit = config.get("maxItemsPerFeed", 30)
    all_items, seen, ok = [], set(), 0

    for feed in config["feeds"]:
        try:
            raw = parse_feed(fetch(feed["url"]))
        except Exception as e:  # network error, bad XML, blocked, etc.
            print(f"!! {feed['name']}: skipped ({e})", file=sys.stderr)
            continue
        ok += 1
        count = 0
        for it in raw:
            title, link = clean(it["title"]), it["link"].strip()
            if not title or not link or link in seen:
                continue
            seen.add(link)
            d = parse_date(it["date"])
            all_items.append({
                "title": title,
                "link": link,
                "source": feed["name"],
                "lang": feed["lang"],
                "date": d.isoformat() if d else None,
                "summary": short(it["summary"]),
            })
            count += 1
            if count >= limit:
                break
        print(f"ok {feed['name']}: {count} items")

    if ok == 0:
        print("No feed could be loaded; keeping the previous news.json.", file=sys.stderr)
        return

    all_items.sort(key=lambda x: x["date"] or "", reverse=True)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "items": all_items,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved {len(all_items)} headlines to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
