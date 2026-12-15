# -*- coding: utf-8 -*-
"""The video pages in the sitemaps (user 2026-12-10: «عايز صفحات الفيديوهات
تكون موجودة فى ال site maps عشان يحصلها index»): every match page that PLAYS
its highlight is indexable, sits in sitemap-matches.xml, and has an entry in
sitemap-videos.xml (named in robots.txt). beIN never plays here, so it is
never there. Reads the built dist/."""
import os
import re
import sys
import xml.dom.minidom

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

fails = 0


def ck(name, ok, info=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  -> {info}"))
    fails += 0 if ok else 1


def rd(p):
    with open(os.path.join("dist", p), encoding="utf-8") as f:
        return f.read()


if not os.path.exists("dist/sitemap-videos.xml"):
    print("no dist/sitemap-videos.xml - build first"); sys.exit(1)
vs = rd("sitemap-videos.xml")
try:
    xml.dom.minidom.parseString(vs.encode("utf-8")); _ok = True
except Exception as e:                       # noqa: BLE001
    _ok, vs_err = False, str(e)
ck("1 the video sitemap is well-formed XML with the video namespace",
   _ok and 'xmlns:video="http://www.google.com/schemas/sitemap-video/1.1"' in vs)
ck("2 robots.txt names it", "Sitemap: https://elgoon.com/sitemap-videos.xml" in rd("robots.txt"))
ck("3 it is NOT in the sitemap index (every page stays in exactly one file of sitemap.xml)",
   "sitemap-videos.xml" not in rd("sitemap.xml"))

vids = re.findall(r"<loc>https://elgoon\.com(/m/\d+)</loc><video:video>(.*?)</video:video>", vs)
ck("4 it lists pages", len(vids) > 0, len(vids))
bad = [u for u, body in vids if not all(t in body for t in ("<video:thumbnail_loc>", "<video:title>",
                                                            "<video:description>", "<video:player_loc>"))]
ck("5 every entry has a thumbnail, a title, a description and a player", not bad, bad[:3])
sm = set(re.findall(r"<loc>https://elgoon\.com(/m/\d+)</loc>", rd("sitemap-matches.xml")))
ck("6 every video page is in sitemap-matches.xml too", {u for u, _ in vids} <= sm,
   sorted({u for u, _ in vids} - sm)[:3])
nope = [u for u, _ in vids if 'id="mp-video"' not in rd(u.lstrip("/") + ".html")
        or 'name="robots" content="noindex' in rd(u.lstrip("/") + ".html")]
ck("7 every listed page plays the video and is indexable", not nope, nope[:3])

from site_lib.media import highlight_links, plays_here, _HL_ROW   # noqa: E402
highlight_links()
# a relation, not a guess (2026-12-15): the page itself says whether it plays.
# The old check took «a highlight row + a page» as «plays», and failed the
# deploy when football-data called two played matches «لم تبدأ» - a page of a
# match that is not FINISHED rightly shows no video. A twin page (canonical
# on its first page) stays out of every sitemap.
want = set()
for mid, v in _HL_ROW.items():
    if plays_here(v) and os.path.exists(f"dist/m/{mid}.html"):
        _pg = rd(f"m/{mid}.html")
        if ('id="mp-video"' in _pg and 'name="robots" content="noindex' not in _pg
                and f'<link rel="canonical" href="https://elgoon.com/m/{mid}"' in _pg):
            want.add(f"/m/{mid}")
ck("8 every page that plays a video is listed (none left out)", want <= {u for u, _ in vids},
   sorted(want - {u for u, _ in vids})[:3])
bein = [u for u, body in vids if _HL_ROW.get(u.split("/")[-1], {}).get("ch") == "bein"]
ck("9 no beIN video in it (beIN never plays on our pages)", not bein, bein[:3])

print(f"\n{fails} FAILED" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
