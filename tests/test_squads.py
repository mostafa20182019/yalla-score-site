# -*- coding: utf-8 -*-
r"""The team card's squad and stadium (2026-12-03).

    python tests/test_squads.py      (from the repo root; the built-site part needs a build)

User: «انا عايز لما اضغط على فريق يجبلى الاسكواد بتاعه وملعبه والمباراة القادمة
ليه واخر مباراة لعبها». squad_feed.py asks the 365scores feed, data/squads.json
keeps the answer in the data store, site_lib/squads.py reads it, the card
(snippets/team_card_js.html) asks for /sq/<id>.json when it opens - from a
standings table and from the two sides of a match page's top row.

What can go wrong is identity and invention: a team found by name outside its
competition, a coach listed as a player, a stadium for a national team, a
capacity the feed has wrong. No network here.
"""
import datetime
import io
import json
import os
import re
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

import squad_feed as SF                         # noqa: E402
from site_lib import squads as SQ               # noqa: E402

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


SF.PAUSE = 0
NOW = datetime.datetime(2026, 12, 3, 12, 0, 0)

print("1. who is asked")
st = [{"competition": "Premier League", "table": [{"team": "Arsenal FC"}, {"team": "Fulham FC"}]},
      {"competition": "Africa Cup of Nations Qualification", "groups": [{"table": [{"team": "مصر"}]}]}]
ms = [{"competition": "Egypt Cup", "home": "طنطا", "away": "فاركو", "kickoff": "2026-12-04"},
      {"competition": "Premier League", "home": "Arsenal FC", "away": "Fulham FC", "kickoff": "2026-12-03"}]
w = SF.wanted(st, ms, NOW.date())
ck("table teams first, then the sides of the window's matches, each pair once",
   w == [("Premier League", "Arsenal FC"), ("Premier League", "Fulham FC"),
         ("Africa Cup of Nations Qualification", "مصر"), ("Egypt Cup", "طنطا"), ("Egypt Cup", "فاركو")], str(w))

print("2. the players")
squad = {"athletes": [
    {"name": "مهاجم", "jerseyNum": 9, "position": {"id": 4}, "age": 27, "id": 501, "imageVersion": 12, "nationalityId": 131},
    {"name": "حارس", "jerseyNum": 1, "position": {"id": 1}, "age": 31},
    {"name": "مدرب", "jerseyNum": -1, "position": None, "age": 55},
    {"name": "مدافع بلا رقم", "jerseyNum": -1, "position": {"id": 2}, "age": 0},
    {"name": "مدافع", "jerseyNum": 4, "position": {"id": 2}, "age": 24},
    {"name": "", "jerseyNum": 8, "position": {"id": 3}}]}
ps = SF.players(squad)
ck("goalkeepers first, each line by shirt number, a missing number last",
   [p[1] for p in ps] == ["حارس", "مدافع", "مدافع بلا رقم", "مهاجم"], str(ps))
ck("no line = not a player (the coach), no name = no row; a bad number or age is left empty, not shown as -1 or 0",
   not any(p[1] in ("مدرب", "") for p in ps) and ps[2] == [None, "مدافع بلا رقم", 2, None, None, None, None])
ck("a player carries his athlete id, image version and nationality id (the card's photo and flag)",
   ps[3] == [9, "مهاجم", 4, 27, 501, 12, 131])

print("3. the stadium: the latest home match in the club's own league")
games = [{"id": 1, "competitionId": 572, "homeCompetitor": {"id": 104}},
         {"id": 2, "competitionId": 7, "homeCompetitor": {"id": 114}},
         {"id": 3, "competitionId": 7, "homeCompetitor": {"id": 104}}]
ck("a league home match before a European one; an away match never", SF.home_game(games, 104, 7) == 3
   and SF.home_game(games, 104, None) == 1 and SF.home_game(games, 999, 7) is None)

print("4. a run")
calls = []


