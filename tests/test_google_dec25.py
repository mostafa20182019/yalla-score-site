# -*- coding: utf-8 -*-
"""The Google items of the 2026-12-25 five-agent list (10-13, 15):
  10  head-to-head pages earlier (14 days) and for clubs with no /team page
      (the feed's club ids + Latin names; the address is written once)
  11  round pages for six Arab leagues (test_dec03_rivals1 holds the list)
  12  day pages name the channels and answer three questions
  13  /assists/<slug>
  15  «متى آخر مرة فاز X على Y؟» on a head-to-head page
Fixture data only - no network, no build needed."""
import datetime
import io
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)
sys.stdout.reconfigure(encoding="utf-8")

fails = []


def ck(name, ok):
    print(("  ok   " if ok else "  FAIL ") + name)
    if not ok:
        fails.append(name)


import h2h_feed as HF                    # noqa: E402
from site_lib import daypages as DP      # noqa: E402
from site_lib import h2h as H            # noqa: E402
from site_lib import stats as ST         # noqa: E402

print("10. the feed asks earlier and keeps who the two clubs are")
T = datetime.date(2026, 12, 25)
ck("fourteen days ahead", HF.AHEAD_D == 14)
ck("the Iraqi, Syrian and Libyan leagues are asked; the second divisions are not",
   not ({"Iraq Stars League", "Syrian Premier League", "Libyan Premier League"} & set(HF.SKIP_COMPS))
   and "Egyptian Second Division" in HF.SKIP_COMPS)


def answer(hid, aid, hurl, aurl, games=()):
    return {"game": {"homeCompetitor": {"id": hid, "nameForURL": hurl}, "awayCompetitor": {"id": aid, "nameForURL": aurl},
                     "h2hGames": [{"id": 900 + i, "startTime": d, "competitionDisplayName": "الدوري السوري",
                                   "scores": [1, 0], "statusText": "انتهت",
                                   "homeCompetitor": {"id": hid}, "awayCompetitor": {"id": aid}}
                                  for i, d in enumerate(games)]}}


cl = HF.clubs_of(answer(11, 22, "Al-Karamah", "hutteen"))
ck("clubs_of: each club's id and Latin name, lower case", cl == {"home": {"id": 11, "url": "al-karamah"}, "away": {"id": 22, "url": "hutteen"}})
fx = [{"competition": "Syrian Premier League", "rounds": [{"round": 12, "matches": [
    {"match_id": 1, "home": "الكرامة", "away": "حطين", "kickoff": "2027-01-05", "status": "UPCOMING"},
    {"match_id": 2, "home": "الكرامة", "away": "الفتوة", "kickoff": "2027-01-20", "status": "UPCOMING"},
    {"match_id": 3, "home": "حطين", "away": "الفتوة", "kickoff": "2026-12-20", "status": "FINISHED"}]}]}]
near = HF.near_fixtures(fx, T)
ck("near_fixtures: the coming matches inside the window, each with its competition",
   [m["match_id"] for m in near] == [1] and near[0]["competition"] == "Syrian Premier League")

M = {"match_id": 1, "home": "الكرامة", "away": "حطين", "kickoff": "2027-01-05", "status": "UPCOMING",
     "competition": "Syrian Premier League"}
calls = []


def fetch(path):
    calls.append(path)
    return answer(11, 22, "al-karamah", "hutteen", ["2026-05-01", "2025-11-01", "2025-04-01", "2024-10-01"])


pairs, changed = HF.run([M], {}, T, fetch, slug_of=lambda e: "al-karamah-hutteen")
key = HF.pair_key("الكرامة", "حطين")
e = pairs[key]
ck("the entry keeps the two ids, the two Latin names and its address",
   changed and set(e["ids"].values()) == {11, 22} and set(e["url"].values()) == {"al-karamah", "hutteen"}
   and e["slug"] == "al-karamah-hutteen" and len(e["games"]) == 4)
ck("ids and names sit on the right side", e["ids"]["a" if e["a"] == "الكرامة" else "b"] == 11
   and e["url"]["a" if e["a"] == "الكرامة" else "b"] == "al-karamah")
