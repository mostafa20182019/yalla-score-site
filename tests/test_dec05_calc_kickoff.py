#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A match leaves the calculator the moment it kicks off.

2026-12-05 (the owner): بولونيا × روما was being played and still stood in
the calculator - a pick could be changed during the match. The build closed a
match only once the feed called it live AND a build ran. Now every match
carries its kick-off (seconds) and the page drops it on the reader's clock.
"""
import datetime
import os
import re
import sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

from site_lib import calc as K           # noqa: E402

bad = []


def ck(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        bad.append(name)


want = int(datetime.datetime(2026, 12, 5, 14, 30, tzinfo=ZoneInfo("Africa/Cairo")).timestamp())
ck("1 a Cairo day and hour give the kick-off second", K.kickoff_epoch("2026-12-05", "14:30") == want)
ck("2 summer time is Cairo's own",
   K.kickoff_epoch("2026-07-05", "21:00") == int(datetime.datetime(2026, 7, 5, 21, 0, tzinfo=ZoneInfo("Africa/Cairo")).timestamp()))
ck("3 no hour, no clock", K.kickoff_epoch("2026-12-05", None) is None and K.kickoff_epoch(None, "14:30") is None
   and K.kickoff_epoch("2026-12-05", "") is None)

teams = [f"T{i}" for i in range(20)]
ST = {"table": [{"team": t, "crest": "", "played": 1, "won": 0, "draw": 1, "lost": 0, "gf": 0, "ga": 0, "pts": 1}
                for t in teams]}
ms = [{"match_id": 100 + i, "home": teams[2 * i], "away": teams[2 * i + 1], "status": "UPCOMING",
       "kickoff": "2026-12-05", "koff_time": "14:30"} for i in range(8)]
ms.append({"match_id": 200, "home": teams[16], "away": teams[17], "status": "POSTPONED", "kickoff": "2026-12-05",
           "koff_time": "14:30"})
ms.append({"match_id": 201, "home": teams[18], "away": teams[19], "status": "UPCOMING", "kickoff": "2026-12-06"})
d = K.calc_data(ST, {"rounds": [{"round": 5, "matches": ms}]})
rows = {m[0]: m for r in d["rounds"] for m in r["m"]} if d else {}
ck("4 a match with an hour carries its kick-off", rows.get("100", [])[4:] == [want])
ck("5 a postponed match carries none (it has no real hour)", len(rows.get("200", [0] * 9)) == 4)
ck("6 a match with no hour carries none", len(rows.get("201", [0] * 9)) == 4)

js = open(os.path.join(ROOT, "site_src", "snippets", "calc_js.html"), encoding="utf-8").read()
ck("7 the page reads the kick-off on the reader's clock",
   "function started(m){ return !!m[4]&&m[4]*1000<=Date.now(); }" in js)
i_f, i_live = js.find("r.m=r.m.filter(function(m){ return !started(m); })"), js.find("var live={}")
ck("8 started matches leave BEFORE the picks are read (so the pick is kept as past)", 0 < i_f < i_live)
i_guard, i_set = js.find("if(started(m)){ location.reload(); return; }"), js.find("else picks[m[0]]=o[0];")
ck("9 a tap after the kick-off changes nothing", 0 < i_guard < i_set and i_set - i_guard < 200)

sys.exit(1 if bad else 0)
