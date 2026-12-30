# -*- coding: utf-8 -*-
r"""Items 41-46 of the rival-sites review (2026-12-03).

    python tests/test_dec03_rivals3.py      (from the repo root; the built-site part needs a build)

41  a table's image says the round, and its address changes when the table does
42  /day/<date> - a page for every day but today, old days from the archive
43  /search.json - clubs, competitions, meetings pages and players that have a page
44  the star on a match row and the «مبارياتي» chip
45  a league folds, the followed clubs' leagues come first
46  the line-up as an image
"""
import glob
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


def rd(*p):
    return io.open(os.path.join(*p), encoding="utf-8").read()


print("41. the table's image")
import og_card                                      # noqa: E402
whole = [{"played": 13, "pts": 30}, {"played": 13, "pts": 20}]
part = [{"played": 13, "pts": 30}, {"played": 12, "pts": 20}]
ck("every club on the same number of matches: «بعد الجولة 13»", og_card.table_stamp(whole, "3 ديسمبر") == "بعد الجولة 13")
ck("a round half played: the date, never a round", og_card.table_stamp(part, "3 ديسمبر") == "حتى 3 ديسمبر")
ck("a season not begun: the date", og_card.table_stamp([{"played": 0}, {"played": 0}], "3 ديسمبر") == "حتى 3 ديسمبر")
ck("the version moves with the table", og_card.table_version(whole) != og_card.table_version(part)
   and og_card.table_version(whole) == og_card.table_version([dict(r) for r in whole]))

print("42. the day pages - the pool")
from site_lib import daypages as DP                 # noqa: E402
fin = lambda m: m.get("home_score") is not None     # noqa: E731
feed = [{"match_id": 1, "kickoff": "2026-12-02"}, {"match_id": 2, "kickoff": "2026-12-03"}, {"match_id": 3, "kickoff": "2026-12-04"}]
arch = [{"match_id": 1, "kickoff": "2026-12-02", "home_score": 1},           # the feed's own day: the feed's copy
        {"match_id": 9, "kickoff": "2026-12-02", "home_score": 1},           # a feed day is the feed's, whole
        {"match_id": 10, "kickoff": "2026-11-20", "home_score": 2},
        {"match_id": 11, "kickoff": "2026-11-20"},                           # never got its score
        {"match_id": 12, "kickoff": "2026-12-03", "home_score": 0}]
p = DP.pool(feed, arch, "2026-12-03", fin)
ck("today is left out of the plain pool", "2026-12-03" not in p)
ck("with_today: today as the feed has it (2026-12-25, the page was a 404 on its own day)",
   [m["match_id"] for m in DP.pool(feed, arch, "2026-12-03", fin, with_today=True)["2026-12-03"]] == [2])
_t3 = DP.texts("2026-12-03", "الخميس 3 ديسمبر 2026", "2026-12-03", 7, ["الدوري المصري"])
ck("today: «مباريات اليوم <date>», title with «المواعيد والنتائج»",
   _t3[0] == "مباريات اليوم الخميس 3 ديسمبر 2026" and _t3[1].endswith(": المواعيد والنتائج") and "7 مباريات" in _t3[2])
ck("a feed day is shown as the feed has it", [m["match_id"] for m in p["2026-12-02"]] == [1])
ck("an old day comes from the archive, finished matches only", [m["match_id"] for m in p["2026-11-20"]] == [10])
ck("a day to come is the feed's", [m["match_id"] for m in p["2026-12-04"]] == [3])
h1, _t, desc = DP.texts("2026-12-02", "الأربعاء 2 ديسمبر 2026", "2026-12-03", 23, ["الدوري المصري", "الدوري السعودي"])
ck("a past day: «نتائج مباريات»", h1 == "نتائج مباريات أمس الأربعاء 2 ديسمبر 2026" and "23 مباراة في بطولتين" in desc)
ck("a day to come: «مواعيد مباريات» and Cairo time",
   DP.texts("2026-12-05", "السبت", "2026-12-03", 2, ["x"])[0] == "مواعيد مباريات السبت"
   and "بتوقيت القاهرة" in DP.texts("2026-12-05", "السبت", "2026-12-03", 2, ["x"])[2])
