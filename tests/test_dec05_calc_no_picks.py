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
ck("2 only for a reader of the round-result post",
   "if(!/[?&]f=round-result(&|$)/.test(location.search)||!dn.length) return;" in blk)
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
   "sessionStorage.setItem('elgoonOpenTried','1')" in blk and "if(!tried) setTimeout(function(){ var go=function(){ try{ location.href=ob.href; }catch(e){} };" in blk
   and blk.index("if(app0&&/Android/.test(ua0)){") < blk.index("elgoonOpenTried"))
ck("14 storage that cannot be written means no jump (never a loop)", "}catch(e){ tried=true; }" in blk)
# 2026-12-08: the jump carries a ticket, and the box for a code is offered
ck("15 the jump asks for a ticket when the sync script is there, and goes plain when it is not",
   "var S=window.elgoonSync; if(S&&S.ticketed) S.ticketed(ob,go); else go(); },600);" in blk)
ck("16 the no-picks case offers the link by hand, in every browser",
   "n0.appendChild(el('span','sync-slot'));" in blk
   and blk.index("sync-slot") < blk.index("if(app0&&/Android/.test(ua0)){"))
css = open(os.path.join(ROOT, "site_src", "style.css"), encoding="utf-8").read()
ck("8 a hidden image button is really hidden", ".calc-shot[hidden]{display:none}" in css)
fb = open(os.path.join(ROOT, "story_events.py"), encoding="utf-8").read() + open(os.path.join(ROOT, "fb_post.py"), encoding="utf-8").read()
ck("9 the post still tags its link round-result", "round-result" in fb)

sys.exit(1 if bad else 0)
