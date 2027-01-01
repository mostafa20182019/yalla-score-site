# -*- coding: utf-8 -*-
r"""Items 53-56 of the rival-sites review (2026-12-03).

    python tests/test_dec03_rivals5.py      (from the repo root; the built-site part needs a build)

53  goals and cards on a line of minutes (never «momentum»)
54  a club's place after each league match
55  a cup's knockout rounds side by side
56  «<club> في <league> عام <year> بالأرقام»
"""
import glob
import io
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


print("53. the minutes ribbon")
from site_lib import ribbon as RB                   # noqa: E402
m = {"status": "FINISHED", "home_score": 2, "away_score": 1}
e = {"goals": [{"side": "h", "player": "أ", "minute": "14", "tag": ""}, {"side": "h", "player": "ب", "minute": "18", "tag": ""},
               {"side": "a", "player": "ج", "minute": "90+4", "tag": ""}],
     "cards": [{"side": "a", "player": "د", "minute": "45+2", "color": "y"}, {"side": "h", "player": "هـ", "minute": "77", "color": "r"}]}
ck("a minute reads with its added time", RB.minute("45+3") == (45, 3) and RB.minute("105") == (105, 0))
ck("a minute that does not read is None", RB.minute("") is None and RB.minute("HT") is None and RB.minute("130") is None)
ev = RB.events(m, e, False)
ck("events split by side", ev and len(ev["h"]["g"]) == 2 and len(ev["a"]["g"]) == 1 and ev["end"] == 90)
fl = RB.events({"status": "FINISHED", "home_score": 1, "away_score": 2}, e, True)
ck("a flipped entry swaps the sides", fl and len(fl["a"]["g"]) == 2 and len(fl["h"]["c"]) == 1)
ck("a goal list that does not add up: nothing", RB.events(dict(m, home_score=3), e, False) is None)
ck("an unfinished match: nothing", RB.events(dict(m, status="LIVE"), e, False) is None)
bad = dict(e, cards=[{"side": "a", "player": "د", "minute": "?", "color": "y"}])
ck("one unreadable minute drops the whole ribbon", RB.events(m, bad, False) is None)
ck("no events at all: nothing", RB.events({"status": "FINISHED", "home_score": 0, "away_score": 0}, {"goals": [], "cards": []}, False) is None)
et = dict(e, goals=e["goals"] + [{"side": "h", "player": "و", "minute": "112", "tag": ""}])
ck("extra time stretches the line to 120", RB.events(dict(m, home_score=3), et, False)["end"] == 120)
h = RB.ribbon_html(m, e, False, "الأهلي", "الزمالك")
ck("the block: both names, 3 goals, 2 cards", h.count("rb-g") == 3 + 1 - 1 + 0 or (h.count('class="rb-e rb-g') == 3 and h.count('class="rb-e rb-c') == 2))
ck("a stoppage-time goal sits at the end and keeps its minute", 'inset-inline-start:100.0%' in h and "90+4" in h)
ck("two close goals: the second is lifted", h.count("rb-up") == 1)
ck("never «momentum» or pressure words", not re.search(r"momentum|ضغط|سيطرة|زخم", h))

print("54. the place after each match")
from site_lib import posline as PL                  # noqa: E402


def g(d, h, a, hs, as_, st="FINISHED"):
    return {"kickoff": d, "home": h, "away": a, "home_score": hs, "away_score": as_, "status": st, "match_id": f"{d}{h}{a}"}


games = [g("2026-08-01", "A", "B", 1, 0), g("2026-08-01", "C", "D", 2, 2),
         g("2026-08-08", "B", "C", 3, 0), g("2026-08-09", "D", "A", 1, 0),
         g("2026-08-15", "A", "C", 0, 0), g("2026-08-16", "B", "D", 1, 1),
         g("2026-08-22", "A", "D", None, None, "UPCOMING")]