ck("a pair with its ids, asked today, is not asked again", HF.wanted([M], pairs, T) == [])
old = {key: {k: v for k, v in e.items() if k not in ("ids", "url", "slug")}}
ck("a pair saved before the ids were kept is asked once more", len(HF.wanted([M], old, T)) == 1)
p2, _ = HF.run([M], {key: dict(e, fetched="2026-11-01")}, T, fetch, slug_of=lambda e: "another-address")
ck("the address is written once, never renamed", p2[key]["slug"] == "al-karamah-hutteen")
p3, ch3 = HF.run([M], {key: dict(e, fetched="2026-11-01")}, T,
                 lambda p: answer(77, 88, "x", "y", ["2026-06-01"]), log=lambda *_: None)
ck("two OTHER clubs under the same names: their games never join, the pair is left for the day",
   len(p3[key]["games"]) == 4 and p3[key]["clash"] == T.isoformat() and set(p3[key]["ids"].values()) == {11, 22}
   and HF.wanted([M], p3, T) == [])
many = [dict(M, match_id=10 + i, home=f"h{i}", away=f"a{i}") for i in range(5)]
calls.clear()
HF.run(many, {}, T, fetch, max_new=2, log=lambda *_: None)
ck("the run's limit counts the asks", len(calls) == 2)

print("10. an open pair: two clubs with no /team page")
E = {"a": "الكرامة", "b": "حطين", "comp": "Syrian Premier League", "ids": {"a": 11, "b": 22},
     "url": {"a": "al-karamah", "b": "hutteen"},
     "games": [{"id": i, "date": f"202{i}-05-01", "comp": "الدوري السوري", "hg": 1, "ag": 0, "status": "انتهت", "home": "a"}
               for i in range(2, 6)]}
ck("its address: the two Latin names in alphabetical order", H.open_slug(E, pages=[]) == "al-karamah-hutteen")
ck("no ids, or a missing Latin name: no address", H.open_slug({k: v for k, v in E.items() if k != "ids"}, pages=[]) is None
   and H.open_slug(dict(E, url={"a": "al-karamah", "b": ""}), pages=[]) is None)
ck("an address is letters, digits and hyphens only", H.open_slug(dict(E, url={"a": "al karamah", "b": "hutteen"}), pages=[]) is None)
keep = list(H.AUTO)
try:
    n = H.set_auto_pairs({}, feed={"k": dict(E, slug="al-karamah-hutteen")}, pages=[])
    p = H.AUTO[0] if H.AUTO else {}
    ck("the pair gets its page under the entry's address, with no /team links",
       n == 1 and p.get("slug") == "al-karamah-hutteen" and p.get("open") and p.get("a_slug") is None
       and p.get("league") == "Syrian Premier League" and p.get("feed_key") == "k")
    ck("no address in the entry: no page", H.set_auto_pairs({}, feed={"k": E}, pages=[]) == 0)
    ck("fewer than four meetings: no page",
       H.set_auto_pairs({}, feed={"k": dict(E, slug="al-karamah-hutteen", games=E["games"][:3])}, pages=[]) == 0)
    mixed = dict(E, slug="al-karamah-hutteen",
                 games=E["games"] + [{"id": 99, "date": "2021-01-01", "comp": "الدوري السعودي", "hg": 0, "ag": 0, "status": "انتهت", "home": "a"}])
    ck("a game of another country's league under the entry: no page", H.set_auto_pairs({}, feed={"k": mixed}, pages=[]) == 0)
    page = [{"slug": "hutteen-other", "name": "حطين", "league": "Saudi Pro League", "match_tokens": [("حطين", ("Saudi Pro League",))]}]
    ck("a name that answers to a club page of another league: no page",
       H.set_auto_pairs({}, feed={"k": dict(E, slug="al-karamah-hutteen")}, pages=page) == 0)
finally:
    H.AUTO[:] = keep

print("12. day pages: channels and questions")
ms = [{"competition": "Egyptian Premier League", "channel": ""}, {"competition": "Egyptian Premier League", "channel": "أون سبورت 1"},
      {"competition": "X", "channel": ""}]
