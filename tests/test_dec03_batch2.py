# -*- coding: utf-8 -*-
r"""Items 9-20 of the 2026-12-03 review (the five agents' list).

    python tests/test_dec03_batch2.py      (from the repo root; the built-site part needs a build)

 9  link previews: a league's table card for its calc / fixtures / club pages
10  image sizes: one match = the match image, a short list = a square
11  «موسم فريقك في صورة»
12  Facebook: «سيناريو الجولة» for four leagues, «نتيجة الجولة» behind FB_ROUND
13  the squad as text on the club page
14  «غلطة سراي» is what the reader sees; the feed's spelling stays the key
15  a head-to-head page for every pair the feed holds
16  a result page's description names the scorers
17  FAQ: the next match in each competition, the group's table
18  an article's «للمتابعة» comes first, as buttons
19  the team card: the club page and «تابع» above the squad
20  /goals: fifteen cards, then «عرض المزيد»
"""
import datetime
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

from site_lib import h2h as H                   # noqa: E402
from site_lib import shell as SH                # noqa: E402
from site_lib import squads as SQ               # noqa: E402
from site_lib.matchdata import scorers_line     # noqa: E402
import story_social as SS                       # noqa: E402

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


def rd(*p):
    return io.open(os.path.join(*p), encoding="utf-8").read()


shot, card = rd("site_src", "snippets", "shot_js.html"), rd("site_src", "snippets", "team_card_js.html")
css = rd("site_src", "style.css")

print("10. image sizes")
ck("one match on a day is drawn as the match image",
   "if(rows.length===1) return {" in shot and "draw:drawMatch," in shot)
# user, 2026-12-08: every image is 1080x1350, the size of a Facebook post
ck("every image is 1080 x 1350: one height, never a square and never a story",
   "var W=1080," in shot and "var SHOT_H=1350," in shot and "var H=SHOT_H," in shot
   and "cv.height=H;" in shot and "H=1920" not in shot and "Math.max(minH" not in shot)
ck("a body taller than the room is drawn smaller inside the frame, not taller",
   "k=body>room?room/body:1" in shot and "c.scale(k,k);" in shot)
ck("the table and the charts size their rows to the room",
   shot.count("RH=Math.min(RH,Math.floor((ROOM_S-TH)/rows.length));") == 2)

print("11. the club's season as an image")
ck("the club page's button carries the data, the script draws it and counts it",
   'data-shot="c" data-club="{{ season_shot }}" hidden' in rd("site_src", "templates", "club.html")
   and "function drawClub(info,pics)" in shot and "k==='c'?'club_img'" in shot and '"club_img"' in rd("worker.js"))

print("12. Facebook")
ck("«سيناريو الجولة» goes out for the four leagues, its link opens the round",
   SS.SCENARIO_COMPS == ("Egyptian Premier League", "Premier League", "Primera Division", "Saudi Pro League")
   and '#r={rn}"' in rd("story_social.py"))
fb = rd("fb_post.py")
ck("«نتيجة الجولة» is its own kind behind its own switch, off until the variable says on",
   'ROUND_KINDS = ("round-result",)' in fb and 'os.environ.get("FB_ROUND", "")' in fb
   and "(kind in ROUND_KINDS and not armed_round)" in fb and "(kind in ROUND_KINDS and not round_on())" in fb
   and all("FB_ROUND: ${{ vars.FB_ROUND }}" in rd(".github", "workflows", w) for w in ("fb-post.yml", "publish.yml")))


def M(i, h, a, day, hs=1, as_=0, st="FINISHED"):
    return {"match_id": i, "home": h, "away": a, "kickoff": day, "koff_time": "20:00", "status": st,
            "home_score": hs if st == "FINISHED" else None, "away_score": as_ if st == "FINISHED" else None}


teams = ["أ", "ب", "ج", "د", "هـ", "و", "ز", "ح"]
table = [{"pos": i + 1, "team": t, "pts": 30 - i, "played": 10} for i, t in enumerate(teams)]
st = [{"competition": "Egyptian Premier League", "table": table}]
done = [M(1, "أ", "ب", "2026-12-01", 2, 1), M(2, "ج", "د", "2026-12-01", 0, 0),
        M(3, "هـ", "و", "2026-12-02", 1, 3), M(4, "ز", "ح", "2026-12-02", 2, 2)]
fx = [{"competition": "Egyptian Premier League", "rounds": [{"round": 9, "matches": done}]}]
at = lambda d, h: datetime.datetime(2026, 12, d, h, 0)      # noqa: E731
ev = SS.round_result(done, fx, st, at(3, 14))
ck("the day after a round's last match: one event, the round's own count and the table's leader",
   len(ev) == 1 and ev[0]["kind"] == "round-result" and ev[0]["round"] == 9 and ev[0]["goals"] == 11
   and "أ أول الجدول" in ev[0]["text"] and ev[0]["link"].endswith("/calc/egypt"), str(ev)[:300])
