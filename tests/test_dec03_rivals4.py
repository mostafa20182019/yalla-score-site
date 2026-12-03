# -*- coding: utf-8 -*-
r"""Items 47-52 of the rival-sites review (2026-12-03).

    python tests/test_dec03_rivals4.py      (from the repo root; the built-site part needs a build)

47  «N أرقام من المباراة» - the match's own numbers as lines, with their image
48  «تشكيلة الجولة» - the highest-rated starters of a whole round
49  «أرقام <league> في <month>» on the numbers page
50  «أصغر وأكبر الهدافين», the age as it is now
51  last season's page, the table computed from its results
52  a page per TV channel family
"""
import datetime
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


print("47. numbers of a match")
from site_lib import five as FV                     # noqa: E402
row = {"status": "ok", "h": {"poss": 63, "xg": 1.98, "shots": 24, "sot": 8, "big": 2}, "a": {"poss": 37, "xg": 2.81, "shots": 15, "sot": 7, "big": 0}}
m = {"home": "A", "away": "B", "home_score": 2, "away_score": 1}
e = {"goals": [{"side": "h", "player": "س", "minute": "14", "tag": ""}, {"side": "a", "player": "ص", "minute": "60", "tag": ""},
               {"side": "h", "player": "ع", "minute": "90+2", "tag": ""}],
     "subs": [{"side": "h", "in": "ع", "out": "ق", "minute": "70"}, {"side": "a", "in": "ص", "out": "ك", "minute": "75"}],
     "cards": [{"color": "y"}, {"color": "y"}, {"color": "r"}]}
ls = FV.lines(m, row, e, False, "أ", "ب")
ck("five lines at most, the stats first", len(ls) == 5 and ls[0].startswith("التسديدات: أ 24 منها 8") and "63%" in ls[1])
ev = FV.event_lines(m, e, False, "أ", "ب")
ck("the first goal, by its scorer and side", ev[0] == "الهدف الأول: س (أ) في الدقيقة 14.")
ck("a substitute's goal counts only after he came ON (ص scored at 60, came on at 75)",
   ev[1] == "هدف من بديل: ع (أ) سجّل بعد نزوله في الدقيقة 70.")
ck("late goals and cards", "أهداف بعد الدقيقة 75: 1 من 3." in ev and "البطاقات: 2 صفراء، 1 حمراء." in ev)
short = dict(e, goals=e["goals"][:2])
ck("a goal list that does not add up: no goal lines", not any("الهدف" in x or "أهداف" in x for x in FV.event_lines(m, short, False, "أ", "ب")))
ck("an unknown card colour drops the cards line", not any("البطاقات" in x for x in FV.event_lines(m, dict(e, cards=[{"color": "yr"}]), False, "أ", "ب")))
ck("a flipped entry gives the goal to the right side", FV.event_lines({"home": "B", "away": "A", "home_score": 1, "away_score": 2}, e, True, "ب", "أ")[0]
   == "الهدف الأول: س (أ) في الدقيقة 14.")
ck("under three lines: no block", FV.five_html(m, None, {"cards": [{"color": "y"}]}, False, "أ", "ب") == "")
ck("the block is the facts block (its image works on it)", 'class="minfo pf five"' in FV.five_html(m, row, e, False, "أ", "ب") and 'class="pf-l"' in FV.five_html(m, row, e, False, "أ", "ب"))

print("48. the round's team")
from site_lib import roundteam as RT                # noqa: E402
POS = ["حارس مرمى"] + ["الدفاع"] * 4 + ["الوسط"] * 3 + ["الهجوم"] * 3


def xi(tag, base, rated=11):
    return [{"name": f"{tag}{i}", "pos": POS[i], "rt": (base + i / 10) if i < rated else None} for i in range(11)]


def game(i, hs=1, as_=0, rated=11):
    mm = {"match_id": i, "home": f"H{i}", "away": f"W{i}", "home_score": hs, "away_score": as_, "status": "FINISHED", "kickoff": "2026-11-01"}
    return mm, {"goals": [], "lineups": {"h": {"xi": xi(f"h{i}_", 6.0, rated)}, "a": {"xi": xi(f"a{i}_", 5.0)}}}