def fake(path):
    calls.append(path)
    if path.startswith("standings/"):
        if "competitions=7&" in path:
            return {"standings": [{"rows": [{"competitor": {"id": 104, "name": "أرسنال"}},
                                            {"competitor": {"id": 51, "name": "فولهام"}}]}]}
        if "competitions=649&" in path:
            return {"standings": [{"rows": [{"competitor": {"id": 7001, "name": "الأهلي"}}]}]}
        if "competitions=552&" in path:
            return {"standings": [{"rows": [{"competitor": {"id": 8001, "name": "الأهلي"}}]}]}
        if "competitions=588&" in path:
            return {"standings": [{"rows": [{"competitor": {"id": 5100, "name": "مصر"}}]}]}
        return {}
    if path.startswith("squads/"):
        ids = [int(x) for x in re.search(r"competitors=([\d,]+)", path).group(1).split(",")]
        return {"competitors": [{"id": i, "name": f"فريق {i}", "mainCompetitionId": 7} for i in ids],
                "countries": [{"id": 131, "name": "مصر"}, {"id": 54, "name": "دولي", "isNotReal": True}],
                "squads": [{"competitorId": i, "athletes": [{"name": f"لاعب {k}", "jerseyNum": k, "id": 1000 + k,
                                                              "imageVersion": 3, "nationalityId": 131 if k % 2 else 54,
                                                              "position": {"id": 1 + k % 4}, "age": 20 + k}
                                                             for k in range(1, 13)]} for i in ids]}
    if path.startswith("games/results/") and "competitors=" in path:
        cid = int(re.search(r"competitors=(\d+)", path).group(1))
        return {"games": [{"id": 900 + cid, "competitionId": 7, "homeCompetitor": {"id": cid}}]}
    if path.startswith("game/"):
        return {"game": {"venue": {"name": "ملعب التجربة", "capacity": 1000}}}
    return {"games": []}


CIDS = {"Premier League": 7, "Saudi Pro League": 649, "Egyptian Premier League": 552,
        "Africa Cup of Nations Qualification": 588}
AR = {"Arsenal FC": "أرسنال", "Fulham FC": "فولهام"}
pairs = [("Premier League", "Arsenal FC"), ("Premier League", "Fulham FC"), ("Saudi Pro League", "الأهلي"),
         ("Egyptian Premier League", "الأهلي"), ("Africa Cup of Nations Qualification", "مصر"),
         ("Premier League", "Wrexham AFC")]
held, changed = SF.run(pairs, {"ix": {}, "ix_at": {}, "teams": {}}, NOW, fake, CIDS, lambda t: AR.get(t, t), log=lambda s: None)
ix, teams = held["ix"], held["teams"]
ck("a football-data name finds the feed's club through the site's Arabic spelling", ix["Premier League"] == {"Arsenal FC": 104, "Fulham FC": 51})
ck("«الأهلي» is the Saudi club's id in the Saudi league and the Egyptian club's in the Egyptian one",
   ix["Saudi Pro League"]["الأهلي"] == 7001 and ix["Egyptian Premier League"]["الأهلي"] == 8001)
ck("a name the feed does not have gets no id - and nobody else's", "Wrexham AFC" not in ix["Premier League"])
ck("every found team has its players and a club has its stadium", changed and len(teams) == 5
   and all(len(t["p"]) == 12 for t in teams.values()) and teams["104"]["v"]["n"] == "ملعب التجربة")
ck("the countries the players carry are kept by name - a real country only, not the feed's «دولي»",
   held["countries"] == {"131": "مصر"} and all(t.get("f") == SF.FORMAT for t in teams.values()))
ck("a national team is given no stadium, and its home matches are never asked for",
   teams["5100"]["v"] is None and not any("competitors=5100&" in c and c.startswith("games/") for c in calls))
ck("the clubs are asked in one squads/ call, not one each", sum(1 for c in calls if c.startswith("squads/")) == 1)
n = len(calls)
held2, changed2 = SF.run(pairs, held, NOW + datetime.timedelta(hours=1), fake, CIDS, lambda t: AR.get(t, t), log=lambda s: None)
ck("an hour later nothing is asked again: the squads are a week fresh and the missing name waits a day",
   len(calls) == n and not changed2, f"{len(calls) - n} calls")
SF.run(pairs, held, NOW + datetime.timedelta(days=8), fake, CIDS, lambda t: AR.get(t, t), max_new=2, log=lambda s: None)
ck("after a week the squads are asked again, never more than the run's budget",
   sum(1 for t in held["teams"].values() if t["at"] > NOW.isoformat()) == 2)
old_shape = {"ix": {"Premier League": {"Arsenal FC": 104}}, "ix_at": {}, "countries": {},
             "teams": {"104": {"n": "أرسنال", "p": [[1, "حارس", 1, 30]] * 12, "v": {"n": "ملعب"}, "at": NOW.isoformat()}}}
SF.run([("Premier League", "Arsenal FC")], old_shape, NOW + datetime.timedelta(hours=1), fake, CIDS, lambda t: AR.get(t, t), log=lambda s: None)
ck("a fresh entry of the old shape (no photo, no nationality) is asked again at once",
   old_shape["teams"]["104"].get("f") == SF.FORMAT and len(old_shape["teams"]["104"]["p"][0]) == 7)

print("5. what the card is given")
tmp = tempfile.mkdtemp()
p = os.path.join(tmp, "squads.json")
held["teams"]["51"]["p"] = held["teams"]["51"]["p"][:5]
json.dump(held, io.open(p, "w", encoding="utf-8"), ensure_ascii=False)
SQ.load(p, force=True)
ck("a club: the stadium's name and the number of its squad file",
   SQ.card_fields("Premier League", "Arsenal FC") == {"st": "ملعب التجربة", "q": 104})
