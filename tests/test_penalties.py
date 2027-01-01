r"""Penalty shoot-outs on the site (2026-11-10).

    python tests/test_penalties.py

The user, on Wadi Degla 0-0 Kahraba Ismailia (Egypt Cup): «المباراة دى ظاهرة
انها تعادل مع انها مباراة كاس لازم حد يفوز ... عايز ضربات الجزاء تظهر وتظهر
لها نتيجة». 365scores sends each competitor's `penaltyScore`; football-data
sends score.penalties and folds them into fullTime. The row shows the kicks
under the score in the same «home - away» order; the match page's title,
description and FAQ name the shoot-out.
"""
import os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
import fetch_data as F                                     # noqa: E402
import results_archive as RA                               # noqa: E402
from site_lib.tables import match_row                      # noqa: E402

fails = []
def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)

# ---------------------------------------------------------------- 365scores
h, a = {"score": 0.0, "penaltyScore": 2.0}, {"score": 0.0, "penaltyScore": 3.0}
ck("1 365scores: the competitors' penaltyScore become home_pens / away_pens",
   F.s365_pens(h, a, "FINISHED") == {"home_pens": 2, "away_pens": 3})
ck("2 no shoot-out (missing or -1) and a live game: nothing",
   F.s365_pens({"score": 1}, {"score": 0}, "FINISHED") == {}
   and F.s365_pens({"penaltyScore": -1}, {"penaltyScore": -1}, "FINISHED") == {}
   and F.s365_pens(h, a, "LIVE") == {})

# ---- the game page's count, not the list's (2026-12-03: اليونان × الإكوادور تحت 17
# showed «ترجيح 2 - 2» for two days; the list's penaltyScore had stopped at 2-2)
def game(hs, as_, sh, sa, **kw):
    return {"homeCompetitor": {"score": float(hs)}, "awayCompetitor": {"score": float(as_)},
            "stages": [{"id": 9, "homeCompetitorScore": float(hs), "awayCompetitorScore": float(as_)},
                       {"id": 11, "homeCompetitorScore": float(sh), "awayCompetitorScore": float(sa), **kw}]}
ck("2a the «ركلات الترجيح» stage IS the kicks: 2-2 and 4-3 is a 4-3 shoot-out (2026-12-07, إسبانيا × الأرجنتين said 2-1)",
   F.pens_from_stages(game(2, 2, 4, 3)) == {"home_pens": 4, "away_pens": 3}
   and F.pens_from_stages(game(1, 1, 4, 3, homeCompetitorExtraScore=2.0, awayCompetitorExtraScore=2.0)) == {"home_pens": 4, "away_pens": 3})
ck("2a2 a score that carries the kicks is cleaned: 7-8 with 5-6 is 2-2, 3-2 with 3-2 is 0-0",
   F.regular_score(7, 8, 5, 6) == (2, 2) and F.regular_score(3.0, 2.0, 3, 2) == (0, 0))
ck("2a3 a level score is the score; a score the kicks do not explain is left alone",
   F.regular_score(2, 2, 4, 3) == (2, 2) and F.regular_score(0, 0, 2, 3) == (0, 0) and F.regular_score(3, 1, 4, 3) == (3, 1)
   and F.regular_score(None, 1, 4, 3) == (None, 1))
ck("2b a goalless tie: the stage is the kicks themselves (Wadi Degla 2-3)",
   F.pens_from_stages(game(0, 0, 2, 3)) == {"home_pens": 2, "away_pens": 3})
ck("2c a level or negative count is not a result; no stage, no game: nothing",
   F.pens_from_stages(game(1, 1, 3, 3)) == {} and F.pens_from_stages(game(2, 2, -1, 4)) == {}
   and F.pens_from_stages({"homeCompetitor": {"score": 1}, "awayCompetitor": {"score": 1}, "stages": []}) == {}
   and F.pens_from_stages(None) == {})
_calls = []
def _fake(path):
    _calls.append(path)
    return {"game": game(1, 1, 4, 3)}
