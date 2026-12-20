# -*- coding: utf-8 -*-
"""SEO review 2026-12-13, items 19-22: the first paint holds the place of what
the script reveals, a phone gets the small article photo, the sitemap names
fewer player pages, and the pair / scorers card is on the page and in the
image sitemap.

    python tests/test_site_dec13.py     (from the repo root, after a build)
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
bad = []


def ck(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        bad.append(name)


def rd(p):
    return io.open(p, encoding="utf-8").read()


css = rd("site_src/style.css")
home = rd("dist/index.html")

# ---- item 19: nothing moves when the script arrives
ck("1 html.js is set in <head>, before the stylesheet paints",
   "c.add('js')" in home.split("</head>")[0])
m = re.search(r'<style>\.js #days>\.day:not\(\[data-day="([0-9-]+)"\]\)\{display:none\}</style>', home)
ck("2 the home page hides every inlined day but one from the first paint", bool(m))
days = re.findall(r'<section class="day" data-day="([0-9-]+)"', home)
today = re.search(r'id="days" data-today="([0-9-]+)"', home).group(1)
all_days = re.search(r'data-days="([0-9,-]*)"', home).group(1).split(",")
first = next((d for d in all_days if d >= today), all_days[-1])
ck("3 the day left showing is the one MATCHES_JS opens (today, else the next)", bool(m) and m.group(1) == first)
ck("4 that day is one of the inlined sections", bool(m) and m.group(1) in days)
ck("5 the day bar already carries that day's name", bool(re.search(r'id="dayLabel"[^>]*>[^<]+<', home)))
ck("6 a day fragment carries no such rule (the script shows it itself)",
   all(".js #days" not in rd(os.path.join("dist/matches/d", f)) for f in os.listdir("dist/matches/d")[:5]))
for i, sel in enumerate((".js .daynav[hidden]", ".js .dn-quick[hidden]", ".js .mfilters[hidden]",
                         ".js .share-btn.shot-m[hidden]", ".js .follow-btn[hidden]",
                         ".js .st-tabs .ltabs[hidden]"), 7):
    ck(f"{i} {sel} keeps its place (visibility, not display)",
       bool(re.search(re.escape(sel) + r"[^{]*\{display:[a-z-]+!important;visibility:hidden\}", css)))
ck("13 the day's heading is hidden where scripts run, as the script did", ".js #days .day-h{display:none}" in css)
club = rd("dist/team/zamalek.html")
ck("14 the follow button is drawn with its words, so its width is held",
   bool(re.search(r'class="follow-btn"[^>]*hidden>⭐ تابع الزمالك</button>', club)))

# ---- item 20: the article photo
from site_lib.config import load  # noqa: E402
arts = [a for a in load("articles.json") if "/media/" in str(a.get("image_url") or "") and not a.get("match_id")]
a = next(x for x in arts if os.path.exists(os.path.join("media", "thumbs", str(x["image_url"]).rsplit("/", 1)[1])))
page = rd(f"dist/a/{a['article_id']}.html")
name = str(a["image_url"]).rsplit("/", 1)[1]
ck("15 a phone is offered the 640px copy",
   f'<source media="(max-width:640px)" srcset="https://elgoon.com/media/thumbs/{name}">' in page
   or f'<source media="(max-width:640px)" srcset="/media/thumbs/{name}">' in page)
ck("16 the <img> itself still names the full photo",
   bool(re.search(r'<img class="a-img" src="[^"]*/media/' + re.escape(name) + '"', page)))
ck("17 og:image stays the full photo", f"/media/thumbs/{name}" not in page.split("</head>")[0])

# ---- item 21: the sitemap names fewer player pages
import site_lib.players as PL  # noqa: E402
ck("18 a curated club's player is named", PL.in_sitemap({}, {"apps": 5, "goals": 0}))
ck("19 another club's player who scored is named", PL.in_sitemap({"page_only": True}, {"apps": 5, "goals": 1}))
ck("20 ... or who played ten matches", PL.in_sitemap({"page_only": True}, {"apps": 10, "goals": 0}))
ck("21 ... and not the one with six matches and no goal", not PL.in_sitemap({"page_only": True}, {"apps": 6, "goals": 0}))
sm = rd("dist/sitemap-pages.xml")
listed = set(re.findall(r"/player/(\d+)<", sm))
files = [f[:-5] for f in os.listdir("dist/player") if f.endswith(".html")]
indexable = [f for f in files if 'content="noindex' not in rd(f"dist/player/{f}.html")[:3000]]
# 2026-12-20: while players.PLAYERS_INDEXED is off, no player page is indexable or named
if PL.PLAYERS_INDEXED:
    ck("22 fewer player pages in the sitemap than are indexable", 0 < len(listed) < len(indexable))
else:
    ck("22 player pages are out of the index: none indexable, none in the sitemap, all still written",
       not listed and not indexable and len(files) > 50)
ck("23 every player page the sitemap names is indexable", listed <= set(indexable))

# ---- item 22: the card on the page, and the image sitemap
h = rd("dist/h2h/al-ahly-zamalek.html")
og = re.search(r'og:image" content="https://elgoon\.com(/og/h2h/al-ahly-zamalek\.jpg\?v=[0-9-]+)"', h)
ck("24 the pair's card address carries the tally", bool(og))
ck("25 the same card is an <img> on the page, with the numbers in its alt",
   bool(og) and f'<figure class="og-fig"><img src="{og.group(1)}" alt="بطاقة حصيلة مواجهات الأهلي والزمالك' in h)
ck("26 the card file is there", os.path.exists("dist/og/h2h/al-ahly-zamalek.jpg"))
s = rd("dist/scorers/egypt.html")
og = re.search(r'og:image" content="https://elgoon\.com(/og/scorers/egypt\.jpg\?v=[0-9-]+)"', s)
ck("27 the scorers card is versioned and on the page",
   bool(og) and f'<figure class="og-fig"><img src="{og.group(1)}" alt="بطاقة ترتيب هدافي' in s)
sa = rd("dist/sitemap-articles.xml")
ck("28 the articles' sitemap declares the image namespace", 'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"' in sa)
imgs = re.findall(r"<url><loc>([^<]+)</loc>(?:<lastmod>[^<]*</lastmod>)?<image:image><image:loc>([^<]+)</image:loc>", sa)
ck("29 article pages name their photo", len(imgs) > 100)
ck("30 never a placeholder, never the banner", all("/media/" in i and not i.endswith(".svg") for _, i in imgs))
ck("31 every named photo is a file we serve",
   all(os.path.exists(os.path.join("dist", i.split("elgoon.com/", 1)[1])) for _, i in imgs[:200]))
ck("32 every <url> still has exactly one <loc> of its own", sa.count("<url>") == len(re.findall(r"<url><loc>", sa)))
import indexnow  # noqa: E402
txt = indexnow.sitemap_text("dist/sitemap.xml")
ck("33 the page list read back from the sitemap holds no photo address",
   "/media/" not in "\n".join(re.findall(r"<loc>([^<]+)</loc>", txt)))

print("\nall good" if not bad else f"\n{len(bad)} FAILED: {bad}")
sys.exit(1 if bad else 0)
