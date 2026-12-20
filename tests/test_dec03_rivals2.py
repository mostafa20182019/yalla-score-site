# -*- coding: utf-8 -*-
r"""Items 35-40 of the rival-sites review (2026-12-03).

    python tests/test_dec03_rivals2.py      (from the repo root; the built-site part needs a build)

35  /abroad - the listed players, their clubs' last and next match
36  «تغييرات التشكيل الأساسي» against the side's match before in the competition
37  «هدافو الفريقين» before a match, only when the official table agrees
38  «مواعيد مباريات <club> في <month>» - a story kind and its card, behind FB_MONTH
39  the sitemap as an index of one file per page type
40  the manifest and the install bar
"""
import datetime
import glob
import io
import json
import os
import re
import sys
import tempfile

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


print("35. /abroad")
from site_lib import abroad as AB                   # noqa: E402
names = lambda m: (m["home"], m["away"])            # noqa: E731
pool = [{"match_id": 1, "home": "نيس", "away": "ليون", "home_score": 2, "away_score": 1, "kickoff": "2026-11-01", "competition": "Ligue 1",
         "goals": [{"side": "h", "player": "محمد عبدالمنعم"}, {"side": "a", "player": "محمد عبدالمنعم"}, {"side": "h", "player": "آخر"}]},
        {"match_id": 2, "home": "باريس", "away": "نيس", "home_score": 0, "away_score": 0, "kickoff": "2026-11-08", "competition": "Ligue 1", "goals": []}]
up = [{"match_id": 3, "home": "نيس", "away": "موناكو", "kickoff": "2026-12-06", "koff_time": "21:00", "competition": "Ligue 1"},
      {"match_id": 4, "home": "نيس", "away": "ليل", "kickoff": "2026-12-13", "koff_time": "", "competition": "Ligue 1"}]
rows = AB.player_rows([{"name": "محمد عبدالمنعم", "team": "نيس"}, {"name": "لاعب", "team": "ناد غائب"}], pool, up, [2, "3"], names)
r = rows[0]
ck("a goal is his only for his own club's side - the namesake on the other side is not counted", r["goals"] == 1 and r["played"] == 2)
ck("the last match is the newest, worded by its result, linked only when it has a page",
   r["last"]["txt"] == "تعادل نيس 0-0 مع باريس" and r["last"]["url"] == "/m/2.html")
ck("the next match is the nearest", r["next"]["txt"] == "أمام موناكو" and r["next"]["time"] == "21:00" and r["next"]["url"] == "/m/3.html")
ck("the line counts the CLUB's matches and says so", "في مباراتين لـنيس يتابعها الموقع" in r["line"] and "هدفًا واحدًا" in r["line"])
ck("a club with no match in the data says so, and shows nothing else", rows[1]["played"] == 0 and rows[1]["last"] is None
   and "لا مباريات" in rows[1]["line"])
ck("the page says the count is not the player's own appearances", "وليس عدد مشاركات اللاعب" in rd("site_src", "templates", "abroad.html"))
ck("the build writes it and the footer links it", "abroad_page(m_all, urls)" in rd("build_site.py")
   and '<a href="/abroad.html">المحترفون في الخارج</a>' in __import__("site_lib.shell").shell.foot())

print("36. line-up changes")
from site_lib import sides as SD                    # noqa: E402
from site_lib.matchdata import match_details_index  # noqa: E402


def xi(ids):
    return [{"name": f"p{i}", "aid": i} for i in ids]


def det(h, a, date, hx, ax, goals=()):
    return {"home": h, "away": a, "date": date, "goals": list(goals), "lineups": {"h": {"xi": xi(hx)}, "a": {"xi": xi(ax)}}}


