# -*- coding: utf-8 -*-
"""Every list of matches runs from the oldest to the newest (user, 2027-01-01:
«الأقدم فوق نبدأ بيه والأحدث تحت ننهى بيه ... فى كل الموقع»). News, the
highlights page and the minutes inside one match are not lists of this kind.

    python tests/test_dates_oldest_first.py     (from the repo root)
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

h = src("site_src/templates/h2h.html")
ck("h2h: the last five, all results and the friendlies", all(f"{{% for g in {x}|reverse %}}" in h for x in ("rows5", "rows", "friendlies")))
ck("h2h: the heading says the order it shows", "من الأقدم إلى الأحدث" in h and "من الأحدث إلى الأقدم" not in h)
c = src("site_src/templates/club.html")
ck("club: the older results open above the last five",
   0 < c.index("{% for row in last_more|reverse %}") < c.index("{% for row in last_rows|reverse %}"))
ck("wrap: January first", "{% for g in rows|reverse %}" in src("site_src/templates/wrap.html"))
ck("the table's «لعب / ف / ت / خ» popup keeps the season's order", ".reverse()" not in src("site_src/snippets/lt_games_js.html"))

from site_lib.tables import other_matches_panel, OTHER_MAX
import datetime
d0 = datetime.date(2026, 1, 1)
pg = {i: {"match_id": i, "competition": "C", "kickoff": (d0 + datetime.timedelta(days=i)).isoformat(), "home": "A", "away": "B",
          "status": "FINISHED", "home_score": 1, "away_score": 0} for i in range(OTHER_MAX + 5)}
ids = [int(x) for x in re.findall(r'href="/m/(\d+)\.html"', other_matches_panel("C", {}, pg))]
ck("a league's other matches: the NEWEST are kept, shown oldest first", ids == list(range(5, OTHER_MAX + 5)), str(ids[:3]))

def days(html, start, end="</section>"):
    i = html.find(start)
    return re.findall(r'<time datetime="(\d{4}-\d\d-\d\d)"', html[i:html.find(end, i)]) if i >= 0 else []
bad, seen = [], 0
for pat, mark in (("dist/h2h/*.html", 'id="h2h-all"'), ("dist/h2h/*.html", 'id="h2h-five"'),
                  ("dist/m/*.html", 'id="mp-meet"'), ("dist/wrap/*/*.html", 'id="wrap-games"')):
    for f in glob.glob(pat):
        ds = days(src(f), mark)
        seen += len(ds) > 1
        if ds != sorted(ds):
            bad.append(f)
if seen:
    ck(f"the built pages: {seen} lists, all oldest first", not bad, str(bad[:3]))
print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