# 2026-12-30: the day before and the day after are searched by those words
ck("tomorrow: «مباريات الغد»; yesterday: «نتائج مباريات أمس»",
   DP.texts("2026-12-04", "الجمعة", "2026-12-03", 2, ["x"])[0] == "مباريات الغد الجمعة"
   and DP.texts("2026-12-02", "الأربعاء", "2026-12-03", 2, ["x"])[0] == "نتائج مباريات أمس الأربعاء"
   and DP.texts("2026-12-01", "الثلاثاء", "2026-12-03", 2, ["x"])[0] == "نتائج مباريات الثلاثاء")
ck("the days around a day that have a page: three each side, never the day itself",
   DP.week_strip(list("abcdefghi"), 4) == list("bcd") + list("fgh") and DP.week_strip(list("abc"), 0) == ["b", "c"])
ck("counts in Arabic", [DP.n_matches(n) for n in (1, 2, 3, 11)] == ["مباراة واحدة", "مباراتان", "3 مباريات", "11 مباراة"])
# 2026-12-21: the thinnest pages the sitemap named were days of 3-5 matches and days two weeks ahead
ck("a day's page is indexed with MIN_INDEX matches, and no further ahead than AHEAD_INDEX_D days",
   (DP.MIN_INDEX, DP.AHEAD_INDEX_D) == (6, 7)
   and DP.indexed("2026-12-02", "2026-12-21", 6) and not DP.indexed("2026-12-02", "2026-12-21", 5)
   and DP.indexed("2026-12-28", "2026-12-21", 12) and not DP.indexed("2026-12-29", "2026-12-21", 30)
   and not DP.indexed("", "2026-12-21", 30))
ck("...and the page writer asks that one function", "if DP.indexed(day, today, n):" in rd(root, "site_pages", "days.py")
   if "rd" in globals() and "root" in globals() else "if DP.indexed(day, today, n):" in open("site_pages/days.py", encoding="utf-8").read())

print("43. the search index - the pure part")
from site_lib import search as S                    # noqa: E402
S._there = lambda rel: "missing" not in rel         # noqa: E731
tps = [{"slug": "al-ahly", "name": "الأهلي"}, {"slug": "missing-club", "name": "بلا صفحة"}]
ck("a club without a written page is not listed", S.clubs(tps) == [[0, "الأهلي", "/team/al-ahly", ""]])
ck("a competition: its table first, one entry a label",
   S.comps({"A": "egypt", "B": "egypt2", "C": "missing"}, {"A": "الدوري المصري", "B": "الدوري المصري", "C": "x"}.get)
   == [[1, "الدوري المصري", "/standings/egypt", ""]])
ck("a pair", S.pairs([{"slug": "al-ahly-zamalek", "a": "الأهلي", "b": "الزمالك"}, {"slug": None, "a": "x", "b": "y"}])
   == [[2, "الأهلي والزمالك", "/h2h/al-ahly-zamalek", ""]])
sq = {"teams": {"7": {"n": "الأهلي", "p": [[1, "محمد الشناوي", 1, 37], [1, "محمد الشناوي", 1, 37], [9, "", 4, 20]]},
                "8": {"n": "مصر", "p": [[1, "محمد الشناوي", 1, 37]]}},
      "ix": {"Egyptian Premier League": {"الأهلي": 7, "غير معروف": 99}, "CAF Champions League": {"الأهلي": 7},
             "Africa Cup of Nations Qualification": {"مصر": 8}}}
match = lambda tp, m: tp["name"] == m["home"]       # noqa: E731
ck("a player: once, under his club, never under a national team",
   S.players(sq, tps, match, ("Africa Cup of Nations Qualification",)) == [[3, "محمد الشناوي", "/team/al-ahly", "الأهلي"]])

print("44-46. the scripts")
mj = rd("site_src", "snippets", "matches_js.html")
ck("44: stars in their own storage key, a week at most", "elgoonStars" in mj and "mrow-star" in mj and "mf-star" in mj)
ck("44: the chip filters the rows", "fStar && !stars[r.__sid]" in mj)
ck("45: a fold is remembered, the followed leagues first", "elgoonFold" in mj and "is-folded" in mj and "is-mine" in mj)
ck("43: the box fetches the index once, on focus", mj.count("fetch('/search.json')") == 1 and "addEventListener('focus',sLoad)" in mj)
ck("43: the hits are built as nodes, never as HTML from the index", "sBox.innerHTML" not in mj and "b.textContent=x[1]" in mj)
sj = rd("site_src", "snippets", "shot_js.html")
ck("46: the line-up image needs both elevens", "function drawXI" in sj and "function jobXI" in sj and "k==='x'" in sj)
css = rd("site_src", "style.css")
ck("the new pieces are styled", all(k in css for k in (".mrow-star", ".comp-fold", ".comp.is-folded .mlist{display:none}",
                                                       ".mf-hits", ".dp-nav", ".day-links", ".xi-shot")))