A, B, C = "نادي أ", "نادي ب", "نادي ج"
e1 = det(A, B, "2026-10-01", range(1, 12), range(101, 112), [{"side": "h", "player": "p1"}, {"side": "h", "player": "p1"}, {"side": "a", "player": "p101", "tag": "عكسية"}])
e2 = det(C, A, "2026-10-08", range(201, 212), [1, 2, 3, 4, 5, 6, 7, 8, 9, 20, 21], [{"side": "a", "player": "p2"}])
e3 = det(A, C, "2026-10-15", [1, 2, 3, 4, 5, 6, 7, 8, 9, 20, 21], range(301, 312))
md = match_details_index([e1, e2, e3])
m1 = {"match_id": 1, "home": A, "away": B, "kickoff": "2026-10-01", "home_score": 2, "away_score": 1, "competition": "X", "status": "FINISHED"}
m2 = {"match_id": 2, "home": C, "away": A, "kickoff": "2026-10-08", "home_score": 0, "away_score": 1, "competition": "X", "status": "FINISHED"}
m3 = {"match_id": 3, "home": A, "away": C, "kickoff": "2026-10-15", "home_score": 0, "away_score": 0, "competition": "X", "status": "FINISHED"}
idx = SD.build([m1, m2, m3], md)
d2 = SD.xi_diff(idx, m2, e2, False)
ck("two came in and two went out against the match before; the opponent's first match has nothing to compare",
   len(d2) == 1 and d2[0]["team"] == A and d2[0]["n"] == 2 and d2[0]["came"] == ["p20", "p21"]
   and d2[0]["left"] == ["p10", "p11"] and d2[0]["opp"] == B)
d3 = SD.xi_diff(idx, m3, e3, False)
ck("the same eleven says so; an eleven sharing fewer than five starters is not compared at all",
   [x["n"] for x in d3 if x["team"] == A] == [0] and not [x for x in d3 if x["team"] == C])
h3 = SD.xi_diff_html(idx, m3, e3, False)
ck("the wording: «التشكيل الأساسي نفسه», and never a reason", "التشكيل الأساسي نفسه" in h3
   and not re.search("إصاب|إيقاف|موقوف|راحة|مصاب", h3 + SD.xi_diff_html(idx, m2, e2, False)))
ck("only the match BEFORE counts - a match is never compared with itself or a later one", SD.xi_diff(idx, m1, e1, False) == [])
ck("the other competition's «نادي أ» is another key", SD._key("X", A) != SD._key("Y", A))
msrc = rd("site_pages", "matches.py")
ck("the page shows it under the line-ups, for an announced eleven too", "_lu = _det or (prematch_for(md_idx, m) if st == \"UPCOMING\" else None)" in msrc)

print("37. the two sides' scorers")
table = [{"team": A, "played": 3, "gf": 3}, {"team": C, "played": 2, "gf": 0}, {"team": B, "played": 1, "gf": 1}]
ck("the list: goals for the side, an own goal for nobody", SD.top_scorers(idx, "X", A, table) == [("p1", 2), ("p2", 1)])
ck("a side that has not scored has an empty list, not a missing one", SD.top_scorers(idx, "X", C, table) == [])
ck("no table = nothing; a table with one more match played = nothing; other goals scored = nothing",
   SD.top_scorers(idx, "X", A, None) is None
   and SD.top_scorers(idx, "X", A, [{"team": A, "played": 4, "gf": 3}]) is None
   and SD.top_scorers(idx, "X", A, [{"team": A, "played": 3, "gf": 4}]) is None)
short = SD.build([m1, m2, m3], match_details_index([e1, e3]))
ck("one match of the side without details = no list for that side", SD.top_scorers(short, "X", A, table) is None)
up_m = {"home": A, "away": C, "competition": "X", "kickoff": "2026-10-22"}
hh = SD.scorers_html(idx, up_m, "الدوري", table)
ck("the block names the competition and each side's matches; one side missing = no block",
   "هدافو الفريقين في الدوري هذا الموسم" in hh and "من 3 مباريات" in hh and "لم يسجل أي لاعب بعد" in hh
   and SD.scorers_html(idx, up_m, "الدوري", table[:1]) == "")
ties = {"sc": {("X", "ت"): {f"q{i}": 1 for i in range(9)}}, "n": {("X", "ت"): 9}, "gf": {("X", "ت"): 9}, "whole": {("X", "ت")}}
ck("a tie longer than the list is dropped whole, never cut in the middle", SD.top_scorers(ties, "X", "ت", [{"team": "ت", "played": 9, "gf": 9}]) == [])
ck("only before the match", 'if st == "UPCOMING" else "")' in msrc and "_SD.scorers_html(_sides, m, comp, (st_by_comp.get" in msrc)

print("38. the month's fixtures")
import story_events as SE                           # noqa: E402
import story_social as SS                           # noqa: E402
import fb_post as fp                                # noqa: E402
ms = [{"match_id": 10 + i, "home": "الأهلي" if i % 2 else "غزل المحلة", "away": "غزل المحلة" if i % 2 else "الأهلي",
       "kickoff": f"2026-12-{d:02d}", "koff_time": t, "status": "UPCOMING", "competition": "Egyptian Premier League"}
      for i, (d, t) in enumerate(((10, "20:00"), (14, ""), (2, "18:00")))]
