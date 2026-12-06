# -*- coding: utf-8 -*-
r"""site_lib/game_page.py: a live-feed game -> the site's /m/ page.

    python tests/test_game_page.py      (from the repo root)

What it guards (2026-12-06): the Tottenham x Arsenal push opened a 404 - the
push, the goal / whistle captions and the line-up caption linked /m/<365 id>,
while the European leagues' pages are built under football-data's id. A game
pairs with its row by both Arabic names (either order) and the day; a game
the data cannot place keeps its own id (Arab-league archive pages use it).
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

from site_lib import game_page as GP      # noqa: E402

fails = 0


def ck(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


ROWS = [
    {"match_id": 560672, "competition": "Premier League", "home": "Tottenham Hotspur FC",
     "away": "Arsenal FC", "kickoff": "2026-12-06"},
    {"match_id": 4804736, "competition": "Egyptian Premier League", "home": "الأهلي",
     "away": "بيراميدز", "kickoff": "2026-11-23"},
    {"match_id": 560999, "competition": "Premier League", "home": "Arsenal FC",
     "away": "Tottenham Hotspur FC", "kickoff": "2027-04-10"},
]
TOT = {"id": 4741962, "h": "توتنهام هوتسبر", "a": "أرسنال", "hs": 0, "as": 0, "c": 7, "d": "2026-12-06"}

ck("1 a Premier League game -> football-data's page, not the 365 id",
   GP.page_url(TOT, ROWS) == "https://elgoon.com/m/560672")
ck("2 home/away reversed in the feed still pairs (same day)",
   GP.page_id(dict(TOT, h=TOT["a"], a=TOT["h"]), ROWS) == "560672")
ck("3 the same pair on another day is not this game",
   GP.page_id(dict(TOT, d="2026-12-20"), ROWS) is None)
ck("4 an Arab-league game whose id IS the page keeps it",
   GP.page_url({"id": 4804736, "h": "الأهلي", "a": "بيراميدز", "d": "2026-11-23"}, ROWS)
   == "https://elgoon.com/m/4804736")
ck("5 a game the data cannot place keeps its own id (never a dead home link)",
   GP.page_url({"id": 123, "h": "س", "a": "ص", "d": "2026-12-06"}, ROWS) == "https://elgoon.com/m/123")
ck("6 no day (line-up caption) + two meetings in the data = no guess",
   GP.page_id({"id": 1, "h": "توتنهام هوتسبر", "a": "أرسنال"}, ROWS) is None)

import fb_post as FB                       # noqa: E402
import push_team as PT                     # noqa: E402
_orig = GP.load
GP.load = lambda name: ROWS
try:
    ck("7 goal caption links the real page", "elgoon.com/m/560672" in FB.goal_caption(TOT, {"p": "ساكا", "m": "12"}))
    ck("8 full-time caption links the real page", "elgoon.com/m/560672" in FB.whistle_caption("ft", TOT, []))
    ck("9 the push opens the real page", json.loads(PT.whistle_payload("ko", TOT, []))["url"].endswith("/m/560672")
       and json.loads(PT.goal_payload(TOT, {}))["url"].endswith("/m/560672"))
    _xi = {"gid": 4741962, "d": "2026-12-06", "comp": "",
           "home": {"name": "توتنهام هوتسبر", "players": []}, "away": {"name": "أرسنال", "players": []}}
    ck("10 line-up caption links the real page", "elgoon.com/m/560672" in FB.xi_caption(_xi, names=False))
finally:
    GP.load = _orig

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
