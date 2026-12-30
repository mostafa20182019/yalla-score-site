# -*- coding: utf-8 -*-
r"""«تحدّى صاحبك» - /challenge (user, 2026-12-20).

    python tests/test_duel.py     (from the repo root)

The picks ride in the link and stay in the browser; the build only writes one
small file a day. These checks hold what keeps the game fair and the link
alive: the day's order never follows the live status, every match of the day
is in the file, a shoot-out is a draw, a postponed match counts for nobody,
and nothing from a link is ever written as HTML.
"""
import io
import json
import os
import re
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
fails = []


def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)


from site_lib import duel as DU                            # noqa: E402

DAY = "2026-12-20"


def m(i, home, away, t="20:00", comp="Premier League", st="UPCOMING", hs=None, aws=None, day=DAY):
    return {"match_id": i, "competition": comp, "home": home, "away": away, "kickoff": day, "koff_time": t,
            "status": st, "home_score": hs, "away_score": aws, "home_badge": "", "away_badge": ""}


ms = [m(1, "Brighton", "Everton", "16:00"), m(2, "الأهلي", "الزمالك", "21:00", comp="Egyptian Premier League"),
      m(3, "Arsenal", "Chelsea", "18:30", st="FINISHED", hs=2, aws=2), m(4, "Leeds", "Fulham", "17:00", st="POSTPONED"),
      m(5, "Wolves", "Burnley", "", st="UPCOMING"), m(6, "Spurs", "Villa", "19:00", st="LIVE", hs=1, aws=0),
      m(7, "Other", "Day", "19:00", day="2026-12-21")]
rows = DU.day_rows(ms, DAY)
by = {r["id"]: r for r in rows}
ck("1 every match of the day is in the file, and only that day's", set(by) == {"1", "2", "3", "4", "5", "6"})
ck("2 our clubs first", rows[0]["id"] == "2")
live = [dict(x, status="LIVE") if x["match_id"] == 1 else x for x in ms]
ck("3 the order never follows the live status (a link's list must not move during a match)",
   [r["id"] for r in DU.day_rows(live, DAY)] == [r["id"] for r in rows])
ck("4 offered: not the postponed match, not a match with no hour", "top" not in by["4"] and "top" not in by["5"]
   and by["4"]["s"] == "p" and by["5"]["k"] == 0 and all(by[i].get("top") for i in ("1", "2", "3", "6")))
ck("5 the score only when the match is over", by["3"]["s"] == "f" and (by["3"]["hs"], by["3"]["as"]) == (2, 2)
   and by["6"]["s"] == "l" and "hs" not in by["6"])
many = [m(100 + i, f"H{i}", f"A{i}", "20:00") for i in range(20)]
ck("6 at most TOP matches are offered, the rest stay in the file",
   sum(1 for r in DU.day_rows(many, DAY) if r.get("top")) == DU.TOP == 12 and len(DU.day_rows(many, DAY)) == 20)
# 2026-12-30 (the owner: «مباريات اليوم لبطولات انا هحددها فقط»): his eleven
mix = [m(200, "H", "A", comp=c) for c in DU.DUEL_COMPS] and [m(200 + i, f"H{i}", f"A{i}", comp=c) for i, c in enumerate(
    ("Premier League", "Egypt Cup", "Saudi King Cup", "UEFA Europa League", "Libyan Premier League", "CAF Confederation Cup",
     "AFC Champions League Elite", "Egyptian Second Division", "Turkish Super Lig"))]
mrows = {r["id"]: r for r in DU.day_rows(mix, DAY)}
ck("6b only his competitions are offered; the others stay in the file for a link made before",
   [i for i in sorted(mrows) if mrows[i].get("top")] == ["200", "201", "202", "205", "206", "208"] and len(mrows) == 9)
ck("6c the list is his eleven + the three he added", set(DU.DUEL_COMPS) == {
    "Egypt Cup", "Saudi King Cup", "AFC Champions League Elite",
    "Premier League", "Primera Division", "Bundesliga", "Serie A", "Ligue 1", "Egyptian Premier League", "Saudi Pro League",
    "Turkish Super Lig", "UEFA Champions League", "CAF Champions League", "CAF Confederation Cup"})
ck("6d a curated club in a competition outside his list (الأهلي in the League Cup) is not offered",
   "top" not in DU.day_rows([m(300, "الأهلي", "الزمالك", comp="Egyptian League Cup")], DAY)[0])
