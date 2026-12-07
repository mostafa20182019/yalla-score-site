#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The team card opened from a MATCH shows that match's line-up.

2026-12-06 (the owner): «انا عايز يظهر بيانات خاصة للفريق ده خاصة بالمباراة
دي. احنا هنشيل المباراة القادمة ونشيل الاسكواد، نحط تشكيلة الفريق للماتش ده
ونسيب لينك الذهاب الى صفحة الفريق».
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

from site_lib import lineup_files as LU          # noqa: E402
from site_lib.matchdata import match_details_index  # noqa: E402

bad = []


def ck(name, ok, extra=""):
    print(("ok   " if ok else "FAIL ") + name + (f"  [{extra}]" if extra and not ok else ""))
    if not ok:
        bad.append(name)


def xi(tag, n=11):
    lines = [1, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4]
    return [{"name": f"{tag}{i}", "num": i + 1, "ln": lines[i], "sd": 100 - i, "aid": 500 + i, "iv": 3} for i in range(n)]


print("1. one side")
s = LU.side_doc({"formation": "4-3-3", "xi": xi("ل")})
ck("eleven rows: shirt, name, line, athlete, image version", s and len(s["xi"]) == 11 and s["xi"][0] == [1, "ل0", 1, 500, 3] and s["f"] == "4-3-3")
ck("the keeper first, then the lines in the feed's order", [r[2] for r in s["xi"]] == [1, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4]
   and [r[1] for r in s["xi"][1:5]] == ["ل4", "ل3", "ل2", "ل1"])
ck("fewer than eleven names is not a line-up", LU.side_doc({"xi": xi("ل", 10)}) is None and LU.side_doc({}) is None and LU.side_doc(None) is None)
five = [dict(p, ln=l, pos=q) for p, l, q in zip(xi("ل"), [1, 2, 2, 2, 2, 3, 3, 4, 4, 4, 5],
        ["حارس مرمى"] + ["الدفاع"] * 4 + ["الوسط"] * 5 + ["الهجوم"])]
s5 = LU.side_doc({"formation": "4-2-3-1", "xi": five})
ck("a 4-2-3-1 has five rows on the pitch: the group is the feed's word for the position (Osasuna's striker was lost)",
   s5 and [r[2] for r in s5["xi"]] == [1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4] and s5["xi"][-1][1] == "ل10")
nop = LU.side_doc({"xi": [dict(p, ln=l) for p, l in zip(xi("ل"), [1, 2, 2, 2, 2, 3, 3, 4, 4, 4, 5])]})
ck("no position word: his row decides (first = keeper, last = attack)", nop and [r[2] for r in nop["xi"]] == [1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4])
ck("eleven players with no keeper (or two) is not a line-up", LU.side_doc({"xi": [dict(p, pos="الدفاع") for p in xi("ل")]}) is None
   and LU.side_doc({"xi": [dict(p, pos="حارس مرمى") if i < 2 else p for i, p in enumerate(xi("ل"))]}) is None)
ck("a player with no line or no name is not counted", LU.side_doc({"xi": xi("ل")[:10] + [{"name": "x", "ln": 9}]}) is None
   and LU.side_doc({"xi": xi("ل")[:10] + [{"name": " ", "ln": 2}]}) is None)
odd = LU.side_doc({"formation": {"x": 1}, "xi": [dict(p, num="7", aid=None) for p in xi("ل")]})
ck("a shirt or an id that is not a number is left empty, never printed as it came", odd["f"] == "" and odd["xi"][0][0] is None and odd["xi"][0][3] == 0)

print("2. one match")
E = {"home": "الأهلي", "away": "الزمالك", "date": "2026-12-06", "lineups": {"h": {"formation": "4-3-3", "xi": xi("أ")}, "a": {"xi": xi("ز")}}}
idx = match_details_index([E])
m = {"match_id": 77, "home": "الأهلي", "away": "الزمالك", "kickoff": "2026-12-06", "status": "UPCOMING"}
d = LU.match_doc(idx, m)
ck("both sides, ours as home and away - whatever the match's status", d and d["h"]["xi"][0][1] == "أ0" and d["a"]["xi"][0][1] == "ز0")
d2 = LU.match_doc(idx, {**m, "home": "الزمالك", "away": "الأهلي"})
ck("an entry the feed holds the other way round is turned to OUR home and away", d2 and d2["h"]["xi"][0][1] == "ز0" and d2["a"]["xi"][0][1] == "أ0")
ck("another day is another match", LU.match_doc(idx, {**m, "kickoff": "2026-12-09"}) is None)
one = match_details_index([{**E, "lineups": {"h": {"xi": xi("أ")}, "a": {"xi": xi("ز", 9)}}}])
ck("one side announced: that side only", list(LU.match_doc(one, m)) == ["h"])
ck("no side announced: no file", LU.match_doc(match_details_index([{**E, "lineups": {}}]), m) is None)

