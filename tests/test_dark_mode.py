# -*- coding: utf-8 -*-
"""«الوضع الليلي» (2026-11-27): the dark theme is generated from the light
stylesheet (site_lib/dark.py) and the reader switches it on.

    python tests/test_dark_mode.py     (from the repo root)
"""
import colorsys, io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
from site_lib import dark as D

fails = 0
def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    fails += not cond

def L(c):
    return D.lightness(c)

# ---------------------------------------------------------------- the colour rules
ck("1 a light surface becomes a dark one; white lands on the card's slate, not a flat grey",
   L(D.surface("#fff")) < 0.2 and L(D.surface("#f1f5f9")) < 0.25 and D.surface("#fff") == D.surface("white")
   and colorsys.rgb_to_hls(*D._rgba(D.surface("#fff"))[:3])[2] > 0.2, D.surface("#fff"))
ck("2 a tint stays a shade apart from the card, so a hover or a stripe still shows",
   L(D.surface("#fff")) < L(D.surface("#f8fafc")) < L(D.surface("#e2e8f0")))
ck("3 a pastel chip keeps its colour, dark", D.surface("#dcfce7") != D.surface("#fee2e2") and L(D.surface("#fee2e2")) < 0.3)
ck("4 a mid or saturated surface is left (the blue button, the yellow card)",
   D.surface("#1f94d3") == "#1f94d3" and D.surface("#fbbf24") == "#fbbf24" and D.surface("#0b1220") == "#0b1220")
ck("5 dark text becomes light text of its hue; light text is left",
   L(D.text("#0f172a")) > 0.8 and L(D.text("#15803d")) > 0.6 and D.text("#fff") == "#fff" and D.text("#94a3b8") == "#94a3b8")
ck("6 a translucent colour is never touched (it sits over a photo or the blue header)",
   D.surface("rgba(255,255,255,.85)") == "rgba(255,255,255,.85)" and D.text("rgba(15,23,42,.6)") == "rgba(15,23,42,.6)")

# ---------------------------------------------------------------- one rule
r = D.rule(".card", "background:#fff;border:1px solid #e2e8f0;color:#0f172a;padding:4px")
ck("7 a rule's twin holds only what changed, under the theme", r.startswith("html[data-theme=dark] .card{") and "padding" not in r
   and r.count(":") == 3, r)
ck("8 every selector of a list gets the theme", D.rule(".a,.b", "background:#fff").startswith("html[data-theme=dark] .a,html[data-theme=dark] .b{"))
ck("9 nothing to change: no rule", D.rule(".x", "display:flex;color:#fff;background:#1f94d3") == "")
y = D.rule(".badge", "background:#fbbf24;color:var(--ink)")
ck("10 text on a surface we keep light stays dark - written in when the rule relied on the page's ink",
   y == "html[data-theme=dark] .badge{color:#0f172a}" and D.rule(".b2", "background:#fbbf24") == "html[data-theme=dark] .b2{color:#0f172a}", y)
ck("11 a link colour from the theme's blue turns light on the dark surface, with or without a fallback",
   D.rule(".l", "color:var(--green-d)") == "html[data-theme=dark] .l{color:#6cc0ee}"
   and D.rule(".l", "color:var(--green-d, #15658f)") == "html[data-theme=dark] .l{color:#6cc0ee}")
ck("12 the footer and what sits over a photo are left", D.rule(".site-foot", "background:#fff") == "" and D.rule(".hero-t", "color:#0f172a") == "")
ck("13 a data: image is not read as colours", D.rule(".i", 'background:url("data:image/svg+xml;utf8,<svg fill=\'#fff\'/>") #fff') == "")
ck("14 a class the scripts put on <html> itself joins the theme on the same element",
   D.rule(".shot-on .comp-shot", "background:#fff").startswith("html[data-theme=dark].shot-on .comp-shot{")
   and D.rule(".shot-only", "background:#fff").startswith("html[data-theme=dark] .shot-only{"))

# ---------------------------------------------------------------- the sheet
css = ".a{background:#fff}@media(max-width:600px){.a{color:#0f172a}.b{display:none}}@keyframes k{from{background:#fff}to{background:#000}}"
d = D.dark_css(css)
ck("15 the theme's variables come first, with color-scheme", d.startswith("html[data-theme=dark]{--ink:") and "color-scheme:dark}" in d)
ck("16 a media query keeps its wrapper; an empty one and @keyframes give nothing",
   "@media(max-width:600px){html[data-theme=dark] .a{color:" in d and "keyframes" not in d and ".b" not in d, d)
