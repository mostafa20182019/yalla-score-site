# -*- coding: utf-8 -*-
r"""Items 29-34 of the rival-sites review (2026-12-03).

    python tests/test_dec03_rivals1.py      (from the repo root; the built-site part needs a build)

29  a match page's own preview image, its state in the file name
30  the section chips stay under the header, with the score copied from the top row
31  «آخر المواجهات» as rows on the match page
32  the date picker and «أمس · اليوم · غدًا»
33  a page per round for six more leagues
34  «أضف للتقويم»: a club's matches and one match as calendar files
"""
import datetime
import glob
import io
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


msrc, tpl, css = rd("site_pages", "matches.py"), rd("site_src", "templates", "match.html"), rd("site_src", "style.css")

print("29. a match's own preview image")
import og_card as OG                               # noqa: E402
ck("the state is in the file name: the time before, the score after, the shoot-out",
   OG.match_name(55, "pre-2100-1204") == "m-55-pre-2100-1204.jpg" and OG.match_name(55, "2-1") == "m-55-2-1.jpg"
   and OG.match_name(55, "0-0-p4-3") == "m-55-0-0-p4-3.jpg" and OG.match_name(55, "") == "m-55-pre.jpg"
   and OG.match_name(55, "../x") == "m-55-x.jpg")
tmp = tempfile.mkdtemp()
from PIL import Image                              # noqa: E402
outs = [OG.match("الأهلي", "الزمالك", "الدوري المصري", "الجمعة 4 ديسمبر 2026", None, None, os.path.join(tmp, "a.jpg"), time="21:00"),
        OG.match("الأهلي", "الزمالك", "الدوري المصري", "الجمعة 4 ديسمبر 2026", None, None, os.path.join(tmp, "b.jpg"), score=(2, 1)),
        OG.match("الأهلي", "الزمالك", "كأس مصر", "الجمعة 4 ديسمبر 2026", None, None, os.path.join(tmp, "c.jpg"), score=(0, 0), pens=(4, 3)),
        OG.match("الأهلي", "الزمالك", "كأس مصر", "الجمعة 4 ديسمبر 2026", None, None, os.path.join(tmp, "d.jpg"), note="مؤجلة")]
ck("the four states are drawn at 1200x630, clubs without a crest too", all(outs) and all(Image.open(o).size == (1200, 630) for o in outs))
a, b = Image.open(outs[0]).convert("RGB"), Image.open(outs[1]).convert("RGB")
ck("the time and the score are different images", a.tobytes() != b.tobytes())
ck("the builder draws it only without an article image, inside the window, and counts it",
   "if not img and _og_from <= m[\"kickoff\"] <= _og_to" in msrc and "n_og += 1" in msrc
   and msrc.index("ensure_match_image(m, _art, st) if _art else None") < msrc.index("_OGC.match(h_ar, a_ar, comp, day_txt"))
ck("a live match keeps the kick-off image (its score is still moving)", 'score=(hs, as_) if _fin else None' in msrc
   and '_fin = st == "FINISHED" and hs is not None and as_ is not None' in msrc)

print("30. the sticky chips")
from site_lib.tables import jump_chips, page_chips  # noqa: E402
art = '<section class="minfo marticle"><h2>t</h2></section>'
det = '<section class="minfo"><h2>تشكيل أ وب</h2></section>'
a2, d2, nav = page_chips(art, det, (("mp-meet", "المواجهات"), None, ("mp-today", "مباريات اليوم")))
ck("the report's sections and the page's own, in page order; a missing block gives no chip",
   [x.split('"')[0] for x in nav.split('href="#')[1:]] == ["mp-report", "mp-xi", "mp-meet", "mp-today"]
   and 'id="mp-report"' in a2 and 'id="mp-xi"' in d2)
ck("a coming match with no report still gets the row; one section alone gets none",
   'class="mp-jump"' in page_chips("", "", (("mp-meet", "م"), ("mp-table", "ت")))[2] and page_chips("", "", (("mp-meet", "م"),))[2] == "")
ck("the row is wrapped to stick, with an EMPTY score line - no number is written at build time",
   nav.startswith('<div class="mp-stick"><div class="mp-bar" hidden></div><nav class="mp-jump"') and not re.search(r"\d", nav))
ck("the old function is as it was (its tests read it)", jump_chips("", det)[2] == "")
js = rd("site_src", "snippets", "mp_stick_js.html")
ck("the score line is copied from the top row the live layer paints, each time that row changes",
   "document.querySelector('.mp-hero .mrow')" in js and "MutationObserver" in js and "IntersectionObserver" in js
   and "MP_STICK_JS" in rd("site_lib", "shell.py"))
ck("the ids the chips point at exist in the template; a jump lands under the sticky row",
   'id="mp-table"' in tpl and '<div id="mp-today">{{ today_strip }}</div>' in tpl
   and "#mp-report,#mp-stats,#mp-events,#mp-xi,#mp-meet,#mp-table,#mp-today{scroll-margin-top:150px}" in css
   and ".mp-stick{position:sticky;top:68px" in css)

