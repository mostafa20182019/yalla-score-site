"""2026-12-04: a player's name in a line-up is never cut, and the home page's
preview image is the site's own banner (not whatever article is newest).

    python tests/test_dec04_names.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

fails = []


def ck(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)
        if detail:
            print("     ", detail)


css = open(os.path.join(HERE, "site_src", "style.css"), encoding="utf-8").read()


def rules(sel):
    return [m.group(1) for m in re.finditer(re.escape(sel) + r"\{([^}]*)\}", css)]


for sel in (".pp-nm", ".lu-l li bdi"):
    rs = rules(sel)
    ck(f"1 {sel} has a rule", bool(rs))
    ck(f"2 {sel} never ends a name with «…»",
       not any("ellipsis" in r or "overflow:hidden" in r for r in rs), str(rs))
ck("3 a long name drops its number on a phone only",
   re.search(r"@media\(max-width:560px\)\{[^@]*\.pp-no-l\{display:none\}", css, re.S) is not None)

from site_lib.tables import match_details_html  # noqa: E402


def xi(names):
    lines = [1, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4]
    return [{"name": n, "num": i + 1, "ln": lines[i], "sd": i * 10} for i, n in enumerate(names)]


short = ["علي %d" % i for i in range(10)]
e = {"goals": [], "cards": [], "subs": [],
     "lineups": {"h": {"xi": xi(short + ["دراغان ماكسيموفيتش"]), "formation": "4-4-2"},
                 "a": {"xi": xi(short + ["سعد"]), "formation": "4-4-2"}}}
html = match_details_html(e, False, "الفريق أ", "الفريق ب")
names = re.findall(r'<span class="pp-nm"><bdi>(.*?)</bdi>', html, re.S)
if names:
    long_ = [n for n in names if "ماكسيموفيتش" in n]
    ck("4 the long name is written whole", bool(long_), str(names[:3]))
    ck("5 its number carries the phone class", bool(long_) and 'class="pp-no pp-no-l"' in long_[0],
       long_[0] if long_ else "")
    ck("6 a short name keeps its number everywhere",
       any('class="pp-no"' in n and "سعد" in n for n in names), str(names[-1:]))
    ck("7 the text still reads «number name» (the line-up image parses it)",
       all(re.match(r"^\d+ \S", re.sub(r"<[^>]+>", "", n)) for n in names), str(names[:2]))
else:
    ck("4 the fixture drew a pitch", False, html[:200])

idx = os.path.join(HERE, "dist", "index.html")
if os.path.exists(idx):
    h = open(idx, encoding="utf-8").read()
    m = re.search(r'<meta property="og:image" content="([^"]+)"', h)
    # since 2026-12-31 (item 16) a day with matches shares the day's card; the
    # banner stays for a day without one - never the old match collage
    ck("8 the home page's preview image is the day's card or the site banner",
       bool(m) and ("/og/day/day-" in m.group(1) or "/assets/og-banner.png" in m.group(1)), m.group(1) if m else "none")
else:
    print("skip 8: no dist/index.html (build first)")

print()
if fails:
    print(f"{len(fails)} FAILED:", fails)
    sys.exit(1)
print("all passed")