real = RT.match_details_for
store = {}
RT.match_details_for = lambda idx, mm: (store[mm["match_id"]], False) if mm["match_id"] in store else None
g1, e1 = game(1)
g2, e2 = game(2)
store.update({1: e1, 2: e2})
team = RT.best([g1, g2], {"x": 1}, "L")
ck("eleven: 3 forwards, 3 midfielders, 4 defenders, a goalkeeper", team and [len(ps) for _, ps in team] == [3, 3, 4, 1])
ck("the highest rating of a line first", team[0][1][0]["rt"] == 7.0 and team[3][1][0]["name"] in ("h1_0", "h2_0"))
store[3] = game(3, rated=5)[1]
ck("a match with too few ratings: no team for the round", RT.best([g1, g2, game(3)[0]], {"x": 1}, "L") is None)
ck("a match still to play: no team", RT.best([g1, dict(g2, status="UPCOMING")], {"x": 1}, "L") is None)
ck("the block credits the feed and never says «الأفضل»", "365scores" in RT.html([g1, g2], {"x": 1}, "L", 9, "الدوري")
   and "الأفضل " not in RT.html([g1, g2], {"x": 1}, "L", 9, "الدوري").split("صاحب النتيجة")[0])
RT.match_details_for = real

print("49-50. the month and the ages")
from site_lib import seasonlists as SL              # noqa: E402
ck("the month before today", SL.last_month("2026-12-03") == "2026-11" and SL.last_month(datetime.date(2027, 1, 9)) == "2026-12")
games = [{"match_id": i, "home": "A" if i % 2 else "B", "away": "C", "home_score": 2, "away_score": 0, "status": "FINISHED",
          "kickoff": f"2026-11-{i + 1:02d}", "competition": "L"} for i in range(9)]
nb = SL.month_numbers(games + [dict(games[0], match_id=99, kickoff="2026-10-30")], None, "2026-11", "L")
ck("only the month's matches", nb and nb["n"] == 9 and nb["goals"] == 18)
ck("no goal lists: no scorers of the month", nb["scorers"] is None)
ck("the points table needs a club that won twice", nb["teams"] and nb["teams"][0][2] >= 6)
ck("nine matches on one margin: «أكبر فوز» is dropped, never cut", nb["biggest"] == [])
ck("under eight matches: no block", SL.month_numbers(games[:5], None, "2026-11", "L") is None)
rows = [{"player": f"p{i}", "team": "t", "goals": 1, "age": a} for i, a in enumerate([17, 18, 18, 19, 19, 19, 19, 25, 30, 31, 33, 35])]
young = SL._cut(rows, lambda r: (r["age"], -r["goals"], r["player"]))
ck("the whole age of the fifth comes in", [r["age"] for r in young] == [17, 18, 18, 19, 19, 19, 19])
ck("the oldest first", [r["age"] for r in SL._cut(rows, lambda r: (-r["age"], -r["goals"], r["player"]))] == [35, 33, 31, 30, 25])

print("51. last season")
from site_lib import pastseason as PS               # noqa: E402
T = ["a", "b", "c", "d"]
ms = [{"home": h, "away": a, "home_score": 1, "away_score": 1, "date": "2025-09-01"} for h in T for a in T if h != a]
for mm in ms:
    if (mm["home"], mm["away"]) == ("a", "b"):
        mm.update(home_score=1, away_score=0)        # a beats b at home
    if (mm["home"], mm["away"]) == ("b", "a"):
        mm.update(home_score=3, away_score=0)        # b wins the return 3-0: level on points, b ahead on both counts
    if (mm["home"], mm["away"]) == ("c", "d"):
        mm.update(home_score=0, away_score=2)
ck("a whole double round is 12 matches of 4 clubs", PS.whole({"matches": ms}) is None and len(ms) == 12)   # under 10 clubs: not a league
rows, level = PS.table(ms, "Premier League")
ab = lambda rr: [r["team"] for r in rr if r["team"] in ("a", "b")]      # noqa: E731
ck("level on points: goal difference decides", ab(rows) == ["b", "a"] and len({r["pts"] for r in rows if r["team"] in ("a", "b")}) == 1)
rows2, _ = PS.table(ms, "Primera Division")
ck("Spain: the matches between the two decide first", ab(rows2) == ["b", "a"] and rows2[0]["team"] == "d")
lv = PS.table([{"home": "x", "away": "y", "home_score": 1, "away_score": 1}, {"home": "y", "away": "x", "home_score": 1, "away_score": 1}],
              "Premier League")[1]