ms.append(dict(ms[0], match_id=99, kickoff="2027-01-03"))
ev = SS.fixtures_month_event("al-ahly", ms, [], datetime.date(2026, 12, 3))
ck("the month's matches still to play, in date order - not the day before, not next month",
   ev and [r["day"] for r in ev["rows"]] == [10, 14] and ev["ref"] == "al-ahly:2026-12" and ev["kind"] == "club-fixtures-month")
ck("the wording: weekday, day, opponent, competition, the Cairo time; a match without a time says so",
   ev["lines"][0] == "🗓 مواعيد مباريات الأهلي في ديسمبر."
   and ev["lines"][1] == "الخميس 10 ديسمبر: أمام غزل المحلة — الدوري المصري — الساعة 20:00."
   and "الموعد لم يُحدد بعد" in ev["lines"][2] and ev["lines"][-1] == "المواعيد بتوقيت القاهرة.")
ck("never a word of prediction or a prize", not re.search("توقع|توقّع|جائزة|اكسب", ev["text"]))
ck("fewer than two matches = no post", SS.fixtures_month_event("al-ahly", ms[:1], [], datetime.date(2026, 12, 3)) is None)
ck("one club a day in the month's first days, nothing after them",
   len(SS.club_fixtures_month(ms, [], datetime.date(2026, 12, 1))) == 1
   and SS.club_fixtures_month(ms, [], datetime.date(2026, 12, 1 + len(SS.MONTH_CLUBS))) == []
   and SS.club_fixtures_month(ms, [], datetime.date(2026, 12, 2)) == [])       # day 2 is الزمالك, who has no match here
src = rd("fb_post.py")
os.environ.pop("FB_MONTH", None)
off = fp.month_on()
os.environ["FB_MONTH"] = "on"
on = fp.month_on()
os.environ.pop("FB_MONTH", None)
ck("its own switch FB_MONTH: off until the repo variable says on; printed, not posted, not counted as pending",
   not off and on and fp.MONTH_KINDS == (SS.KIND_FIXTURES,) and "(kind in MONTH_KINDS and not armed_month)" in src
   and "(kind in MONTH_KINDS and not month_on())" in src and SS.KIND_FIXTURES not in fp.SOCIAL_KINDS)
ck("both workflows hand the variable to the step", all(rd(".github", "workflows", w).count("FB_MONTH: ${{ vars.FB_MONTH }}") == 1
                                                      for w in ("fb-post.yml", "publish.yml")))
ck("registered before the social kinds; the visit is counted under its own kind",
   SS.KIND_FIXTURES in [k for k, _ in SE.DETECTORS] and '"club-fixtures-month"' in rd("worker.js"))
import fixtures_card as FXC                         # noqa: E402
from PIL import Image                               # noqa: E402
img = Image.open(io.BytesIO(FXC.render_bytes(ev)))
ck("the card is drawn at 1080x1350 without a crest too", img.size == (1080, 1350))

print("39. the sitemap index")
from site_lib import sitemap as FL                  # noqa: E402
ck("every path has exactly one file",
   [FL.sitemap_part(u) for u in ("/m/5.html", "/a/7.html", "/news.html", "/team/x.html", "/h2h/a-b.html", "/standings/e.html",
                                  "/fixtures/e/round-3.html", "/", "/tv.html", "/abroad.html")]
   == ["matches", "articles", "articles", "clubs", "clubs", "leagues", "leagues", "pages", "pages", "pages"])
ck("no file is called «news» - that name is the Google-News sitemap's", "news" not in [k for k, _ in FL.SITEMAP_PARTS])
import indexnow as IN                               # noqa: E402
tmp = tempfile.mkdtemp()
io.open(os.path.join(tmp, "sitemap.xml"), "w", encoding="utf-8").write(
    '<sitemapindex>\n  <sitemap><loc>https://elgoon.com/sitemap-a.xml</loc></sitemap>\n  <sitemap><loc>https://elgoon.com/sitemap-b.xml</loc></sitemap>\n</sitemapindex>')
