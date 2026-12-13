# -*- coding: utf-8 -*-
r"""Head-to-head pages, SEO review items 8-12 (2026-12-13).

    python tests/test_h2h_dec13.py     (from the repo root)

8  a name two clubs share («الأهلي») gets its pairs when the country is certain
9  the big pairs are asked a month ahead, a far pair once a day
10 a friendly is listed, never counted
11 a page links the other pages of its two clubs
12 the head-to-head post links the pair's page behind FB_H2H_PAGE
+  a pair keeps its page after its fixture leaves our data
"""
import datetime
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
fails = []


def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)


from site_lib import h2h as H                              # noqa: E402

EG, SA = "Egyptian Premier League", "Saudi Pro League"
PAGES = [
    {"slug": "al-ahly", "name": "الأهلي", "match_tokens": [("الأهلي", (EG,))]},
    {"slug": "al-ahli-saudi", "name": "الأهلي السعودي", "match_tokens": [("الأهلي", (SA,))]},
    {"slug": "ghazl", "name": "غزل المحلة", "match_tokens": [("غزل المحلة", (EG,))]},
    {"slug": "al-ittihad-saudi", "name": "الاتحاد السعودي", "match_tokens": [("الاتحاد", (SA,))]},
    {"slug": "al-ettifaq", "name": "الاتفاق", "match_tokens": [("الاتفاق", (SA,))]},
    {"slug": "smouha", "name": "سموحة", "match_tokens": [("سموحة", (EG,))]},
    {"slug": "zed", "name": "زد", "match_tokens": [("زد", (EG,))]},
]


def G(i, date, comp, hg, ag, home="a"):
    return {"id": i, "date": date, "comp": comp, "hg": hg, "ag": ag, "home": home, "status": ""}


def entry(a, b, comps, **kw):
    return dict({"a": a, "b": b, "games": [G(100 + i, f"202{i}-01-0{i + 1}", c, 1, 0) for i, c in enumerate(comps)]}, **kw)


def fx(*rows):
    out = {}
    for comp, h, a in rows:
        out.setdefault(comp, {"rounds": [{"matches": []}]})["rounds"][0]["matches"].append({"home": h, "away": a})
    return out


FEED = {
    "الأهلي|غزل المحلة": entry("الأهلي", "غزل المحلة", ["الدوري المصري"] * 4 + ["كأس الرابطة المصرية"]),
    "الأهلي|الاتحاد": entry("الأهلي", "الاتحاد", ["الدوري السعودي"] * 5),
    "الأهلي|الاتفاق": entry("الأهلي", "الاتفاق", ["الدوري السعودي"] * 4 + ["الدوري المصري"]),      # two clubs under one key
    "الأهلي|سموحة": entry("الأهلي", "سموحة", ["الدوري المصري"] * 3 + ["المباريات الودية للأندية"] * 2),  # 3 domestic only
    "زد|سموحة": entry("زد", "سموحة", ["الدوري المصري"] * 5, comp=EG),                               # no fixture of ours
}
H.set_auto_pairs(fx((EG, "الأهلي", "غزل المحلة"), (SA, "الأهلي", "الاتحاد"), (SA, "الأهلي", "الاتفاق"),
                    (EG, "الأهلي", "سموحة")), feed=FEED, pages=PAGES)
auto = {p["slug"]: p for p in H.AUTO}
ck("1 the Cairo club's pair is in, under its bare name",
   "al-ahly-ghazl" in auto and {auto["al-ahly-ghazl"]["a"], auto["al-ahly-ghazl"]["b"]} == {"الأهلي", "غزل المحلة"}, list(auto))
sa = auto.get("al-ahli-saudi-al-ittihad-saudi") or {}
ck("2 the Jeddah club's pair is in, written «الأهلي السعودي»",
   {sa.get("a"), sa.get("b")} == {"الأهلي السعودي", "الاتحاد"} and sa.get("alias") == {"الأهلي": "الأهلي السعودي"} and sa.get("country") == "sa", str(sa))
ck("3 a key that holds BOTH countries' games is refused - two clubs under one name", not any("ettifaq" in s for s in auto), list(auto))
ck("4 fewer than four games of the country: no pair (friendlies do not make it up)", not any("smouha" in s and "ahly" in s for s in auto))
ck("5 a pair whose fixture left our data keeps its page: the competition the feed wrote down", "smouha-zed" in auto, list(auto))
e = dict(FEED["زد|سموحة"]); e.pop("comp")
H.set_auto_pairs({}, feed={"زد|سموحة": e}, pages=PAGES)
ck("6 ... or, for an older entry, the league most of its games were played in", [p["slug"] for p in H.AUTO] == ["smouha-zed"] and H.AUTO[0]["league"] == EG)

