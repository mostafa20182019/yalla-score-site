# -*- coding: utf-8 -*-
r"""«حصاد <year>» - /wrap/<year>/<slug> (2026-12-20, user: «ابدأ بحصاد 2026 لفريقك»).

    python tests/test_year_wrap.py     (from the repo root)

The page is computed from the club's own list of matches of the year
(data/year_wrap.json, year_wrap.py). These checks hold what keeps it honest:
a shoot-out is a draw in the tally and the feed's mark says who went through,
a friendly never counts, a highlight is printed only when there is ONE answer,
a final is said won or lost and never counted as a title, and the year's
scorer is named only when every goal of the year has its scorer.
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
fails = []


def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)


from site_lib import yearwrap as YW                        # noqa: E402
import year_wrap as F                                      # noqa: E402

ME, N = 1, [0]


def g(date, f, a, home=True, comp="الدوري", status="انتهت", won=None, opp="منافس"):
    """One match from the club's side: f goals for, a against."""
    N[0] += 1
    hg, ag = (f, a) if home else (a, f)
    hw = (f > a) if won is None else won
    aw = (a > f) if won is None else (not won)
    if not home:
        hw, aw = aw, hw
    return {"id": N[0], "date": date, "comp": comp, "home": "نحن" if home else opp, "away": opp if home else "نحن",
            "home_id": ME if home else 9, "away_id": 9 if home else ME, "hg": hg, "ag": ag,
            "status": status, "home_won": hw, "away_won": aw}


# ---- 1) the feed rows year_wrap.py keeps
raw = [{"group": 4, "comp": "الدوري المصري", "hg": 2.0, "ag": 1.0, "date": "2026-02-01"},
       {"group": 4, "comp": "المباريات الودية للأندية", "hg": 5.0, "ag": 0.0, "date": "2026-07-20"},
       {"group": 4, "comp": "كأس خوان غامبر - النهائي", "hg": 2.0, "ag": 1.0, "date": "2026-08-19"},
       {"group": 2, "comp": "الدوري المصري", "hg": None, "ag": None, "date": "2026-12-28"},
       {"group": 4, "comp": "الدوري المصري", "hg": -1, "ag": -1, "date": "2026-03-01"}]
kept = F.official(raw)
ck("1 friendlies, invitation cups, unplayed and unscored matches are left out",
   len(kept) == 1 and kept[0]["hg"] == 2 and kept[0]["ag"] == 1 and "group" not in kept[0])

pages = {"p1": {"games": [{"id": 3, "startTime": "2026-03-01T20:00:00+02:00", "statusGroup": 4,
                           "homeCompetitor": {"id": ME, "name": "نحن", "score": 1.0, "isWinner": True},
                           "awayCompetitor": {"id": 9, "name": "هم", "score": 0.0}}],
                 "paging": {"previousPage": "/web/p2"}},
         "p2": {"games": [{"id": 2, "startTime": "2025-12-20T20:00:00+02:00", "statusGroup": 4,
                           "homeCompetitor": {"id": 9, "name": "هم", "score": 0.0},
                           "awayCompetitor": {"id": ME, "name": "نحن", "score": 0.0}}],
                "paging": {}}}
calls = []


def fake(path):
    calls.append(path)
    return pages["p2" if path == "p2" else "p1"]


keep_sleep = F.time.sleep
F.time.sleep = lambda s: None
try:
    rows, reached = F.club_year(ME, 2026, fetch=fake)
    short, reached2 = F.club_year(ME, 2026, fetch=lambda p: {"games": pages["p1"]["games"], "paging": {"previousPage": "/web/p1"}})
finally:
    F.time.sleep = keep_sleep
ck("2 the list is paged back until a match before 1 January, and only the year is kept",
   reached and [r["id"] for r in rows] == [3] and calls[1] == "p2" and rows[0]["home_won"] is True)
ck("3 a list that never reaches January is reported, not saved as a year", reached2 is False)

