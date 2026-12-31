# -*- coding: utf-8 -*-
"""The page content of the five-agent review of 2026-12-31 (list items 11 to
14): what was built, held by a check each.

    python tests/test_dec31_pages.py     (from the repo root, after a build)
"""
import glob, io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

fails = 0
def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    fails += not cond

def src(p):
    return io.open(p, encoding="utf-8").read()

print("11. the head-to-head page on match day")
hp, tpl = src("site_pages/h2h.py"), src("site_src/templates/h2h.html")
ck("the coming match stands under the title while it is within a week",
   tpl.index("</h1>") < tpl.index("{% if soon_line %}") < tpl.index('<p class="hintline h2h-last">'))
ck("the two places come from the table of the competition they meet in, both or neither",
   '(st_by_comp or {}).get(nxt.get("competition")) if nxt else None' in hp
   and "if all(r and r.get(\"pos\") is not None and r.get(\"pts\") is not None for r, _n in _two):" in hp
   and 'not _stc.get("zeroed")' in hp)
ck("the last match's scorers are shown only when they add up to its score",
   'len(_hs) == int(last["hg"]) and len(_as) == int(last["ag"])' in hp)
ck("the block is for a game that has our page, and is dropped when it holds nothing",
   'if last.get("ours"):' in hp and "if _lines or _stats or _hl:" in hp)
ck("the build hands the pages the tables and the match numbers",
   "h2h_pages(articles, m_all, urls, fx_by_comp, st_by_comp=st_by_comp, mstats=_mstats)" in src("build_site.py"))

print("13. the query's own heading, the questions, the index")
ck("«آخر 5 مباريات بين X وY» is a heading only for a pair with more than five games",
   "<h2>آخر 5 مباريات بين {{ a }} و{{ b }}</h2>" in tpl and "rows5=rows[:5] if n > 5 else []" in hp)
ck("the draws and each side's goals are questions of their own",
   'f"كم مرة تعادل {a} و{b}؟"' in hp and 'f"كم هدفًا سجل {x} في مباريات {a} و{b}؟"' in hp)
ids = re.findall(r'<a href="#(h2h-[a-z]+)">', tpl)
ck("every chip of the index has its section", ids and all(f'id="{i}"' in tpl for i in ids), str(ids))
from site_lib import h2h as H
short = H.seo_desc("الأهلي", "إنبي", 5, 3, 1, 1, "الأهلي 1 - 0 إنبي يوم 1 مايو 2026.", "لعبا 5 مباريات.")
long_ = H.seo_desc("الأهلي", "الزمالك", 81, 42, 14, 25, "الزمالك 0 - 2 الأهلي في الدوري المصري يوم 11 أكتوبر 2026.",
                   "لعب الأهلي والزمالك 81 مباراة منذ ديسمبر 1997 في كل البطولات. فاز الأهلي في 42 مباراة.")
ck("a description that fits ends with what only the page holds", short.endswith("كل النتائج بالتاريخ والبطولة.") and len(short) <= 155)
ck("a long one stays as it was (the ending would be cut anyway)", "كل النتائج" not in long_)
pages = glob.glob("dist/h2h/*.html")
if pages:
    n5 = sum('id="h2h-five"' in src(p) for p in pages)
    nl = sum('id="h2h-lastm"' in src(p) for p in pages)
    ck("built: most pairs carry the five-games heading, many the last match block",
       n5 * 2 >= len(pages) and nl >= 20, f"{n5} / {nl} of {len(pages)}")
    bad = [p for p in pages if re.search(r"وانتهت 0 بالتعادل|فاز [^.]{2,30} 0،", src(p))]
    ck("built: no sentence counts «0» of anything", not bad, str(bad[:2]))
    for p in pages:
        s = src(p)
        if 'id="h2h-lastm"' in s and "h2h-st" not in s and "أهداف " not in s.split('id="h2h-lastm"')[1][:1200] \
                and "ملخص المباراة" not in s.split('id="h2h-lastm"')[1][:3000]:
            ck("built: the last match block is never empty", False, p)
            break
    else:
        ck("built: the last match block is never empty", True)

print("12. a page a round for the continental competitions")
from site_lib import rounds as RD
for c in ("CAF Champions League", "CAF Confederation Cup", "AFC Champions League Elite",
          "UEFA Champions League", "UEFA Europa League"):
    ck(f"{c} gets round pages", c in RD.ROUND_COMPS)
ck("a cup's named stage still gets none", "Egypt Cup" not in RD.ROUND_COMPS and "Saudi King Cup" not in RD.ROUND_COMPS)
ck("a labelled round is never numbered",
   RD.numbered({"rounds": [{"round": 3, "label": "دور الـ 16", "matches": [{"match_id": 1}]}]}) == [])

print("14. penalties scored and own goals per club")
ln = src("site_lib/league_numbers.py")
ck("a goal counts for the side it was given to, by its tag", 'if _sp in name and g.get("tag") in ("ج", "عكسية"):' in ln)
nt = src("site_src/templates/numbers.html")
ck("the table says SCORED penalties and whose favour an own goal is in",
   "<th>ركلات جزاء مسجَّلة</th><th>أهداف عكسية لصالحه</th>" in nt and "{% if spot %}" in nt)
ck("the sentence above it says what is and is not counted",
   "الجدول يعدّ ركلات الجزاء المسجَّلة فقط" in src("site_pages/numbers.py"))
if os.path.exists("dist/numbers/egypt.html"):
    s = src("dist/numbers/egypt.html")
    if "ركلات الجزاء والأهداف العكسية" in s:
        blk = s.split("ركلات الجزاء والأهداف العكسية", 1)[1].split("</section>", 1)[0]
        rows = re.findall(r'<td class="nb-v">(\d+)</td><td class="nb-v">(\d+)</td>', blk)
        tot = re.search(r"سُجّلت (\d+) ركلة جزاء و(\d+) هدفًا عكسيًا", blk)
        ck("built: the table's columns add up to the sentence above it",
           not tot or (sum(int(a) for a, _b in rows) == int(tot.group(1)) and sum(int(b) for _a, b in rows) == int(tot.group(2))))
        ck("built: no club listed with nothing", all(int(a) + int(b) > 0 for a, b in rows))
print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