_real, F._s365, F._PENS_DONE, _sleep, F.time.sleep = F._s365, _fake, {}, F.time.sleep, lambda s: None
lvl = ({"score": 1.0, "penaltyScore": 2.0}, {"score": 1.0, "penaltyScore": 2.0})
G = {"id": 77, "statusText": "بعد ركلات الترجيح"}
ck("2d a list row's level 2-2 is replaced by the game page's 4-3, and marked",
   F.s365_shootout(G, *lvl, "FINISHED") == {"home_pens": 4, "away_pens": 3, "pens_src": "kicks"})
ck("2e the game page is asked once a run for a game, and never for a match with no shoot-out or still in play",
   F.s365_shootout(G, *lvl, "FINISHED")["home_pens"] == 4 and len(_calls) == 1
   and F.s365_shootout({"id": 78, "statusText": "انتهت"}, {"score": 1.0}, {"score": 0.0}, "FINISHED") == {}
   and F.s365_shootout({"id": 79, "statusText": "ركلات الترجيح"}, *lvl, "LIVE") == {} and len(_calls) == 1)
def _boom(path):
    raise OSError("down")
F._s365 = _boom
ck("2f the game page down: the list's count if somebody won it, nothing if it is level - and it is asked again next run",
   F.s365_shootout({"id": 80, "statusText": "بعد ركلات الترجيح"}, h, a, "FINISHED") == {"home_pens": 2, "away_pens": 3}
   and F.s365_shootout({"id": 81, "statusText": "بعد ركلات الترجيح"}, *lvl, "FINISHED") == {}
   and 80 not in F._PENS_DONE and 81 not in F._PENS_DONE)
F._s365, F._PENS_DONE, F.time.sleep = _real, None, _sleep

# ---- 2026-12-07: a row counted by the old rule and gone from the list is read again
_old = [{"match_id": 5, "home_score": 1, "away_score": 1, "home_pens": 3, "away_pens": 2, "pens_src": "stages"},
        {"match_id": 6, "home_score": 0, "away_score": 0, "home_pens": 2, "away_pens": 3},
        {"match_id": 7, "home_score": 2, "away_score": 2, "home_pens": 4, "away_pens": 3, "pens_src": "kicks"}]
_asked = []
def _ask(path):
    _asked.append(path)
    return {"game": game(1, 1, 4, 3)}
ck("2g an archived row marked by the old rule takes the stage's own count; the others are not asked",
   F.reread_old_pens(_old, ask=_ask) == 1 and _old[0]["home_pens"] == 4 and _old[0]["away_pens"] == 3
   and _old[0]["pens_src"] == "kicks" and (_old[0]["home_score"], _old[0]["away_score"]) == (1, 1)
   and len(_asked) == 1 and _old[1]["home_pens"] == 2 and _old[2]["home_pens"] == 4)
_old[0]["pens_src"] = "stages"
ck("2h a game page that does not answer leaves the row for the next run",
   F.reread_old_pens(_old, ask=_boom) == 0 and _old[0]["pens_src"] == "stages")

# ---- 2027-01-01: the kicks themselves (المقاولون العرب × القناة: stage 6-4, kicks 5-3)
def kicks(g, home, away):
    ev = [{"stageId": 11, "competitorId": c, "gameTimeDisplay": str(n), "eventType": {"id": 1 if s else 6}}
          for c, side in ((1, home), (2, away)) for n, s in side]
    g["homeCompetitor"]["id"], g["awayCompetitor"]["id"] = 1, 2
    return dict(g, events=ev)
H5 = [(n, 1) for n in range(1, 6)]
A4 = [(1, 0), (2, 1), (3, 1), (4, 0), (4, 1)]          # round 4 taken again
ck("2i the kicks win over a stage that added the match's goals",
   F.pens_from_stages(kicks(game(1, 1, 6, 4), H5, A4)) == {"home_pens": 5, "away_pens": 3})
ck("2j a list with a round missing, or a shoot-out not over on it, is not counted: the stage stands",
   F.kicks_scored(kicks(game(1, 1, 4, 3), H5[1:], A4)) is None
   and F.kicks_scored(kicks(game(1, 1, 4, 3), H5[:3], A4[:3])) is None
   and F.pens_from_stages(kicks(game(1, 1, 4, 3), H5[1:], A4)) == {"home_pens": 4, "away_pens": 3})