print("31. the last meetings as rows")
from site_lib import prefacts as PF               # noqa: E402
feed = {"أ|ب": {"a": "أ", "b": "ب", "games": [
    {"id": 11, "date": "2026-10-01", "comp": "الدوري", "hg": 2, "ag": 1, "status": "انتهت", "home": "a"},
    {"id": 12, "date": "2026-03-01", "comp": "الكأس", "hg": 0, "ag": 0, "status": "بعد ركلات الترجيح", "home": "b"},
    {"id": 13, "date": "2025-11-01", "comp": "الدوري", "hg": 1, "ag": 3, "status": "انتهت", "home": "b"}]}}
PF.setup([], {}, [], feed=feed, matches=[])
m = {"match_id": 99, "home": "أ", "away": "ب", "kickoff": "2026-12-05", "competition": "x"}
pages = {11: {"home": "أ", "away": "ب", "kickoff": "2026-10-01"}, 13: {"home": "ج", "away": "د", "kickoff": "2025-11-01"}}
h = PF.meet_block_html(m, pages, ("/h2h/a-b.html", "مواجهات أ وب"))
ck("the heading counts what is shown; the rows run oldest to newest", "آخر 3 مواجهات بين أ وب" in h and h.index("2025-11-01") < h.index("2026-03-01") < h.index("2026-10-01"))
ck("a row links its page only when that page is this pair's match of that day",
   h.count('class="h2h-l"') == 1 and 'href="/m/11.html"' in h and "/m/13.html" not in h and "/m/12.html" not in h)
ck("the winner is marked, a shoot-out is named, the pair's page is linked under the rows",
   '<b class="h2h-n w">أ</b>' in h and "بعد ركلات الترجيح" in h and 'href="/h2h/a-b.html"' in h and "كل المواجهات" in h)
ck("a match of the past shows only what came BEFORE it; a pair that never met shows nothing",
   "آخر مواجهة بين" in PF.meet_block_html(dict(m, kickoff="2026-03-01"), pages)
   and PF.meet_block_html({"home": "أ", "away": "ز", "kickoff": "2026-12-05"}, pages) == "")
ck("never an all-time record in the wording", "كل تاريخ" not in h and "عبر التاريخ" not in h)
ck("the template shows the rows; the bare link stays for a page without them", "{{ meet }}" in tpl and "if _h2p and not _meet else None" in msrc)

print("32. the date picker")
days_t, mjs = rd("site_src", "templates", "_days.html"), rd("site_src", "snippets", "matches_js.html")
ck("the label is a button with a date input beside it, and three quick chips",
   '<button type="button" id="dayLabel"' in days_t and '<input type="date" id="dayPick"' in days_t
   and [x for x in re.findall(r'data-q="(-?\d)"', days_t)] == ["-1", "0", "1"])
ck("the picker is bounded to the days the feed holds; a day without matches steps to the nearest and says so",
   "pick.min=days[0]; pick.max=days[days.length-1];" in mjs and "function nearest(iso)" in mjs and "هذا أقرب يوم فيه مباريات" in mjs)
ck("a quick chip of a day the feed does not hold is disabled, never a dead tap", "if(days.indexOf(iso)<0) b.disabled=true;" in mjs)
ck("the chips hide with the day list when a league view opens", "if(quick) quick.style.display = on ? '' : 'none';" in mjs)
ck("Latin digits in the note, as everywhere on the site", "ar-EG-u-nu-latn" in mjs)

print("33. round pages")
from site_lib import rounds as RD                  # noqa: E402
ck("the two first leagues and the six new ones", set(RD.ROUND_COMPS) == {
    "Egyptian Premier League", "Saudi Pro League", "Turkish Super Lig", "Premier League", "Primera Division",
    "Serie A", "Bundesliga", "Ligue 1",
    # + the six Arab leagues (2026-12-25)
    "Syrian Premier League", "Iraq Stars League", "Libyan Premier League", "Tunisian Ligue 1",
    "Moroccan Botola Pro", "Algerian Ligue 1",
    # + the continental competitions with numbered rounds (2026-12-31, item 12)
    "CAF Champions League", "CAF Confederation Cup", "AFC Champions League Elite",
    "UEFA Champions League", "UEFA Europa League"} and RD.round_url("Syrian Premier League", 11) == "/fixtures/syria/round-11.html" and RD.round_url("Premier League", 14) == "/fixtures/england/round-14.html")

print("34. the calendar")
from site_lib import cal as CAL                    # noqa: E402
mm = {"match_id": 77, "home": "الأهلي", "away": "الزمالك", "competition": "Egyptian Premier League",
      "kickoff": "2026-12-05", "koff_time": "20:00"}
