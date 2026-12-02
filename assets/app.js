/* BG Vesti — bilingual news site. No frameworks, no build step. */
(function () {
  "use strict";

  var T = {
    bg: {
      home: "Начало", headlines: "Заглавия от медиите", ours: "Нашите материали",
      latest: "Последни заглавия", all: "Всички", seeAll: "Виж всички →", more: "Покажи още",
      back: "← Към началото", noArticles: "Все още няма статии в тази рубрика.",
      noNews: "Заглавията се зареждат автоматично след публикуване на сайта.",
      bothLangs: "Покажи заглавия и на английски", onlyLang: "Само на български",
      readIn: "Read this article in English", missing: "Тази статия все още няма превод на български. Показваме английската версия.",
      updated: "Заглавията са обновени", note: "Заглавията водят към статиите на съответните издатели. Авторските права са на техните автори.",
      contact: "Контакт", by: "Автор", loadError: "Неуспешно зареждане на данните.",
      cats: { bulgaria: "България", politics: "Политика", economy: "Икономика", society: "Общество", culture: "Култура", sport: "Спорт", world: "Свят", diaspora: "Диаспора", site: "За сайта" }
    },
    en: {
      home: "Home", headlines: "Media headlines", ours: "Our stories",
      latest: "Latest headlines", all: "All", seeAll: "See all →", more: "Show more",
      back: "← Back to home", noArticles: "No articles in this section yet.",
      noNews: "Headlines load automatically once the site is published.",
      bothLangs: "Also show Bulgarian-language headlines", onlyLang: "English only",
      readIn: "Прочетете статията на български", missing: "This article has no English version yet. Showing the Bulgarian version.",
      updated: "Headlines updated", note: "Headlines link to the original stories on each publisher's site. Copyright belongs to their authors.",
      contact: "Contact", by: "By", loadError: "Could not load the site data.",
      cats: { bulgaria: "Bulgaria", politics: "Politics", economy: "Economy", society: "Society", culture: "Culture", sport: "Sport", world: "World", diaspora: "Diaspora", site: "About the site" }
    }
  };
  var CAT_ORDER = ["bulgaria", "politics", "economy", "society", "culture", "sport", "world", "diaspora", "site"];

  var state = { lang: "bg", config: null, articles: [], news: { items: [] }, source: "all", both: false, shown: 30 };

  // ---------- helpers ----------
  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function t(key) { return T[state.lang][key]; }
  function catName(c) { return T[state.lang].cats[c] || c; }
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function locale() { return state.lang === "bg" ? "bg-BG" : "en-GB"; }

  function fmtDate(iso) {
    if (!iso) return "";
    var d = new Date(iso.length === 10 ? iso + "T12:00:00" : iso);
    if (isNaN(d)) return iso;
    return d.toLocaleDateString(locale(), { day: "numeric", month: "long", year: "numeric" });
  }
  function ago(iso) {
    if (!iso) return "";
    var diff = (new Date(iso) - new Date()) / 1000;
    if (isNaN(diff)) return "";
    var rtf = new Intl.RelativeTimeFormat(locale(), { numeric: "auto" });
    var a = Math.abs(diff);
    if (a < 3600) return rtf.format(Math.round(diff / 60), "minute");
    if (a < 86400) return rtf.format(Math.round(diff / 3600), "hour");
    if (a < 86400 * 7) return rtf.format(Math.round(diff / 86400), "day");
    return fmtDate(iso);
  }

  // Pick the article text in the current language, falling back to the other one.
  function view(a) {
    var other = state.lang === "bg" ? "en" : "bg";
    var cur = a[state.lang] || {};
    if (cur.title) return { v: cur, fallback: false, hasOther: !!(a[other] && a[other].title) };
    return { v: a[other], fallback: true, hasOther: false };
  }

  // Each article has its own page (made by scripts/build_pages.py); the offline preview uses #/a/ links instead.
  function artUrl(a) {
    if (window.__DATA__) return "#/a/" + encodeURIComponent(a.slug);
    var x = view(a);
    var lang = x.fallback ? (state.lang === "bg" ? "en" : "bg") : state.lang;
    return (lang === "en" ? "en/" : "") + "a/" + encodeURIComponent(a.slug) + "/";
  }

  function pic(a, cls) {
    if (a.image) return '<div class="pic ' + cls + '" style="background-image:url(&quot;' + esc(a.image) + '&quot;)"></div>';
    return '<div class="pic placeholder c-' + esc(a.category) + " " + cls + '"><span>' + esc(catName(a.category)) + "</span></div>";
  }

  // ---------- chrome ----------
  function renderChrome() {
    var c = state.config, L = state.lang;
    document.documentElement.lang = L;
    $("logo").textContent = c.siteName[L];
    $("tagline").textContent = c.tagline[L];
    $("foot-name").textContent = c.siteName[L];
    $("foot-about").innerHTML = esc(c.about[L]) + ' <a href="' + (window.__DATA__ ? "#/a/about" : (L === "en" ? "en/" : "") + "a/about/") + '">' + (L === "en" ? "About us" : "За нас") + "</a>";
    $("foot-note").textContent = t("note");
    $("foot-updated").textContent = state.news.updated ? t("updated") + ": " + ago(state.news.updated) : "";
    $("foot-contact").innerHTML = c.contactEmail ? t("contact") + ': <a href="mailto:' + esc(c.contactEmail) + '">' + esc(c.contactEmail) + "</a>" : "";
    var today = new Date().toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    $("today").textContent = today;
    Array.prototype.forEach.call(document.querySelectorAll(".lang button"), function (b) {
      b.classList.toggle("on", b.getAttribute("data-lang") === L);
    });

    var used = {};
    state.articles.forEach(function (a) { used[a.category] = true; });
    var links = [["#/", t("home")], ["#/headlines", t("headlines")]];
    CAT_ORDER.forEach(function (c) { if (used[c] && c !== "site") links.push(["#/c/" + c, catName(c)]); });
    var here = location.hash || "#/";
    $("nav").innerHTML = links.map(function (l) {
      return '<a href="' + l[0] + '"' + (here === l[0] ? ' class="on"' : "") + ">" + esc(l[1]) + "</a>";
    }).join("");
  }

  // ---------- pieces ----------
  function cardHTML(a) {
    var x = view(a);
    return '<a class="card" href="' + esc(artUrl(a)) + '">' + pic(a, "") +
      '<span class="kicker">' + esc(catName(a.category)) + "</span>" +
      "<h3>" + esc(x.v.title) + "</h3>" +
      (x.v.summary ? "<p>" + esc(x.v.summary) + "</p>" : "") +
      '<span class="meta">' + esc(fmtDate(a.date)) + "</span></a>";
  }

  function newsList() {
    var L = state.lang;
    return state.news.items.filter(function (n) {
      if (!state.both && n.lang !== L) return false;
      return state.source === "all" || n.source === state.source;
    });
  }

  function headlinesHTML(limit, full) {
    var items = newsList();
    var sources = [];
    state.news.items.forEach(function (n) {
      if ((state.both || n.lang === state.lang) && sources.indexOf(n.source) < 0) sources.push(n.source);
    });
    var chips = '<div class="chips">' + ["all"].concat(sources).map(function (s) {
      return '<button class="chip' + (state.source === s ? " on" : "") + '" data-src="' + esc(s) + '">' + esc(s === "all" ? t("all") : s) + "</button>";
    }).join("") + "</div>";
    if (full) {
      chips += '<div class="chips"><button class="chip' + (state.both ? " on" : "") + '" data-both="1">' + esc(state.both ? t("onlyLang") : t("bothLangs")) + "</button></div>";
    }
    if (!items.length) return chips + '<p class="empty">' + esc(t("noNews")) + "</p>";
    var list = items.slice(0, limit).map(function (n) {
      return '<li><a class="h ext" href="' + esc(n.link) + '" target="_blank" rel="noopener">' + esc(n.title) + "</a>" +
        (full && n.summary ? '<p class="sum">' + esc(n.summary) + "</p>" : "") +
        '<div class="meta"><span class="src">' + esc(n.source) + "</span>" + esc(ago(n.date)) + "</div></li>";
    }).join("");
    var more = full && items.length > limit ? '<button class="more" data-more="1">' + esc(t("more")) + "</button>" : "";
    return chips + '<ul class="headlines">' + list + "</ul>" + more;
  }

  // ---------- pages ----------
  function pageHome() {
    var arts = state.articles.filter(function (a) { return a.category !== "site" && view(a).v && view(a).v.title; });
    var hero = arts.filter(function (a) { return a.featured; })[0] || arts[0];
    var rest = arts.filter(function (a) { return a !== hero; });
    var left = "", restHTML = "";
    if (hero) {
      var x = view(hero);
      left += '<a class="hero" href="' + esc(artUrl(hero)) + '">' + pic(hero, "") +
        '<span class="kicker">' + esc(catName(hero.category)) + "</span><h2>" + esc(x.v.title) + "</h2>" +
        (x.v.summary ? "<p>" + esc(x.v.summary) + "</p>" : "") +
        '<span class="meta">' + esc(fmtDate(hero.date)) + "</span></a>";
    }
    if (rest.length) restHTML = '<h2 class="section-title">' + esc(t("ours")) + '</h2><div class="cards">' + rest.map(cardHTML).join("") + "</div>";
    if (!left) left = '<p class="empty">' + esc(t("noArticles")) + "</p>";

    var right = '<h2 class="section-title">' + esc(t("latest")) + ' <a href="#/headlines">' + esc(t("seeAll")) + "</a></h2>" + headlinesHTML(12, false);
    return '<div class="layout"><div class="top">' + left + '</div><aside>' + right + '</aside><div class="rest">' + restHTML + "</div></div>";
  }

  function pageCategory(cat) {
    var arts = state.articles.filter(function (a) { return a.category === cat; });
    return '<div class="layout"><div class="top"><h2 class="section-title">' + esc(catName(cat)) + "</h2>" +
      (arts.length ? '<div class="cards">' + arts.map(cardHTML).join("") + "</div>" : '<p class="empty">' + esc(t("noArticles")) + "</p>") +
      '</div><aside><h2 class="section-title">' + esc(t("latest")) + "</h2>" + headlinesHTML(10, false) + "</aside></div>";
  }

  function pageHeadlines() {
    return '<div class="article" style="max-width:820px"><h2 class="section-title">' + esc(t("headlines")) + "</h2>" +
      '<p class="note">' + esc(t("note")) + "</p>" + headlinesHTML(state.shown, true) + "</div>";
  }

  function pageArticle(slug) {
    var a = state.articles.filter(function (x) { return x.slug === slug; })[0];
    if (!a) return '<div class="article"><a class="back" href="#/">' + esc(t("back")) + '</a><p class="empty">404</p></div>';
    var x = view(a);
    document.title = x.v.title + " — " + state.config.siteName[state.lang];
    return '<article class="article"><a class="back" href="#/">' + esc(t("back")) + "</a>" +
      (x.fallback ? '<p class="note">' + esc(t("missing")) + "</p>" : "") +
      '<span class="kicker">' + esc(catName(a.category)) + "</span><h1>" + esc(x.v.title) + "</h1>" +
      (x.v.summary ? '<p class="lede">' + esc(x.v.summary) + "</p>" : "") +
      '<div class="meta">' + esc(fmtDate(a.date)) + (a.author ? " · " + esc(t("by")) + " " + esc(a.author) : "") + "</div>" +
      (a.image ? pic(a, "") : "") +
      '<div class="body">' + x.v.html + "</div>" +
      (x.hasOther ? '<div class="other-lang"><button data-switch="1">' + esc(t("readIn")) + "</button></div>" : "") +
      "</article>";
  }

  // ---------- router ----------
  function render() {
    var h = location.hash || "#/";
    var m;
    document.title = state.config.siteName[state.lang];
    renderChrome();
    var html;
    if ((m = h.match(/^#\/a\/(.+)$/))) html = pageArticle(decodeURIComponent(m[1]));
    else if ((m = h.match(/^#\/c\/(.+)$/))) html = pageCategory(m[1]);
    else if (h === "#/headlines") html = pageHeadlines();
    else html = pageHome();
    $("app").innerHTML = html;
  }

  function setLang(l) {
    state.lang = l === "en" ? "en" : "bg";
    state.source = "all";
    store("lang", state.lang);
    render();
  }

  document.addEventListener("click", function (e) {
    var b = e.target.closest("button");
    if (!b) return;
    if (b.hasAttribute("data-lang")) setLang(b.getAttribute("data-lang"));
    else if (b.hasAttribute("data-src")) { state.source = b.getAttribute("data-src"); render(); }
    else if (b.hasAttribute("data-both")) { state.both = !state.both; state.source = "all"; render(); }
    else if (b.hasAttribute("data-more")) { state.shown += 30; render(); }
    else if (b.hasAttribute("data-switch")) setLang(state.lang === "bg" ? "en" : "bg");
  });
  window.addEventListener("hashchange", function () { state.shown = 30; render(); window.scrollTo(0, 0); });

  // ---------- start ----------
  function getJSON(url) {
    return fetch(url, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(url); return r.json(); });
  }

  function start(data) {
    state.config = data.config;
    state.articles = data.articles || [];
    state.news = data.news || { items: [] };
    var q = new URLSearchParams(location.search).get("lang");
    var saved = store("lang");
    var nav = (navigator.language || "").toLowerCase().indexOf("bg") === 0 ? "bg" : null;
    state.lang = q || saved || nav || "bg";
    if (state.lang !== "en") state.lang = "bg";
    render();
  }

  if (window.__DATA__) {
    start(window.__DATA__); // used by the offline preview
  } else {
    Promise.all([
      getJSON("config.json"),
      getJSON("data/articles.json"),
      getJSON("data/news.json").catch(function () { return { items: [] }; })
    ]).then(function (r) {
      start({ config: r[0], articles: r[1], news: r[2] });
    }).catch(function () {
      $("app").innerHTML = '<p class="empty">Неуспешно зареждане / Could not load the site data.</p>';
    });
  }
})();
