#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The «انتهت الجولة» post's link never lands on a silent page.

2026-12-05 (the owner): he opened /calc/england?f=round-result and found
only the next round's choices. Picks live in the browser they were made in
and Facebook opens its own. A reader who comes from that post with no saved
picks is told so and sees the round's real scores; anyone else sees the page
as before.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")

bad = []


def ck(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        bad.append(name)


js = open(os.path.join(ROOT, "site_src", "snippets", "calc_js.html"), encoding="utf-8").read()
blk = js.split("if(!mine.length){", 1)[1].split("var rmax=", 1)[0] if "if(!mine.length){" in js else ""
import re                                 # noqa: E402
blk = re.sub(r"/\*.*?\*/", "", blk, flags=re.S)          # the code, not its comment
ck("1 the no-picks case has its own branch", bool(blk))
# 2026-12-22: any reader with no saved picks sees the box (the owner came through
# the leagues page and found nothing about the round that had just ended); the
# post's reader alone gets the scores open and the jump out of the app's browser
ck("2 the box is for any reader with no picks; the open list and the jump are the post's",
   "fromPost=/[?&]f=round-result(&|$)/.test(location.search);" in blk and "if(!dn.length) return;" in blk
   and "if(!tried&&fromPost)" in blk and "if(!fromPost){" in blk and "l0.hidden=true;" in blk)
ck("3 it says no picks are saved in this browser", "لا توجد اختيارات محفوظة لك على هذا المتصفح" in blk)
ck("4 it shows the round's real scores", "x[6]" in blk and "x[7]" in blk and "x[1]===rl" in blk)
ck("5 nothing to share: the image button is hidden", "s0.hidden=true" in blk)
ck("6 no word of prediction or prize in it", "توقّع" not in blk and "توقع" not in blk and "جائز" not in blk)
ck("7 the box is opened", "resBox.hidden=false" in blk)
push = open(os.path.join(ROOT, "site_src", "snippets", "push_js.html"), encoding="utf-8").read()
APP = r"/FBAN|FBAV|FB_IAB|Instagram|Line\/|; wv\)/"
ck("10 an app's own browser is told apart, by the same test as the notifications line", APP in blk and APP in push)
ck("11 on Android: a link that opens this very page in the phone's browser",
   "ob.href='intent://'+location.host+location.pathname+location.search+'#Intent;scheme=https;end';" in blk
   and "if(app0&&/Android/.test(ua0)){" in blk)
ck("12 on an iPhone: the words for the app's own menu, no dead button", "اضغط ⋯ ثم «فتح في المتصفح»" in blk)
ck("13 the page tries the jump itself, once a visit, and only where the button is",
   "sessionStorage.setItem('elgoonOpenTried','1')" in blk and "if(!tried&&fromPost) setTimeout(function(){ try{ location.href=ob.href; }" in blk
   and blk.index("if(app0&&/Android/.test(ua0)){") < blk.index("elgoonOpenTried"))
# 2026-12-22, the lost picks: a page older than the saved picks (another tab, or
# the one the browser brings back whole) wrote its memory over them on its first tap
_js = open(os.path.join(ROOT, "site_src", "snippets", "calc_js.html"), encoding="utf-8").read()
ck("15 every tap reads the saved picks again before it changes one",
   _js.count("sync();") == 3 and "function sync(){" in _js
   and _js.index("sync();\n          if(picks[m[0]]===o[0])".replace("\n", "\r\n" if "\r\n" in _js else "\n")) > 0
   and "function(){ sync(); picks={}; shared=false; save();" in _js)
ck("16 a page brought back whole is loaded again; a friend's shared picks stay in memory until his own tap",
   "if(e.persisted) location.reload();" in _js and "if(n){ picks=got; shared=true; }" in _js and "if(shared) return;" in _js)
ck("14 storage that cannot be written means no jump (never a loop)", "}catch(e){ tried=true; }" in blk)
css = open(os.path.join(ROOT, "site_src", "style.css"), encoding="utf-8").read()
ck("8 a hidden image button is really hidden", ".calc-shot[hidden]{display:none}" in css)
fb = open(os.path.join(ROOT, "story_events.py"), encoding="utf-8").read() + open(os.path.join(ROOT, "fb_post.py"), encoding="utf-8").read()
ck("9 the post still tags its link round-result", "round-result" in fb)

sys.exit(1 if bad else 0)
