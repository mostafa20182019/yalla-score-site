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
ck("the render refuses a reel over 15 s", "assert secs <= (MAX_SECS_FULL if ctx.get(\"full\") else MAX_SECS)" in open(os.path.join(ROOT, "h2h_race_reel.py"), encoding="utf-8").read())

pool = {"1": {"home": "الأهلي", "away": "الهلال", "home_badge": "saudi/8946", "competition": "Saudi Pro League"},
        "2": {"home": "الأهلي", "away": "بيراميدز", "home_badge": "egypt/8200", "competition": "Egyptian Premier League"}}
ck("a shared Arabic name takes the crest from the pair's own league (the Saudi Al-Ahli's came out first)",
   HR.badge_of("الأهلي", pool, "Egyptian Premier League") == "egypt/8200")
ck("no league given: as before", HR.badge_of("الأهلي", pool) == "saudi/8946")
ck("never an all-time record: «آخر N مواجهة منذ»", "آخر {HR._meetings(ctx['n'])} منذ {since}" in open(os.path.join(ROOT, "h2h_race_reel.py"), encoding="utf-8").read())

import json  # noqa: E402
rec = RR.full_record("al-ahly-pyramids")
ck("the full record (2026-12-08): a hand-checked list with its sources", rec and len(rec["games"]) >= 25 and rec.get("sources") and rec.get("checked"))
fctx = {"pair": PAIR, "notes": {}, "all": [dict(x) for x in rec["games"]] * 2, "full": True}
fc, fgap = RR.plan(fctx)
ftotal = fc[-1]["t1"] + RR.HOLD + RR.OUTRO
ck("the full record may pass 15 s (the owner's word) but stays within its own cap", 15 < ftotal <= RR.MAX_SECS_FULL, str(ftotal))
from site_lib import h2h as H  # noqa: E402
hist = json.load(open(os.path.join(ROOT, "data", "h2h_history.json"), encoding="utf-8"))["pairs"].get("الأهلي|بيراميدز", {}).get("games") or []
fk = {(x["date"], x["home"], x["hg"], x["ag"]) for x in rec["games"]}
ck("every meeting the feed saved is in the hand list, same score", all((x["date"], x["home"], x["hg"], x["ag"]) in fk for x in hist))
src = open(os.path.join(ROOT, "h2h_race_reel.py"), encoding="utf-8").read()
ck("the full reel says how many and since when, never «كل»", "مواجهة رسمية منذ" in src and "كل المواجهات" not in src)
ck("a game played under the old name says so", "باسم {g['era']}" in src)
ck("the ending carries no lead sentence and no old-name line (the owner, 2026-12-08)", "متقدم بفارق" not in src and 'ctx.get("era_note")' not in src)

sys.exit(1 if bad else 0)