from site_lib.text import css_min
real = css_min(io.open("site_src/style.css", encoding="utf-8").read())
dk = D.dark_css(real)
ck("17 the real sheet: balanced braces, every rule under the theme, a few hundred rules",
   dk.count("{") == dk.count("}") and 250 < dk.count("html[data-theme=dark]") < 900
   and not re.search(r"(^|})(?!html\[data-theme=dark\]|@media|@supports|html\[data-theme=dark\])[^@}]", dk.replace("}}", "}")), str(dk.count("html[data-theme=dark]")))
ck("18 the light sheet is not changed by a byte: the theme is added after it",
   "dark_css(_css)" in io.open("site_pages/files.py", encoding="utf-8").read() and "data-theme" not in real)

# ---------------------------------------------------------------- the colour pass of 2026-12-01
def _lum(c):
    a = [(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4) for v in D._rgba(c)[:3]]
    return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2]
def CR(a, b):
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)
card = D.surface("#fff")
ck("25 the slate, the live red and #dc2626 as TEXT reach 4.5:1 on a card (they stayed as written: 3.5:1)",
   all(CR(D.text(c), card) >= 4.5 for c in ("#64748b", "#e11d48", "#dc2626")) and D.LIVE_TXT == D.text("#e11d48")
   and D.rule(".l", "color:var(--live)") == "html[data-theme=dark] .l{color:%s}" % D.LIVE_TXT
   and D.rule(".l", "background:var(--live)") == "", D.text("#64748b"))
ck("26 the card variable is the tone a white card gets; the «قادمة» pill carries white text at 4.5:1",
   "--card:%s;" % card in D.VARS and CR("#fff", re.search(r"--up:(#\w+)", D.VARS).group(1)) >= 4.5)
st = D.dark_css(".chip{background:#fff;color:#0f172a;border:1px solid #e2e8f0}"
                ".chip.is-on{background:var(--green-d);color:#fff;border-color:var(--green-d)}"
                ".chip.plain{background:none}.other.is-on{background:var(--green-d)}.chip::before{background:red}")
ck("27 a state a light rule paints without a colour we move is written again, or the twin of its base rule outranks it",
   "html[data-theme=dark] .chip.is-on{background:var(--green-d);color:#fff;border-color:var(--green-d)}" in st
   and "html[data-theme=dark] .chip.plain{background:none}" in st, st)
ck("27b only where a twin reaches it: another class, a pseudo-element and the rule alone are left",
   ".other" not in st and "::before" not in st and D.rule(".chip.is-on", "background:var(--green-d);color:#fff") == "")
ck("27c written in the rule's own place, so the dark rules follow one another as the light ones do",
   st.index(".chip{") < st.index(".chip.is-on{") < st.index(".chip.plain{"))
ck("28 the focus ring takes the light link blue; a selector list is split outside brackets only",
   D.rule(":is(a,button):focus-visible", "outline:2px solid var(--green-d)")
   == "html[data-theme=dark] :is(a,button):focus-visible{outline:2px solid %s}" % D.LINK and CR(D.LINK, card) >= 3)
ck("29 the hand-written rules ride at the end, each under the theme",
   dk.endswith(D.EXTRA) and D.EXTRA.count("{") == D.EXTRA.count("html[data-theme=dark]"))

# ---------------------------------------------------------------- the switch
sh = io.open("site_lib/shell.py", encoding="utf-8").read()
ck("19 the choice is read in <head>, before the stylesheet: no white flash",
   sh.index("<script>{_DARK.HEAD_JS}</script>") < sh.index('<link rel="stylesheet" href="/assets/style.css'))
ck("20 opt-in only: the theme never follows the device by itself",
   "prefers-color-scheme" not in real and "prefers-color-scheme" not in D.HEAD_JS and "prefers-color-scheme" not in D.BUTTON_JS)
ck("21 the button is hidden until the script finds storage it can use; the script is in app.js",
   " hidden " in D.BUTTON and "{_DARK.BUTTON}" in sh and "_js_body(_DARK.BUTTON_JS)" in sh and "b.hidden=false" in D.BUTTON_JS)
ck("21b it sits in the header beside the bell, drawn as the bell is - not in the footer (user, 2026-11-29)",
   'class="theme-btn head-bell"' in D.BUTTON and sh.index("{push_bell}") < sh.index("{_DARK.BUTTON}") < sh.index("</header>")
   and sh.count("{_DARK.BUTTON}") == 1)
ck("21c an icon alone, so the words are in aria-label and title, and follow the state",
   'aria-label="الوضع الليلي"' in D.BUTTON and "b.setAttribute('aria-label',t); b.title=t;" in D.BUTTON_JS)
ck("22 the script fails quietly without storage and keeps the choice under one key",
   "catch(e){ return; }" in D.BUTTON_JS and D.BUTTON_JS.count("'theme'") == 2 and "getItem('theme')==='dark'" in D.HEAD_JS)

