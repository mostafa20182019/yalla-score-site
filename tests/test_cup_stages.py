# -*- coding: utf-8 -*-
"""The cup stage pages and the other four items of 2027-01-01.

    python tests/test_cup_stages.py     (from the repo root)
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from site_lib import cupstages as CS  # noqa: E402

bad = 0


def ck(name, ok, got=""):
    global bad
    bad += not ok
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f"  [{got}]"))


def M(i, h, a, hs=None, as_=None, day="2026-11-04", st=None, **k):
    return dict({"match_id": i, "home": h, "away": a, "home_score": hs, "away_score": as_, "kickoff": day,
                 "status": st or ("FINISHED" if hs is not None else "UPCOMING"), "koff_time": "17:00"}, **k)


E, S, R16 = "Egypt Cup", "Saudi King Cup", "دور الـ 16"
fx = {"rounds": [{"round": 3, "label": R16, "matches": [
    M(1, "زد", "سموحة", 1, 0), M(2, "القناة", "المقاولون العرب", 1, 1, home_pens=4, away_pens=6),
    M(3, "الأهلي", "بتروجت", day="2026-12-01", st="POSTPONED"), M(4, "الأهلي", "بتروجت", day="2027-01-01")]},
    {"round": 6, "label": "النهائي", "matches": [M(9, "أ", "ب")]}]}
got = CS.stages(E, fx)
ms = dict(got)[R16]
ck("1 the stage is found, the relisted postponed row is not in it", [k for k, _ in got] == [R16] and len(ms) == 3, got)
ck("2 its address", CS.stage_url(E, R16) == "/fixtures/egypt-cup/round-of-16.html")
ck("3 through: the winner, and the shoot-out's winner", CS.through(E, ms) == [("زد", False), ("المقاولون العرب", True)], CS.through(E, ms))
ck("4 a level tie with no shoot-out on record names nobody", CS.through(E, [M(1, "أ", "ب", 1, 1), M(2, "ج", "د", 2, 0)]) == [("ج", False)])
ck("5 two legs: one match decides nothing", CS.through(E, [M(1, "أ", "ب", 1, 0), M(2, "ب", "أ", 3, 0)]) == [])
ck("6 the Saudi side is named as such", CS.through(S, [M(1, "الأنوار", "الأهلي", 1, 2)]) == [("الأهلي السعودي", False)])
ck("7 the title follows the state", "المباريات المتبقية" in CS.title(E, R16, ms)
   and CS.title(E, R16, ms[:2]).endswith("والفرق المتأهلة") and CS.title(E, R16, ms[2:]).startswith("مواعيد"))
ck("8 the sentence counts", "لُعبت مباراتان" in CS.intro(E, R16, ms) and "المتبقي: مباراة واحدة" in CS.intro(E, R16, ms), CS.intro(E, R16, ms))
rows = [M(i, f"h{i}", f"a{i}", 1, 0, stage="ربع النهائي") for i in range(4)]
ck("9 a whole stage the feed dropped comes back from the results, a part of one does not",
   [k for k, _ in CS.stages(E, fx, rows)] == [R16, "ربع النهائي"] and [k for k, _ in CS.stages(E, fx, rows[:3])] == [R16])
ck("10 a league gets none", CS.stages("Premier League", fx) == [])
ck("11 every title fits", all(len(CS.title(c, k, m)) <= CS.TITLE_MAX for c in (E, S) for k in CS.STAGES for m in (ms, ms[:2], ms[2:])))


def rd(*p):
    return io.open(os.path.join(ROOT, *p), encoding="utf-8").read()


ck("12 built once, linked from the cup's page and the match page",
   rd("build_site.py").count("cup_stage_pages(fx_by_comp") == 1 and "_CS.hub_links(" in rd("site_pages", "leagues.py")
   and "_CS.stage_url(" in rd("site_pages", "matches.py"))
import facts_card  # noqa: E402
ck("13 the facts card draws four", facts_card.MAX_FACTS == 4)
ck("14 the year just ended stands until the new one has its matches",
   "_YN.year_numbers(_raw, _yr, _prev_s, _lg, srow) or _YN.year_numbers(_raw, _yr - 1" in rd("site_pages", "clubs.py"))
print(f"\n{bad} FAILED" if bad else "\nall ok")
sys.exit(1 if bad else 0)
