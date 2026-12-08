#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The head-to-head RACE reel (2026-12-08, the owner: «عايز نبقى نعمل شبهه
ريلز»; first sample «الأهلي وبيراميدز»). Fixture data only."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

import h2h_race_reel as RR                       # noqa: E402
import h2h_reel as HR                            # noqa: E402

bad = []


def ck(name, ok, extra=""):
    print(("ok   " if ok else "FAIL ") + name + (f"  [{extra}]" if extra and not ok else ""))
    if not ok:
        bad.append(name)


PAIR = {"slug": "x-y", "a": "الأهلي", "b": "بيراميدز", "league": "Egyptian Premier League"}


def g(date, home, hg, ag, away):
    return {"date": date, "home": home, "away": away, "hg": hg, "ag": ag}


games = [g("2026-11-23", "الأهلي", 0, 2, "بيراميدز"), g("2025-01-26", "الأهلي", 2, 2, "بيراميدز"),
         g("2023-05-05", "بيراميدز", 0, 1, "الأهلي")]
ctx = {"pair": PAIR, "notes": {}, "all": games}
cards, gap = RR.plan(ctx)
ck("oldest first", [k["g"]["date"] for k in cards] == ["2023-05-05", "2025-01-26", "2026-11-23"])
ck("each meeting lands in its result's box: first side / draw / second side", [k["col"] for k in cards] == [0, 1, 2])
ck("the count is what has landed", RR.counts_at(cards, cards[1]["t1"]) == [1, 1, 0] and RR.counts_at(cards, 99) == [1, 1, 1])
ck("the crown: the side ahead, nobody on a level count", RR.leader([3, 1, 2]) == 0 and RR.leader([1, 5, 2]) == 2 and RR.leader([2, 0, 2]) is None)
many = {"pair": PAIR, "notes": {}, "all": games * 10}
c2, _ = RR.plan(many)
total = c2[-1]["t1"] + RR.HOLD + RR.OUTRO
ck("15 s or less however many meetings (user rule 2026-11-10)", total <= RR.MAX_SECS, str(total))
ck("the render refuses a reel over 15 s", "assert secs <= MAX_SECS" in open(os.path.join(ROOT, "h2h_race_reel.py"), encoding="utf-8").read())

pool = {"1": {"home": "الأهلي", "away": "الهلال", "home_badge": "saudi/8946", "competition": "Saudi Pro League"},
        "2": {"home": "الأهلي", "away": "بيراميدز", "home_badge": "egypt/8200", "competition": "Egyptian Premier League"}}
ck("a shared Arabic name takes the crest from the pair's own league (the Saudi Al-Ahli's came out first)",
   HR.badge_of("الأهلي", pool, "Egyptian Premier League") == "egypt/8200")
ck("no league given: as before", HR.badge_of("الأهلي", pool) == "saudi/8946")
ck("never an all-time record: «آخر N مواجهة منذ»", "آخر {HR._meetings(ctx['n'])} منذ {since}" in open(os.path.join(ROOT, "h2h_race_reel.py"), encoding="utf-8").read())

sys.exit(1 if bad else 0)
