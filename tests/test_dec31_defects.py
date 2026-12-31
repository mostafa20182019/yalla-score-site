# -*- coding: utf-8 -*-
"""The defects of the five-agent review of 2026-12-31 (list items 1 to 10):
what was fixed, held by a check each.

    python tests/test_dec31_defects.py     (from the repo root, after a build)
"""
import glob, io, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

fails = 0
def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    fails += not cond

def src(p):
    return io.open(p, encoding="utf-8").read()

print("1. a played round links its matches and names the scorers")
# the results archive writes a match id as text, the match pages' pool as a
# number: a round rebuilt from the archive linked nothing (91 of 196 rounds)
import results_archive as RA
arch = {str(k): v for k, v in (RA.load() or {}).items() if isinstance(v, dict)}
paged = {os.path.basename(p)[:-5] for p in glob.glob("dist/m/*.html")}
# the archive's id of a match the page shows, by the fixture itself
by_fixture = {(v.get("home"), v.get("away"), str(v.get("kickoff"))[:10]): mid for mid, v in arch.items()}
bad, seen, named = [], 0, 0
for p in glob.glob("dist/fixtures/*/round-*.html"):
    s = src(p)
    if "pill-fin" not in s:
        continue
    linked = set(re.findall(r'href="/m/(\d+)', s))
    # a match the page shows that HAS a page and is not linked from its row
    shown = [by_fixture.get(k) for k in re.findall(r'data-h="([^"]*)" data-a="([^"]*)" data-d="([^"]*)"', s)]
    miss = [m for m in shown if m and m in paged and m not in linked]
    if miss:
        bad.append((p, miss[:2]))
    seen += 1
    named += 'class="mg"' in s
r = src("site_pages/rounds.py")
ck("the pool is asked with the id as text, both ways round", "paged = {str(k) for k in pool}" in r and 'str(m["match_id"]) in paged' in r)
ck("the scorers come from the results archive, not from the feed's round rows", "RD.scored()" in r and "RA.load()" in src("site_lib/rounds.py") and "scored.get(str(m.get(\"match_id\")))" in r)
ck("no finished row with a match page is left unlinked", not bad, str(bad[:3]))
_r11 = "dist/fixtures/egypt/round-11.html"
if os.path.exists(_r11) and any(v.get("round") == 11 and v.get("competition") == "Egyptian Premier League" for v in arch.values()):
    s = src(_r11)
    ck("the Egyptian round 11 links its ten matches", len(set(re.findall(r'href="/m/(\d+)', s))) >= 10)
    ck("... and names a scorer under a result", 'class="mg"' in s)
ck("most played rounds name their scorers", seen == 0 or named * 2 >= seen, f"{named} of {seen}")

print("2, 3, 6, 7. the phone and desktop rules")
css = src("site_src/style.css")
ck("the «مباشر» pill is a dot on the narrowest phones", re.search(r"@media\(max-width:400px\)\{\s*\.mlist>\.mrow \.pill-live\{font-size:0;width:9px;height:9px", css) is not None)
ck("the phone pitch is taller", "@media(max-width:759px){.pitch{aspect-ratio:10/20}}" in css)
ck("an article and a match report keep a readable line on a desktop", "@media(min-width:1000px){.article,.marticle{max-width:860px;margin-inline:auto}}" in css)
ck("a table inside a report is tighter on a phone", ".a-body td:first-child{white-space:nowrap}" in css)
ck("the placeholder rule is still the file's last", css.rstrip().endswith('img[src*="/media/ph-"]{object-fit:contain;object-position:50% 50%;background:#1f94d3}'))

print("4, 5. the score after «فاز X على Y», and links that mislead")
import seo_gate as G
def won(t):
    m = G._WON_SCORE.search(t)
    return bool(m and int(m.group(1)) < int(m.group(2)))
ck("«تشيلسي فاز على إبسويتش تاون 0-4» is caught", won("تشيلسي فاز على إبسويتش تاون 0-4.. ثنائية كايسيدو قادت الفوز"))
ck("«فاز تشيلسي على مضيفه كوفنتري سيتي 1-3» is caught", won("فاز تشيلسي على مضيفه كوفنتري سيتي 1-3 في الدوري"))
ck("the winner's goals first passes", not won("تشيلسي فاز على إبسويتش تاون 4-0.. ثنائية كايسيدو"))
ck("the home-order score after «نتيجة مباراة» is left alone", not won("نتيجة مباراة إبسويتش وتشيلسي 0-4: فاز تشيلسي بثنائية"))
base = {"kind": "report", "title": "تشيلسي فاز على إبسويتش تاون 0-4.. ثنائية كايسيدو قادت الفوز",
        "summary": "فاز تشيلسي على مضيفه إبسويتش تاون 4-0 في الجولة 19 من الدوري الإنجليزي بثنائية كايسيدو وهدفي بالمر وجاكسون.",
        "body": ""}
