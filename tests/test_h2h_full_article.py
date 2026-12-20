# -*- coding: utf-8 -*-
r"""The head-to-head data article from a FULL record (2026-12-20).

    python tests/test_h2h_full_article.py      (from the repo root)

The owner: «نعتمد على مصادر برة ونجيب المواجهات كلها بين الفريقين ... أكتر من
زاوية فى نفس المقال», then, on the Ahly-Zamalek sample, «ابنِ عليه». What it
guards: the pack of a pair with a hand-checked record carries the angles and
the outside lists the record was put together from; every angle agrees with
the tally the /h2h page shows; the publish gate refuses a draft that leaves an
outside source out; and the pair still waits for its fixture (H2H_DAYS).
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

import article_put as AP           # noqa: E402
import data_brief as DB            # noqa: E402
from site_lib import h2h as H      # noqa: E402

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


# ---- 1) the pure helpers, on a made-up row (newest first)
def g(d, home, hg, ag, away, comp="الدوري"):
    return {"date": d, "home": home, "away": away, "hg": hg, "ag": ag, "comp": comp}


P = {"a": "أ", "b": "ب"}
GS = [g("2026-10-01", "أ", 2, 0, "ب"), g("2026-03-01", "ب", 1, 1, "أ", "السوبر"), g("2025-09-01", "أ", 3, 0, "ب"),
      g("2025-01-01", "ب", 2, 1, "أ"), g("2024-09-01", "أ", 0, 0, "ب"), g("2024-01-01", "أ", 4, 3, "ب")]
NOTES = {"2026-03-01": {"note": "ب بالترجيح", "winner": "ب"}, "2025-09-01": {"note": "قرار إداري", "played": False}}
run = H.longest_run(GS, lambda x: H.winner(x) != "ب")
ck("1 the longest unbeaten row is read oldest first and keeps its edges",
   [x["date"] for x in run] == ["2025-09-01", "2026-03-01", "2026-10-01"]
   and [x and x["date"] for x in H.run_edges(GS, run)] == ["2025-01-01", None])
ck("2 a win awarded by decision is not a win on the pitch; the last one on the pitch skips it",
   H.played_wins(GS, P, NOTES) == {"أ": 2, "ب": 1} and H.last_played_win(GS[1:], "أ", NOTES)["date"] == "2024-01-01")
ck("3 shoot-outs with the side that won the kicks; the game with most goals; a season runs July to June",
   [(x["date"], w) for x, w in H.shootouts(GS, NOTES)] == [("2026-03-01", "ب")]
   and H.most_goals(GS, NOTES)["date"] == "2024-01-01"
   and (H.season_of("2026-06-30"), H.season_of("2026-07-01")) == ("2025-2026", "2026-2027"))

# ---- 2) the real pack (the fixture rule lifted for the test only)
src = io.open("data_brief.py", encoding="utf-8").read()
ck("4 the pair still waits for its fixture: the full record changes the article, not its day",
   "if not near_fixture(nxt, REF_TODAY):" in src and DB.H2H_DAYS == 3)
keep = DB.near_fixture
DB.near_fixture = lambda *a, **k: {"kickoff": DB.REF_TODAY}
try:
    b = DB.h2h("al-ahly-zamalek")
    plain = DB.h2h("al-ahly-pyramids")
finally:
    DB.near_fixture = keep
A, Z = b["a"], b["b"]
an = b["angles"]
n = b["meetings_on_record"]
ck("5 a full record: angles, outside sources, the page's own count",
   b["full_record"] and n >= 81 and len(b["outside_sources"]) >= 4
   and all(s["url"].startswith("https://") and s["name"] for s in b["outside_sources"]))
bc = an["by_competition"]
ck("6 competition by competition adds up to the tally",
   sum(r["games"] for r in bc) == n and sum(r["wins"][A] for r in bc) == b["wins"][A]
   and sum(r["wins"][Z] for r in bc) == b["wins"][Z] and sum(r["draws"] for r in bc) == b["draws"]
   and all(r["games"] == r["wins"][A] + r["wins"][Z] + r["draws"] for r in bc))
ck("7 wins on the pitch = wins less the awarded results",
   sum(an["wins_on_the_pitch"].values()) == b["wins"][A] + b["wins"][Z] - b["awarded_results"]
   and not an["last_win_on_the_pitch"][Z]["note"])
ru = an["longest_runs"][A]["unbeaten"]
ck("8 the 21-game run: 2007-07-02 to 2015-07-21, a Zamalek win before it and one after it",
   (ru["games"], ru["from"], ru["to"], ru["wins"], ru["draws"]) == (21, "2007-07-02", "2015-07-21", 11, 10)
   and ru["game_before"]["away_goals"] > ru["game_before"]["home_goals"]
   and ru["game_that_ended_it"]["date"] == "2015-09-21", str(ru)[:200])
so = an["shootouts"]
ck("9 shoot-outs: the count is the list, each won by one of the two, every one a level score",
   so["count"] == len(so["games"]) == sum(so["won"].values()) >= 6
   and all(x["home_goals"] == x["away_goals"] and x["won_the_kicks"] in (A, Z) for x in so["games"]))
ck("10 the biggest win is 6-1 (2002-05-16); the game with most goals carries its sum",
   an["biggest_win"]["date"] == "2002-05-16"
   and an["most_goals_game"]["goals"] == an["most_goals_game"]["home_goals"] + an["most_goals_game"]["away_goals"] >= 8)
lt = an["last_ten"]
ss = an["seasons"]
ck("11 the last ten and the two seasons each add up; last season is the one before this",
   lt["games"] == 10 == sum(lt["wins"].values()) + lt["draws"]
   and all(v["meetings"] == len(v["games"]) == sum(v["wins"].values()) + v["draws"] for v in ss.values())
   and int(ss["this_season"]["season"][:4]) == int(ss["last_season"]["season"][:4]) + 1)
ck("12 every figure of the angles is in the numbers guard",
   not AP.data_problems({"title": "", "summary": "", "faq": [], "sources": [b["data_source"]] + b["outside_sources"],
                         "body": "<p>" + json.dumps(an, ensure_ascii=False) + "</p>"}, b),
   str(AP.data_problems({"title": "", "summary": "", "faq": [], "sources": [b["data_source"]] + b["outside_sources"],
                         "body": "<p>" + json.dumps(an, ensure_ascii=False) + "</p>"}, b))[:300])
ck("13 Ahly-Pyramids: 26 games with the 2018 cup quarter-final, and its own outside list (2026-12-20)",
   plain["full_record"] and "angles" in plain and plain["meetings_on_record"] >= 26
   and len(plain["outside_sources"]) >= 3)

# ---- 3) the gate
rec = {"title": f"{A} و{Z}", "summary": "", "body": "<p>نص</p>", "faq": [],
       "sources": [b["data_source"]] + b["outside_sources"]}
ck("14 the gate passes a draft that lists the data source and every outside source",
   AP.data_problems(rec, b) == [], str(AP.data_problems(rec, b)))
short = dict(rec, sources=[b["data_source"]] + b["outside_sources"][1:])
ck("15 ... and refuses one that leaves an outside source out, naming it",
   any(b["outside_sources"][0]["name"] in p for p in AP.data_problems(short, b)))
ck("16 a pack without outside sources asks for none (every other data kind is untouched)",
   AP.data_problems(dict(rec, sources=[plain["data_source"]]), dict(plain, outside_sources=[])) == [])
full = json.load(io.open("data/h2h_full.json", encoding="utf-8"))["pairs"]
ck("17 public sources are name + https url, no duplicate inside a pair",
   all(set(s) == {"name", "url"} and s["url"].startswith("https://") for v in full.values() for s in v.get("public_sources") or [])
   and all(len({s["url"] for s in v.get("public_sources") or []}) == len(v.get("public_sources") or []) for v in full.values()))
prompt = io.open(".github/prompts/daily-article.md", encoding="utf-8").read()
ck("18 the prompt tells the writer about the long piece and its sources",
   "`outside_sources`" in prompt and "wins_on_the_pitch" in prompt and "the gate refuses the draft without them" in prompt)

print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
