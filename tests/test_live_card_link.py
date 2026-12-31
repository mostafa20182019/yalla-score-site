# -*- coding: utf-8 -*-
"""The «مباشر الآن» card on the home page opens the SAME match page as the
row under it (user, 2026-12-31: بيراميدز v البنك الاهلي in the cup opened the
pair's league match of another day).

    python tests/test_live_card_link.py     (from the repo root, after a build)
"""
import io, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
fails = 0
def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    fails += not cond

src = io.open("site_pages/home.py", encoding="utf-8").read()
ck("one match a pair, whichever side is at home", "pair = frozenset((h, a))" in src)
ck("the pair's match nearest today is the one kept",
   "if pair in _pair_far and _pair_far[pair][0] <= _far(m):" in src and "fav_meta.pop(_pair_far[pair][1], None)" in src)
if os.path.exists("dist/index.html"):
    s = io.open("dist/index.html", encoding="utf-8").read()
    m = re.search(r"__favMeta\s*=\s*(\{.*?\});", s, re.S)
    meta = json.loads(m.group(1)) if m else {}
    pairs = [frozenset(k.split("|")) for k in meta]
    ck("built: no pair is in the table twice", len(pairs) == len(set(pairs)), str(len(pairs) - len(set(pairs))))
print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
