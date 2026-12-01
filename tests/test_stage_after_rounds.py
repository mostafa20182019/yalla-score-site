# -*- coding: utf-8 -*-
r"""Groups first, then a knock-out: the rounds panel keeps both (2026-12-01).

    python tests/test_stage_after_rounds.py      (from the repo root)

كأس العالم تحت 17: its group games carry a round number, its knock-out games
only a stage. The day the round of 32 began no game in the feed had a round,
the competition left fixtures.json, /fixtures/u17-world-cup stopped being
built and a test that read that file stopped every deploy for eleven hours -
with Egypt playing that evening. fetch_data.round_key is the rule; no network
here.
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

import fetch_data as F                          # noqa: E402

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


U17, CUP, LEAGUE = 5582, 553, 552
ck("1 the U-17 World Cup is a groups-then-knock-out competition, and not a pure cup",
   U17 in F.STAGE_AFTER_ROUNDS and U17 not in F.STAGE_ROUNDS and CUP in F.STAGE_ROUNDS)
ck("2 a group game sits under its round number, unlabelled («الجولة 2»)",
   F.round_key({"round": 2, "stage_num": 1, "stage": ""}, U17) == (2, False))
ck("3 a knock-out game sits under its stage, after every group round, labelled",
   F.round_key({"round": None, "stage_num": 2, "stage": "دور الـ 32"}, U17) == (F.STAGE_BASE + 2, True)
   and F.STAGE_BASE + 2 > 3)
ck("4 the stages keep their order: the round of 32 before the round of 16",
   F.round_key({"round": None, "stage_num": 2}, U17)[0] < F.round_key({"round": None, "stage_num": 3}, U17)[0])
ck("5 a pure cup is what it was: its stage number, labelled",
   F.round_key({"round": None, "stage_num": 2, "stage": "دور الـ 32"}, CUP) == (2, True))
ck("6 a league is what it was: a game with no round is in no round, and no stage stands in",
   F.round_key({"round": 7}, LEAGUE) == (7, False) and F.round_key({"round": None, "stage_num": 2}, LEAGUE) == (None, False))
ck("7 a game with neither a round nor a stage is in no round", F.round_key({"round": None}, U17) == (None, False))

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
