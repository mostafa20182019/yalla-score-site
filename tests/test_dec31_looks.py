# -*- coding: utf-8 -*-
"""The looks of the five-agent review of 2026-12-31 (list items 21 to 24):
what was built, held by a check each.

    python tests/test_dec31_looks.py     (from the repo root, after a build)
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

css = src("site_src/style.css")

print("21. the report folded on a phone, today's matches under the line-up")
from site_lib.articles import match_article_block as MAB
a = {"article_id": "1", "title": "تقرير", "summary": "ملخص", "body": "<p>نص</p>", "pub_date": "2026-12-30",
     "kind": "report", "sources": [{"name": "365scores"}]}
fin = MAB(a, "Premier League", status="FINISHED")
up = MAB(a, "Premier League", status="UPCOMING")
ck("a finished page's report carries the fold: box, body, label - in that order",
   re.search(r'<input type="checkbox" id="rf-c" class="rf-c" hidden><div class="a-body">.*?</div><label class="rf-more" for="rf-c">', fin, re.S) is not None)
ck("an upcoming page's piece is never folded", "rf-c" not in up)
ck("a preview left on a finished page is not folded either",
   "rf-c" not in MAB(dict(a, kind="preview"), "Premier League", status="FINISHED"))
ck("the fold is a phone rule only, and the label shows only while folded",
   ".rf-more{display:none}" in css
   and re.search(r"@media\(max-width:759px\)\{\s*\.rf-c:not\(:checked\)~\.a-body\{max-height:17em;overflow:hidden", css) is not None
   and ".rf-c:not(:checked)~.rf-more{display:flex" in css)
ck("the whole text stays in the page (folded by CSS, never cut)", "<p>نص</p>" in fin)
tpl = src("site_src/templates/match.html")
ck("«مباريات اليوم» sits right under the details on a finished page, at the foot elsewhere",
   tpl.index("{{ details }}") < tpl.index('{% if today_up %}<div id="mp-today">{{ today_strip }}</div>{% endif %}') < tpl.index("{{ absence }}")
   and '{% if not today_up %}<div id="mp-today">{{ today_strip }}</div>{% endif %}' in tpl)
mp = src("site_pages/matches.py")
ck("its chip follows it: before the meetings when up, last when at the foot",
   mp.index('("mp-today", "مباريات اليوم") if _today_strip and _today_up else None') < mp.index('("mp-meet", "المواجهات")')
   < mp.index('("mp-today", "مباريات اليوم") if _today_strip and not _today_up else None'))
for p in glob.glob("dist/m/*.html")[:400]:
    s = src(p)
    if s.count('id="mp-today"') > 1:
        ck("no page holds two «مباريات اليوم»", False, p)
        break
else:
    ck("no page holds two «مباريات اليوم»", True)

print("22. the scorers page ends in today's matches and the league's news")
t = src("site_src/templates/scorers.html")
ck("the strip and the news stand between the chips and the questions",
   t.index('<nav class="lk-row"') < t.index("{{ today_strip }}") < t.index("{% if news %}") < t.index("{{ reading_faq }}"))
lg = src("site_pages/leagues.py")
ck("a story is the league's only when it names the league, three at most",
   'if label in (_a.get("title") or "") or label in (_a.get("summary") or ""):' in lg and "if len(_lnews) == 3:" in lg)
if os.path.exists("dist/scorers/egypt.html"):
    s = src("dist/scorers/egypt.html")
    n = re.search(r"<h2>أخبار الدوري المصري</h2>(.*?)</section>", s, re.S)
    ck("the built page: no more than three stories, each a link to an article",
       not n or 1 <= n.group(1).count('class="al-row"') <= 3)

print("23, 24. match rows, header buttons, the competition's name, «توقّع وشارك»")
ck("phone rows: narrower side columns, names a size up",
   ".mlist>.mrow{grid-template-columns:30px minmax(0,1fr) auto minmax(0,1fr) 30px;gap:4px 6px}" in css
   and ".mlist>.mrow .team{font-size:.9rem}" in css and ".mlist>.mrow .team{font-size:.86rem}" in css)
ck("the bigger names come AFTER the older phone rules they replace",
   css.rindex(".mlist>.mrow .team{font-size:.9rem}") > css.index(".mlist>.mrow .team{gap:6px;font-size:.84rem}"))
ck("the header's round buttons are 36px on a phone, written after the 30px rule",
   css.rindex(".head-bell,.head-social .nf-fb,.head-social .nf-tg{width:36px;height:36px}")
   > css.index(".head-bell,.head-social .nf-fb,.head-social .nf-tg{width:30px;height:30px}"))
ck("a competition's name carries the arrow of a link", '.comp-a::after{content:"‹"' in css)
ck("«توقّع وشارك» is outlined", ".shot-on .comp-pick{background:transparent;color:var(--green-d)}" in css)
ck("the placeholder rule is still the file's last",
   css.rstrip().endswith('img[src*="/media/ph-"]{object-fit:contain;object-position:50% 50%;background:#1f94d3}'))
print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