# the names of a Saudi pair, game by game
H.set_auto_pairs(fx((SA, "الأهلي", "الاتحاد")), feed=FEED, pages=PAGES)
p = H.AUTO[0]
H._FILES["h2h_feed.json"] = FEED
ours = {"9": {"match_id": 9, "home": "الاتحاد", "away": "الأهلي", "competition": SA, "status": "FINISHED",
              "home_score": 1, "away_score": 1, "kickoff": "2026-12-11"},
        "8": {"match_id": 8, "home": "الأهلي", "away": "الاتحاد", "competition": EG, "status": "FINISHED",
              "home_score": 4, "away_score": 0, "kickoff": "2026-12-01"}}
games = H.meetings(p, H.load_history(p), ours)
ck("7 every game of the Saudi pair names «الأهلي السعودي»; a match of another country's competition is not its game",
   len(games) == 6 and all({g["home"], g["away"]} == {"الأهلي السعودي", "الاتحاد"} for g in games), str([(g["date"], g["home"]) for g in games]))
ck("8 a match of ours finds its pair by its competition", H.pair_of_match("الأهلي", "الاتحاد", SA) is p and H.pair_of_match("الأهلي", "الاتحاد", EG) is None)
H._FILES.pop("h2h_feed.json", None)

# 10 - friendlies
pair = {"slug": "x-y", "a": "زد", "b": "سموحة", "a_slug": "zed", "b_slug": "smouha", "league": EG}
hist = [{"id": 1, "date": "2026-01-01", "comp": "الدوري المصري", "home": "زد", "away": "سموحة", "hg": 2, "ag": 0},
        {"id": 2, "date": "2025-07-20", "comp": "المباريات الودية للأندية", "home": "سموحة", "away": "زد", "hg": 5, "ag": 0}]
fr = []
g = H.meetings(pair, hist, {}, friendlies=fr)
t = H.tally(g, pair, {})
ck("9 a friendly is not a meeting that counts: one game, one win, two goals", len(g) == 1 and t["wins"] == {"زد": 1, "سموحة": 0} and t["goals"]["سموحة"] == 0)
ck("10 ... and it is handed back to be listed apart", [x["date"] for x in fr] == ["2025-07-20"])
ck("11 a caller that does not ask for them still does not count them", len(H.meetings(pair, hist, {})) == 1)

# 11 - the other pages of a club
H.AUTO[:] = [{"slug": "al-ahly-ghazl", "a": "الأهلي", "b": "غزل المحلة", "a_slug": "al-ahly", "b_slug": "ghazl", "league": EG}]
z = next(x for x in H.PAIRS if x["slug"] == "al-ahly-zamalek")
o = H.others(z, "a")
ck("12 a club's other pages: the hand pairs and the feed's, never the page itself",
   ("غزل المحلة", "al-ahly-ghazl") in o and ("بيراميدز", "al-ahly-pyramids") in o and all(s != "al-ahly-zamalek" for _, s in o), str(o))
ck("13 only pages that are written", H.others(z, "a", live={"al-ahly-pyramids"}) == [("بيراميدز", "al-ahly-pyramids")])
H.AUTO[:] = []

# 9 - the big pairs
import h2h_feed as F                                       # noqa: E402

today = datetime.date(2026, 12, 13)
far_m = {"match_id": 77, "home": "ميلان", "away": "إنتر ميلان", "competition": "Serie A", "status": "UPCOMING", "kickoff": "2027-01-10"}
small = {"match_id": 78, "home": "كومو", "away": "مونزا", "competition": "Serie A", "status": "UPCOMING", "kickoff": "2027-01-10"}
late = dict(far_m, match_id=79, kickoff="2027-03-01")
fixt = [{"competition": "Serie A", "rounds": [{"matches": [far_m, small, late]}]}]
far = F.far_matches(fixt, today)
ck("14 a big pair's match inside a month is picked from the season's fixtures; a small pair's and a later one are not",
   [m["match_id"] for m in far] == [77], str(far))