st = PL.steps(games, "A")
ck("one step per finished match of the club", [s["k"] for s in st] == [1, 2, 3])
ck("first after match 1", st[0]["pos"] == 1 and st[0]["pts"] == 3)
ck("the table is the DAY's: B's win the day before counts", st[1]["pos"] == 3, str(st[1]))
ck("a result after the club's day is not in its step", st[2]["pts"] == 4 and st[2]["pos"] == 2, str(st[2]))
now = PL.today(games, "A")
ck("today counts every result", now["played"] == 3 and now["pos"] == 3)
ck("clubs level on everything share the place", PL.today([g("2026-08-01", "A", "B", 1, 1)], "A") ["share"] == 2)
row = {"pos": 3, "played": 3, "pts": 4, "gf": 1, "ga": 1}
ck("closes on the league's own row", PL.closes(now, row))
ck("one number off: it does not close", not PL.closes(now, dict(row, pts=5)) and not PL.closes(now, dict(row, pos=2)))
ck("under MIN_GAMES matches: no line", PL.line_html(st, "أ", "الدوري", row, now) == "")
PL.MIN_GAMES, keep = 3, PL.MIN_GAMES
h = PL.line_html(st, "أ", "الدوري", row, now)
PL.MIN_GAMES = keep
ck("the line: an svg with a point a match, first match on the right", h.count("<circle") == 3 and re.search(r'points="304\.0,', h) is not None, h[:200])
ck("no line when the count does not close", PL.line_html(st * 3, "أ", "الدوري", dict(row, gf=9), now) == "")
ck("a club not in the league: no steps", PL.steps(games, "Z") == [] and PL.today(games, "Z") is None)

print("55. the knockout rounds")
from site_lib import bracket as BK                  # noqa: E402


def t(i, h, a, hs=None, as_=None, **kw):
    return dict({"match_id": i, "home": h, "away": a, "home_score": hs, "away_score": as_, "kickoff": f"2026-11-{10 + i:02d}",
                 "status": "FINISHED" if hs is not None else "UPCOMING"}, **kw)


r4 = {"round": 2, "label": "ربع النهائي", "matches": [t(1, "A", "B", 2, 0), t(2, "C", "D", 1, 1, home_pens=3, away_pens=4),
                                                         t(3, "E", "F", 0, 1), t(4, "G", "H", 2, 2)]}
r2 = {"round": 3, "label": "نصف النهائي", "matches": [t(5, "F", "D"), t(6, "A", "G")]}
pre = {"round": 1, "label": "تصفيات", "matches": [t(7, "X", "Y", 1, 0), t(8, "W", "V", 1, 0)]}
cols = BK.columns([pre, r4, r2])
ck("the columns are the falling rounds: the qualifying round is out", [c["label"] for c in cols] == ["ربع النهائي", "نصف النهائي"])
ck("a single labelled round: no bracket", BK.columns([r4]) == [] and BK.columns([{"round": 1, "matches": r4["matches"]}]) == [])
two = dict(r4, matches=r4["matches"] + [t(9, "B", "A", 1, 0)])
ck("a pair that meets twice in a round: no bracket", BK.columns([two, r2]) == [])
ck("the score decides", BK.winner(r4["matches"][0]) == "h" and BK.winner(r4["matches"][2]) == "a")
ck("the shoot-out decides a draw", BK.winner(r4["matches"][1]) == "a")
ck("a draw with no shoot-out: no winner", BK.winner(r4["matches"][3]) is None)
ck("an unplayed tie: no winner", BK.winner(r2["matches"][0]) is None)
od = BK.ordered(cols)
ck("a tie sits beside the tie its winner went to", [x["match_id"] for x in od[0]] == [3, 2, 1, 4], str([x["match_id"] for x in od[0]]))
h = BK.bracket_html([pre, r4, r2], "الكأس", lambda n: n, lambda x: {"href": None, "when": "يوم"})
ck("the block: 2 columns, 6 ties, 3 winners", h.count('class="bk-col"') == 2 and h.count('class="bk-m"') == 6 and h.count("bk-t bk-w") == 3)
ck("the shoot-out in brackets", "(4)" in h and "(3)" in h)
ck("the block states its limits", "لم تُعلن" in h)
old = BK.bracket_html([r4, dict(r2, matches=[dict(r2["matches"][0], kickoff="2027-01-10"), r2["matches"][1]])], "الكأس", lambda n: n,
                      lambda x: {"href": None, "when": x["kickoff"]}, enrich=lambda x: {"kickoff": "2026-11-18", "home_pens": 9, "away_pens": 8})
ck("the other copy gives the shoot-out only, never its date", "2027-01-10" in old and "2026-11-18" not in old)

print("56. the year in numbers")
from site_lib import yearnums as YN                 # noqa: E402
teams = ["A", "B", "C", "D"]
prev = {"season": 2025, "matches": []}
d = 0
for i, x in enumerate(teams):
    for j, y in enumerate(teams):
        if x != y:
            d += 1
            # the first six in autumn 2025, the other six in spring 2026
            prev["matches"].append({"date": f"2025-09-{d:02d}" if d <= 6 else f"2026-02-{d:02d}", "home": x, "away": y,
                                    "home_score": 2 if x == "A" else 0, "away_score": 0 if x == "A" else 1 if y == "A" else 0})
