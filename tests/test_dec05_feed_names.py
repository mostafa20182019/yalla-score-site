#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Al Hilal's side in the Sudanese league is shown as «الهلال (الرديف)».

2026-12-05 (the user's word). The rename happens where data is read
(config.FEED_NAMES), in that league only; the live scripts fold the shown
name back to the feed's so the row still follows the live match.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

from site_lib import config as C         # noqa: E402

bad = []


def ck(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        bad.append(name)


L, OLD, NEW = "Sudan Premier League", "الهلال السوداني", "الهلال (الرديف)"
rows = [{"competition": L, "home": "السهم الدامر", "away": OLD},
        {"competition": "CAF Champions League", "home": "المغرب الفاسي", "away": OLD},
        {"competition": L, "groups": [{"table": [{"team": OLD, "pos": 1}, {"team": "المريخ", "pos": 2}]}]},
        {"competition": L, "rounds": [{"matches": [{"competition": L, "home": OLD, "away": "المريخ"}]}]},
        {"competition": "CAF Champions League", "groups": [{"table": [{"team": OLD}]}]}]
C._feed_names(rows)
ck("1 a league match is renamed", rows[0]["away"] == NEW and rows[0]["home"] == "السهم الدامر")
ck("2 a Champions League match is not", rows[1]["away"] == OLD)
ck("3 the league table row is renamed, the others kept",
   rows[2]["groups"][0]["table"][0]["team"] == NEW and rows[2]["groups"][0]["table"][1]["team"] == "المريخ")
ck("4 a fixture inside the league's rounds is renamed", rows[3]["rounds"][0]["matches"][0]["home"] == NEW)
ck("5 the Champions League table is not", rows[4]["groups"][0]["table"][0]["team"] == OLD)

SN = os.path.join(ROOT, "site_src", "snippets")
for i, n in enumerate(("live_js.html", "live_fx_js.html", "live_table_js.html", "live_scorers_js.html")):
    with open(os.path.join(SN, n), encoding="utf-8") as f:
        ck(f"{6 + i} {n} folds the shown name to the feed's",
           ".replace('الهلال(الرديف)','الهلالالسوداني')" in f.read())

dist = os.path.join(ROOT, "dist", "standings", "sudan-league.html")
if os.path.exists(dist):
    with open(dist, encoding="utf-8") as f:
        h = f.read()
    ck("10 the built league table says the reserves", NEW in h and OLD not in h)

# 2026-12-12: Latin-only player names -> Arabic (config.PLAYER_NAMES)
from site_lib import config as _C
_o = _C._feed_names([{"competition": "FIFA U-17 World Cup", "scorers": [{"name": "Alan Alcaraz", "team": "x"}],
                      "goals": [{"player": "Zhao Songyuan", "assist": "Rodrigo Júnior"}]}])
ck("11 a listed Latin player name is shown in Arabic (name / player / assist)",
   _o[0]["scorers"][0]["name"] == "آلان ألكاراز" and _o[0]["goals"][0]["player"] == "تشاو سونغ يوان"
   and _o[0]["goals"][0]["assist"] == "رودريغو جونيور")
ck("12 every listed name is Arabic", all(not __import__("re").search("[A-Za-z]", v) for v in _C.PLAYER_NAMES.values()))
_sc = os.path.join("dist", "scorers", "u17-world-cup.html")
if os.path.exists(_sc):
    _t = __import__("re").sub(r"<script.*?</script>|<style.*?</style>", "", open(_sc, encoding="utf-8").read(), flags=__import__("re").S)
    _lat = [k for k in _C.PLAYER_NAMES if k in _t]
    ck("13 the U-17 World Cup scorers page has no listed name left in Latin " + str(_lat), not _lat)

sys.exit(1 if bad else 0)
