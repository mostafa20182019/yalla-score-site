# -*- coding: utf-8 -*-
r"""The live table (2026-11-13, user: «خلى ارقام الجدول لحظية كمان»).

    python tests/test_live_table.py     (from the repo root)

While a competition's matches are on, its standings tables are recalculated as
if those matches ended now. The rule that matters most is the one a reader
cannot see: a match is never counted twice. Checked in the browser with a fake
reply (Trabzonspor 2-0 live went top on goal difference; the guard dropped the
match when the official table already counted it; the official table came
back when nothing was live); these checks keep the code saying so.
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
fails = []


def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)


import site_lib.tables as T                                  # noqa: E402

rows = [{"pos": 1, "team": "جلطة سراي", "played": 2, "won": 1, "draw": 1, "lost": 0, "gf": 3, "ga": 1, "gd": 2, "pts": 4}]
games = [{"match_id": 1, "home": "جلطة سراي", "away": "x", "kickoff": "2026-01-01", "home_score": 2, "away_score": 0},
         {"match_id": 2, "home": "y", "away": "جلطة سراي", "kickoff": "2026-01-08", "home_score": 1, "away_score": 1}]
out = T.standings_table("Turkish Super Lig", rows, embedded=True, games=games)
ck("1 each row says how many finished matches our data holds (the double-count guard)",
   'data-pc="2"' in out)
ck("2 without the season's matches the row says nothing (such a row is never recalculated)",
   "data-pc" not in T.standings_table("Turkish Super Lig", rows, embedded=True))
ck("3 a pre-season table and a last-season table never go live",
   " data-z" in T.standings_table("Turkish Super Lig", rows, embedded=True, zeroed=True)
   and " data-z" in T.standings_table("Turkish Super Lig", rows, embedded=True, past=True)
   and " data-z" not in out)

js = io.open("site_src/snippets/live_table_js.html", encoding="utf-8").read()
ck("4 it runs on the live reply's event, per table with a live id, never a data-z table",
   "document.addEventListener('lv:update',run);" in js and ".ltable[data-cid]" in js
   and "tbl.hasAttribute('data-z')" in js)
ck("5 only matches of the table's own competition, between two of its teams",
   "String(g.c)===String(cid)" in js and "if(!H||!A) return;" in js)
ck("6 a live match counts only while the official «لعب» equals our finished count",
   "if(g.live) return r.v[0]===r.pc;" in js)
ck("6b a row with no finished count is never recalculated (the source's table already counts the live match)",
   "if(r.pc===null) return false;" in js and "return !inPool" not in js)
ck("7 a just-ended match counts only while the official table has not counted it",
   "return inPool?r.v[0]<r.pc:r.v[0]===r.pc;" in js)
ck("8 both sides must pass, or the match is left out", ".every(function(q){" in js and "delete alt[H.name]; delete alt[A.name]; return;" in js)
ck("9 points: 3 a win, 1 a draw; played, W/D/L and goals both ways",
   "d[7]+=res===1?3:(res===2?1:0)" in js and "d[4]+=x[1];d[5]+=x[2];d[6]+=x[1]-x[2]" in js)
ck("10 order: points, difference, goals for, then the official order",
   "b.v[7]-a.v[7]||b.v[6]-a.v[6]||b.v[4]-a.v[4]||a.r.pos-b.r.pos" in js)
ck("11 the official table comes back when nothing is live", "if(!used.length&&!anyLive){ if(B.sig) restore(tbl,B); return; }" in js
   and "c.innerHTML=r.html[i]" in js)
ck("12 every calculation starts from the official numbers, never from the last live picture",
   "var d=add[r.name], v=((d&&alt[r.name])||r.v).slice();" in js and "if(tbl.__lt) return tbl.__lt;" in js)
ck("13 a changed row drops the match-list buttons (they list the official matches)",
   "if(x.d) r.cells[k+1].textContent=String(x.v[k]);" in js)
ck("14 the table says «مباشر» while it is live", "lt-lvb" in js and ">مباشر<" in js)
ck("14a a team on the pitch is marked even when its numbers cannot be recalculated",
   "if(g.live){ playing[H.name]=1; playing[A.name]=1; anyLive=true; }" in js
   and "B.rows.forEach(function(r){r.tr.classList.toggle('lt-lvr',!!playing[r.name]);});" in js)
ck("14b the label goes when the last live match ends (the numbers may still wait for the official table)",
   "if(!anyLive){ if(lb) lb.parentNode.removeChild(lb); }" in js and "anyLive=true; }" in js)
ck("14c an ended match of an earlier day is never «just ended» (it was counted twice: «لعب 7» of 6)",
   "if(!g.live&&g.d&&g.d<cut) return;" in js and "Date.now()-36*3600e3" in js)
ck("14d a row that does not add up is never recalculated (2026-12-25: a win counted twice, 25 points for 22)",
   "if(r.v[0]!==r.v[1]+r.v[2]+r.v[3]||r.v[7]>3*r.v[1]+r.v[2]) return false;" in js)
ck("14e a team gets one added match at most (a reply that lists the match twice)",
   "if(add[H.name]||add[A.name]) return;" in js)
sh = io.open("site_lib/shell.py", encoding="utf-8").read()
ck("15 it ships once, in app.js", "(REL_JS, LIVE_JS, SWIPE_JS, TEAM_CARD_JS, LIVE_TABLE_JS, LIVE_SCORERS_JS, LIVE_LEAGUE_JS" in sh)
lj = io.open("site_src/snippets/live_js.html", encoding="utf-8").read()
ck("16 LIVE_JS announces every reply", "new CustomEvent('lv:update')" in lj)

# 2026-12-28: the source counts a match in play - the row before it (tests/test_live_table_pre.mjs runs the script)
import fetch_data as F                                       # noqa: E402
old = [{"competition": "L", "table": [dict(team="A", played=10, won=6, draw=1, lost=3, gf=14, ga=9, gd=5, pts=19),
                                      dict(team="B", played=10, won=5, draw=3, lost=2, gf=12, ga=9, gd=3, pts=18)]}]
new = [{"competition": "L", "table": [dict(team="A", played=11, won=6, draw=2, lost=3, gf=14, ga=9, gd=5, pts=20),
                                      dict(team="B", played=10, won=5, draw=3, lost=2, gf=12, ga=9, gd=3, pts=18)]}]
F.keep_pre(new, old)
ck("17 «لعب» went up by one between two fetches: the row before is kept beside it; an unchanged row keeps nothing",
   new[0]["table"][0].get("pre") == [10, 6, 1, 3, 14, 9, 5, 19] and "pre" not in new[0]["table"][1])
nxt = [{"competition": "L", "table": [dict(team="A", played=11, won=7, draw=1, lost=3, gf=15, ga=9, gd=6, pts=22)]}]
F.keep_pre(nxt, new)
ck("18 it is carried while «لعب» stays the same (the score moves during the match)", nxt[0]["table"][0].get("pre") == [10, 6, 1, 3, 14, 9, 5, 19])
far = [{"competition": "L", "table": [dict(team="A", played=13, won=7, draw=1, lost=5, gf=15, ga=12, gd=3, pts=22)]}]
F.keep_pre(far, nxt)
ck("19 a jump of two, or a new team: nothing kept", "pre" not in far[0]["table"][0] and "pre" not in F.keep_pre([{"competition": "L", "table": [dict(team="Z", played=1)]}], nxt)[0]["table"][0])
prow = [dict(pos=1, team="جلطة سراي", played=3, won=1, draw=2, lost=0, gf=3, ga=1, gd=2, pts=5, pre=[2, 1, 1, 0, 3, 1, 2, 4])]
ck("20 the page gets the row before the match only while our data has NOT finished that match",
   'data-lb="2,1,1,0,3,1,2,4"' in T.standings_table("Turkish Super Lig", prow, embedded=True, games=games)
   and "data-lb" not in T.standings_table("Turkish Super Lig", prow, embedded=True, games=games + [
       {"match_id": 3, "home": "جلطة سراي", "away": "z", "kickoff": "2026-01-15", "home_score": 0, "away_score": 0}])
   and "data-lb" not in out)
ck("21 the live score is added to the row before the match, never to the one that counts it",
   "if(g.live&&q.lb&&q.pc!==null&&q.v[0]===q.pc+1&&q.lb[0]===q.pc)" in js)

print()
if fails:
    print(f"{len(fails)} FAILED: " + "; ".join(fails))
    sys.exit(1)
print("all good")