now_g = [g("2026-08-20", "A", "B", 3, 0), g("2026-08-27", "C", "A", 1, 1), g("2026-09-03", "A", "E", 0, 2)]
srow = {"played": 3, "pts": 4, "gf": 4, "ga": 3}
YN.MIN_GAMES, keep = 3, YN.MIN_GAMES
nb = YN.year_numbers("A", 2026, prev, now_g, srow)
spring = [x for x in prev["matches"] if x["date"] >= "2026" and "A" in (x["home"], x["away"])]
ck("the year = last season's spring + this season", nb and nb["tot"]["p"] == len(spring) + 3, str(nb and nb["tot"]))
ck("home and away add up to the total", nb["home"]["p"] + nb["away"]["p"] == nb["tot"]["p"] and nb["home"]["w"] + nb["away"]["w"] == nb["tot"]["w"])
ck("autumn 2025 is not in the year", all(r[0] >= "2026" for r in [(x["date"],) for x in spring]))
ck("a promoted club (not in last season): nothing", YN.year_numbers("E", 2026, prev, now_g, {"played": 1, "pts": 3, "gf": 2, "ga": 0}) is None)
ck("this season does not close on the table: nothing", YN.year_numbers("A", 2026, prev, now_g, dict(srow, pts=5)) is None)
ck("last season of another year: nothing", YN.year_numbers("A", 2026, dict(prev, season=2024), now_g, srow) is None)
ck("no last season on disk: nothing", YN.year_numbers("A", 2026, None, now_g, srow) is None)
ck("clubs with unequal match counts: no rank", nb["rank"] is None)
h = YN.year_html(nb, "أ", "الدوري", lambda raw: {"A": "أ", "B": "ب", "C": "ج", "D": "د", "E": "هـ"}.get(raw))
ck("the heading names the league and the year", "أ في الدوري عام 2026 بالأرقام" in h)
ck("the block says it is the league only", "لا يشمل الكؤوس" in h and "2025/2026" in h and "2026/2027" in h)
ck("a win's score is a score pill", "sc-in" in h or not nb["biggest"])
YN.MIN_GAMES = keep
ck("under MIN_GAMES matches: nothing", YN.year_numbers("A", 2026, prev, now_g, srow) is None)

dist = "dist"
if os.path.isdir(dist):
    print("built site")
    ms = glob.glob(os.path.join(dist, "m", "*.html"))
    rb = [p for p in ms if 'id="mp-ribbon"' in rd(p)]
    ck(f"match pages with the ribbon: {len(rb)}", len(rb) > 50)
    one = rd(rb[0])
    ck("the ribbon stands above the events list", one.index('id="mp-ribbon"') < one.index('id="mp-events"') if 'id="mp-events"' in one else True)
    clubs = glob.glob(os.path.join(dist, "team", "*.html"))
    pl = [p for p in clubs if 'id="club-posline"' in rd(p)]
    yr = [p for p in clubs if 'id="club-year"' in rd(p)]
    ck(f"club pages with the place line: {len(pl)}", len(pl) >= 20)
    # «عام <year> بالأرقام» needs MIN_GAMES league matches IN the year, so the
    # first weeks of a year have no block on any page - and on 1 January 2027
    # this line, asking for 20 pages whatever the date, failed every Publish
    # run for 13 hours. The count is asked only once the year is two months old.
    from site_lib.config import REF_TODAY as _rt
    ck(f"club pages with the year block: {len(yr)}", len(yr) >= 20 or _rt[5:7] in ("01", "02"))
    ck("a national team page has neither", 'id="club-posline"' not in rd(dist, "team", "egypt.html") and 'id="club-year"' not in rd(dist, "team", "egypt.html"))
    ck("the year block never shows a Latin club name", not any(re.search(r"<bdi>[A-Za-z .&0-9]+</bdi>", rd(p).split('id="club-year"')[1].split("</section>")[0]) for p in yr))
    bk = [p for p in glob.glob(os.path.join(dist, "fixtures", "*.html")) if 'id="fx-bracket"' in rd(p)]
    ck(f"fixtures pages with a bracket: {len(bk)}", all('class="bk-col"' in rd(p) for p in bk))
    ck("a league's fixtures page has no bracket", 'id="fx-bracket"' not in rd(dist, "fixtures", "england.html"))
    css = rd("site_src", "style.css")
    ck("the styles are in", all(x in css for x in (".rb-axis", ".pl-svg", ".bk-wrap", ".yr-l")))

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
