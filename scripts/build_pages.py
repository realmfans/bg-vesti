"""Make one real web page per article (Bulgarian and English), plus sitemap.xml and RSS feeds.

Run after build_articles.py. Pages are written to:
    a/<slug>/index.html       Bulgarian version
    en/a/<slug>/index.html    English version
These give every article its own address, so Google can find it and
Facebook / WhatsApp / Messenger show a proper preview when it's shared.
"""
import json
import shutil
from datetime import datetime, timezone
from email.utils import format_datetime
from html import escape
from urllib.parse import quote
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ARTICLES = json.loads((ROOT / "data" / "articles.json").read_text(encoding="utf-8"))
BASE = CONFIG.get("siteUrl", "").rstrip("/")
DEFAULT_IMAGE = "images/og-default.png"

MONTHS_BG = ["януари", "февруари", "март", "април", "май", "юни", "юли", "август",
             "септември", "октомври", "ноември", "декември"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August",
             "September", "October", "November", "December"]
CATS = {
    "bg": {"bulgaria": "България", "politics": "Политика", "economy": "Икономика", "society": "Общество",
           "culture": "Култура", "sport": "Спорт", "world": "Свят", "diaspora": "Диаспора", "site": "За сайта"},
    "en": {"bulgaria": "Bulgaria", "politics": "Politics", "economy": "Economy", "society": "Society",
           "culture": "Culture", "sport": "Sport", "world": "World", "diaspora": "Diaspora", "site": "About the site"},
}
TXT = {
    "bg": {"home": "Начало", "headlines": "Заглавия от медиите", "back": "← Към началото", "by": "Автор",
           "other": "Read this article in English", "note": "Заглавията водят към статиите на съответните издатели. Авторските права са на техните автори.",
           "contact": "Контакт", "locale": "bg_BG", "about": "За нас",
           "share": "Сподели:", "copy": "Копирай връзката", "copied": "Копирано!", "more": "Още…"},
    "en": {"home": "Home", "headlines": "Media headlines", "back": "← Back to home", "by": "By",
           "other": "Прочетете статията на български", "note": "Headlines link to the original stories on each publisher's site. Copyright belongs to their authors.",
           "contact": "Contact", "locale": "en_GB", "about": "About us",
           "share": "Share:", "copy": "Copy link", "copied": "Copied!", "more": "More…"},
}


def has(art, lang):
    return bool(art.get(lang, {}).get("title"))


def path_for(slug, lang):
    return ("en/" if lang == "en" else "") + "a/" + slug + "/"


def url_for(slug, lang):
    return BASE + "/" + path_for(slug, lang)


def nice_date(iso, lang):
    try:
        d = datetime.strptime(iso, "%Y-%m-%d")
    except ValueError:
        return iso
    if lang == "bg":
        return f"{d.day} {MONTHS_BG[d.month - 1]} {d.year} г."
    return f"{d.day} {MONTHS_EN[d.month - 1]} {d.year}"


def rfc822(iso):
    try:
        d = datetime.strptime(iso, "%Y-%m-%d").replace(hour=12, tzinfo=timezone.utc)
    except ValueError:
        d = datetime.now(timezone.utc)
    return format_datetime(d)


def share_bar(url, title, t):
    u, both = quote(url, safe=""), quote(title + " " + url, safe="")
    return (f'<div class="share"><span>{t["share"]}</span>'
            f'<a class="fb" href="https://www.facebook.com/sharer/sharer.php?u={u}" target="_blank" rel="noopener">Facebook</a>'
            f'<a class="wa" href="https://wa.me/?text={both}" target="_blank" rel="noopener">WhatsApp</a>'
            f'<a class="vb" href="viber://forward?text={both}">Viber</a>'
            f'<a class="ms m-only" href="fb-messenger://share/?link={u}">Messenger</a>'
            f'<a class="tg" href="https://t.me/share/url?url={u}&amp;text={quote(title, safe="")}" target="_blank" rel="noopener">Telegram</a>'
            f'<button type="button" data-copy="{escape(url)}" data-done="{escape(t["copied"])}">{t["copy"]}</button>'
            f'<button type="button" data-native hidden>{t["more"]}</button></div>')


SHARE_JS = """<script>
document.addEventListener("click", function (e) {
  var b = e.target.closest("[data-copy]");
  if (b) {
    var done = function () { var o = b.textContent; b.textContent = b.getAttribute("data-done"); setTimeout(function () { b.textContent = o; }, 2000); };
    if (navigator.clipboard) navigator.clipboard.writeText(b.getAttribute("data-copy")).then(done, function () {}); else done();
  }
  var n = e.target.closest("[data-native]");
  if (n && navigator.share) navigator.share({ title: document.title, url: location.href }).catch(function () {});
});
if (navigator.share) document.querySelectorAll("[data-native]").forEach(function (n) { n.hidden = false; });
</script>"""