ck("five names are not a squad: the stadium only", SQ.card_fields("Premier League", "Fulham FC") == {"st": "ملعب التجربة"})
ck("a national team: the squad, no stadium", SQ.card_fields("Africa Cup of Nations Qualification", "مصر") == {"q": 5100})
ck("a name is looked up inside its competition only: nothing for the same name elsewhere, nothing for a stranger",
   SQ.card_fields("UEFA Champions League", "Arsenal FC") == {} and SQ.card_fields("Premier League", "Wrexham AFC") == {}
   and SQ.card_fields("Saudi Pro League", "الأهلي")["q"] == 7001)
n_files = SQ.write_files(tmp)
doc = json.load(io.open(os.path.join(tmp, "sq", "104.json"), encoding="utf-8"))
ck("one small file a team with a squad: the name, the players and their countries' names, and NO capacity (the feed says 1,000 for Anfield)",
   n_files == 4 and set(doc) == {"n", "p", "c"} and len(doc["p"]) == 12 and not os.path.exists(os.path.join(tmp, "sq", "51.json"))
   and "1000" not in json.dumps(SQ.card_fields("Premier League", "Arsenal FC")))
ck("the file names only the countries its own players carry, and a player whose country has no name keeps his row",
   doc["c"] == {"131": "مصر"} and any(p[6] == 54 for p in doc["p"]))
ck("a team of the old shape still gets its file: rows without a photo or a country",
   SQ.squad_doc({"n": "فريق", "p": [[1, "حارس", 1, 30]] * 12}, {"131": "مصر"}) == {"n": "فريق", "p": [[1, "حارس", 1, 30]] * 12})
SQ.load(force=True)

print("6. the wiring")
import data_store as DS                         # noqa: E402
yml = io.open(os.path.join(".github", "workflows", "publish.yml"), encoding="utf-8").read()
ck("squads.json is in the data store, and the script runs after the fetch and before the build and the save",
   "squads.json" in DS.STORE_FILES
   and yml.index("python fetch_data.py") < yml.index("python squad_feed.py") < yml.index("python build_site.py") < yml.index("python data_store.py push"))
js = io.open(os.path.join("site_src", "snippets", "team_card_js.html"), encoding="utf-8").read()
ck("the card asks for the squad file only when the row names one, and a file that does not come leaves no error line",
   "if(c.q) loadSquad(c.q)" in js and "'/sq/'+encodeURIComponent(q)+'.json'" in js and "box.innerHTML=''" in js)
ck("the card opens from a table's team name and from the two sides of a match page's top row",
   ".lt-tb,.mp-hero[data-tch] .team" in js)
ck("a player's row draws his photo and his country's flag from the squad file's numbers; a row without them still shows",
   "function face(p)" in js and "if(!p[4]) return '<span class=\"sq-ph\"></span>';" in js
   and "var nm=p[6]&&names&&names[p[6]]; if(!nm) return '';" in js and "Countries/Round/" in js and "Athletes/" in js)
ck("the photos are asked for lazily, send no referrer, and one that does not come leaves no broken image",
   js.count('loading="lazy"') >= 2 and js.count('referrerpolicy="no-referrer"') >= 2
   and "onerror=\"this.style.visibility=" in js and 'onerror="this.remove()"' in js)
ck("the next and the last match stay in the card, the stadium and the squad after them",
   js.index("'آخر نتيجة'") < js.index("'المباراة القادمة'") < js.index("'الملعب'") < js.index('class="tc-sq"'))

print("7. the built site")
if os.path.isdir(os.path.join("dist", "m")) and SQ.load()["teams"]:
    ids = {int(f[:-5]) for f in os.listdir(os.path.join("dist", "sq")) if f.endswith(".json")}
    named = set()
    for folder in ("standings", "m"):
        for f in sorted(os.listdir(os.path.join("dist", folder)))[:400]:
            h = io.open(os.path.join("dist", folder, f), encoding="utf-8").read()
            named |= {int(x) for x in re.findall(r"&quot;q&quot;:(\d+)", h)}
    ck(f"every squad file a page names exists ({len(named)} named)", named and named <= ids, str(sorted(named - ids)[:5]))
    hero = [f for f in sorted(os.listdir(os.path.join("dist", "m")))[:400]
            if 'class="mlist mp-hero" data-tch="' in io.open(os.path.join("dist", "m", f), encoding="utf-8").read()]
    ck("match pages carry the two sides' card data on their top row", len(hero) > 300, str(len(hero)))

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
