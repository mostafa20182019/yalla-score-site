# -*- coding: utf-8 -*-
"""The search audit of 2026-12-30 (five agents, items 4 to 16): what was
fixed, held by a check each. The round pages have their own checks in
test_round_pages.py (33 to 38).

    python tests/test_dec30_search.py     (from the repo root)
"""
import io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

fails = 0
def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    fails += not cond

def src(p):
    return io.open(p, encoding="utf-8").read()

from site_lib import h2h as H
from site_lib import daypages as DP
from site_lib.dates import mecca_time
from site_lib.tables import scorers_list

print("6. an unknown /a/<id>")
ck("article 404 writes no stub: dist/a/404.html would answer every unknown /a/ address",
   'if str(a["article_id"]) != "404":' in src("site_pages/articles.py"))
print("7. a pair with no page is never linked")
keep = list(H.AUTO)
try:
    H.AUTO[:] = [{"slug": "no-such-a-no-such-b", "a": "فريق لا يوجد", "b": "فريق آخر لا يوجد", "league": "Bundesliga", "auto": True}]
    gone = H.drop_pageless({})
    ck("drop_pageless takes it out of AUTO and names it", gone == ["no-such-a-no-such-b"] and not H.AUTO, str(gone))
finally:
    H.AUTO[:] = keep
b = src("build_site.py")
ck("the build drops them right after the pairs are set, before the first page",
   b.index("set_auto_pairs(fx_by_comp)") < b.index("drop_pageless(_h2h_pool)") < b.index("home_page(articles"))
print("8. <lastmod>")
ck("a head-to-head page: its newest meeting, or today while the title opens with the coming match",
   '_LASTMOD[url] = REF_TODAY if _soon else (str(last.get("date") or "")[:10] or REF_TODAY)' in src("site_pages/h2h.py"))
f = src("site_pages/files.py")
ck("/assists, /goals and /leagues are rebuilt every run: today", '"/assists/"' in f and '"/goals.html", "/leagues.html"' in f)
ck("a year's page: the club's last match of the year", '_LASTMOD[url] = str(w["last"])[:10]' in src("site_pages/wrap.py"))
print("15. robots.txt")
ck("the calendar files, the line-up and squad JSON and the counter are not crawled; the images are",
   all(x in f for x in ("Disallow: /*.ics$", "Disallow: /lu/", "Disallow: /sq/", "Disallow: /e/")) and "Disallow: /im" not in f
   and "Disallow: /pi" not in f and "Disallow: /matches" not in f)
print("9-12. match and day pages")
m = src("site_pages/matches.py")
ck("«اليوم» in the title of a match to come on its own day", '_tod = " اليوم" if m["kickoff"][:10] == REF_TODAY else ""' in m
   and 'f"موعد مباراة {h_ar} و{a_ar}{_tod} والقنوات الناقلة — "' in m)
ck("the Mecca clock, from the Cairo one (winter: an hour ahead; summer: the same)",
   mecca_time("2026-12-31", "15:35") == "16:35" and mecca_time("2026-07-10", "21:00") == "21:00" and mecca_time("2026-12-31", None) == "")
ck("a Saudi or Asian match opens its snippet with it", 'MECCA_FIRST = ("Saudi Pro League", "Saudi King Cup", "AFC Champions League Elite")' in m
   and "بتوقيت مكة المكرمة ({m['koff_time']} بتوقيت القاهرة)" in m)
ck("a goalless match with a video: «ملخص», never «أهداف»", '_vid = "ملخص" if _gl else "أهداف وملخص"' in m and "بلا أهداف. ترتيب البطولة هنا." in m)
ck("the date of a match opens its day's page when the day has one", 'if m["kickoff"][:10] in _day_pages else day_txt' in m)
ck("the standings page links the assists page", '<a href="/assists/{slug}.html">ترتيب صناع الأهداف في {esc(label)} ←</a>' in src("site_pages/leagues.py"))
ck("a day page links the days around it", "DP.week_strip(order, i)" in src("site_pages/days.py") and 'class="dp-week"' in src("site_src/templates/day.html"))
print("13. the scorers chart is a table")
h = scorers_list([{"name": "لاعب", "team": "نادٍ", "goals": 9}, {"name": "آخر", "team": "نادٍ", "goals": 7}], "أهداف")
ck("a <table> with a header row and one <tr> a player; the class names the scripts read are kept",
   h.startswith('<table class="sc-list sc-nom">') and h.count('<tr class="sc-row"') == 2 and '<thead><tr class="sc-hd">' in h
   and h.count('<th scope="col">') == 3 and '<td class="sc-g">' in h and "<div" not in h and h.endswith("</tbody></table>"), h[:200])
