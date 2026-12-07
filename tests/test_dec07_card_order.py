#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A match's team card, in the owner's order.

2026-12-07 (the owner): «فى الصف بتاع المباراة لما بضغط على فريق انا عايز
يجبلى فى البوب اب اول حاجة التشكيل والبدلاء، تانى حاجة اخر مباراة للفريق،
تالت حاجة لينك صفحة الفريق، رابع حاجة لينك لأخر مثلا 5 مباريات تقابل فيها
الفريقين او 6 او 7 العدد مش ثابت يعنى».
"""
import glob
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

from site_lib import lineup_files as LU          # noqa: E402
from site_lib import tables as T                 # noqa: E402
from site_lib.matchdata import match_details_index  # noqa: E402

bad = []


def ck(name, ok, extra=""):
    print(("ok   " if ok else "FAIL ") + name + (f"  [{extra}]" if extra and not ok else ""))
    if not ok:
        bad.append(name)


def xi(tag):
    lines = [1, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4]
    return [{"name": f"{tag}{i}", "num": i + 1, "ln": lines[i], "sd": 100 - i, "aid": 500 + i, "iv": 3} for i in range(11)]


print("1. the bench")
bench = [{"name": "بديل مهاجم", "num": 19, "pos": "الهجوم", "aid": 9, "iv": 2},
         {"name": "بديل حارس", "num": 16, "pos": "حارس مرمى", "aid": 8, "iv": 1},
         {"name": "ل3", "num": 4, "pos": "الدفاع"},            # already in the eleven
         {"name": "بديل مهاجم", "num": 19, "pos": "الهجوم"},     # written twice
         {"name": " ", "num": 5}, "x",
         {"name": "بلا مركز", "num": "7", "aid": None}]
s = LU.side_doc({"formation": "4-3-3", "xi": xi("ل"), "bench": bench})
ck("the substitutes ride with the eleven, the keeper first, then the feed's order",
   s and s.get("b") == [[16, "بديل حارس", 1, 8, 1], [19, "بديل مهاجم", 4, 9, 2], [None, "بلا مركز", 0, 0, 0]], str(s and s.get("b")))
ck("a starter, a repeated name, an empty name are not on the bench", s and len(s["b"]) == 3)
ck("no bench from the feed = the eleven alone, no empty list", "b" not in LU.side_doc({"xi": xi("ل")}))
ck("a bench without an eleven is nothing", LU.side_doc({"xi": xi("ل")[:9], "bench": bench}) is None)
src = open(os.path.join(ROOT, "fetch_data.py"), encoding="utf-8").read()
ck("the fetch keeps the members the feed marks as substitutes, and only with an eleven",
   'mm.get("status") != 2' in src and 'lineups[side]["bench"] = bench' in src)
wk = open(os.path.join(ROOT, "worker.js"), encoding="utf-8").read()
ck("the live reply carries them too, never for a probable eleven",
   "if (mm.status !== 2) continue;" in wk and "if (b.length) lineups[k].b = b;" in wk
   and wk.index("lu.isProbable") < wk.index("if (mm.status !== 2) continue;"))

print("2. the meetings' count")
E = {"home": "الأهلي", "away": "الزمالك", "date": "2026-12-06", "lineups": {"h": {"xi": xi("أ"), "bench": bench[:2]}, "a": {"xi": xi("ز")}}}
idx = match_details_index([E])
m = {"match_id": 77, "home": "الأهلي", "away": "الزمالك", "kickoff": "2026-12-06", "status": "UPCOMING"}
d = LU.match_doc(idx, m, lambda _m: 6)
ck("the file says how many meetings the page lists - whatever the number", d and d["n"] == 6 and len(d["h"]["b"]) == 2 and "b" not in d["a"])
ck("no meetings: no count", "n" not in LU.match_doc(idx, m, lambda _m: 0) and "n" not in LU.match_doc(idx, m))
other = {**m, "match_id": 78, "kickoff": "2026-12-20"}
ck("meetings and no line-up yet: a file with the count alone", LU.match_doc(idx, other, lambda _m: 5) == {"n": 5})
ck("neither: no file", LU.match_doc(idx, other, lambda _m: 0) is None)
tmp = tempfile.mkdtemp()
n = LU.write_files(tmp, [m, other, {**m, "match_id": 79, "kickoff": "2026-12-25"}], idx, meet=lambda x: 5 if x["match_id"] == 78 else 0)
ck("written for both kinds", n == 2 and sorted(os.listdir(os.path.join(tmp, "lu"))) == ["77.json", "78.json"])
build = open(os.path.join(ROOT, "build_site.py"), encoding="utf-8").read()
ck("the count is the match page's own list", "meet=lambda m: len(_PF.meet_rows(m))" in build)
pf = open(os.path.join(ROOT, "site_lib", "prefacts.py"), encoding="utf-8").read()
ck("the page's section is where the link lands", 'id="mp-meet"' in pf and "gs = meet_rows(m)" in pf)

print("3. the last match and the one before it")
fx = {"دوري": {"rounds": [{"matches": [
    {"match_id": 1, "home": "الأهلي", "away": "سموحة", "home_score": 2, "away_score": 0, "status": "FINISHED", "kickoff": "2026-11-20"},
    {"match_id": 2, "home": "المصري", "away": "الأهلي", "home_score": 1, "away_score": 1, "status": "FINISHED", "kickoff": "2026-11-27"},
    {"match_id": 3, "home": "الأهلي", "away": "الزمالك", "home_score": 0, "away_score": 1, "status": "FINISHED", "kickoff": "2026-12-04"},
    {"match_id": 4, "home": "الزمالك", "away": "سموحة", "home_score": None, "away_score": None, "status": "UPCOMING", "kickoff": "2099-01-01"},
]}]}}
T.set_team_info(fx, {}, {}, {1, 2, 3})
one = T.team_card_data("دوري", "الأهلي")
two = T.team_card_data("دوري", "الأهلي", two=True)
ck("a table's row is as it was: one last result, no second", one["ls"]["s"] == "0 - 1" and one["ls"]["r"] == "l" and "l2" not in one)
ck("a match's card also holds the one before it", two["ls"]["u"] == "/m/3" and two["l2"]["s"] == "1 - 1" and two["l2"]["r"] == "d" and two["l2"]["u"] == "/m/2")
ck("each carries its day", two["ls"]["k"] == "2026-12-04" and two["l2"]["k"] == "2026-11-27")
ck("one finished match: no second", "l2" not in T.team_card_data("دوري", "سموحة", two=True))
tsrc = open(os.path.join(ROOT, "site_lib", "tables.py"), encoding="utf-8").read()
ck("the match page's two cards and a team's file both hold it",
   "team_card_data(comp, m.get(side), two=True)" in tsrc and 'out["l2"] = _last_doc(*prev[-1])' in tsrc)
T.set_team_info({}, {}, {}, ())

print("4. the card")
js = open(os.path.join(ROOT, "site_src", "snippets", "team_card_js.html"), encoding="utf-8").read()
code = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
opn = code[code.index("function open(btn,file){"):code.index("function close(){")]
order = [opn.index(x) for x in ("if(mx)h+='<div class=\"tc-xi tc-sq\"></div>';", "h+=line(mx?'آخر مباراة':'آخر نتيجة',",
                                "صفحة '+esc(name)+' ←", "if(mx)h+='<div class=\"tc-h2h\"></div>';")]
ck("the owner's order: line-up, last match, the team's page, the meetings", order == sorted(order), str(order))
ck("the bench is drawn under the eleven", "البدلاء" in code and "var bn=(side.b||[])" in code
   and code.index("[1,2,3,4].forEach(function(k){\n      if(!by[k]) return;\n      h+='<div class=\"sq-g\"><span class=\"sq-h\">'+LINES[k]+'</span><ul class=\"sq-l\">'\n        +by[k].map(function(p){\n          return '<li>'+face([p[0]") < code.index("var bn=(side.b||[])"))
ck("the live reply's bench in the same shape", "(s.b||[]).forEach(" in code and "return {f:s.f||'',xi:xi,b:b};" in code)
ck("a match's card: those four things only", "if(c.sc&&!mx)" in code and "if(c.st&&!mx)" in code and "if(c.nx&&!mx){" in code)
ck("the last match is not the match the card was opened on", "ls=c.l2||null;" in code and "lid===mx.id" in code and "ls.k===mx.day" in code)
ck("the meetings link is named by the file's number and never drawn without it",
   "paintMeet(mx,d&&d.n)" in code and "if(!n||!href){ box.innerHTML=''; return; }" in code and "mx.href+'#mp-meet'" in code)
ck("the wording follows the number", "n===1?'آخر مواجهة':n===2?'آخر مواجهتين':'آخر '+n+" in code and "' بين الفريقين ←" in code)
ck("on the match's own page the section in front of us is counted", "document.getElementById('mp-meet')" in code and "sec.querySelectorAll('.h2h-g').length" in code)
ck("a link inside the page closes the card", "a[href^=\"#\"]" in code)
ck("a file with the count alone is kept and still asks the live eleven", "if(d&&(d.h||d.a||d.n)) luCache[mx.id]=d;" in code and "if(s) put(s); else live();" in code)
ck("names and links are escaped", "esc(href)" in code and code.count("esc(p[1])") >= 3)
css = open(os.path.join(ROOT, "site_src", "style.css"), encoding="utf-8").read()
ck("the meetings link has its own look, an empty box takes no room", ".tc-h2h .tc-more{" in css and ".tc-xi:empty,.tc-h2h:empty{display:none}" in css)

dist = os.path.join(ROOT, "dist", "lu")
if os.path.isdir(dist) and glob.glob(os.path.join(dist, "*.json")):
    print("5. the built site")
    wrong, meet = [], 0
    for p in glob.glob(os.path.join(dist, "*.json")):
        doc = json.load(open(p, encoding="utf-8"))
        if "n" in doc:
            meet += 1
            page = os.path.join(ROOT, "dist", "m", os.path.basename(p).replace(".json", ".html"))
            if not os.path.exists(page):
                wrong.append(os.path.basename(p) + " no page")
                continue
            html = open(page, encoding="utf-8").read()
            if 'id="mp-meet"' not in html or html.count('class="h2h-g"') < doc["n"]:
                wrong.append(os.path.basename(p))
        for k in ("h", "a"):
            for r in (doc.get(k) or {}).get("b") or []:
                if len(r) != 5 or not r[1] or r[2] not in (0, 1, 2, 3, 4):
                    wrong.append(os.path.basename(p) + " bench")
    ck("every count has its section on the match's page, with that many rows", not wrong, str(wrong[:4]))
    ck("matches with past meetings have a file", meet > 0, str(meet))

sys.exit(1 if bad else 0)