dist = "dist"
if not os.path.isdir(os.path.join(dist, "day")):
    print("\n(no build here - the built-site checks are skipped)")
else:
    print("42. the built day pages")
    from site_lib.config import REF_TODAY as today  # noqa: E402
    import indexnow                                 # noqa: E402
    days = sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(dist, "day", "*.html")))
    ck(f"{len(days)} day pages", len(days) > 20)
    if today in days:
        ck("today has its page: «مباريات اليوم», its own canonical",
           '<h1 class="page-h">مباريات اليوم' in rd(dist, "day", today + ".html")
           and f'rel="canonical" href="https://elgoon.com/day/{today}"' in rd(dist, "day", today + ".html"))
    sm = indexnow.sitemap_text(os.path.join(dist, "sitemap.xml"))
    in_sm = [d for d in days if f"/day/{d}<" in sm]
    ck(f"{len(in_sm)} of them in the sitemap", len(in_sm) > 15)
    past, nxt = [d for d in days if d < today], [d for d in days if d > today]
    for d, word in ((past[-1], "نتائج مباريات"), (nxt[0], "مباريات الغد" if DP._rel_day(nxt[0], today) == 1 else "مواعيد مباريات")) if past and nxt else ():
        h = rd(dist, "day", d + ".html")
        ck(f"/day/{d}: «{word}», its own canonical, rows that link match pages",
           f"<h1 class=\"page-h\">{word}" in h and f'rel="canonical" href="https://elgoon.com/day/{d}"' in h
           and 'class="mstretch" href="/m/' in h and 'class="comp-pick"' not in h)
    thin = [d for d in days if d not in in_sm]
    ck("a thin day is written but not indexed", all("noindex" in rd(dist, "day", d + ".html") for d in thin[:5]))
    home = rd(dist, "index.html")
    ck("the home page links the day before and the day after",
       bool(past and nxt) and f'href="/day/{past[-1]}"' in home and f'href="/day/{nxt[0]}"' in home)
    old = [d for d in past if d < min(re.findall(r'data-day="([0-9-]+)"', home) or [today])]
    ck(f"old days come from the archive ({len(old)})", len(old) > 30)

    print("43. the built index")
    rows = json.loads(rd(dist, "search.json"))
    kinds = [sum(1 for r in rows if r[0] == k) for k in range(4)]
    ck(f"clubs {kinds[0]}, competitions {kinds[1]}, pairs {kinds[2]}, players {kinds[3]}",
       kinds[0] > 50 and kinds[1] > 10 and kinds[2] > 10 and kinds[3] > 1000)
    ck("every entry lands on a written page", all(os.path.exists(os.path.join(dist, r[2].lstrip("/") + ".html")) for r in rows))
    ck("a player names his club", all(r[3] for r in rows if r[0] == 3) and not any(r[3] for r in rows if r[0] != 3))
    ck("the names are the ones the pages show", not any("جلطة سراي" in r[1] or "جلطة سراي" in r[3] for r in rows))

    print("41 and 46. the built pages")
    st = sorted(glob.glob(os.path.join(dist, "standings", "*.html")))
    ver = [f for f in st if re.search(r'og:image" content="[^"]+/og/standings/[^"]+\.jpg\?v=\d+-\d+"', io.open(f, encoding="utf-8").read())]
    ck(f"{len(ver)} table pages carry a versioned image", len(ver) >= 10)
    pages = sorted(glob.glob(os.path.join(dist, "m", "*.html")))
    xi = sum(1 for f in pages[:: max(1, len(pages) // 200)] if 'data-shot="x"' in io.open(f, encoding="utf-8").read())
    ck(f"match pages with the line-up image button in a sample of 200: {xi}", xi > 20)
    ck("the shared script draws it", "function drawXI" in rd(dist, "assets", "app.js"))

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