ck("2k sudden death ends on a whole round only",
   F.kicks_scored(kicks(game(0, 0, 6, 5), H5 + [(6, 1)], H5 + [(6, 0)])) == (6, 5)
   and F.kicks_scored(kicks(game(0, 0, 6, 5), H5 + [(6, 1)], H5)) is None)
F._PENS_DONE = {5: {"home_pens": 5, "away_pens": 3, "pens_src": "kicks"}}
_un = [{"match_id": 5, "home_pens": 4, "away_pens": 2}, {"match_id": 9, "home_pens": 4, "away_pens": 2}]
ck("2l an unmarked archive row takes the count already read for the fixtures; one nobody read is left",
   F.reread_old_pens(_un, ask=_boom) == 1 and _un[0]["home_pens"] == 5 and _un[1] == {"match_id": 9, "home_pens": 4, "away_pens": 2})
F._PENS_DONE = None
_ar = {"5": {"home_pens": 2, "away_pens": 2, "frozen": True, "home_score": 1}, "6": {"home_pens": 4, "away_pens": 2}}
ck("2m the results archive's kicks are corrected, frozen or not, from a marked row only",
   RA.sync_pens(_ar, [_un[0], {"match_id": 6, "home_pens": 1, "away_pens": 0}]) == ["5"]
   and (_ar["5"]["home_pens"], _ar["5"]["away_pens"], _ar["5"]["home_score"]) == (5, 3, 1) and _ar["6"]["home_pens"] == 4)

# ---------------------------------------------------------------- football-data
pso = {"duration": "PENALTY_SHOOTOUT", "fullTime": {"home": 5, "away": 4},
       "regularTime": {"home": 1, "away": 1}, "extraTime": {"home": 0, "away": 0},
       "penalties": {"home": 4, "away": 3}}
ck("3 football-data: a shoot-out's score is regular + extra time, not fullTime (which adds the kicks)",
   F.fd_score(pso) == (1, 1, {"home_pens": 4, "away_pens": 3}), F.fd_score(pso))
ck("4 without regularTime the kicks are taken back out of fullTime",
   F.fd_score({k: v for k, v in pso.items() if k not in ("regularTime", "extraTime")}) == (1, 1, {"home_pens": 4, "away_pens": 3}))
ck("5 a normal match: fullTime, no pens", F.fd_score({"duration": "REGULAR", "fullTime": {"home": 2, "away": 1}}) == (2, 1, {}))

# ---------------------------------------------------------------- archive
row = {"match_id": 1, "competition": "Egypt Cup", "kickoff": "2026-11-09", "koff_time": "17:00",
       "home": "وادي دجلة", "away": "كهرباء الاسماعيلية", "home_score": 0, "away_score": 0,
       "round": None, "home_pens": 2, "away_pens": 3}
ck("6 the results archive keeps the kicks", RA._row(row).get("home_pens") == 2 and RA._row(row).get("away_pens") == 3)
ck("7 and a match without them keeps no empty pens keys",
   "home_pens" not in RA._row({k: v for k, v in row.items() if "pens" not in k}))

# ---------------------------------------------------------------- the row
html = match_row(dict(row, status="FINISHED"), show_time=True, show_comp=False)
ck("8 the row shows «ترجيح 2 - 3» under the score, home first like the score",
   '<span class="mpen" title="ركلات الترجيح">ترجيح <b>2 - 3</b></span>' in html
   and html.index('class="score"') < html.index('class="mpen"'), html[:400])
ck("9 no shoot-out, no line", "mpen" not in match_row(dict(row, status="FINISHED", home_pens=None, away_pens=None)))

# ---------------------------------------------------------------- page text
mp = open("site_pages/matches.py", encoding="utf-8").read()
ck("10 the match page title and description name the shoot-out",
   '{hs}-{as_}{_pens} — {comp}' in mp and 'بنتيجة {hs}-{as_}{_pen_win} يوم' in mp and "بركلات الترجيح" in mp)
rd = open("site_lib/reads.py", encoding="utf-8").read()
ck("11 the FAQ's «كم انتهت» answer names the winner on penalties", "بركلات الترجيح" in rd and "{_pen}." in rd)

print(f"\n{len(fails)} FAILED" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