ck("the post never says «توقّع» (the owner's rule for every post: «اختر نتائجك», no prize, no points)",
   not any(w in ev[0]["text"] for w in ("توقع", "توقّع", "اكسب", "جائزة", "رهان", "اربح")))
ck("not before 13:00, not two days later, not the same evening",
   not SS.round_result(done, fx, st, at(3, 9)) and not SS.round_result(done, fx, st, at(4, 14))
   and not SS.round_result(done, fx, st, at(2, 23)))
late = done[:3] + [M(4, "ز", "ح", "2026-12-02", st="POSTPONED")]
ck("a round with a match not played is not over",
   not SS.round_result(late, [{"competition": "Egyptian Premier League", "rounds": [{"round": 9, "matches": late}]}], st, at(3, 14)))

print("13. the squad as text")
SQ._DATA = {"ix": {"L": {"X": 7}, "Africa Cup of Nations Qualification": {"مصر": 9}},
            "countries": {"131": "مصر", "5": "فرنسا"},
            "teams": {"7": {"n": "X", "p": [[1, "حارس", 1, 30, 11, 1, 131], [10, "صانع", 3, 19, 12, 1, 5],
                                            [None, "بلا رقم", 2, None, 13, None, None]]
                            + [[20 + i, f"لاعب {i}", 4, 25, 20 + i, 1, 131] for i in range(9)]},
                      "9": {"n": "مصر", "p": [[i, f"ل{i}", 2, 25, i, 1, 131] for i in range(1, 24)]}}}
ro = SQ.roster("L", "X")
ck("the rows: number, name, position in a word, age, country - an empty number or age stays empty",
   ro and ro["n"] == 12 and ro["rows"][0] == {"num": 1, "name": "حارس", "pos": "حارس مرمى", "age": 30, "nat": "مصر"}
   and ro["rows"][2]["num"] == "" and ro["rows"][2]["age"] == "" and ro["rows"][2]["nat"] == "", str(ro and ro["rows"][:3]))
ck("the countries counted, number 10 named, the youngest and the oldest only when one player alone is",
   ro["nations"][0] == ("مصر", 10) and ro["ten"] == "صانع" and ro["youngest"] == ("صانع", 19) and ro["oldest"] == ("حارس", 30))
ck("a national team has no roster section (the feed's pool is not a call-up), a stranger none",
   SQ.roster("Africa Cup of Nations Qualification", "مصر") is None and SQ.roster("L", "Y") is None)
SQ._DATA = None
club_t = rd("site_src", "templates", "club.html")
ck("the page: «قائمة لاعبي X» with the five columns; the old block is «إحصائيات لاعبي X»",
   "<h2>قائمة لاعبي {{ name }} {{ season }}: أرقام القمصان والمراكز والأعمار والجنسيات</h2>" in club_t
   and "<h2>إحصائيات لاعبي {{ name }} هذا الموسم</h2>" in club_t and "<h2>أرقام لاعبي" not in club_t)

print("14. the reader's spelling")
page = ('<title>مواجهات جلطة سراي وفنربخشة</title><div class="mrow" data-lv data-h="جلطة سراي" data-a="فنربخشة">'
        '<bdi>جلطة سراي</bdi></div>')
out = SH.show_names(page)
ck("a page says «غلطة سراي» in its title and text, and the live layer's keys keep the feed's spelling",
   out.count("غلطة سراي") == 2 and 'data-h="جلطة سراي"' in out and out.count("جلطة سراي") == 1, out)
ck("pages are filtered as they are written; the browser's name matching folds the two spellings",
   "content = show_names(content)" in rd("site_lib", "shell.py")
   and all(".replace('غلطهسراي','جلطهسراي')" in rd("site_src", "snippets", f)
           for f in ("live_js.html", "live_fx_js.html", "live_table_js.html", "live_scorers_js.html", "team_card_js.html")))
ck("an image names the clubs as the reader sees them", "txt(r.querySelector('.team.th bdi'))||r.getAttribute('data-h')" in shot)

print("15. head-to-head pairs from the feed")
PAGES = [{"slug": "aa", "name": "ألف", "match_tokens": [("ألف", ("L",))]},
         {"slug": "bb", "name": "باء", "match_tokens": [("باء", ("L",))]},
         {"slug": "cc", "name": "جيم", "match_tokens": [("جيم", ("L",))]},
         {"slug": "dd", "name": "جيم", "match_tokens": [("جيم", ("K",))]}]
G = lambda n: [{"id": i, "date": f"2025-0{i}-01", "comp": "L", "hg": 1, "ag": 0, "home": "a", "status": "انتهت"} for i in range(1, n + 1)]   # noqa: E731
FEED = {"ألف|باء": {"a": "ألف", "b": "باء", "games": G(5)}, "باء|جيم": {"a": "باء", "b": "جيم", "games": G(5)},
        "ألف|دال": {"a": "ألف", "b": "دال", "games": G(5)}, "ألف|جيم": {"a": "ألف", "b": "جيم", "games": G(3)}}