ck("two clubs level on everything are named", [sorted(g) for g in lv] == [["x", "y"]])
ck("a missing match: no page", PS.whole({"matches": [{"home": f"t{h}", "away": f"t{a}", "home_score": 0, "away_score": 0}
                                                     for h in range(10) for a in range(10) if h != a][:-1]}) is None)
ck("the address", PS.url_of("england", 2025) == "/season/england-2025-26.html" and PS.years(2025) == "2025/2026")
ck("a name with no Arabic spelling keeps the page out", PS.name_of("Nowhere FC", "Premier League", lambda n, c: n) is None
   and PS.name_of("Burnley FC", "Premier League", lambda n, c: n) == "بيرنلي")

print("52. TV channel families")
from site_lib import tvguide as TV                  # noqa: E402
ck("beIN's numbered channels are one family", TV.families("beIN Sports 3") == ["bein-sports"] and TV.families("beIN Sports Xtra 1") == ["bein-sports"])
ck("a text that names two networks is on both pages", TV.families("MBC Action وشاهد") == ["mbc-action", "shahid"])
ck("an unknown name gets no page", TV.families("قناة لا نعرفها") == [] and TV.families("") == [])
ck("slugs are ASCII and unique", len({f[0] for f in TV.FAMILIES}) == len(TV.FAMILIES) and all(re.fullmatch(r"[a-z0-9-]+", f[0]) for f in TV.FAMILIES))

dist = "dist"
if not os.path.isdir(os.path.join(dist, "season")):
    print("\n(no build here - the built-site checks are skipped)")
else:
    print("the built site")
    import indexnow                                 # noqa: E402
    sm = indexnow.sitemap_text(os.path.join(dist, "sitemap.xml"))
    pages = sorted(glob.glob(os.path.join(dist, "m", "*.html")))
    five = [p for p in pages[:: max(1, len(pages) // 300)] if 'id="mp-five"' in io.open(p, encoding="utf-8").read()]
    ck(f"match pages with «أرقام من المباراة» in a sample of 300: {len(five)}", len(five) > 30)
    ck("every one of them is a finished match with its image button",
       all('data-shot="f"' in io.open(p, encoding="utf-8").read().split('id="mp-five"')[1][:1500] for p in five[:40]))
    rt = glob.glob(os.path.join(dist, "fixtures", "*", "round-*.html"))
    with_team = [p for p in rt if 'id="rd-team"' in io.open(p, encoding="utf-8").read()]
    ck(f"round pages with the round's team: {len(with_team)}", len(with_team) > 5)
    ck("eleven players each", all(io.open(p, encoding="utf-8").read().count('class="rt-p"') == 11 for p in with_team))
    nbp = glob.glob(os.path.join(dist, "numbers", "*.html"))
    ck(f"numbers pages with the month: {sum('id=\"nb-month\"' in rd(p) for p in nbp)}", any('id="nb-month"' in rd(p) for p in nbp))
    ages = [p for p in nbp if 'id="nb-ages"' in rd(p)]
    ck(f"numbers pages with the age lists: {len(ages)}, each says «عمره الآن»", ages and all("عمره الآن" in rd(p) for p in ages))
    seasons = sorted(glob.glob(os.path.join(dist, "season", "*.html")))
    ck(f"last-season pages: {len(seasons)}, in the sitemap", seasons and all(f"/season/{os.path.basename(p)[:-5]}<" in sm for p in seasons))
    for p in seasons:
        h = rd(p)
        n_rows = h.split('class="nb-t ps-t"')[1].split("</table>")[0].count("<tr>") - 1
        ck(f"{os.path.basename(p)}: a full table, the limit stated, no «البطل»",
           n_rows in (18, 20) and "خصم نقاط" in h and "البطل" not in h and not re.search(r"<bdi>[A-Za-z .0-9]+</bdi>", h))
    ck("a league page links its last season", "/season/england-2025-26" in rd(dist, "standings", "england.html"))
    tvs = sorted(glob.glob(os.path.join(dist, "tv", "*.html")))
    ck(f"TV channel pages: {len(tvs)}", len(tvs) >= 3)
    ck("/tv links every one of them", all(f'href="/tv/{os.path.basename(p)[:-5]}"' in rd(dist, "tv.html") for p in tvs))
    ck("each row of a channel page links its match", all('href="/m/' in rd(p) for p in tvs))

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