sp = CAL.span(mm)
ck("Cairo's 20:00 in December is 18:00 UTC; two hours long", sp and sp[0].strftime("%Y%m%dT%H%M%SZ") == "20261205T180000Z"
   and (sp[1] - sp[0]).total_seconds() == 7200)
ck("no kick-off time = no event (a date alone would sit at a wrong hour)", CAL.event(dict(mm, koff_time="")) == [] and CAL.span({"kickoff": "x"}) is None)
now = datetime.datetime(2026, 12, 3, tzinfo=datetime.timezone.utc)
ev = CAL.event(mm, "أون سبورت", now=now)
ck("the event names the two sides and the channel, and links the match page marked ?f=cal",
   "UID:m77@elgoon.com" in ev and any(x.startswith("SUMMARY:الأهلي × الزمالك") for x in ev)
   and "URL:https://elgoon.com/m/77?f=cal" in ev and any("أون سبورت" in x for x in ev))
ck("a match with no page yet links the home page", "URL:https://elgoon.com/?f=cal" in CAL.event(mm, has_page=False, now=now))
ics = CAL.calendar("مباريات الأهلي — الجون", [ev, []])
ck("a calendar: CRLF lines, none over 75 octets, a name, a refresh interval",
   ics.startswith("BEGIN:VCALENDAR\r\n") and ics.endswith("END:VCALENDAR\r\n") and "\n" not in ics.replace("\r\n", "")
   and max(len(x.encode("utf-8")) for x in ics.split("\r\n")) <= 75 and "X-WR-CALNAME" in ics and "REFRESH-INTERVAL" in ics
   and ics.count("BEGIN:VEVENT") == 1)
ck("folding never cuts a character: the unfolded text reads back whole", "الأهلي × الزمالك — الدوري المصري" in ics.replace("\r\n ", ""))
ck("no event = no file", CAL.calendar("x", [[], []]) == "")
ck("commas, semicolons and line breaks are escaped", CAL._esc("a,b;c\nd") == "a\\,b\\;c\\nd")
g = CAL.google_event(mm, "أون سبورت")
ck("Google's own «add event» link with the same times", "action=TEMPLATE" in g and "dates=20261205T180000Z/20261205T200000Z" in g
   and CAL.google_subscribe("/team/al-ahly.ics").endswith("cid=webcal%3A%2F%2Felgoon.com%2Fteam%2Fal-ahly.ics"))
menu = CAL.menu_html("أضف للتقويم", g, "/m/77.ics")
ck("the button is a <details>: two choices, no script", menu.startswith('<details class="cal-d"><summary class="cal-s share-btn">')
   and menu.count("<a ") == 2 and "<script" not in menu)
ck("the Worker counts a visit that came from a calendar", '"cal"' in re.search(r"export const VISIT_KINDS = \[(.*?)\];", rd("worker.js"), re.S).group(1))
ck("one-match files only for the coming days, and only for a match with a time",
   'if _CAL.MATCH_BUTTON and st == "UPCOMING" and m.get("koff_time") and REF_TODAY <= m["kickoff"] <= _cal_to' in msrc and CAL.MATCH_ICS_DAYS <= 14)

print("the built site")
dist = os.path.join(os.getcwd(), "dist")
if os.path.exists(os.path.join(dist, "index.html")):
    pages = sorted(glob.glob(os.path.join(dist, "m", "*.html")))
    own = [p for p in pages if "/og/m/m-" in io.open(p, encoding="utf-8").read()]
    ck(f"pages with their own image name a file the build wrote ({len(own)})",
       all(os.path.exists(os.path.join(dist, "og", "m", re.search(r"/og/m/(m-[^\"']+\.jpg)", io.open(p, encoding="utf-8").read()).group(1)))
           for p in own[:60]))
    for p in glob.glob(os.path.join(dist, "m", "*.ics"))[:40]:
        s = io.open(p, encoding="utf-8", newline="").read()
        if not (s.count("BEGIN:VEVENT") == 1 and os.path.exists(p[:-4] + ".html")):
            ck("a match's calendar file holds one event and stands beside its page", False, p)
            break
    else:
        ck("a match's calendar file holds one event and stands beside its page", True)
    if not CAL.MATCH_BUTTON:          # hidden by the user's word, 2027-01-01
        ck("the calendar button is on no match page while it is switched off",
           not glob.glob(os.path.join(dist, "m", "*.ics"))
           and not any("أضف للتقويم" in io.open(p, encoding="utf-8").read() for p in pages))
    teams = glob.glob(os.path.join(dist, "team", "*.ics"))
    ck(f"a club's calendar is linked from its page ({len(teams)})",
       all(f"/team/{os.path.basename(t)}" in io.open(t[:-4] + ".html", encoding="utf-8").read() for t in teams))
    files = sum(len(f) for _, _, f in os.walk(dist))
    ck(f"the deploy stays under Cloudflare's 20,000 files ({files})", files < 19000)

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