def page(art, lang):
    t, v = TXT[lang], art[lang]
    other = "bg" if lang == "en" else "en"
    up = "../../../" if lang == "en" else "../../"  # from the page folder back to the site root
    home = up + ("?lang=en" if lang == "en" else "")
    site = CONFIG["siteName"][lang]
    url = url_for(art["slug"], lang)
    image = BASE + "/" + (art.get("image") or DEFAULT_IMAGE)
    title, summary = v["title"], v.get("summary", "")
    cat = CATS[lang].get(art["category"], art["category"])

    alternates = f'<link rel="alternate" hreflang="{lang}" href="{url}">\n'
    lang_links = f'<a class="on" href="{escape(url)}">{"БГ" if lang == "bg" else "EN"}</a>'
    other_link = ""
    if has(art, other):
        ourl = url_for(art["slug"], other)
        alternates += f'  <link rel="alternate" hreflang="{other}" href="{ourl}">\n'
        lang_links = (f'<a{" class=on" if lang == "bg" else ""} href="{up}{path_for(art["slug"], "bg")}">БГ</a>'
                      f'<a{" class=on" if lang == "en" else ""} href="{up}{path_for(art["slug"], "en")}">EN</a>')
        other_link = f'<div class="other-lang"><a href="{up}{path_for(art["slug"], other)}">{t["other"]}</a></div>'

    ld = {
        "@context": "https://schema.org", "@type": "NewsArticle",
        "headline": title, "description": summary, "image": [image],
        "datePublished": art["date"], "inLanguage": lang,
        "author": {"@type": "Organization" if "Редакцията" in art.get("author", "") or not art.get("author") else "Person",
                   "name": art.get("author") or site},
        "publisher": {"@type": "Organization", "name": site},
        "mainEntityOfPage": url,
    }
    pic = ""
    if art.get("image"):
        pic = f'<div class="pic" style="background-image:url(&quot;{escape(up + art["image"])}&quot;)"></div>'
    body = v["html"].replace('src="images/', f'src="{up}images/')
    contact = ""
    if CONFIG.get("contactEmail"):
        e = escape(CONFIG["contactEmail"])
        contact = f'<p>{t["contact"]}: <a href="mailto:{e}">{e}</a></p>'

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)} — {escape(site)}</title>
  <meta name="description" content="{escape(summary)}">
  <link rel="canonical" href="{url}">
  {alternates}  <link rel="alternate" type="application/rss+xml" title="{escape(site)}" href="{BASE}/{'en/' if lang == 'en' else ''}feed.xml">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="{escape(site)}">
  <meta property="og:locale" content="{t['locale']}">
  <meta property="og:title" content="{escape(title)}">
  <meta property="og:description" content="{escape(summary)}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{escape(image)}">
  <meta property="article:published_time" content="{escape(art['date'])}">
  <meta name="twitter:card" content="summary_large_image">
  <script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
  <link rel="stylesheet" href="{up}assets/style.css">
</head>
<body>
  <div class="tricolor" aria-hidden="true"><span></span><span></span><span></span></div>
  <header class="masthead">
    <div class="wrap masthead-top">
      <span class="today"></span>
      <div class="lang" role="group" aria-label="Language">{lang_links}</div>
    </div>
    <div class="wrap">
      <a href="{home}" class="logo">{escape(site)}</a>
      <p class="tagline">{escape(CONFIG['tagline'][lang])}</p>
    </div>
    <nav class="nav wrap" aria-label="Sections">
      <a href="{home}">{t['home']}</a>
      <a href="{home}#/headlines">{t['headlines']}</a>
    </nav>
  </header>
  <main class="wrap">
    <article class="article">
      <a class="back" href="{home}">{t['back']}</a>
      <span class="kicker">{escape(cat)}</span>
      <h1>{escape(title)}</h1>
      {f'<p class="lede">{escape(summary)}</p>' if summary else ''}
      <div class="meta">{nice_date(art['date'], lang)}{(' · ' + t['by'] + ' ' + escape(art['author'])) if art.get('author') else ''}</div>
      {pic}
      <div class="body">{body}</div>
      {share_bar(url, title, t)}
      {other_link}
    </article>
  </main>
  <footer class="footer">
    <div class="wrap footer-grid">
      <div><strong>{escape(site)}</strong><p>{escape(CONFIG['about'][lang])} <a href="{up}{path_for('about', lang)}">{t['about']}</a></p></div>
      <div><p>{t['note']}</p>{contact}</div>
    </div>
  </footer>
  {SHARE_JS}
</body>
</html>
"""


def feed(lang):
    site = CONFIG["siteName"][lang]
    items = []
    for a in ARTICLES:
        if not has(a, lang):
            continue
        u = url_for(a["slug"], lang)
        items.append(f"""  <item>
    <title>{escape(a[lang]['title'])}</title>
    <link>{u}</link>
    <guid>{u}</guid>
    <pubDate>{rfc822(a['date'])}</pubDate>
    <description>{escape(a[lang].get('summary', ''))}</description>
  </item>""")
    home = BASE + "/" + ("?lang=en" if lang == "en" else "")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>{escape(site)}</title>
  <link>{escape(home)}</link>
  <description>{escape(CONFIG['tagline'][lang])}</description>
  <language>{lang}</language>
{chr(10).join(items)}
</channel>
</rss>
"""


def main():
    if not BASE:
        raise SystemExit("config.json needs \"siteUrl\"")
    for folder in ("a", "en"):
        shutil.rmtree(ROOT / folder, ignore_errors=True)
    (ROOT / "a").mkdir()
    (ROOT / "en" / "a").mkdir(parents=True)

    urls = [(BASE + "/", datetime.now(timezone.utc).strftime("%Y-%m-%d"))]
    count = 0
    for art in ARTICLES:
        for lang in ("bg", "en"):
            if not has(art, lang):
                continue
            out = ROOT / path_for(art["slug"], lang) / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(page(art, lang), encoding="utf-8")
            urls.append((url_for(art["slug"], lang), art["date"]))
            count += 1

    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u, d in urls:
        sitemap.append(f"  <url><loc>{escape(u)}</loc><lastmod>{escape(d)}</lastmod></url>")
    sitemap.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8")
    (ROOT / "feed.xml").write_text(feed("bg"), encoding="utf-8")
    (ROOT / "en" / "feed.xml").write_text(feed("en"), encoding="utf-8")
    print(f"Made {count} article pages, sitemap.xml and RSS feeds")


if __name__ == "__main__":
    main()
