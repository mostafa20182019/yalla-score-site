# -*- coding: utf-8 -*-
"""The short-post test (2026-12-26, item 18 of the 12-25 review): for two
weeks half the articles (even id) go out short, counted as `art-short`.
fb_post.art_short / art_short_text / art_short_on."""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)
sys.stdout.reconfigure(encoding="utf-8")
import fb_post as fp      # noqa: E402

fails = []


def ck(name, ok):
    print(("  ok   " if ok else "  FAIL ") + name)
    if not ok:
        fails.append(name)


LONG = "\n".join(["العنوان", "", "سطر 1.", "سطر 2.", "سطر 3.", "سطر 4.", "سطر 5.", "",
                  "التحليل الكامل بالأرقام على الموقع 👇", "https://elgoon.com/m/1", "", "#الجون #الأهلي"])
short = fp.art_short_text(LONG)
ck("1 the first line, two facts, the count, the link, the hashtags - nothing rewritten",
   short == "العنوان\n\nسطر 1.\nسطر 2.\n\nعلى الموقع: 3 معلومات أخرى والتفاصيل الكاملة 👇\nhttps://elgoon.com/m/1\n\n#الجون #الأهلي")
ck("2 the count's Arabic forms", fp._more_facts(1) == "معلومة أخرى" and fp._more_facts(2) == "معلومتان أخريان"
   and fp._more_facts(10) == "10 معلومات أخرى" and fp._more_facts(11) == "11 معلومة أخرى")
ck("3 a post with one line to drop stays as written",
   fp.art_short_text("العنوان\nسطر 1.\nسطر 2.\nسطر 3.\nhttps://elgoon.com/a/1\n#الجون") is None)
ck("4 a post with no link is never cut", fp.art_short_text(LONG.replace("https://elgoon.com/m/1", "")) is None)
os.environ.pop("FB_ART_SHORT", None)
ck("5 switch off: nothing changes", fp.art_short(LONG, {"article_id": 1452}, "2026-12-28") == (LONG, False))
os.environ["FB_ART_SHORT"] = "on"
ck("6 on, inside the two weeks, an EVEN id: short", fp.art_short(LONG, {"article_id": 1452}, "2026-12-28") == (short, True)
   and fp.art_short(LONG, {"article_id": "1452"}, "2027-01-09")[1])
ck("7 an odd id stays long", fp.art_short(LONG, {"article_id": 1451}, "2026-12-28") == (LONG, False))
ck("8 the test ends by itself", fp.art_short(LONG, {"article_id": 1452}, "2027-01-10") == (LONG, False)
   and (fp.ART_SHORT_FROM, fp.ART_SHORT_UNTIL) == ("2026-12-26", "2027-01-09"))
ck("9 an id that is not a number stays long", fp.art_short(LONG, {"article_id": "x"}, "2026-12-28")[1] is False)
os.environ.pop("FB_ART_SHORT", None)
rd = lambda *p: io.open(os.path.join(HERE, *p), encoding="utf-8").read()      # noqa: E731
src = rd("fb_post.py")
ck("10 the short half is counted under its own name, link post included",
   '_TAG[0] = "art-short"' in src and '"link": _LT.tag_url(link, _TAG[0])' in src
   and '"art-short"' in re.search(r"export const VISIT_KINDS = \[(.*?)\];", rd("worker.js"), re.S).group(1))
import link_tag as LT      # noqa: E402
ck("11 the mark is a valid kind", LT.tag_url("https://elgoon.com/m/1", "art-short") == "https://elgoon.com/m/1?f=art-short")
ck("12 an edited post keeps its form", "msg, _ = FP.art_short(msg, a)" in rd("fb_update_posts.py"))
ck("13 both workflows hand the switch to the run",
   all(rd(".github", "workflows", w).count("FB_ART_SHORT: ${{ vars.FB_ART_SHORT }}") == 1 for w in ("fb-post.yml", "publish.yml")))
print(f"\n{len(fails)} FAILED" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
