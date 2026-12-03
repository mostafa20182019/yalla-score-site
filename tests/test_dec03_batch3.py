# -*- coding: utf-8 -*-
r"""Items 21-28 of the 2026-12-03 review (the owner's own decisions).

    python tests/test_dec03_batch3.py      (from the repo root; the built-site part needs a build)

21  Facebook's first line: the story for an even match id, the title for an odd one
23  a reel's page goes in a first comment (the caption stays its title)
24  every caption link is marked ?f=<kind>, and the Worker counts the visit
25  the AdSense script is added after the reader's first move, not in the head
26  button and empty-state wording
28  «لو فاز اليوم»: what a win does to the top, only when it is certain
(22 and 27 are switches and a list the owner keeps - nothing to test here)
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

import link_tag as LT                           # noqa: E402
import fb_reel as FR                            # noqa: E402
from site_lib import prefacts as PF             # noqa: E402

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


def rd(*p):
    return io.open(os.path.join(*p), encoding="utf-8").read()


worker, live, fb = rd("worker.js"), rd("liveposts.js"), rd("fb_post.py")

print("24. which post brought the visit")
ck("a link is marked before its fragment, a marked one keeps its mark, a file is never marked",
   LT.tag_url("https://elgoon.com/calc/egypt#r=10", "round-scenario") == "https://elgoon.com/calc/egypt?f=round-scenario#r=10"
   and LT.tag_url("https://elgoon.com/a/7?f=art", "ft") == "https://elgoon.com/a/7?f=art"
   and LT.tag_url("https://elgoon.com/media/x.jpg", "art") == "https://elgoon.com/media/x.jpg"
   and LT.tag_url("https://elgoon.com/m/5?x=1", "goal") == "https://elgoon.com/m/5?x=1&f=goal")
ck("in a caption: every site link, the full stop after it left outside, another site's link untouched",
   LT.tag_text("أ https://elgoon.com/m/5. ب https://example.com/x ج https://elgoon.com", "ft")
   == "أ https://elgoon.com/m/5?f=ft. ب https://example.com/x ج https://elgoon.com/?f=ft")
ck("a kind that is not a plain short word marks nothing", LT.tag_url("https://elgoon.com/m/5", "x y") == "https://elgoon.com/m/5"
   and LT.tag_text("https://elgoon.com/m/5", "") == "https://elgoon.com/m/5")
ck("every post goes out through the two functions that mark it; an event under its own kind, an article as «art»",
   "caption = _marked(caption)" in fb and '{"message": _marked(message), "access_token": token}' in fb
   and '_TAG[0] = str(ev.get("kind") or "fb")[:24]' in fb and '_TAG[0] = "art"' in fb)
ck("the live posts mark their own link: goal, half-time, second half, kick-off, full time, line-ups",
   all(f"?f={k}" in live for k in ("goal", "ht", "sh", "ko", "ft", "xi")) and live.count("${SITE}/m/${g.id}?f=") == 6)
kinds = re.search(r"export const VISIT_KINDS = \[(.*?)\];", worker, re.S).group(1)
import story_events as SE                       # noqa: E402
ck("the Worker counts every kind the posts can carry - and nothing else by name",
   all(f'"{k}"' in kinds for k, _ in SE.DETECTORS) and all(f'"{k}"' in kinds for k in ("fb", "art", "card", "goal", "ft", "reel", "img"))
   and 'return "f:" + (VISIT_KINDS.includes(f) ? f : "other");' in worker)
ck("the count never delays or changes the page", "ctx.waitUntil(countVisit(env, vk))" in worker
   and worker.index("ctx.waitUntil(countVisit(env, vk))") < worker.index("return assetResponse(await env.ASSETS.fetch(request), url);\n  },"))

print("23. a reel's way to the site")
ck("the link is the one the full caption named, marked «reel»; none named = the home page",
   FR.reel_link("عنوان\nالتفاصيل: https://elgoon.com/m/55.\n#الجون") == "https://elgoon.com/m/55?f=reel"
   and FR.reel_link("عنوان بلا رابط") == "https://elgoon.com/?f=reel")
calls = []
cid = FR.link_comment("T", "99", "x https://elgoon.com/standings/egypt", post=lambda u, f: calls.append((u, f)) or {"id": "c1"})
ck("it is posted as a comment on the reel itself, by the page", cid == "c1" and calls[0][0].endswith("/99/comments")
   and "https://elgoon.com/standings/egypt?f=reel" in calls[0][1]["message"])


def boom(u, f):
    raise OSError("403")


ck("a refused or failed comment never fails the reel", FR.link_comment("T", "99", "x", post=boom) is None
   and FR.link_comment("T", "99", "x", post=lambda u, f: {"error": "no"}) is None)
ck("the caption is still the reel's title only (the owner's rule of 2026-11-23)",
   "https://elgoon.com" not in FR.reel_caption("عنوان الريل\nسطر ثانٍ https://elgoon.com/m/1\n#الجون"))
ck("the comment is asked after the reel is published", rd("fb_reel.py").index('"video_state": "PUBLISHED"') < rd("fb_reel.py").index("link_comment(token, vid, full_text)"))

print("21. the first line on Facebook")
mp = rd(".github", "prompts", "match-article.md")
ck("an even match id opens with the story, an odd one with the title; the title field never changes",
   "when $MATCH_ID is an EVEN number, line 1 is the piece's strongest FACT" in mp
   and "An ODD $MATCH_ID keeps line 1 = the title exactly as before" in mp and "The `title` field itself NEVER changes" in mp)

print("25. the AdSense script")
sh = rd("site_lib", "shell.py")
ck("the head names the account in a meta tag and holds no <script src> to the ad server",
   '<meta name="google-adsense-account" content="{ADSENSE_CLIENT}">' in sh
   and '<script async src="https://pagead2.googlesyndication.com' not in sh)
ck("the script is added on the first scroll / touch / key / mouse move, or after five seconds - once",
   '["scroll","touchstart","keydown","mousemove"]' in sh and "setTimeout(go,5000)" in sh and "if(done)return;done=true;" in sh)

print("26. words")
shot = rd("site_src", "snippets", "shot_js.html")
ck("the image dialog: «شارك الصورة», «احفظ الصورة»; the sheet: «اعرض توقعاتي في صورة», «اضغط على فريق لتبدأ»",
   all(w in shot for w in (">شارك الصورة<", ">احفظ الصورة<", "'اعرض توقعاتي في صورة'", "'اضغط على فريق لتبدأ'")))
ck("the buttons on tables and facts say what a tap does: «شارك كصورة»",
   "<span>شارك كصورة</span>" in rd("site_lib", "tables.py") and "<span>شارك كصورة</span>" in rd("site_lib", "prefacts.py"))

print("28. what a win does to the top")
T = lambda rows: [{"team": t, "pts": p, "played": n} for t, p, n in rows]      # noqa: E731
lv = PF.stake_facts("الزمالك", "مولودية الجزائر", T([("مولودية الجزائر", 3, 1), ("الزمالك", 3, 1), ("ج", 0, 1), ("د", 0, 1)]), "المجموعة ب")
ck("level on top, everyone else behind: the winner is alone on top",
   len(lv) == 1 and "متساويان في 3 نقاط في صدارة المجموعة ب" in lv[0][1] and "الفائز منهما ينفرد بالصدارة" in lv[0][1], str(lv))
ch = PF.stake_facts("أ", "ب", T([("أ", 20, 9), ("ب", 18, 9), ("ج", 15, 9), ("د", 3, 9)]), "الدوري")
ck("the leader against the side within three points and ahead of the rest: a win takes the chaser to the top",
   len(ch) == 1 and "ب يتأخر عن أ متصدر الدوري بـنقطتين" in ch[0][1], str(ch))
ck("nothing is said unless it is certain: a third side level, three points apart, a chaser not clear of the rest",
   PF.stake_facts("أ", "ب", T([("أ", 20, 9), ("ب", 20, 9), ("ج", 20, 9)]), "x") == []
   and PF.stake_facts("أ", "ب", T([("أ", 21, 9), ("ب", 18, 9), ("ج", 10, 9)]), "x") == []
   and PF.stake_facts("أ", "ب", T([("أ", 21, 9), ("ب", 19, 9), ("ج", 19, 9)]), "x") == [])
ck("nothing when the sides have not all played the same number of matches, or a side is not in the table",
   PF.stake_facts("أ", "ب", T([("أ", 20, 9), ("ب", 20, 9), ("ج", 10, 8)]), "x") == []
   and PF.stake_facts("أ", "ز", T([("أ", 20, 9), ("ب", 20, 9), ("ج", 10, 9)]), "x") == []
   and PF.stake_facts("أ", "ب", T([("أ", 0, 0), ("ب", 0, 0), ("ج", 0, 0)]), "x") == [])
ck("no forecast and no betting word in the sentence", not any(w in lv[0][1] + ch[0][1] for w in ("توقع", "توقّع", "مرشح", "اكسب")))

print("the built site")
if os.path.exists(os.path.join("dist", "index.html")):
    h = rd("dist", "index.html")
    ck("a built page: the account meta, the late loader, no ad script tag in the head",
       'name="google-adsense-account"' in h and "setTimeout(go,5000)" in h and '<script async src="https://pagead2' not in h)

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