FX = {"L": {"rounds": [{"round": 1, "matches": [{"home": "باء", "away": "ألف"}, {"home": "جيم", "away": "باء"},
                                                {"home": "ألف", "away": "دال"}, {"home": "ألف", "away": "جيم"}]}]}}
keep = list(H.AUTO)
n = H.set_auto_pairs(FX, feed=FEED, pages=PAGES)
ck("a pair needs its competition, a page for each side, four meetings - and names that mean one club each",
   n == 1 and H.AUTO[0]["slug"] == "aa-bb" and H.AUTO[0]["league"] == "L", str(H.AUTO))
ck("the slug is the two page slugs in order: the same two clubs, the same address",
   H.AUTO[0]["a_slug"] == "aa" and H.AUTO[0]["b_slug"] == "bb" and H.AUTO[0]["a"] == "ألف")
H._FILES["h2h_feed.json"] = FEED
hist = H.load_history(H.AUTO[0])
ck("its games come from the feed, home and away by name", len(hist) == 5 and hist[0]["home"] == "ألف" and hist[0]["away"] == "باء")
ck("a hand-listed pair is never doubled", H.set_auto_pairs(FX, feed={"الأهلي|الزمالك": {"a": "الأهلي", "b": "الزمالك", "games": G(6)}}, pages=PAGES) == 0)
H._FILES.pop("h2h_feed.json", None)
H.AUTO[:] = keep

print("16. the scorers in the snippet")
gs = [{"side": "h", "player": "أ", "minute": "26"}, {"side": "h", "player": "ب", "minute": "38"},
      {"side": "a", "player": "ج", "minute": "48", "tag": "ر.ج"}, {"side": "h", "player": "ب", "minute": "73"}]
ck("in the order they scored, a player's goals on one entry, the tag kept",
   scorers_line(gs) == "سجّل الأهداف: أ (26′)، ب (38′، 73′)، ج (48′ ر.ج).", scorers_line(gs))
ck("no goals on record: nothing (the page keeps its old sentence)", scorers_line([]) == "" and scorers_line(None) == "")

print("18-20. after landing")
art = rd("site_src", "templates", "article.html")
ck("an article's «للمتابعة» comes before «اقرأ أيضًا», as 44px buttons",
   0 < art.find('aria-label="للمتابعة"') < art.find("<h2>اقرأ أيضًا</h2>") and ".club-next a{display:inline-flex;align-items:center;min-height:44px" in css)
ck("the team card: the club page and «تابع» before the squad, on the star's own list",
   card.index('class="tc-acts"') < card.index("if(c.q)h+='<div class=\"tc-sq\"></div>';") and "window.elgoonFollow" in card
   and "window.elgoonFollow={" in rd("site_src", "snippets", "follow_js.html"))
gj = rd("site_src", "snippets", "goals_js.html")
ck("/goals: fifteen cards of the chosen filter, a button for fifteen more, every card still in the HTML",
   "var STEP=15" in gj and "k.hidden=!mine||n>limit;" in gj and 'class="gl-more" hidden' in rd("site_src", "templates", "goals.html"))

print("the built site")
if os.path.isdir(os.path.join("dist", "team")):
    og = lambda p: (re.search(r'property="og:image" content="([^"]*)"', rd(*p)) or [None, ""])[1]   # noqa: E731
    calc = [f for f in os.listdir(os.path.join("dist", "calc")) if f.endswith(".html")]
    ck(f"9 every predictions page ({len(calc)}) shares with its league's table card",
       calc and all("/og/standings/" in og(("dist", "calc", f)) for f in calc))
    ck("9 a club page with no identity card shares with its own card (2027-01-01; it was its league's table card)",
       "/og/team/tottenham.jpg" in og(("dist", "team", "tottenham.html")))
    a = rd("dist", "team", "al-ahly.html")
    if "ro-t" in a:
        ck("13 the club page holds its squad as text, and the questions about it",
           a.count("<tr><td>") >= 11 and "كم لاعبًا في قائمة الأهلي هذا الموسم؟" in a)
    ck("17 the next match in each competition is its own question", a.count("متى مباراة الأهلي القادمة في ") >= 1)
    pages = [f for f in os.listdir(os.path.join("dist", "h2h")) if f.endswith(".html")]
    ck(f"15 head-to-head pages: the nineteen by hand and the feed's ({len(pages)})", len(pages) >= 19)
    gal = os.path.join("dist", "team", "galatasaray.html")
    if os.path.exists(gal):
        g = rd(gal)
        ck("14 the club's page says «غلطة سراي»; «جلطة سراي» is left only in the live layer's keys",
           "<title>غلطة سراي" in g and "جلطة سراي" not in re.sub(r'data-(?:h|a)="[^"]*"', "", g))
    res = [f for f in sorted(x for x in os.listdir(os.path.join("dist", "m")) if x.endswith(".html"))[:1200]
           if "سجّل الأهداف:" in (re.search(r'name="description" content="([^"]*)"', rd("dist", "m", f)) or [0, ""])[1]]
    ck(f"16 result pages name their scorers in the description ({len(res)} of the first 1200)", len(res) > 100)

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
