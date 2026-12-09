# -*- coding: utf-8 -*-
"""The night's results card / reel / caption: matches side by side by
competition, not by kick-off (user 2026-12-09: «رتب المباريات بالبطولة وليس
بالتوقيت»). The pick (curated clubs first) still decides which matches go out."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import fb_post as P

fails = 0


def ck(name, ok, info=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  -> {info}"))
    fails += 0 if ok else 1


def m(i, comp, t):
    return {"match_id": i, "competition": comp, "koff_time": t}


pick = [m(1, "LaLiga", "22:00"), m(2, "Premier League", "17:00"), m(3, "LaLiga", "15:00"),
        m(4, "Serie A", "19:00"), m(5, "Premier League", "20:00")]
out = P.by_competition(pick)
ids = [x["match_id"] for x in out]
ck("1 a competition's matches stand together", ids == [1, 3, 2, 5, 4], ids)
ck("2 the first competition of the pick leads", out[0]["competition"] == "LaLiga", out[0])
ck("3 nothing lost, nothing added", sorted(ids) == [1, 2, 3, 4, 5], ids)
comps = [x["competition"] for x in out]
ck("4 no competition comes back after another", all(comps.index(c) == i or comps[i - 1] == c for i, c in enumerate(comps)), comps)

# the real pick goes through it (both branches end in by_competition)
src = open(os.path.join(HERE, "fb_post.py"), encoding="utf-8").read()
body = src.split("def daycard_matches", 1)[1].split("\ndef ", 1)[0]
ck("5 both returns of daycard_matches group by competition", body.count("return by_competition(") == 2, body.count("return by_competition("))

dc = open(os.path.join(HERE, "day_card.py"), encoding="utf-8").read()
ck("6 the ungrouped card keeps the given order (no hero jump to the top)", "groups = [(None, rows)]" in dc)

print(f"\n{fails} FAILED" if fails else "\nALL PASSED")
sys.exit(1 if fails else 0)