# ---- 2) the numbers
N[0] = 0
year = [
    g("2026-01-05", 2, 0), g("2026-01-12", 1, 1, home=False), g("2026-01-20", 0, 1),
    g("2026-02-02", 3, 0), g("2026-02-09", 2, 1, home=False), g("2026-02-16", 4, 0), g("2026-02-23", 1, 0),
    g("2026-03-03", 0, 0, comp="كأس مصر - نصف النهائي", status="بعد ركلات الترجيح", won=True),
    g("2026-03-20", 1, 1, comp="كأس مصر - النهائي", status="بعد ركلات الترجيح", won=False, opp="الخصم"),
    g("2026-04-04", 0, 2, home=False), g("2026-05-01", 1, 0, comp="كأس السوبر - النهائي", opp="البطل"),
    g("2026-05-08", 2, 2),
]
w = YW.compute(year, ME, {})
t = w["tot"]
ck("4 every match is counted once and the tally adds up", t["p"] == 12 and t["w"] + t["d"] + t["l"] == 12
   and (t["w"], t["d"], t["l"], t["gf"], t["ga"]) == (6, 4, 2, 17, 8))
ck("5 a match settled on penalties is a draw in the tally, and the mark says who went through",
   [(r["res"], r["won_tie"]) for r in w["pens"]] == [("d", True), ("d", False)])
ck("6 home and away split the same matches", w["home"]["p"] + w["away"]["p"] == 12 and w["away"]["p"] == 3)
ck("7 one row a competition, its rounds folded in",
   {c["name"]: c["p"] for c in w["comps"]} == {"الدوري": 9, "كأس مصر": 2, "كأس السوبر": 1}
   and sum(c["gf"] for c in w["comps"]) == t["gf"])
ck("8 the biggest win is the widest margin", [(b["f"], b["g"]) for b in w["biggest"]] == [(4, 0)])
ck("9 the longest winning run, with its two dates", w["win_run"] == {"n": 4, "from": "2026-02-02", "to": "2026-02-23", "open": False})
ck("10 the longest run without a loss", w["unbeaten"]["n"] == 6 and w["unbeaten"]["from"] == "2026-02-02"
   and w["unbeaten"]["to"] == "2026-03-20")
ck("11 the best month by points, among months with enough matches", w["month"]["name"] == "فبراير" and w["month"]["w"] == 4)
ck("12 a final is said won or lost, by the feed's mark - never a title count",
   [(f["comp"], f["won"], f["pens"]) for f in w["finals"]] == [("كأس مصر", False, True), ("كأس السوبر", True, False)])
ck("13 clean sheets and blanks", w["clean"] == 6 and w["blank"] == 3)

# two answers = no answer
two = [g(f"2026-0{m}-0{d}", 2, 0) for m in (1, 2) for d in (1, 2, 3)]
two += [g("2026-03-01", 0, 1), g("2026-03-02", 1, 1), g("2026-03-03", 0, 3), g("2026-03-04", 1, 2)]
level = YW.compute(two, ME, {})
two.insert(3, g("2026-01-20", 0, 1))
w2 = YW.compute(two, ME, {})
ck("14 two equal winning runs: none is «the longest»", w2["win_run"] is None and level["win_run"]["n"] == 6)
ck("15 two months level on points and goal difference: no «best month»", level["month"] is None and w2["month"]["name"] == "فبراير")
ck("16 more level biggest wins than MAX_LEVEL: none is printed", w2["biggest"] == [] and YW.MAX_LEVEL == 3)
ck("17 too few matches: no page", YW.compute(year[:5], ME, {}) is None and YW.MIN_GAMES == 10)

# two-legged final: one final, the last leg decides
legs = [g(f"2026-01-{d:02d}", 1, 0) for d in range(1, 10)]
legs += [g("2026-05-09", 0, 1, home=False, comp="الكونفدرالية الافريقية - النهائي", won=False, opp="اتحاد العاصمة"),
         g("2026-05-16", 1, 0, comp="الكونفدرالية الافريقية - النهائي", status="بعد ركلات الترجيح", won=False, opp="اتحاد العاصمة")]
w3 = YW.compute(legs, ME, {})
ck("18 a two-legged final is ONE final, lost on penalties, with the feed's spelling fixed",
   len(w3["finals"]) == 1 and w3["finals"][0] == {"comp": "الكونفدرالية الأفريقية", "opp": "اتحاد العاصمة", "date": "2026-05-16",
                                                   "won": False, "pens": True, "legs": [(0, 1), (1, 0)]})

# ---- 3) the year's scorer
N[0] = 0
sg = [g(f"2026-01-{d:02d}", 1, 0) for d in range(1, 10)] + [g("2026-02-01", 2, 0), g("2026-02-02", 0, 0)]
goals = {str(i): {"ok": True, "g": [{"side": "h", "player": "أحمد", "minute": "10", "tag": ""}]} for i in range(1, 10)}
goals["10"] = {"ok": True, "g": [{"side": "h", "player": "محمود", "minute": "5", "tag": ""},
                                  {"side": "h", "player": "مدافع الخصم", "minute": "50", "tag": "عكسية"}]}
