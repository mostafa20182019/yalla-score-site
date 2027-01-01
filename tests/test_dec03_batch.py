# -*- coding: utf-8 -*-
r"""The first eight items of the 2026-12-03 review (the five agents' list).

    python tests/test_dec03_batch.py      (from the repo root; the built-site part needs a build)

1  a report of a HOME side is never held back by the day's cap
2  one data-only article slot a day
3  the report title template is in the past tense
4  bugs: a dead /m/ link in an article, two pages for one match, a friend's
   picks saved over the visitor's, the phone search field
5  a shared image carries its words, its link and its page's address
6  a door to «توقّع وشارك» on an upcoming match page and under an article
7  the match page's own image
8  «ترتيبي المتوقع» shows what the picks moved
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

import match_brief as MB                        # noqa: E402
from site_lib import deadlinks as DL            # noqa: E402
from site_lib import pick as PK                 # noqa: E402

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


def rd(*p):
    return io.open(os.path.join(*p), encoding="utf-8").read()


worker, live = rd("worker.js"), rd("liveposts.js")
shot, calc = rd("site_src", "snippets", "shot_js.html"), rd("site_src", "snippets", "calc_js.html")

print("1. our own sides' reports")
today = MB._now().date().isoformat()
full = [{"kind": "report", "pub_date": today}] * (MB.REPORT_DAILY_CAP + 3)
AHLY = {"competition": "CAF Confederation Cup", "home": "الأهلي", "away": "بريميرو دي اوجوستو"}
ck("a full day still has room for الأهلي / الزمالك / بيراميدز in Africa",
   all(MB.has_room(full, "report", dict(AHLY, home=h)) for h in ("الأهلي", "الزمالك", "بيراميدز")))
ck("... and not for a European match, nor for the Saudi «الأهلي»",
   not MB.has_room(full, "report", {"competition": "Bundesliga", "home": "SV Werder Bremen", "away": "FC Bayern München"})
   and not MB.has_room(full, "report", {"competition": "Saudi Pro League", "home": "الأهلي", "away": "النصر"}))
ck("previews keep their own cap, home side or not",
   not MB.has_room([{"kind": "preview", "pub_date": today}] * (MB.PREVIEW_DAILY_CAP + 1), "preview", AHLY))
ck("the pick passes the match to the cap", 'has_room(d["articles"], c["kind"], c["m"])' in rd("match_brief.py"))
ck("the Worker's cap is match_brief's, and a home side's queue row is dispatched past it",
   f"const REPORT_DAILY_CAP = {MB.REPORT_DAILY_CAP};" in worker
   and "Number(cnt.n) >= REPORT_DAILY_CAP && !homeScope({ c: r.c, h: r.h, a: r.a })" in worker
   and "continue;                                   // a home side further down the list still goes" in worker)
home_lines = [ln for ln in live.splitlines() if "home: true" in ln and "t:" in ln]
ck("the Worker's home sides are the five the feed names (منتخب السودان has no live scope)",
   sorted(re.search(r't: "([^"]+)"', ln).group(1) for ln in home_lines)
   == sorted(["الأهلي", "الزمالك", "بيراميدز", "مصر"]), str(home_lines))   # الهلال السوداني out 2027-01-01

print("2. the data article")
wf, prompt = rd(".github", "workflows", "daily-article.yml"), rd(".github", "prompts", "daily-article.md")
ck("one of the six slots asks for a data article, the others stay silent, the outlet news stays off",
   "const REWRITTEN_NEWS_ON = false;" in worker and "export const DATA_ARTICLE_HOUR_UTC = 11;" in worker
   and 'dispatchWorkflow(env, "daily-article.yml", { mode: "data" })' in worker)
ck("the workflow takes the mode, reads no outlet in data mode and tells the prompt",
   "      mode:" in wf and "if: inputs.mode != 'data'" in wf and "MODE: ${{ inputs.mode || 'news' }}" in wf)
ck("the prompt: in data mode no news search, one open pack, never an outlet story",
   "## MODE=data" in prompt and "do NOT search for news" in prompt and "never fall back to an outlet story" in prompt)

print("3. the past tense")
mp = rd(".github", "prompts", "match-article.md")
ck("no «يفوز على» left in the report title forms or the gate's hint",
   "يفوز على {loser}" not in mp and "فاز على {loser}" in mp and "X يفوز على Y" not in rd("seo_gate.py"))

print("4. bugs")
html = 'x <a href="/m/1">أ</a> y <a class="k" href="/m/2.html#t">ب <b>ج</b></a> z <a href="/team/egypt">د</a> <a href="/m/3?x=1">هـ</a>'
out, n = DL.unwrap(html, lambda i: i == "1")
ck("an article's link to a match with no page is unwrapped - the words stay, other links stay",
   n == 2 and out == 'x <a href="/m/1">أ</a> y ب <b>ج</b> z <a href="/team/egypt">د</a> هـ', out)
ck("the build runs it after the pages are written", "_DL.fix_articles(DIST)" in rd("build_site.py"))
ck("a friend's shared picks are shown, not saved over the visitor's own",
   "if(n){ picks=got; shared=true; }" in calc and "if(n){ picks=got; save(); }" not in calc)
css = rd("site_src", "style.css")
ck("the phone's search field shows its whole placeholder", ".mf-search input{font-size:.8rem}" in css)

print("5. a shared image leads back")
ck("the share sends the image WITH its words and link, and both actions are counted",
   "var d={files:[f]}; if(sayNow) d.text=sayNow;" in shot and "hit('shot_share');" in shot and "hit('shot_dl');" in shot
   and "navigator.share({files:[f]})" not in shot)
ck("the link is the image's own page, marked ?s=img, and only a plain path is accepted",
   "location.origin+path+'?s=img'" in shot and "if(!/^\\/[A-Za-z0-9\\/_-]*$/.test(path)) path='/';" in shot)
ck("the image prints its page's address, not the bare domain",
   "job.info.addr='elgoon.com'+(path==='/'?'':path);" in shot and "info.addr||'elgoon.com'" in shot)
ck("the Worker counts the new names", all(f'"{e}"' in worker.split("const EVENTS = ")[1].split("]")[0]
                                          for e in ("shot_share", "shot_dl", "match_img")))

print("6. the door to the predictions")
ck("no club, or a league with no predictions page: no door", PK.article_door(None) is None
   and PK.article_door({"league": "No Such League", "name": "x"}) is None)
import site_lib.pick as _PK
_PK.pick_page, _pp = (lambda c: "/calc/egypt"), _PK.pick_page
ck("an article's door reads like the match page's: «توقّع نتائج الجولة وشارك صورتك» (the owner, 2026-12-09)",
   PK.article_door({"league": "EGY", "name": "x"}) == {"href": "/calc/egypt", "label": "توقّع نتائج الجولة وشارك صورتك"}
   and "توقّع نتائج الجولة وشارك صورتك ←" in rd("site_src", "templates", "match.html"))
_PK.pick_page = _pp
ck("the templates carry the door only when the page was given one",
   "{% if pick_door %}" in rd("site_src", "templates", "match.html") and "{% if pick_door %}" in rd("site_src", "templates", "article.html"))
ck("a match page gets it only while the match is still to play",
   'if st == "UPCOMING" else ""' in rd("site_pages", "matches.py"))

print("7. the match as an image")
ck("the match page's button is hidden until the script runs, and draws the row on the page",
   'class="share-btn shot-m" data-shot="m" hidden' in rd("site_src", "templates", "match.html")
   and "document.querySelector('.mp-hero .mrow')" in shot and "b.hidden=false;" in shot)
ck("home on the right with its goals on its side; a shoot-out line as in the day image",
   "c.textAlign='left';  c.fillText(d.hs,CX+46,cy-6);       /* home = right */" in shot
   and shot.count("st='ترجيح '+d.ph+' - '+d.pa;") == 2)

print("8. the predicted table")
ck("with picks the image is «ترتيبي المتوقع» after the last picked round, each row with its move",
   "label:'ترتيبي المتوقع'" in shot and "' · بعد الجولة '+o.after" in shot and "mv:r.i-p" in calc and "mine:mine, after:after" in calc)
ck("without picks it is the plain table it was", ": {label:o.label, day:o.what+' · '+today(), rows:o.rows, live:false};" in shot)

print("9. the built site")
if os.path.isdir(os.path.join("dist", "m")):
    ms = sorted(f for f in os.listdir(os.path.join("dist", "m")) if f.endswith(".html"))
    doors = [f for f in ms if 'class="whatif pick-door"' in rd("dist", "m", f)]
    bad = [f for f in doors if 'class="pill pill-up"' not in rd("dist", "m", f) and "mrow-up" not in rd("dist", "m", f)]
    ck(f"match pages with a door ({len(doors)}) are all still to play", doors and not bad, str(bad[:3]))
    ck("every door leads to a predictions page that exists",
       all(os.path.exists(os.path.join("dist", "calc", s + ".html"))
           for f in doors[:80] for s in re.findall(r'pick-door" href="/calc/([a-z0-9-]+)', rd("dist", "m", f))))
    canon = {}
    for f in ms:
        c = re.search(r'<link rel="canonical" href="https://elgoon\.com/m/(\d+)"', rd("dist", "m", f))
        if c and c.group(1) != f[:-5]:
            canon[f[:-5]] = c.group(1)
    import indexnow as _IN
    sm = _IN.sitemap_text(os.path.join("dist", "sitemap.xml"))
    ck(f"a match the feed numbered twice: the second page ({len(canon)}) points at the first and is not in the sitemap",
       all(os.path.exists(os.path.join("dist", "m", v + ".html")) and f"/m/{k}<" not in sm for k, v in canon.items()))
    titles = {}
    for f in ms:
        t = re.search(r"<title>(.*?)</title>", rd("dist", "m", f)).group(1)
        titles.setdefault(t, []).append(f[:-5])
    dup = [v for v in titles.values() if len({canon.get(i, i) for i in v}) > 1]
    dead = []
    for f in sorted(os.listdir(os.path.join("dist", "a")))[:600]:
        for i in re.findall(r'href="/m/(\d+)', rd("dist", "a", f)):
            if not os.path.exists(os.path.join("dist", "m", i + ".html")):
                dead.append((f, i))
    ck("no article page links a match page that is not there", not dead, str(dead[:3]))

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
