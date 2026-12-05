#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A PROBABLE eleven from the feed is never a line-up.

2026-12-05: «التشكيل الرسمي» of مولودية الجزائر × الزمالك went out with
ناصر منسي starting; he began on the bench (محمود بنتايك started). The feed
shows its own guess (lineups.isProbable, status «ليس مؤكد») before the clubs
announce, and every reader of the feed took eleven starters as official.
"""
import copy
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

import lineup_card as LC                 # noqa: E402

bad = []


def ck(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        bad.append(name)


def side(base, probable):
    mem = [{"id": base + i, "status": 1, "yardFormation": {"line": 1 + i % 4, "fieldSide": 1 + i % 3,
                                                           "fieldLine": 1 + i % 4}} for i in range(11)]
    lu = {"status": "ليس مؤكد" if probable else "مؤكد", "formation": "4-3-3",
          "hasFieldPositions": True, "members": mem}
    if probable:
        lu["isProbable"] = True
    return {"id": base, "name": f"T{base}", "lineups": lu}


def game(probable_home, probable_away):
    g = {"id": 1, "competitionId": 624, "startTime": "2026-12-05T21:00:00+02:00",
         "homeCompetitor": side(100, probable_home), "awayCompetitor": side(200, probable_away)}
    g["members"] = [{"id": i, "name": f"لاعب {i}", "jerseyNumber": i % 30 + 1}
                    for b in (100, 200) for i in range(b, b + 11)]
    return g


ok_names = LC.parse_names(game(False, False))
ck("1 two confirmed elevens are a line-up", bool(ok_names))
ck("2 a probable home eleven is not", LC.parse_names(game(True, False)) is None and LC.parse(game(True, False)) is None)
ck("3 a probable away eleven is not", LC.parse_names(game(False, True)) is None and LC.parse(game(False, True)) is None)
ck("4 two probable elevens are not", LC.parse_names(game(True, True)) is None and LC.parse(game(True, True)) is None)

src = open(os.path.join(ROOT, "fetch_data.py"), encoding="utf-8").read()
ck("5 the fetcher skips a probable side too", 'not isinstance(lu, dict) or lu.get("isProbable")' in src)
wsrc = open(os.path.join(ROOT, "worker.js"), encoding="utf-8").read()
ck("6 the live detail skips it", "|| lu.isProbable) continue;" in wsrc)

js = """
import { parseLineups } from './liveposts.js';
const g = JSON.parse(process.argv[2]);
console.log(parseLineups(g) ? 'yes' : 'no');
"""
import json                               # noqa: E402
p = os.path.join(ROOT, "_probable_test.mjs")
with open(p, "w", encoding="utf-8") as f:
    f.write(js)
try:
    def run(g):
        return subprocess.run(["node", p, json.dumps(g)], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    ck("7 the Worker posts a confirmed line-up", run(game(False, False)) == "yes")
    ck("8 the Worker never posts a probable one", run(game(True, False)) == "no" and run(game(False, True)) == "no")
finally:
    os.remove(p)

sys.exit(1 if bad else 0)
