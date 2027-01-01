# -*- coding: utf-8 -*-
r"""Items 66 and 61 of the rival-sites review (2026-12-03).

    python tests/test_dec03_rivals6.py      (from the repo root; the built-site part needs a build)

66  the Sudanese league (365scores 5481) and a page for المريخ
61  the match's own ground on its page, and the SportsEvent markup with it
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


print("66. the Sudanese league and المريخ")
import fetch_data as FD                             # noqa: E402
import match_brief as MB                            # noqa: E402
from site_lib import clubs as C                     # noqa: E402
from site_lib import competitions as CP             # noqa: E402
from site_lib.names import _team_match, comp_emoji  # noqa: E402
from site_pages.leagues import ARAB_SLUGS           # noqa: E402

N, I = "Sudan Premier League", 5481
live = re.search(r'const LIVE_COMPS = "([^"]+)"', rd("worker.js")).group(1).split(",")
ck("the same id in the fetch list, the comps string, the worker, match_brief and the build",
   (I, N) in FD.S365_LEAGUES and str(I) in FD.S365_ALL_COMPS.split(",") and str(I) in live
   and str(I) in MB.S365_ALL.split(",") and CP.S365_COMP_IDS.get(N) == I and N in CP.S365_COMPETITIONS)
ck("slug, label, emblem, flag; under «الدوريات العربية»",
   CP.COMP_SLUG.get(N) == "sudan-league" and CP.COMP_LABEL.get(N) == "الدوري السوداني" and N in CP.COMP_LOGO
   and comp_emoji(N) == "🇸🇩" and comp_emoji("الدوري السوداني") == "🇸🇩" and "sudan-league" in ARAB_SLUGS)
ck("an Arab first division: after Libya, before the second division",
   CP.COMP_ORDER.index("Libyan Premier League") < CP.COMP_ORDER.index(N) < CP.COMP_ORDER.index("Egyptian Second Division"))
ck("its four groups are kept as group tables; no scorers chart, no TV channel claimed",
   I in FD.GROUP_TABLES and not any(i == I for i, _ in FD.S365_SCORER_COMPS) and N not in CP.COMP_TV)
ck("the league's slug is not the national team's page slug", CP.COMP_SLUG[N] != "sudan")
by = {tp["slug"]: tp for tp in C.TEAM_PAGES}
mk = by.get("al-merrikh")
M = lambda comp, h, a: {"competition": comp, "home": h, "away": a}      # noqa: E731
ck("المريخ has a page, page-only", bool(mk) and mk.get("page_only") and mk not in C.CURATED_PAGES and mk not in C.MATCH_PIECE_PAGES)
ck("its name is matched exactly: never one of the league's four namesakes",
   _team_match(mk, M(N, "الفجر الأبيض", "المريخ"))
   and not any(_team_match(mk, M(N, x, "أم مغد")) for x in ("المريخ الأبيض", "المريخ بورتسودان", "المريخ خشم القربة", "مريخ كوستي")))
ck("its news never rides the bare «المريخ»", "المريخ" not in mk["news_tokens"])
ck("الهلال السوداني: the league side is the reserves (2026-12-05), not the club's; nor the Saudi الهلال",
   not _team_match(by["al-hilal-sudan"], M(N, "السهم الدامر", "الهلال السوداني"))
   and _team_match(by["al-hilal-sudan"], M("CAF Champions League", "الهلال السوداني", "حوريا"))
   and not _team_match(by["al-hilal-sudan"], M("Saudi Pro League", "الهلال", "الفتح"))
   and not _team_match(by["al-hilal-sudan"], M(N, "هلال المناقل", "الهلال كريمة")))
ck("a Sudanese league match gets no preview and no report (the feed has no scorers)",
   N in MB.NO_PIECE_COMPS and MB.curated_club(M(N, "السهم الدامر", "الهلال السوداني")) is None
   and MB.curated_clubs(M(N, "السهم الدامر", "الهلال السوداني")) == [])
ck("...and since 2027-01-01 (out of the curated clubs, the user's word) nor does its CAF match",
   MB.curated_club(M("CAF Champions League", "الهلال السوداني", "حوريا")) is None and by["al-hilal-sudan"].get("page_only"))

print("61. the ground and the markup")
from site_lib import venue as VN                    # noqa: E402
import data_store as DS                             # noqa: E402
ck("the game's own ground, with its country when the feed gives it",
   FD._venue_of({"venue": {"name": " ملعب الأبيض ", "countryCode": "sd"}}) == {"n": "ملعب الأبيض", "cc": "SD"}
   and FD._venue_of({"venue": {"name": "استاد السويس الجديد"}}) == {"n": "استاد السويس الجديد"})
ck("no name: no ground", FD._venue_of({"venue": {"countryCode": "EG"}}) is None and FD._venue_of({}) is None and FD._venue_of(None) is None)
ck("a details entry carries the ground", "venue" in FD._detail_rows({"venue": {"name": "x", "countryCode": "eg"}}, None))
now = datetime.datetime(2026, 12, 3, 12, 0, tzinfo=FD.CAIRO)


def g(i, h, a, day, **kw):
    return dict({"id": i, "statusGroup": 2, "startTime": f"2026-12-{day:02d}T18:00:00+02:00",
                 "homeCompetitor": {"name": h}, "awayCompetitor": {"name": a}}, **kw)


calls = []


def feed(path):
    calls.append(path)
    if path.startswith("games/current"):
        return {"games": [g(1, "أ", "ب", 6), g(2, "ج", "د", 5, venue={"name": "ملعب ج", "countryCode": "EG"}),
                          g(3, "هـ", "و", 20), g(4, "ز", "ح", 3, statusGroup=4), g(5, "ط", "ي", 6)]}
    gid = path.split("gameId=")[1]
    return {"game": {"venue": {"name": "ملعب أ", "countryCode": "sd"}}} if gid == "1" else {"game": {}}


FD.time.sleep = lambda s: None
items, dbg = FD.fetch_upcoming_venues([], fetch=feed, now=now)
byid = {e["match_id"]: e for e in items}
ck("a coming match's ground is read from its own page", byid[1]["venue"] == {"n": "ملعب أ", "cc": "SD"} and byid[1]["date"] == "2026-12-06")
ck("the list's ground is taken without a call when it has its country", byid[2]["venue"]["n"] == "ملعب ج" and not any("gameId=2" in c for c in calls))
ck("a match past the window and a finished one are not asked", 3 not in byid and 4 not in byid)
ck("a match with no ground in the feed is remembered with none", byid[5]["venue"] is None)
calls.clear()
again, dbg2 = FD.fetch_upcoming_venues(items, fetch=feed, now=now)
ck("the next run asks none of them again", len(calls) == 1 and dbg2["kept"] == 2, str(dbg2))
calls.clear()
FD.fetch_upcoming_venues(items, fetch=feed, now=now + datetime.timedelta(days=1, hours=1))
ck("...and a day later, still none; after the refresh days, again", len(calls) == 1)
FD.fetch_upcoming_venues(items, fetch=feed, now=now + datetime.timedelta(days=FD.VENUE_REFRESH_D))
ck("after VENUE_REFRESH_D days the ground is asked again", any("gameId=1" in c for c in calls))
many = {"games": [g(100 + k, f"a{k}", f"b{k}", 4) for k in range(40)]}
calls.clear()
FD.fetch_upcoming_venues([], fetch=lambda p: (calls.append(p), many if p.startswith("games/current") else {"game": {}})[1], now=now)
ck("never more than VENUE_CAP game pages a run", len(calls) == 1 + FD.VENUE_CAP, str(len(calls)))
ck("a dead feed keeps what we had", FD.fetch_upcoming_venues(items, fetch=lambda p: 1 / 0, now=now)[0] == sorted(items, key=lambda e: (e["date"], str(e["match_id"]))))
ck("venues.json is a store file, merged by match id", "venues.json" in DS.STORE_FILES and DS.ACCUMULATING["venues.json"]({"match_id": 7}) == "7")
ck("...and is not committed", "data/venues.json" in rd(".gitignore"))

n = VN.setup([{"home": "الأهلي", "away": "الزمالك", "date": "2026-12-10", "goals": [], "venue": {"n": "استاد القاهرة", "cc": "EG"}},
              {"home": "x", "away": "y", "date": "2026-12-10", "goals": []}],
             [{"match_id": 1, "home": "الأهلي", "away": "الزمالك", "date": "2026-12-10", "venue": {"n": "ملعب قديم", "cc": "EG"}},
              {"match_id": 2, "home": "بيراميدز", "away": "المصري", "date": "2026-12-11", "venue": {"n": "استاد الدفاع الجوي"}},
              {"match_id": 3, "home": "سموحة", "away": "إنبي", "date": "2026-12-11", "venue": None}])
m1 = {"home": "الأهلي", "away": "الزمالك", "kickoff": "2026-12-10", "koff_time": "20:00", "status": "UPCOMING"}
m2 = {"home": "بيراميدز", "away": "المصري", "kickoff": "2026-12-11", "koff_time": "17:00", "status": "UPCOMING"}
ck("two matches have a ground; the played entry wins over the coming-matches file", n == 2 and VN.for_match(m1)["n"] == "استاد القاهرة")
ck("the return leg is another match: no ground from the first", VN.for_match(dict(m1, home="الزمالك", away="الأهلي")) is None)
ck("another day: no ground", VN.for_match(dict(m1, kickoff="2026-12-17")) is None)
ck("a match with none stored: none", VN.for_match({"home": "سموحة", "away": "إنبي", "kickoff": "2026-12-11"}) is None)
ld = VN.event_ld(m1, VN.for_match(m1), "الأهلي", "الزمالك", "الدوري المصري", "وصف <b>x</b>", "https://elgoon.com/m/1")
ck("the markup: SportsEvent with the ground, its country and the Cairo kick-off",
   '"SportsEvent"' in ld and "استاد القاهرة" in ld and '"addressCountry": "EG"' in ld.replace('":"', '": "') and "2026-12-10T20:00:00+02:00" in ld and "<b>" not in ld)
ck("a ground without its country: a line on the page, NO markup", VN.for_match(m2)["n"] == "استاد الدفاع الجوي" and VN.event_ld(m2, VN.for_match(m2), "a", "b", "c", "d", "u") == "")
ck("no ground: no markup", VN.event_ld(m1, None, "a", "b", "c", "d", "u") == "")
_ld2 = VN.event_ld(dict(m1, kickoff="2026-12-10", koff_time="20:00"), VN.for_match(m1), "الأهلي", "الزمالك", "الدوري المصري", "d",
                   "https://elgoon.com/m/1", image="https://elgoon.com/og/m/x.jpg", comp_url="https://elgoon.com/standings/egypt")
ck("GSC 2026-12-13: endDate two hours on, both teams as performer, the image, the organizer's url, no made-up offers",
   '"endDate": "2026-12-10T22:00:00+02:00"' in _ld2.replace('":"', '": "') and '"performer"' in _ld2
   and "og/m/x.jpg" in _ld2 and "standings/egypt" in _ld2 and '"offers"' not in _ld2)
ck("a league ground whose country is not the league's: no markup (Rizespor «SI»)",
   VN.event_ld(dict(m1, competition="Turkish Super Lig"), {"n": "x", "cc": "SI"}, "a", "b", "c", "d", "u") == ""
   and VN.event_ld(dict(m1, competition="Turkish Super Lig"), {"n": "x", "cc": "TR"}, "a", "b", "c", "d", "u") != "")
ck("a postponed match says so", "EventPostponed" in VN.event_ld(dict(m1, status="POSTPONED"), VN.for_match(m1), "a", "b", "c", "d", "u"))

dist = "dist"
if os.path.isdir(dist):
    print("built site")
    ck("المريخ's page is built", os.path.exists(os.path.join(dist, "team", "al-merrikh.html")))
    ev = [p for p in glob.glob(os.path.join(dist, "m", "*.html")) if '"SportsEvent"' in rd(p)]
    print(f"       match pages with the markup: {len(ev)}")
    for p in ev[:40]:
        h = rd(p)
        name = re.search(r'"StadiumOrArena", *"name": *"([^"]+)"', h)
        if not (name and f'<dd>{name.group(1)}' in h.replace("&quot;", '"') and "الملعب" in h):
            ck(f"{os.path.basename(p)}: the markup's ground is the one the page shows", False)
            break
    else:
        ck("every page with the markup shows the same ground in its info", True)
    if os.path.exists(os.path.join(dist, "fixtures", "sudan-league.html")):      # once the league's data has arrived
        h = rd(dist, "fixtures", "sudan-league.html")
        ck("the Sudanese league's page shows its groups", "المجموعة أ" in h)
        ck("/leagues lists it", "/fixtures/sudan-league" in rd(dist, "leagues.html") or "/standings/sudan-league" in rd(dist, "leagues.html"))

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