print("3. the files")
import tempfile  # noqa: E402
tmp = tempfile.mkdtemp()
n = LU.write_files(tmp, [m, m, {**m, "match_id": "x"}, {**m, "match_id": 78, "kickoff": "2026-12-09"}], idx)
ck("one file a match that has a line-up, by the match's number", n == 1 and os.listdir(os.path.join(tmp, "lu")) == ["77.json"])
ck("the file is what the card reads", json.load(open(os.path.join(tmp, "lu", "77.json"), encoding="utf-8")) == d)
src = open(os.path.join(ROOT, "fetch_data.py"), encoding="utf-8").read()
ck("the feed's probable eleven still never reaches the details (so never a file)", "isProbable" in src)
build = open(os.path.join(ROOT, "build_site.py"), encoding="utf-8").read()
ck("the build writes them", "_LU.write_files(DIST, list(m_all.values()), md_idx, meet=" in build)

print("4. the card")
js = open(os.path.join(ROOT, "site_src", "snippets", "team_card_js.html"), encoding="utf-8").read()
code = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
ck("a card opened from a match row or a match page knows its match", code.count("mx=matchOf(btn,") == 2)
ck("no «المباراة القادمة» in a match's card", "if(c.nx&&!mx){" in code)
ck("no squad in a match's card: the line-up box instead", "if(mx)h+='<div class=\"tc-xi tc-sq\"></div>';" in code
   and "else if(c.q)h+='<div class=\"tc-sq\"></div>';" in code and "if(mx) loadXI(mx); else if(c.q) loadSquad(c.q);" in code)
ck("a match row never loads the squad", "c=file.t||{}; delete c.q;" in code)
ck("the club page link stays", "صفحة '+esc(name)+' ←" in code)
ck("the line-up is asked from the match's own file, by its number", "fetch('/lu/'+encodeURIComponent(mx.id)+'.json')" in code
   and r"/\/m\/(\d+)/.exec(" in code)
ck("the tapped side: away is the row's second team", "side:away?'a':'h'" in code and "btn.classList.contains('ta')" in code)
ck("no file and the match is on: the Worker's announced eleven for that game", "fetch('/live/ev/'+encodeURIComponent(g.id)+'.json" in code
   and "fromEv(norm(g.h)===nm?lu.h:lu.a)" in code)
ck("eleven or nothing, in both shapes", "if(ps.length!==11) return '';" in code and "if(!s||!s.xi||s.xi.length!==11) return null;" in code)
ck("nothing to show is said plainly, and differently before and after kick-off",
   "التشكيل غير متاح لهذه المباراة." in code and "لم يُعلن التشكيل بعد." in code)
ck("a slow reply never paints into another card", "function mine(){ return my===seq&&!pop.hidden; }" in code)
ck("a table's card is as it was (squad, next match)", "function loadSquad(q){" in code and "h+=line('المباراة القادمة'," in code)
ck("names are escaped", "esc(p[1])" in code and "esc(side.f)" in code)

dist = os.path.join(ROOT, "dist", "lu")
if os.path.isdir(dist):
    print("5. the built site")
    files = glob.glob(os.path.join(dist, "*.json"))
    ck("line-up files are there", len(files) > 0, str(len(files)))
    wrong = []
    for p in files:
        doc = json.load(open(p, encoding="utf-8"))
        if not (isinstance(doc.get("n", 1), int) and doc.get("n", 1) > 0):
            wrong.append(os.path.basename(p))
        for k, sd in doc.items():
            if k == "n":                  # the past meetings' count (2026-12-07)
                continue
            if k not in ("h", "a") or len(sd["xi"]) != 11 or sd["xi"][0][2] != 1 or any(not r[1] or r[2] not in (1, 2, 3, 4) for r in sd["xi"]):
                wrong.append(os.path.basename(p))
    ck("every file: h / a only, eleven players, the keeper first", not wrong, str(wrong[:3]))
    ck("each file has its match page", all(os.path.exists(os.path.join(ROOT, "dist", "m", os.path.basename(p).replace(".json", ".html"))) for p in files))

sys.exit(1 if bad else 0)