brief = {"match": {"home": "إبسويتش تاون", "away": "تشيلسي", "score": "0-4"}}
os.environ.pop("SEO_GATE", None)
ps = G.seo_problems(base, brief)
ck("the gate refuses the reversed score in a title", any("winner's goals come FIRST" in x for x in ps), str(ps[:2]))
ps = G.seo_problems(dict(base, title="تشيلسي فاز على إبسويتش تاون 4-0.. ثنائية كايسيدو قادت الفوز"), brief)
ck("... and takes the winner-first title though the brief's score is «0-4»",
   not any("winner's goals" in x or "carries the result" in x for x in ps), str(ps[:3]))
pv = {"kind": "preview", "title": "موعد مباراة الأهلي ومنتخب السويس بتروجت بكأس مصر والقناة الناقلة",
      "summary": "يستضيف الأهلي منتخب السويس بتروجت الجمعة 1 يناير 2027 الساعة 5:00 مساءً في كأس مصر، دون إعلان القناة الناقلة حتى الآن.", "body": ""}
ck("a preview title that promises a channel the piece says is not announced is refused",
   any("promises «والقناة الناقلة»" in x for x in G.seo_problems(pv)))
lk = dict(base, title="تشيلسي فاز على إبسويتش تاون 4-0.. ثنائية كايسيدو قادت الفوز",
          body='<p>يتصدر الفريق <a href="/team/pyramids">ترتيب الدوري المصري</a> والتفاصيل <a href="/m/1.html">من هنا</a>.</p>')
ps = G.seo_problems(lk, brief)
ck("«ترتيب …» that goes to a club page is refused", any("promises a table" in x for x in ps))
ck("a link that says only «من هنا» is refused", any("says only «من هنا»" in x for x in ps))
ck("a .html address is NOT refused (the briefs hand them out)", not any(".html" in x for x in ps), str(ps))
pr = src(".github/prompts/match-article.md")
ck("the writer is told: the winner's goals first", pr.count("{winner's goals}-{loser's goals}") == 2 and "{winner} فاز على {loser} {hs}-{as}" not in pr)
tf = json.load(io.open("data/text_fixes.json", encoding="utf-8"))["fixes"]
ck("the published reversed scores are in the text fixes, each turned round once",
   all(a != b and a[:-3].rstrip("0123456789-") == b[:-3].rstrip("0123456789-") for f in tf if f.get("added") == "2026-12-31" and "fields" not in f for a, b in f["replace"]))

print("8. a visit tag per post kind and per reel kind")
import link_tag as LT
import fb_reel as FR
fp, w = src("fb_post.py"), src("worker.js")
kinds = set(re.findall(r'"([a-z0-9-]+)"', w[w.index("export const VISIT_KINDS"):w.index("export function visitKind")]))
for k in ("digest", "h2h", "day-today", "day-results"):
    ck(f"fb_post marks «{k}» and the Worker counts it", f'_TAG[0] = "{k}"' in fp and k in kinds)
ck("the poster marks «poster»", 'P._TAG[0] = "poster"' in src("match_poster.py") and "poster" in kinds)
ck("every reel kind is a name the Worker counts and the link mark accepts",
   all(k in kinds and LT.KIND_RE.match(k) for k in set(FR.REEL_KINDS.values()) | {"reel"}), str(set(FR.REEL_KINDS.values()) - kinds))
ck("every reel script that posts has a kind", all(os.path.exists(s + ".py") for s in FR.REEL_KINDS))
ck("a day reel's link is marked reel-day, an unknown caller stays reel",
   FR.reel_link("x https://elgoon.com/day/2026-12-30", FR.reel_kind("day_reel.py")).endswith("?f=reel-day") and FR.reel_kind("fb_post.py") == "reel")

print("9, 10. links")
sc = src("dist/scorers/egypt.html") if os.path.exists("dist/scorers/egypt.html") else ""
if sc:
    main = sc.split("<main", 1)[-1]
    ck("the scorers page ends in a row of chips, not a line of dots", '<nav class="lk-row" aria-label="صفحات ذات صلة">' in main and "شاهد أيضًا:" not in main)
    if "بقية هدافي" in main:
        rest = main[main.index("بقية هدافي"):]
        ck("a club in the two lower tables is a link where it has a page", 'class="nb-n"><a href="/team/' in rest)
from site_lib import rounds as RD
ck("no round links for a competition without round pages", RD.hub_links("Egypt Cup", {"rounds": []}, []) == [])
st = src("dist/standings/egypt.html") if os.path.exists("dist/standings/egypt.html") else ""
if st and glob.glob("dist/fixtures/egypt/round-*.html"):
    got = re.findall(r'<a href="(/fixtures/egypt/round-\d+)[^"]*">', st)
    ck("the standings page links the league's round pages", bool(got))
    ck("... and only pages that are written", all(os.path.exists("dist" + g + ".html") for g in got), str(got))
    cl = src("dist/team/al-ahly.html") if os.path.exists("dist/team/al-ahly.html") else ""
    ck("the club page links them too", not cl or "/fixtures/egypt/round-" in cl)
print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