css = src("site_src/style.css")
ck("laid out as the grid it was", "table.sc-list{display:block" in css and "tbody>.sc-row:first-child{background:#f3f9fd}" in css
   and ".sc-hd span:nth-child" not in css)
print("16. the article picture keeps its place before it loads")
ck("the tag carries its own ratio and the rule reserves the box", 'style="--ar:{{ img_w }}/{{ img_h }}"' in src("site_src/templates/article.html")
   and 'style="--ar:{_iw}/{_ih}"' in src("site_lib/articles.py")
   and '.a-img[style*="--ar"]{width:min(100%,calc(540px*var(--ar)));aspect-ratio:var(--ar);max-height:none}' in css)
print("9. the channel and the club are links")
from site_lib import tvguide as TV
ck("one family with a page: the channel text is the link",
   TV.channel_link("beIN Sports 1", {"bein-sports"}) == '<a href="/tv/bein-sports.html">beIN Sports 1</a>')
ck("no page written for the family: no link", TV.channel_link("beIN Sports 1", {"thmanyah"}) is None)
ck("a name no rule knows: no link", TV.channel_link("قناة لا نعرفها", {"bein-sports"}) is None)
_two = TV.channel_link("MBC Action وشاهد", {"mbc-action", "shahid"}) or ""
ck("two families: the text stays, a link a family",
   _two.startswith("MBC Action وشاهد · ") and _two.count("<a href=") == 2, _two)
_one = TV.channel_link("MBC Action وشاهد", {"shahid"}) or ""
ck("two families, one page: one link, the text whole", _one.count("<a href=") == 1 and "/tv/shahid.html" in _one, _one)
_sc = scorers_list([{"name": "لاعب", "team": "الزمالك", "goals": 3}, {"name": "آخر", "team": "نادٍ بلا صفحة", "goals": 2}],
                   "أهداف", "Egyptian Premier League")
ck("a club with a page is linked under the scorer", '<span class="sc-club"><a href="/team/zamalek.html"><bdi>الزمالك</bdi></a></span>' in _sc, _sc[:300])
ck("a club with no page stays plain text", '<span class="sc-club"><bdi>نادٍ بلا صفحة</bdi></span>' in _sc)
ck("no competition given: nothing is guessed", "<a href" not in scorers_list([{"name": "لاعب", "team": "الزمالك", "goals": 3}]))
from site_lib.names import team_page_href
ck("a name that only CONTAINS a club's token is another club: no link",
   team_page_href("CAF Confederation Cup", "شباب بلوزداد") == "" and team_page_href("CAF Confederation Cup", "الأهلي طرابلس") == "")
ck("the Arabic name finds a club whose feed token is English", team_page_href("Premier League", "أرسنال") == "/team/arsenal.html"
   and team_page_href("UEFA Champions League", "ريال مدريد") == "/team/real-madrid.html")
ck("«الأهلي» is the club of the competition it plays in", team_page_href("Saudi Pro League", "الأهلي") == "/team/al-ahli-saudi.html"
   and team_page_href("Egyptian Premier League", "الأهلي") == "/team/al-ahly.html")
# 2026-12-31, the owner's screenshot («حسّن شكل اللينكات»): the links under a
# page are a row of chips, and a league's head-to-head pairs sit closed in one
# box - never again a paragraph of twenty underlined links
import glob as _g, re as _re2
_st = open("dist/standings/egypt.html", encoding="utf-8").read()
ck("links: the standings page ends in a row of chips", '<nav class="lk-row" aria-label="صفحات ذات صلة">' in _st)
ck("links: the pairs sit in one closed box that says how many",
   bool(_re2.search(r'<details class="lk-more">\s*<summary>تاريخ مواجهات أندية الدوري المصري \(\d+\)</summary>', _st)))
ck("links: every pair still linked, by the two names alone", _st.count('href="/h2h/') >= 20 and "تاريخ مواجهات الأهلي والزمالك ←" not in _st)
ck("links: no template joins a list of links with dots any more",
   not any('<p class="more-link">{% for' in open(t, encoding="utf-8").read() for t in _g.glob("site_src/templates/*.html")))
print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
