# -*- coding: utf-8 -*-
r"""SEO review of 2026-12-12 (the five agents' list, items 1-7).

    python tests/test_seo_dec12.py     (from the repo root, after a build)

Each check is a mistake that was live: a kick-off hour nobody announced, a
68px crest as a link preview, the site's name inside the H1, a link to a page
that does not exist, an alt naming the wrong club, the old site name in front
of the search engine, a placeholder as an article's image.
"""
import glob
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
fails = []


def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)


def rd(*p):
    return io.open(os.path.join(*p), encoding="utf-8").read()


# 1 ------------------------------------------------ the hour nobody announced
src = rd("fetch_data.py")
ck("1 a SCHEDULED match stamped midnight UTC gets no hour; every other match keeps its own",
   '"koff_time": ("" if (m.get("status") or "").upper() == "SCHEDULED"' in src
   and '(m.get("utcDate") or "")[11:19] == "00:00:00" else dt.strftime("%H:%M"))' in src)
from site_lib import tables as T                            # noqa: E402
ck("2 a fixture row without an hour shows a dash, never an empty cell or a guess",
   'title="لم تُحدَّد الساعة بعد">—</span>' in rd("site_lib", "tables.py"))

pages = {k: glob.glob(os.path.join("dist", k, "*.html")) for k in ("m", "h2h", "a", "team")}
if not pages["m"]:
    print("  (no dist/ - the page checks need a build)")
else:
    html = {k: {f: rd(f) for f in v} for k, v in pages.items()}
    every = [t for v in html.values() for t in v.values()] + [rd("dist", "index.html")]
    # 2 -------------------------------------------- the crest as a preview
    bad = [f for v in html.values() for f, t in v.items()
           if re.search(r'og:image" content="[^"]*/(im|pi)/', t)]
    ck("3 no page shares a Worker-served crest or player picture as its preview", not bad, bad[:3])
    # 3 -------------------------------------------- the H1
    bad = [f for f, t in html["m"].items() if re.search(r"<h1[^>]*>[^<]*\| الجون\s*</h1>", t)]
    ck("4 no match page's H1 ends with the site's name", not bad, bad[:3])
    # 4 -------------------------------------------- the missing standings page
    bad = []
    for f, t in html["h2h"].items():
        for s in re.findall(r'href="/standings/([^"#?]+?)(?:\.html)?"', t):
            if not os.path.exists(os.path.join("dist", "standings", s + ".html")):
                bad.append((os.path.basename(f), s))
    ck("5 a head-to-head page links a standings page only when there is one", not bad, bad[:3])
    # 5 -------------------------------------------- the alt
    bad = [f for f, t in html["a"].items() if re.search(r'class="a-img"[^>]*alt="[^"]*يلا سكور', t)]
    ck("6 no article image is described with the old site name", not bad, bad[:3])
    import json
    subj = {r["file"]: r for r in json.loads(rd("data", "team_photos.json")).get("photos", []) if r.get("file")}
    bad = []
    for f, t in html["a"].items():
        m = re.search(r'class="a-img" src="[^"]*/([^"/?]+)[^"]*" alt="([^"]*)"', t)
        if m and m.group(1) in subj and "تصميم الجون" in m.group(2) and subj[m.group(1)].get("subject") not in m.group(2):
            bad.append((os.path.basename(f), m.group(1), m.group(2)))
    ck("7 a card of ours is described by the club ON it, not the first club of the headline", not bad, bad[:3])
    # 6 -------------------------------------------- one name
    home = rd("dist", "index.html")
    ck("8 the home page's entity carries one name: no old name, no paused channel",
       not re.search(r'"alternateName": \[[^\]]*(يلا سكور|Yalla Score|yallascore)', home)
       and not re.search(r'"sameAs": \[[^\]]*t\.me', home))
    # 7 -------------------------------------------- the placeholder, the table
    bad = [f for f, t in html["a"].items() if re.search(r'"image": \[[^\]]*\.svg', t)]
    ck("9 no article tells the search engine its image is the placeholder drawing", not bad, bad[:3])
css = rd("site_src", "style.css")
ck("10 a table inside an article scrolls inside its own box on a phone",
   ".a-body table{display:block;max-width:100%;overflow-x:auto" in css and ".a-body th,.a-body td{" in css)

print()
if fails:
    print(f"{len(fails)} FAILED: " + "; ".join(fails))
    sys.exit(1)
print("all good")