ck("15 it is asked although it is beyond the four days", [m["match_id"] for m in F.wanted([], {}, today, far=far)] == [77])
k = F.pair_key("ميلان", "إنتر ميلان")
ck("16 a far pair the feed could not find is not asked twice a day - and is asked again tomorrow",
   F.wanted([], {k: {"a": "x", "b": "y", "games": [], "tried": "2026-12-13"}}, today, far=far) == []
   and len(F.wanted([], {k: {"a": "x", "b": "y", "games": [], "tried": "2026-12-12"}}, today, far=far)) == 1)
near = dict(far_m, kickoff="2026-12-15")
ck("17 inside the four days nothing holds it back",
   len(F.wanted([near], {k: {"a": "x", "b": "y", "games": [], "tried": "2026-12-13"}}, today, far=[near])) == 1)
from site_lib.loaders import load                          # noqa: E402
from site_lib.names import ar_team                         # noqa: E402
names = {ar_team(m[s]) for lg in load("fixtures.json") for r in lg.get("rounds") or [] for m in r.get("matches") or [] for s in ("home", "away")}
if names:
    missing = sorted({n for pr in F.BIG_PAIRS for n in pr} - names)
    ck("18 every club of the big pairs is spelled as the site spells it", not missing, str(missing))

# 12 - the post
import fb_post as FP                                       # noqa: E402

H.AUTO[:] = []
m = {"match_id": 5, "home": "الأهلي", "away": "الزمالك", "competition": EG}
r = {"n": 10, "wins": {"الأهلي": 5, "الزمالك": 2}, "draws": 3, "goals": {"الأهلي": 12, "الزمالك": 7}, "last": {}}
os.environ.pop("FB_H2H_PAGE", None)
ck("19 the post links the match page until the switch is on", "/m/5" in FP.h2h_text(m, r) and "/h2h/" not in FP.h2h_text(m, r))
os.environ["FB_H2H_PAGE"] = "on"
tx = FP.h2h_text(m, r)
ck("20 on: a pair that has a page links it", "تاريخ المواجهات كاملًا: https://elgoon.com/h2h/al-ahly-zamalek" in tx and "/m/5" not in tx, tx)
ck("21 ... a pair without one keeps the match page", "/m/6" in FP.h2h_text({"match_id": 6, "home": "زد", "away": "سموحة", "competition": EG},
                                                                     {"n": 4, "wins": {"زد": 1, "سموحة": 1}, "draws": 2, "goals": {"زد": 3, "سموحة": 3}, "last": {}}))
os.environ.pop("FB_H2H_PAGE", None)
ck("22 the workflow hands the switch to the run",
   "FB_H2H_PAGE: ${{ vars.FB_H2H_PAGE }}" in io.open(os.path.join(".github", "workflows", "fb-post.yml"), encoding="utf-8").read())

tpl = io.open(os.path.join("site_src", "templates", "h2h.html"), encoding="utf-8").read()
ck("23 the page has a share button, the friendlies' own list and the two clubs' other pages",
   'class="share-btn"' in tpl and "{% if friendlies %}" in tpl and "{% if others_a %}" in tpl and "{% if others_b %}" in tpl)

# 13 - the full Al Ahly v Zamalek record (the owner read the draft, 2026-12-13)
import importlib                                           # noqa: E402

importlib.reload(H)
az = next(x for x in H.PAIRS if x["slug"] == "al-ahly-zamalek")
hist = H.page_history(az)
old = [x for x in H.meetings(az, hist, {}) if x["date"] <= "2026-10-11"]
tt = H.tally(old, az, H.notes_for(az, hist))
ck("24 Al Ahly v Zamalek from 1997-98 to October 2026: 81 games, 42 / 25 / 14, four awarded, goals 124 and 71 without them",
   (len(old), old[-1]["date"], tt["wins"]["الأهلي"], tt["draws"], tt["wins"]["الزمالك"], tt["awarded"], tt["goals"]["الأهلي"], tt["goals"]["الزمالك"])
   == (81, "1997-12-12", 42, 25, 14, 4, 124, 71), str((len(old), tt)))
nn = H.notes_for(az, hist)
ck("25 the six shoot-outs name their winner and stay draws",
   sorted(d for d, v in nn.items() if v.get("winner")) == ["2003-08-28", "2014-09-14", "2017-02-10", "2020-02-20", "2024-09-27", "2024-10-24"])

print()
if fails:
    print(f"{len(fails)} FAILED: " + "; ".join(fails))
    sys.exit(1)
print("all good")
