# -*- coding: utf-8 -*-
r"""The reader's spelling of a club in what LEAVES the site (2026-12-03).

    python tests/test_shown_spelling.py      (from the repo root)

The feed writes «جلطة سراي», the reader «غلطة سراي». The pages were fixed by
shell.show_names; Facebook posts, cards and reels still said «جلطة». Now the
last step before a text goes out respells it - and nothing that matches or
stores a name does.
"""
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

from site_lib import clubs as CL                 # noqa: E402

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


def rd(*p):
    return io.open(os.path.join(*p), encoding="utf-8").read()


F, S = "جلطة سراي", "غلطة سراي"
ck("1 a caption: the name and its hashtag, every time it comes",
   CL.shown(f"⚽ هدف! {F} 1 - 0 فنربخشة\n{F} يتصدر\n#الجون #جلطة_سراي")
   == f"⚽ هدف! {S} 1 - 0 فنربخشة\n{S} يتصدر\n#الجون #غلطة_سراي")
ck("2 with a prefix glued to it («لجلطة سراي», «وجلطة سراي»)", CL.shown(f"هدف ل{F} و{F}") == f"هدف ل{S} و{S}")
ck("3 another text is returned as it is - «جلطة» alone is a word, not the club",
   CL.shown("اشتباه بجلطة وفحوصات") == "اشتباه بجلطة وفحوصات" and CL.shown("") == "" and CL.shown(None) == "")
ck("4 the feed's spelling stays the key everywhere else: the match tokens and the fold are untouched",
   CL.TEAM_SPELLINGS.get(S) == F and CL.DISPLAY_SPELLINGS == {F: S})

fb, cards, reel, live = rd("fb_post.py"), rd("fb_cards.py"), rd("fb_reel.py"), rd("liveposts.js")
ck("5 every post's text goes out through it: the photo caption, the text post and the link post (fb_post._marked)",
   "return shown(LT.tag_text(text, _TAG[0]))" in fb and "caption = _marked(caption)" in fb
   and '{"message": _marked(message), "access_token": token}' in fb and '"message": _marked(message), "link"' in fb)
ck("6 a result card's caption and a reel's caption too",
   "caption = shown(caption)" in cards and "description = shown(reel_caption(description))" in reel)
ck("7 the words DRAWN on every card and reel: the one shaping function", "get_display(_reshaper.reshape(shown(text)))" in cards)
others = [f for f in os.listdir(".") if f.endswith(".py") and f != "fb_cards.py" and "get_display(" in rd(f)]
ck("8 no card module shapes Arabic by itself, past that function", others == [], str(others))

import fb_post as FP                             # noqa: E402
FP._TAG[0] = "ft"
ck("9 the real function: the name respelt, the link marked",
   FP._marked(f"{F} فاز\nhttps://elgoon.com/m/5\n#جلطة_سراي") == f"{S} فاز\nhttps://elgoon.com/m/5?f=ft\n#غلطة_سراي")

ck("10 the Worker's live posts: one place, the call to Facebook itself",
   'for (const k of ["message", "caption"]) if (typeof params[k] === "string") params[k] = shown(params[k]);' in live)
js = ("import { shown, DISPLAY_SPELLINGS, goalMessage } from './liveposts.js';"
      "const g={id:5,h:'جلطة سراي',a:'فنربخشة',hs:1,as:0,c:'x'};"
      "const m=goalMessage(g,{p:'أوسيمين',m:'10'});"
      "console.log(JSON.stringify({t:DISPLAY_SPELLINGS, raw:m.includes('جلطة سراي'), out:shown(m)}));")
try:
    out = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=60)
    import json
    d = json.loads(out.stdout.strip().splitlines()[-1])
    ck("11 the same table in the Worker as in Python", d["t"] == CL.DISPLAY_SPELLINGS, str(d["t"]))
    ck("12 a goal post: built with the feed's name (the store and the dedup read it), sent with the reader's",
       d["raw"] and S in d["out"] and F not in d["out"] and "#غلطة_سراي" in d["out"] and "?f=goal" in d["out"], d["out"])
except Exception as e:                           # noqa: BLE001
    ck("11-12 node ran the Worker module", False, str(e)[:200])

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
