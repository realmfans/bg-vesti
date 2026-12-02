"""Turn the article files in articles/*.md into data/articles.json for the website.

Article file format (see articles/README.md):

    ---
    date: 2026-11-28
    category: culture
    title_bg: Заглавие
    title_en: Title
    summary_bg: Кратко резюме
    summary_en: Short summary
    ---
    [BG]
    Текстът на статията на български...
    [EN]
    The article text in English...
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "articles"
OUT = ROOT / "data" / "articles.json"


def inline(text):
    t = html.escape(text, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", r'<img src="\2" alt="\1" loading="lazy">', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])", r"<em>\1</em>", t)
    return t


def markdown(md):
    """Small Markdown converter: headings, paragraphs, lists, quotes, bold, italic, links, images."""
    out, para, lst, quote = [], [], [], []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()
        if lst:
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in lst) + "</ul>")
            lst.clear()
        if quote:
            out.append("<blockquote>" + inline(" ".join(quote)) + "</blockquote>")
            quote.clear()

    for line in md.splitlines():
        s = line.strip()
        if not s:
            flush()
            continue
        h = re.match(r"^(#{1,3})\s+(.*)", s)
        if h:
            flush()
            level = len(h.group(1)) + 1  # # -> h2 (the page title is h1)
            out.append(f"<h{level}>{inline(h.group(2))}</h{level}>")
        elif re.match(r"^[-*]\s+", s):
            if para or quote:
                flush()
            lst.append(re.sub(r"^[-*]\s+", "", s))
        elif s.startswith(">"):
            if para or lst:
                flush()
            quote.append(s.lstrip("> "))
        else:
            if lst or quote:
                flush()
            para.append(s)
    flush()
    return "\n".join(out)


def parse(path):
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise ValueError("missing the --- header block at the top")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip().strip('"')
    body = m.group(2)

    parts = {"bg": "", "en": ""}
    chunks = re.split(r"^\[(BG|EN)\]\s*$", body, flags=re.M)
    if len(chunks) == 1:
        parts["bg"] = body  # no markers: treat it all as Bulgarian
    else:
        for i in range(1, len(chunks), 2):
            parts[chunks[i].lower()] = chunks[i + 1]

    slug = meta.get("slug") or re.sub(r"^\d{4}-\d{2}-\d{2}-", "", path.stem)
    art = {
        "slug": slug,
        "date": meta.get("date", ""),
        "category": meta.get("category", "bulgaria").lower(),
        "author": meta.get("author", ""),
        "image": meta.get("image", ""),
        "featured": meta.get("featured", "").lower() in ("yes", "true", "да", "1"),
    }
    for lang in ("bg", "en"):
        art[lang] = {
            "title": meta.get(f"title_{lang}", ""),
            "summary": meta.get(f"summary_{lang}", ""),
            "html": markdown(parts[lang]) if parts[lang].strip() else "",
        }
    if not art["bg"]["title"] and not art["en"]["title"]:
        raise ValueError("needs title_bg or title_en")
    return art


def main():
    articles, errors = [], 0
    for path in sorted(SRC.glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        try:
            articles.append(parse(path))
            print(f"ok {path.name}")
        except Exception as e:
            errors += 1
            print(f"!! {path.name}: {e}", file=sys.stderr)
    articles.sort(key=lambda a: a["date"], reverse=True)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(articles, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved {len(articles)} articles to {OUT.relative_to(ROOT)}")
    if errors:
        sys.exit(1)  # makes the GitHub Action show a red X so you notice the broken file


if __name__ == "__main__":
    main()