io.open(os.path.join(tmp, "sitemap-a.xml"), "w", encoding="utf-8").write("<url><loc>https://elgoon.com/m/1</loc><lastmod>2026-12-03</lastmod></url>")
io.open(os.path.join(tmp, "sitemap-b.xml"), "w", encoding="utf-8").write("<url><loc>https://elgoon.com/a/2</loc><lastmod>2026-12-01</lastmod></url>")
txt = IN.sitemap_text(os.path.join(tmp, "sitemap.xml"))
ck("IndexNow reads the index and its files as one text; a plain urlset reads as before",
   "/m/1<" in txt and "/a/2<" in txt and IN.changed_today(os.path.join(tmp, "sitemap.xml"), today="2026-12-03")[1] == 1
   and IN.sitemap_text(os.path.join(tmp, "sitemap-a.xml")).startswith("<url>"))

print("40. the manifest and the install bar")
man = json.load(io.open(os.path.join("root-extras", "manifest.webmanifest"), encoding="utf-8"))
ck("an id, a counted start address, no «any maskable» icon, shortcuts to pages that exist",
   man["id"] == "/" and man["start_url"] == "/?f=app" and all(i["purpose"] in ("any", "maskable") for i in man["icons"])
   and {i["purpose"] for i in man["icons"]} == {"any", "maskable"} and len(man["shortcuts"]) == 4)
ck("the Worker counts a visit from the installed site", '"app"' in re.search(r"export const VISIT_KINDS = \[(.*?)\];", rd("worker.js"), re.S).group(1))
ijs = rd("site_src", "snippets", "install_js.html")
ck("the bar: from the second visit, never in an app's browser, never when installed, closed for 30 days",
   "if(visits<2) return;" in ijs and "FBAN|FBAV|FB_IAB" in ijs and "display-mode: standalone" in ijs and "30*864e5" in ijs)
ck("Chrome's own prompt is kept until the reader taps; iPhone gets the one line that says where the button is",
   "e.preventDefault(); ev=e; show();" in ijs and "ev.prompt();" in ijs and "إضافة إلى الشاشة الرئيسية" in ijs)
ck("it rides in the shared script, and sits above the phone's tab bar", "INSTALL_JS" in rd("site_lib", "shell.py")
   and "@media(max-width:760px){.inst-bar{bottom:calc(76px" in rd("site_src", "style.css"))

print("the built site")
dist = os.path.join(os.getcwd(), "dist")
if os.path.exists(os.path.join(dist, "index.html")):
    ab = rd(dist, "abroad.html")
    n_cards = ab.count('class="minfo ab-card"')
    ck(f"/abroad: a card a listed player ({n_cards}), each match link a page that exists",
       n_cards == len(SS.load_abroad()) and all(os.path.exists(os.path.join(dist, "m", i + ".html")) for i in re.findall(r'href="/m/(\d+)"', ab)))
    sm = rd(dist, "sitemap.xml")
    kids = re.findall(r"<loc>https://elgoon\.com/(sitemap-[a-z]+\.xml)</loc>", sm)
    locs = [u for k in kids for u in re.findall(r"<loc>([^<]+)</loc>", rd(dist, k))]
    ck(f"the index names {len(kids)} files that exist; no URL twice ({len(locs)})",
       "<sitemapindex" in sm and len(kids) >= 4 and all(os.path.exists(os.path.join(dist, k)) for k in kids)
       and len(locs) == len(set(locs)) and "https://elgoon.com/abroad" in locs)
    ck("robots.txt still names /sitemap.xml and the news sitemap", "Sitemap: https://elgoon.com/sitemap.xml" in rd(dist, "robots.txt")
       and "sitemap-news.xml" in rd(dist, "robots.txt") and "sitemap-news.xml" not in kids)
    pages = sorted(glob.glob(os.path.join(dist, "m", "*.html")))
    sc = [p for p in pages if 'id="mp-scorers"' in io.open(p, encoding="utf-8").read()]
    xd = sum(1 for p in pages[:: max(1, len(pages) // 300)] if 'id="mp-xidiff"' in io.open(p, encoding="utf-8").read())
    ck(f"match pages: scorers before a match ({len(sc)}), all of them matches still to play",
       all("لم تبدأ بعد" in io.open(p, encoding="utf-8").read() for p in sc[:60]))
    ck(f"match pages with line-up changes in a sample of 300: {xd}", xd > 20)
    ck("the shared script carries the install bar", "ys_inst_x" in rd(dist, "assets", "app.js"))

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
