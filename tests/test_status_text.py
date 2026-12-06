# -*- coding: utf-8 -*-
r"""A status where the scorer's name goes is not a scorer (2026-12-06).

    python tests/test_status_text.py      (from the repo root)

طرابزون سبور 90+1: the goal card named «الهدف الغي» as the scorer; a minute
later the feed named بول أوناتشو and the 3-0 stood. fetch_data._goal_rows
(the site) and worker.js gameDetail (the live layer) both drop such an event,
and fb_post / liveposts.js refuse to post it. Whole words only: «الغامدي» is
a name.
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

import fetch_data as F      # noqa: E402

fails = 0


def ck(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


ck("1 the feed's labels are statuses",
   all(F.is_status_text(s) for s in ["الهدف الغي", "هدف ملغي", "إلغاء الهدف", "مراجعة الفيديو", "VAR", " الهدف ألغي "]))
ck("2 real names are not - «الغامدي» holds «الغ» but is a name",
   not any(F.is_status_text(s) for s in ["الغامدي", "سالم الدوسري", "بول أوناتشو", "محمد صلاح", "", None]))
game = {"homeCompetitor": {"id": 1, "score": 3}, "awayCompetitor": {"id": 2, "score": 0},
        "members": [{"id": 11, "name": "محمد صلاح"}, {"id": 12, "name": "علي هابيسو أوغلو"}, {"id": 13, "name": "الهدف الغي"}],
        "events": [{"eventType": {"name": "هدف"}, "competitorId": 1, "playerId": 11, "gameTime": 10},
                   {"eventType": {"name": "هدف"}, "competitorId": 1, "playerId": 12, "gameTime": 24},
                   {"eventType": {"name": "هدف"}, "competitorId": 1, "playerId": 13, "gameTime": 90, "addedTime": 1}]}
rows = F._goal_rows(game, 1)
goals = rows[0] if isinstance(rows, tuple) else rows
ck("3 the site's reader leaves the «الهدف الغي» event out (the list then waits for a real name)",
   not any("الغي" in str(g) for g in (goals or [])), )
js = open("worker.js", encoding="utf-8").read() + open("liveposts.js", encoding="utf-8").read()
py_re = F._STATUS_TEXT.pattern
ck("4 the Worker uses the same words, and checks the name and the subtype",
   "isStatusText(player) || isStatusText(ev.subTypeName)" in js and "isStatusText(ev.p)" in js
   and "ملغ[يى]|ملغاة?|ألغي|أُلغي|الغي|إلغاء|الغاء|يلغى|مراجعة" in js and "ملغ[يى]|ملغاة?|ألغي|أُلغي|الغي|إلغاء|الغاء|يلغى|مراجعة" in py_re)
fb = open("fb_post.py", encoding="utf-8").read()
ck("5 the runner refuses such a «scorer» too", "_FD.is_status_text(ev.get(\"p\"))" in fb)

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