ws = YW.compute(sg, ME, goals)
ck("19 the year's scorer, an opponent's own goal credited to nobody",
   ws["top"] == ["أحمد"] and ws["top_goals"] == 9 and dict(ws["scorers"]) == {"أحمد": 9, "محمود": 1})
miss = dict(goals)
del miss["4"]
bad = dict(goals, **{"5": {"ok": False, "g": []}})
ck("20 one match without its scorers: no scorer of the year at all",
   YW.compute(sg, ME, miss)["top"] == [] and YW.compute(sg, ME, miss)["scorers"] == []
   and YW.compute(sg, ME, bad)["top"] == [])

# ---- 4) the card and the page
c = YW.card("الأهلي", 2026, w)
ck("21 the image's numbers are the page's own", (c["p"], c["w"], c["d"], c["l"], c["gf"], c["ga"], c["cs"]) == (12, 6, 4, 2, 17, 8, 6)
   and c["big"] == {"s": "4 - 0", "o": "منافس"} and c["run"] == 4 and c["unb"] == 6 and c["fin"] == ["كأس السوبر"]
   and "sc" not in c and c["to"] == "8 مايو")
fx = YW.facts("الأهلي", 2026, w)
ck("22 the page's sentences: one computed fact each, the penalties said plainly",
   fx[0] == "لعب الأهلي 12 مباراة رسمية في 2026 حتى 8 مايو." and "فاز في 6 وتعادل في 4 وخسر 2." in fx
   and YW.facts("الأهلي", 2026, w, over=True)[0] == "لعب الأهلي 12 مباراة رسمية في 2026."
   and YW.year_over(2026, "2027-01-01") and not YW.year_over(2026, "2026-12-31")
   and "خسر نهائي كأس مصر أمام الخصم بركلات الترجيح." in fx and "فاز بنهائي كأس السوبر على البطل." in fx
   and not any("لقب" in s or "بطل " in s for s in fx))
rows = YW.match_rows("الأهلي", w)
ck("23 the match list is newest first, the score an RTL-safe pill, the club on its own side",
   rows[0]["iso"] == "2026-05-08" and 'class="h2h-sc"' in rows[0]["pill"] and rows[-1]["home"] == "الأهلي"
   and rows[1]["note"] == "" and any(r["note"] == "خسر بركلات الترجيح" for r in rows)
   and any(r["note"] == "تأهل بركلات الترجيح" for r in rows))

# ---- 5) the file on disk and the wiring
if os.path.exists("data/year_wrap.json"):
    d = json.load(io.open("data/year_wrap.json", encoding="utf-8"))
    yr = max(d["years"], key=int)
    clubs = d["years"][yr]
    ok, why = True, ""
    for slug, v in clubs.items():
        ids = [x["id"] for x in v["games"]]
        mine = [x for x in v["games"] if v["id"] in (x["home_id"], x["away_id"])]
        if len(ids) != len(set(ids)) or len(mine) != len(v["games"]) or any(x["date"][:4] != yr for x in v["games"]) \
                or any(w_ in x["comp"] for x in v["games"] for w_ in F.FRIENDLY) or slug not in F.CLUBS or F.CLUBS[slug] != v["id"]:
            ok, why = False, slug
    ck("24 the saved year: each club's own matches, once each, inside the year, no friendly", ok, why)
    ck("25 every saved club gets a page", set(YW.ready()) == set(clubs), str(set(clubs) - set(YW.ready())))
tpl = io.open("site_src/templates/wrap.html", encoding="utf-8").read()
js = io.open("site_src/snippets/shot_js.html", encoding="utf-8").read()
wk = io.open("worker.js", encoding="utf-8").read()
ck("26 the image button, its drawing and its counter are wired",
   'data-shot="y"' in tpl and "function drawWrap" in js and "k==='y'?jobWrap(btn)" in js and '"wrap_img"' in wk)
ck("27 the page says what it counts", "نتيجة وقت اللعب" in tpl and "الودية خارج الحساب" in tpl)
bs = io.open("build_site.py", encoding="utf-8").read()
ck("28 the build writes the pages", "wrap_pages(standings, matches, fixtures, urls)" in bs)

print("\n" + (f"{len(fails)} FAILED" if fails else "ALL OK"))
sys.exit(1 if fails else 0)
