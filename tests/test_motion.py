# -*- coding: utf-8 -*-
"""The three touches of 2026-12-31 (site_lib/motion.py): the goal moment, the
move between pages, the clubs' colours behind the match page's top row.
Run after a build: python tests/test_motion.py"""
import glob, io, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
from site_lib import motion as M

fails = 0
def ck(name, ok, extra=""):
    global fails
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok or not extra else f"  [{extra}]"))
    fails += 0 if ok else 1

rd = lambda p: io.open(p, encoding="utf-8").read()
live, leg = rd("site_src/snippets/live_js.html"), rd("site_src/legends.css")

print("1. the goal moment")
ck("the row is lit only when the score CHANGED between two replies", "if(popped){ flash(mid.querySelector('.score')); goalOn(e,prev,g); }" in live)
ck("only a number that ROSE is a goal (a goal taken back is not), and only in a live match",
   "var h=+g.hs>+p[1], a=+g.as>+p[2]; if(!h&&!a)return;" in live and "if(!p||!g.live)return;" in live)
ck("the side that scored carries the ball; the mark leaves by itself", ".mrow.goal-h .team.th>span::after,.mrow.goal-a .team.ta>span::after" in leg
   and "row.classList.remove('goal-on','goal-h','goal-a');},8000)" in live)
ck("no animation for a reader who asked for less motion", "@media(prefers-reduced-motion:reduce){.mrow.goal-on{animation:none}}" in leg)

print("2. the move between pages")
css = rd("dist/assets/style.css")
ck("the built sheet asks for it, inside the no-preference query only",
   "@media(prefers-reduced-motion:no-preference){@view-transition{navigation:auto}" in css and css.count("@view-transition") == 1)
ck("the dark theme's generator wrote no twin of it", "html[data-theme=dark] @view-transition" not in css and "html[data-theme=dark]{navigation" not in css)
home, mp = rd("dist/index.html"), rd(sorted(glob.glob("dist/m/*.html"))[0])
ck("the script is in <head> of every page, before the stylesheet", all(M.VT_JS in h and h.index(M.VT_JS) < h.index('rel="stylesheet"') for h in (home, mp)))
ck("a browser without the feature runs nothing", M.VT_JS.startswith("(function(){if(!('onpageswap' in window))return;"))
ck("a match page never names a second row (its top row holds the names)", M.VT_JS.count("!document.querySelector('.mp-hero')") == 2)
ck("names of an earlier move are taken off first", M.VT_JS.count("clr();") == 2)
ck("the top row's crests and score are named in CSS", all(f".mp-hero {s}{{view-transition-name:{n}}}" in css for s, n in
   ((".team.th img", "vt-h"), (".team.ta img", "vt-a"), (".mid", "vt-m"))))
ck("a list row links its page the way the script looks for it", bool(re.search(r'<a class="mstretch" href="/m/\d+"', home)))

print("3. the clubs' colours")
EG, ES, SA, LY = "Egyptian Premier League", "Primera Division", "Saudi Pro League", "Libyan Premier League"
ck("each side its own colour", M.hero_tint("الأهلي", "بيراميدز", EG) == "--kh:#c00c24;--ka:#172c69", M.hero_tint("الأهلي", "بيراميدز", EG))
ck("two reds: the home side's only", M.hero_tint("الأهلي", "الزمالك", EG) == "--kh:#c00c24", M.hero_tint("الأهلي", "الزمالك", EG))
ck("a white club is not its trim: its side stays plain", M.hero_tint("ريال مدريد", "برشلونة", ES) == "--ka:#004d98", M.hero_tint("ريال مدريد", "برشلونة", ES))
ck("a club the table lacks: nothing is guessed", M.hero_tint("زد", "سموحة", EG) == "")
ck("«الأهلي» of the Saudi league is green", M.hero_tint("الأهلي", "الهلال", SA).startswith("--kh:#0b8a3e"), M.hero_tint("الأهلي", "الهلال", SA))
ck("a name is not a club: Libya's «النصر» and «الهلال» get no colour", M.hero_tint("النصر", "الهلال", LY) == "", M.hero_tint("النصر", "الهلال", LY))
ck("no competition given: nothing is coloured", M.hero_tint("الأهلي", "بيراميدز") == "")
tinted = [p for p in glob.glob("dist/m/*.html") if 'class="mlist mp-hero" style="--k' in rd(p)]
ck("built match pages carry it, and a page without colours carries no style", 0 < len(tinted) < len(glob.glob("dist/m/*.html")), str(len(tinted)))
ck("the colour is laid over the row's own background (the dark theme keeps its surface)", ".mp-hero[style]>.mrow{background-image:linear-gradient(" in css)

print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
