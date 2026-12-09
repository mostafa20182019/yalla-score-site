r"""«هدف عكسي» and «ض.ج» by a goal (the owner, 2026-12-09).

    python tests/test_goal_tags.py

«عايز لما يكون الهدف عكسى يتكتب جنبه او تحته هدف عكسى، ولما يكون من ضربة
جزاء يتكتب ضربة جزاء او ض.ج». The site already printed a tag beside a goal,
but every stored tag was empty: 365scores names the kind INSIDE eventType
(subTypeName «ركلة جزاء» id 3, «هدف ذاتي» id 2) and the fetch read the
event's own subTypeName. The stored goals get the tag from goal_tags.json.
"""
import os, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
import fetch_data as F                                      # noqa: E402
import goal_tags as GT                                      # noqa: E402
from site_lib.matchdata import scorers_line, tag_label      # noqa: E402

fails = []
def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)

# the feed's real shape (2026-12-09, Napoli - Club Brugge / Sevilla - Malaga)
ev = lambda pid, cid, t, sid, sname: {
    "competitorId": cid, "playerId": pid, "gameTime": t, "addedTime": 0,
    "eventType": {"id": 1, "name": "هدف", "subTypeId": sid, "subTypeName": sname}}
game = {"homeCompetitor": {"id": 1, "score": 2}, "awayCompetitor": {"id": 2, "score": 1},
        "members": [{"id": 10, "name": "دي بروين"}, {"id": 20, "name": "كيكي سالاس"},
                    {"id": 30, "name": "مهاجم"}],
        "events": [ev(10, 1, 81, 3, "ركلة جزاء"), ev(20, 2, 13, 2, "هدف ذاتي"),
                   ev(30, 1, 50, 1, "هدف ميداني")]}
rows, health = F._goal_rows(game, 1)
tag = {r["player"]: r["tag"] for r in rows}
ck("1 a penalty read from eventType is tagged «ج»", tag.get("دي بروين") == "ج", rows)
ck("2 «هدف ذاتي» is an own goal", tag.get("كيكي سالاس") == "عكسية", rows)
ck("3 a goal from open play carries no tag", tag.get("مهاجم") == "" and health == "ok", rows)

ck("4 the words a reader sees", tag_label("عكسية") == "هدف عكسي" and tag_label("ج") == "ض.ج"
   and tag_label("") == "" and tag_label("ركلة جزاء") == "ركلة جزاء")
ck("5 the result description says them",
   scorers_line([{"player": "دي بروين", "minute": "81", "tag": "ج"}]) == "سجّل الأهداف: دي بروين (81′ ض.ج).")

for f in ("site_src/snippets/live_js.html", "site_src/snippets/shot_js.html", "worker.js"):
    src = open(f, encoding="utf-8").read()
    ck(f"6 {f} knows both kinds", ("'هدف عكسي'" in src and "'ض.ج'" in src) if f.endswith(".html")
       else ("subTypeId" in src and "ذاتي" in src))

# the stored goals: only an empty tag is filled, by date|player|minute
tags = {GT.key_of("2026-12-08", "لوكا يوفيتش", "25"): "ج"}
ents = [{"kickoff": "2026-12-08", "goals": [{"player": "لوكا يوفيتش\t", "minute": "25", "tag": ""},
                                            {"player": "آخر", "minute": "40", "tag": ""}]},
        {"date": "2026-12-08", "goals": [{"player": "لوكا يوفيتش", "minute": "25", "tag": "عكسية"}]}]
n = GT.fill(ents, tags)
ck("7 the map fills an empty tag (a trailing tab in the name too) and nothing else",
   n == 1 and ents[0]["goals"][0]["tag"] == "ج" and ents[0]["goals"][1]["tag"] == ""
   and ents[1]["goals"][0]["tag"] == "عكسية", ents)
wf = open(".github/workflows/publish.yml", encoding="utf-8").read()
ck("8 the Publish run tags the stored goals after the archive, before the build",
   wf.index("python results_archive.py") < wf.index("python goal_tags.py") < wf.index("python build_site.py"))

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
