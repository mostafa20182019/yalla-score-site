# -*- coding: utf-8 -*-
"""«آخر 5 · آخر 10 · آخر 15 · الكل» over a pair's results, with the tally of
what is shown (user, 2027-01-01). The behaviour itself: tests/test_h2h_range.mjs.

    python tests/test_h2h_range.py     (from the repo root)
"""
import glob, io, re, sys
sys.stdout.reconfigure(encoding="utf-8")
fails = 0
def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    fails += not cond
css = io.open("site_src/style.css", encoding="utf-8").read()
ck("a folded row takes no room (.h2h-g is a grid)", ".h2h-g[hidden]{display:none}" in css)
bad, seen = [], 0
for f in glob.glob("dist/h2h/*.html"):
    h = io.open(f, encoding="utf-8").read()
    i = h.find('id="h2h-all"')
    if i < 0:
        continue
    s = h[i:h.find("</section>", i)]
    w = re.findall(r'<li class="h2h-g" data-w="([abd])"', s)
    n = len(w)
    want = [str(k) for k in (5, 10, 15) if n > k]
    got = re.findall(r'class="gl-chip" data-n="(\d+)"', s)
    seen += bool(got)
    top = [int(x) for x in re.findall(r'class="h2h-cell[^"]*">.*?<b>(\d+)</b>', h[:i], re.S)[:3]]
    if got != (want + ["0"] if want else []) or [w.count("a"), w.count("d"), w.count("b")] != top \
            or n != s.count('class="h2h-g"') or ("h2h-rng'" in h) != bool(want) or "<li" in s and "h2h-g\" hidden" in s:
        bad.append((f, n, got, top))
if seen:
    ck(f"built: {seen} pages have the buttons their number of matches allows, every match is in the HTML, "
       "and all rows add up to the page's tally", not bad, str(bad[:3]))
print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
