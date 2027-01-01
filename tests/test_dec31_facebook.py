# -*- coding: utf-8 -*-
"""The Facebook items of the five-agent review of 2026-12-31 (list items 31 to
35): what was built, held by a check each.

    python tests/test_dec31_facebook.py     (from the repo root)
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

import fb_post as P
import fb_reel as FR

print("31. a live card's link says what the page adds")
g = {"id": 5, "h": "الأهلي", "a": "الزمالك", "hs": 1, "as": 0, "c": 0, "d": "2026-12-31"}
ev = {"p": "زيزو", "m": "55", "s": "h"}
goal, ht, ft, ko = (P.goal_caption(g, ev), P.whistle_caption("ht", g, [ev]), P.whistle_caption("ft", g, [ev]),
                    P.whistle_caption("ko", g, []))
ck("the goal card no longer says «المباراة لحظة بلحظة»",
   "كل أحداث المباراة دقيقة بدقيقة: https://elgoon.com/m/5" in goal and "لحظة بلحظة" not in goal)
ck("half-time names the half", "ما حدث في الشوط الأول دقيقة بدقيقة: https://elgoon.com/m/5" in ht)
ck("kick-off and full-time keep theirs (they were not the weak ones)",
   "المباراة لحظة بلحظة: " in ko and "تفاصيل المباراة والهدافون: " in ft)
ck("every live kind has a sentence", set(P.LIVE_LINK_SAY) == {"xi", "ko", "sh", "goal", "ht", "ft"})
js = src("liveposts.js")
ck("the Worker's text fallback writes the same sentences",
   all(f"{P.LIVE_LINK_SAY[k]}: ${{SITE}}/m/${{g.id}}?f={k}" in js for k in ("goal", "ht", "sh", "ko", "ft", "xi")))

print("32. a reel's link comment")
ck("each kind of reel has its own sentence, an unknown one the general",
   FR.reel_say("reel-day") != FR.reel_say("reel-h2h") and FR.reel_say("reel") == FR.REEL_LINK_SAY
   and set(FR.REEL_SAY) == set(FR.REEL_KINDS.values()))
calls = []
_argv = sys.argv[0]
sys.argv[0] = "table_reel.py"
try:
    FR.link_comment("T", "9", "x https://elgoon.com/standings/egypt", post=lambda u, f: calls.append(f) or {"id": "c"})
finally:
    sys.argv[0] = _argv
ck("the comment carries that sentence and the reel's own page",
   calls and calls[0]["message"] == "جدول الترتيب كاملًا: https://elgoon.com/standings/egypt?f=reel-table", str(calls))

print("33 + 34. the round's result and the question")
ss = src("story_social.py")
ck("the round's result opens on «رصيدك في {league}» and links under that name",
   'lines = [f"📊 رصيدك في {SE.comp_label(comp)} تحدّث بعد الجولة {rn}: كم نتيجة أصبت؟",' in ss
   and '"رصيدك في الدوري",' in ss)
ck("the question links the league's results, when the league has a page",
   '_hint = f"{SE.SITE}/fixtures/{_CS[comp]}" if _CS.get(comp) else None' in ss)
import story_events as SE
e = SE.event("goon-question", "2026-12-31", "سؤال الجون", ["❓ سؤال الجون"], "https://elgoon.com/fixtures/egypt",
             "ابحث عن الإجابة في نتائج الدوري المصري", ["#سؤال_الجون"])
ck("the link is the line before the tags",
   e["text"].split("\n")[-2] == "ابحث عن الإجابة في نتائج الدوري المصري: https://elgoon.com/fixtures/egypt")

print("35. «حصاد» on Facebook")
import wrap_posts as WP
w = {"tot": {"p": 40, "w": 26, "d": 8, "l": 6, "gf": 76, "ga": 30}, "last": "2026-12-28", "clean": 20,
     "top": ["حسين الشحات"], "top_goals": 10, "biggest": [], "win_run": None, "unbeaten": None, "month": None, "finals": []}
t = WP.post_text("الأهلي", "al-ahly", 2026, w, "#الأهلي")
from site_lib import yearwrap as YW
ck("every fact line of the post is one of the page's own sentences",
   all(l in YW.facts("الأهلي", 2026, w, over=YW.year_over(2026)) for l in t.split("\n")[2:7]))
ck("the link goes to the club's wrap page with its own tag",
   "https://elgoon.com/wrap/2026/al-ahly?f=wrap" in t and '"wrap"];' in src("worker.js"))
ck("«للأهلي», not «لـالأهلي»", "ما أفضل مباراة للأهلي في 2026؟" in t
   and "ما أفضل مباراة لريال مدريد في 2026؟" in WP.post_text("ريال مدريد", "real-madrid", 2026, w))
ck("the script posts nothing: it writes files the owner posts by hand",
   "urlopen" not in src("wrap_posts.py") and "FB_PAGE_TOKEN" not in src("wrap_posts.py"))
ck("the tag is marked once, not twice", P._marked("x https://elgoon.com/wrap/2026/al-ahly?f=wrap").count("f=") == 1)
ck("both Saudi clubs are in the year's list", {"al-hilal-saudi", "al-nassr"} <= set(__import__("year_wrap").CLUBS))
print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