import datetime                                            # noqa: E402
ck("7 the kick-off is Cairo's hour (21:00 = 19:00 UTC in winter)", datetime.datetime.fromtimestamp(by["2"]["k"], datetime.timezone.utc).strftime("%Y-%m-%d %H:%M") == "2026-12-20 19:00")
ck("8 the day files: BACK days behind, today, AHEAD after", DU.days(DAY) == [
    "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21"])

# the rule, in one place
done = [dict(r) for r in rows]
for r in done:
    if r["id"] == "1":
        r.update(s="f", hs=0, **{"as": 1})
    if r["id"] == "2":
        r.update(s="f", hs=1, **{"as": 1})          # settled on penalties later: still a draw
A = {"1": "a", "2": "h", "3": "d", "4": "h", "6": "h", "999": "h"}
B = {"1": "h", "2": "d", "3": "d"}
ck("9 a point a right outcome; the postponed and the unknown match count for nobody; a live one waits",
   DU.score(done, A, B) == (2, 2, 3, 4), str(DU.score(done, A, B)))
ck("10 a draw is a draw (the playing-time score)", DU.outcome(1, 1) == "d" and DU.outcome(2, 0) == "h" and DU.outcome(0, 3) == "a")
ck("11 no answer for a match = no point", DU.score(done, A, {})[1] == 0)

# the page
tpl = io.open("site_src/templates/duel.html", encoding="utf-8").read()
js = io.open("site_src/snippets/duel_js.html", encoding="utf-8").read()
ck("12 the page says how the challenge is counted", "ركلات الترجيح تُحسب تعادلًا" in tpl and "المؤجلة لا تُحسب" in tpl
   and "لا تُرسل إلى الموقع" in tpl)
ck("13 nothing from a link or the feed is parsed as HTML", "innerHTML" not in js and "insertAdjacentHTML" not in js
   and "document.write" not in js and "eval(" not in js)
ck("14 a link's picks: digits + h/d/a only, capped", r"/^(\d{1,12})([hda])$/" in js and "MAXP=12" in js)
ck("15 the picks never leave the browser: the only requests are the day file and the click counter",
   set(re.findall(r"fetch\('([^']+)'", js)) == {"/challenge/", "/e/"} and "XMLHttpRequest" not in js)
ck("16 a pick is closed at kick-off, on the reader's clock", "m.k*1000>Date.now()" in js and "if(!isOpen(m)) return;" in js)
ck("17 the friend answers before he sees the maker's picks", js.index("function join(") < js.index("function both(")
   and "توقّع أنت أولًا" in js)
ck("18 the score between two names: two elements, never one text run", "mk('span','',String(m.hs))" in js and "mk('i','','-')" in js)
p = os.path.join(tempfile.gettempdir(), "duel_check.js")
io.open(p, "w", encoding="utf-8").write(re.search(r"<script>(.*)</script>", js, re.S).group(1))
try:
    r = subprocess.run(["node", "--check", p], capture_output=True, text=True)
    ck("19 the script parses", r.returncode == 0, r.stderr[:200])
except OSError:
    print("  skip 19 (no node here)")
wk = io.open("worker.js", encoding="utf-8").read()
ck("20 the four counters are on the Worker's list",
   all(f'"{n}"' in wk for n in ("duel_make", "duel_share", "duel_join", "duel_done"))
   and set(re.findall(r"hit\('(duel_[a-z]+)'\)", js)) | {"duel_share"} == {"duel_make", "duel_share", "duel_join", "duel_done"})
bs = io.open("build_site.py", encoding="utf-8").read()
import site_lib.shell as SH                                # noqa: E402
ck("21 the build writes it and the footer links it", "duel_page(matches)" in bs and '<a href="/challenge.html">تحدّى صاحبك</a>' in SH.foot())
if os.path.exists("dist/challenge.html"):
    pg = io.open("dist/challenge.html", encoding="utf-8").read()
    files = sorted(os.listdir("dist/challenge"))
    doc = json.load(io.open(os.path.join("dist", "challenge", files[-2]), encoding="utf-8"))
    ck("22 built: the page is not indexed, the day files are there and small",
       '<meta name="robots" content="noindex">' in pg and len(files) == DU.BACK + DU.AHEAD + 1
       and doc["d"] == files[-2][:10] and all(os.path.getsize(os.path.join("dist", "challenge", f)) < 60000 for f in files))
    ck("23 built: the page names today and tomorrow only", re.search(r'data-days="(\d{4}-\d\d-\d\d),(\d{4}-\d\d-\d\d)"', pg) is not None)

print("\n" + (f"{len(fails)} FAILED" if fails else "ALL OK"))
sys.exit(1 if fails else 0)
