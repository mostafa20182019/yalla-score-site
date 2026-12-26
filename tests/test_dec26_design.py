# -*- coding: utf-8 -*-
"""Designer's review of 2026-12-25, items 26 and 29 (built 12-26):
26 - a link preview of their own for the «حصاد» pages, «تحدّى صاحبك» and an
     article whose image is a placeholder (og_card.title / og_card.wrap);
29 - the header's search button on every page (site_lib/search_ui.py)."""
import io
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)
sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw      # noqa: E402
import og_card as OG                  # noqa: E402
from site_lib import search_ui as SU  # noqa: E402
from site_lib import shell as SH      # noqa: E402

fails = []


def ck(name, ok):
    print(("  ok   " if ok else "  FAIL ") + name)
    if not ok:
        fails.append(name)


rd = lambda *p: io.open(os.path.join(HERE, *p), encoding="utf-8").read()      # noqa: E731
tmp = tempfile.mkdtemp()

# ---- 26: the preview images
LONG = "شهاب الدين أحمد لاعب الأهلي السابق عارض بقاء مدرب الفريق بعد الخسارة أمام بيراميدز"
p = OG.title(LONG, os.path.join(tmp, "t.jpg"))
ck("26.1 a headline card is drawn, 1200x630", bool(p) and Image.open(p).size == (1200, 630))
FC = OG._fc()
d = ImageDraw.Draw(Image.new("RGB", (OG.W, OG.H)))
lines, f, sz = OG._lines(FC, d, LONG, "ExtraBold", 84, OG.X1 - OG.X0, 3, 460, min_size=60)
ck("26.2 a long headline keeps every word, on three lines or fewer",
   len(lines) <= 3 and " ".join(lines) == LONG and all(d.textlength(FC.ar(x), font=f) <= OG.X1 - OG.X0 for x in lines))
lines, f, sz = OG._lines(FC, d, " ".join(["كلمة"] * 80), "ExtraBold", 72, OG.X1 - OG.X0, 4, 460)
ck("26.3 a headline too long for the card ends with «…», never runs off it",
   len(lines) == 4 and lines[-1].endswith("…") and sz == 36)
ck("26.4 one word alone is one line", OG._lines(FC, d, "الأهلي", "ExtraBold", 84, 1000, 3, 460)[0] == ["الأهلي"])
p = OG.wrap("الأهلي", 2026, 40, 26, 8, 6, 76, 30, None, os.path.join(tmp, "w.jpg"))
ck("26.5 a club's year card is drawn without a crest too", bool(p) and Image.open(p).size == (1200, 630))
ck("26.6 the address stamp follows the words", OG.text_version("a") == OG.text_version("a") != OG.text_version("b")
   and len(OG.text_version("a")) == 8)
w, du, ar = rd("site_pages", "wrap.py"), rd("site_pages", "duel.py"), rd("site_pages", "articles.py")
ck("26.7 the club's «حصاد» page hands its card to the head, the numbers in the address",
   "og_card.wrap(" in w and "image=_img" in w and "?v={t['p']}-{t['w']}-{t['d']}-{t['l']}-{t['gf']}-{t['ga']}" in w)
ck("26.8 the «حصاد» index and «تحدّى صاحبك» get a headline card", w.count("og_card.title(") == 1 and "og_card.title(" in du
   and "image=_img" in du)
ck("26.9 an article with a placeholder or no image previews as its own headline",
   'str(img).lower().endswith(".svg")' in ar and "og_card.title(a[\"title\"]" in ar and "image=_og_img" in ar)
ck("26.10 the page itself still shows the article's own image", "img=img, img_sm=" in ar)
head = SH.head("t", "d", "https://elgoon.com/x", image="https://elgoon.com/og/wrap/2026/al-ahly.jpg?v=1")
ck("26.11 the head keeps a drawn card (not swapped for the banner)",
   'property="og:image" content="https://elgoon.com/og/wrap/2026/al-ahly.jpg?v=1"' in head)

# ---- 29: the header's search
h = SH.head("t", "d", "https://elgoon.com/")
ck("29.1 the button is in every page's header, hidden until the script runs",
   h.count('class="srch-btn head-bell" hidden') == 1 and h.index("srch-btn") < h.index("</header>")
   and 'aria-label="بحث"' in SU.BUTTON)
ck("29.2 it stands before the star, the bell and the theme switch", h.index("srch-btn") < h.index("my-star"))
app = SH.app_js() if hasattr(SH, "app_js") else ""
ck("29.3 its script is in the site's one script file", "querySelector('.srch-btn')" in app and "b.hidden=false" in SU.JS)
ck("29.4 it reads the same index as the home page's box, once", SU.JS.count("fetch('/search.json')") == 1
   and "fetch('/search.json')" in rd("site_src", "snippets", "matches_js.html"))
ck("29.5 names are matched as the home page matches them",
   "replace(/[أإآ]/g,'ا').replace(/ة/g,'ه').replace(/ى/g,'ي').toLowerCase()" in SU.JS
   and "replace(/[أإآ]/g,'ا').replace(/ة/g,'ه').replace(/ى/g,'ي').toLowerCase()" in rd("site_src", "snippets", "matches_js.html"))
ck("29.6 Escape and a tap outside close it; Enter opens the first hit",
   "e.key==='Escape'" in SU.JS and "e.target===pop" in SU.JS and "e.key==='Enter'" in SU.JS)
ck("29.7 hits are written as text, never as markup", "innerHTML" not in SU.JS and "textContent" in SU.JS)
css = rd("site_src", "style.css")
ck("29.8 the styles are in the stylesheet, a closed box takes no room",
   ".srch-pop[hidden]{display:none}" in css and css.count(".srch-pop{position:fixed") == 1)
ck("29.9 six buttons still fit a narrow phone", "@media(max-width:380px)" in css)
js = os.path.join(tmp, "s.js")
io.open(js, "w", encoding="utf-8").write(SH._js_body(SU.JS))
try:
    r = subprocess.run(["node", "--check", js], capture_output=True, text=True, timeout=60)
    ck("29.10 the script parses (node --check)", r.returncode == 0)
except FileNotFoundError:
    print("  skip 29.10 (no node here)")
print(f"\n{len(fails)} FAILED" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