dist = os.path.join(os.getcwd(), "dist")
if os.path.isfile(os.path.join(dist, "assets", "style.css")):
    built = io.open(os.path.join(dist, "assets", "style.css"), encoding="utf-8").read()
    home = io.open(os.path.join(dist, "index.html"), encoding="utf-8").read()
    ck("23 the built stylesheet carries the theme once, after the light rules",
       built.count("html[data-theme=dark]{--ink:") == 1 and built.index("html[data-theme=dark]{") > len(built) * 0.6)
    ck("24 every page has the head script and the header's button, before </header>",
       "getItem('theme')==='dark'" in home and 'class="theme-btn head-bell"' in home
       and home.index('class="theme-btn head-bell"') < home.index("</header>"))
# 2026-12-31, the eye-comfort pass the owner chose from a before/after sample
def _lum(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
def _cr(a, b):
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)
_v = dict(x.split(":") for x in D.VARS.split(";"))
ck("40 the ink on a card reads between 11:1 and 13:1 - clear, without the glare of 14:1",
   11 <= _cr(_v["--ink"], _v["--card"]) <= 13, "%.1f" % _cr(_v["--ink"], _v["--card"]))
ck("41 headings and the table's numbers take the ink; the blue is left to links",
   all(f"html[data-theme=dark] {x}{{color:var(--ink)}}" in D.EXTRA for x in (".page-h", ".a-body h2", ".lt-n", "summary")))
ck("42 the header is a shade deeper, and white still reads on it",
   "html[data-theme=dark] .site-head{background:linear-gradient(90deg,#114f72,#135d8a)}" in D.EXTRA and _cr("#ffffff", "#135d8a") >= 4.5)
_real = open("site_src/style.css", encoding="utf-8").read()
ck("43 the crest is lifted off the row in both themes, and no shadow is put on a team's name",
   ".mrow .team img{filter:drop-shadow(0 4px 3px rgba(15,23,42,.38));transform:translateY(-2px)}" in _real
   and "html[data-theme=dark] .mrow .team img{filter:drop-shadow(0 4px 4px rgba(0,0,0,.8))}" in D.EXTRA
   and not re.search(r"\.team[^{]*(bdi|span)[^{]*\{[^}]*text-shadow", _real))
print("ALL OK" if not fails else f"{fails} FAILED")
_js = open("site_src/snippets/team_card_js.html", encoding="utf-8").read()
_dk = open("site_lib/dark.py", encoding="utf-8").read()
_R = ".mlist:not(.mp-hero)>.mrow"
ck("44 three taps: the middle of a list row reads as a button, a result and a kick-off time alike - not on the match page's top row",
   f"{_R}:has(.mstretch) .mid>.score,{_R}:has(.mstretch) .mid>.ko{{display:inline-block;background:#eaf2fa;border-radius:999px" in _real)
ck("45 three taps: only a crest that opens a card gets the ring, and a press shades the team alone or the whole row",
   f"{_R} .team[data-ti] img{{background:#fff;border-radius:50%" in _real
   and f"{_R} .team[data-ti]:active{{background:#dcebf9" in _real and f"{_R}:has(.mstretch:active){{background:#eef4fa}}" in _real)
ck("46 three taps: each part has its dark twin", all(x in _dk for x in
   (".mid>{x}{{background:#1c3147", ".team[data-ti] img{{background:#22344a", ".team[data-ti]:active{{background:#1f4466", ".tap-hint{background:#2b2714")))
ck("47 the hint: three visits at most, ended for good by the x or the first tap, never without storage, only above a row that has both kinds of tap",
   "if(n>=3) return;" in _js and "put(9);" in _js and "catch(_){ return; }" in _js
   and "rows[i].offsetParent&&rows[i].querySelector('.mstretch')&&rows[i].querySelector('.team[data-ti]')" in _js
   and "e.target.closest('.mrow .team[data-ti],.mrow .mstretch')" in _js)

_G = ".mlist>.mrow:has(.mgoals .mg)"
ck("48 phone: in a row with a highlights link the star shares the scorers' line and the away side keeps room for it",
   _G + " .mrow-star.has-hl{align-self:start;justify-self:end;width:26px;height:24px;transform:translateY(11px)}" in _real
   and _G + ":has(.mrow-star.has-hl) .mgoals{grid-row:2}" in _real
   and _G + ":has(.mrow-star.has-hl) .mgoals .mg-side:last-child{padding-inline-end:28px}" in _real)
ck("49 phone: no scorers - the star goes under the link, in its cell, still no line of its own",
   ".mlist>.mrow:not(:has(.mgoals .mg)) .mrow-star.has-hl{grid-area:hl;align-self:end;height:22px}" in _real
   and ".mlist>.mrow:not(:has(.mgoals .mg)):has(.mrow-star.has-hl) .mhl{align-self:start;padding-bottom:22px}" in _real)

sys.exit(1 if fails else 0)