tv = DP.tv_rows(ms, lambda c: {"Egyptian Premier League": "الدوري المصري", "X": "بطولة"}[c],
                lambda m: "أون سبورت" if m["competition"].startswith("Egypt") else "")
ck("tv_rows: one line a competition, the feed's channel beside the verified one, none where unknown",
   tv == [("الدوري المصري", "أون سبورت، أون سبورت 1")])
qa = DP.faq("السبت 26 ديسمبر 2026", 7, ["أ", "ب"], ("الأهلي", "الزمالك", "الدوري المصري", "20:00"), tv)
ck("three questions: how many, the first match, the channels",
   len(qa) == 3 and qa[0][1] == "تقام 7 مباريات في بطولتين يوم السبت 26 ديسمبر 2026."
   and "أول مباراة الأهلي والزمالك في الدوري المصري الساعة 20:00" in qa[1][1] and "الدوري المصري: أون سبورت" in qa[2][1])
ck("no time, no channel: one question only", len(DP.faq("x", 2, ["أ"], None, [])) == 1)
ck("today's questions say «اليوم»", DP.faq("الجمعة", 3, ["أ"], None, [], is_today=True)[0][0] == "كم مباراة تقام اليوم الجمعة؟")
ck("the title promises channels only when the page names them, and never for a past day",
   DP.texts("2026-12-27", "الأحد", "2026-12-25", 7, ["أ"], tv=True)[1] == "مواعيد مباريات الأحد والقنوات الناقلة"
   and DP.texts("2026-12-27", "الأحد", "2026-12-25", 7, ["أ"])[1] == "مواعيد مباريات الأحد"
   and DP.texts("2026-12-26", "السبت", "2026-12-25", 7, ["أ"], tv=True)[1] == "مباريات الغد السبت والقنوات الناقلة"
   and DP.texts("2026-12-24", "الخميس", "2026-12-25", 7, ["أ"], tv=True)[1] == "نتائج مباريات أمس الخميس"
   and DP.texts("2026-12-25", "الجمعة", "2026-12-25", 7, ["أ"], tv=True)[1].endswith(": المواعيد والقنوات الناقلة"))
tpl = io.open("site_src/templates/day.html", encoding="utf-8").read()
ck("the template shows both blocks and the FAQ markup", "dp-tv" in tpl and "{{ faq_ld }}" in tpl)

print("13. /assists/<slug>")
asst = [{"name": "لامين يامال", "team": "برشلونة", "value": 9}, {"name": "فينيسيوس", "team": "ريال مدريد", "value": 7},
        {"name": "بيدري", "team": "برشلونة", "value": 6}]
title, desc, ans, qa = ST.assists_texts("الدوري الإسباني", "2026-2027", asst)
ck("the title in the searcher's words", title == "ترتيب صناع الأهداف في الدوري الإسباني 2026-2027")
ck("the answer names the leader, his club and his count", "لامين يامال (برشلونة)" in ans and "9" in ans and ans.startswith("يتصدر"))
ck("two questions; the second names who follows", len(qa) == 2 and "فينيسيوس (ريال مدريد)" in qa[1][1])
tie = [dict(asst[0]), dict(asst[1], value=9)] + asst[2:]
ck("a shared lead says so", ST.assists_texts("الدوري", "2026", tie)[2].startswith("يتقاسم صدارة"))
ck("an empty chart: a title and nothing invented", ST.assists_texts("الدوري", "2026", [])[2:] == ("", []))
src = io.open("site_pages/leagues.py", encoding="utf-8").read()
ck("the page is written beside the scorers page, indexed from ASSISTS_MIN rows, and linked from it",
   'write(f"assists/{slug}.html"' in src and "len(asst) >= ASSISTS_MIN" in src and ST.ASSISTS_MIN == 5
   and 'href="/assists/{slug}.html"' in src)

print("15. «متى آخر مرة فاز X على Y؟»")
src = io.open("site_pages/h2h.py", encoding="utf-8").read()
ck("one question a side, from last_win, only when that side has won", 'f"متى آخر مرة فاز {x} على {y}؟"' in src and "H.last_win(games, x)" in src)

print(f"\n{len(fails)} FAILED" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
