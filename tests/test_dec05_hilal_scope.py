#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Al Hilal (Sudan): the club's own lines are the FIRST team only.

2026-12-05: the feed names the side Al Hilal fields in the Sudanese league
«الهلال السوداني» with the first team's id, though it is the reserves (the
first team plays the CAF Champions League abroad). A form post mixed both.
The league must stay out of the club's scope, and no curated club may ever
be shown with two matches on one day.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

from site_lib import clubs as C          # noqa: E402
from site_lib import names as N          # noqa: E402

bad = []


def ck(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        bad.append(name)


L = "Sudan Premier League"
ck("1 the league is not in the club's scope", L not in C.SUDAN_SCOPE)
tp = next(t for t in C.TEAM_PAGES if t["slug"] == "al-hilal-sudan")
ck("2 nor in the club page's match tokens",
   all(L not in (sc or ()) for _, sc in tp["match_tokens"]))
ck("3 nor in the ticker",
   all(L not in (sc or ()) for t, sc in C.TICKER_TEAMS if t == "الهلال السوداني"))
ck("4 the Champions League still is", "CAF Champions League" in C.SUDAN_SCOPE)
ck("5 a league match is not the club's", not N._tp_in_comp(tp, L))
ck("6 a Champions League match is", N._tp_in_comp(tp, "CAF Champions League"))

sys.exit(1 if bad else 0)
