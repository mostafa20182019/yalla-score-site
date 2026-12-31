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
# 2026-12-31 (design item 20): «تحدّى صاحبك» moved from the headline card to its own (og_card.challenge)
ck("26.8 the «حصاد» index gets a headline card, «تحدّى صاحبك» its own card", w.count("og_card.title(") == 1
   and "og_card.challenge(" in du and "image=_img" in du)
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

# ---- 30: /news - the facts box after the first three articles
from site_lib.render import render, Markup      # noqa: E402
import re                                       # noqa: E402


def news(n, f="<F>"):
    rows = [dict(href=f"/a/{i}", th="", kl="", k="", title=f"T{i}", summary="s", byline="b", when="") for i in range(n)]
    h = render("news_archive.html", page_head="", h1="h", crumbs=False, rows=rows, pager=None, facts=Markup(f),
               sections=[], page_foot="")
    return re.sub(r'<a class="al-row".*?</a>', "R", h)


ck("30.1 the facts box follows the third article", '<div class="alist">RRR</div><F><div class="alist">RR</div>' in news(5))
ck("30.2 three articles or fewer: the box follows the list", news(3).endswith('<div class="alist">RRR</div><F>')
   and news(2).endswith('<div class="alist">RR</div><F>'))
ck("30.3 no box: one list, as before", '<div class="alist">RRRRR</div>' in news(5, "") and news(5, "").count("alist") == 1)
ck("30.4 the box is written once whatever the count", all(news(n).count("<F>") == 1 for n in (0, 1, 3, 4, 9)))

# ---- 28: the poster's crest fills its disc
import fb_cards as FCM                           # noqa: E402
small = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
ImageDraw.Draw(small).ellipse([10, 10, 110, 110], fill=(200, 0, 0, 255))
_real = FCM.crest_image
FCM.crest_image = lambda url, size: (lambda c: (c.paste(small, ((size - 120) // 2, (size - 120) // 2), small), c)[1])(
    Image.new("RGBA", (size, size), (0, 0, 0, 0)))
try:
    big = FCM.crest_big("https://example.org/c.png", 273)
    bb = big.getchannel("A").getbbox()
    ck("28.1 a 100px crest is scaled to fill a 273px box, centred",
       big.size == (273, 273) and 250 <= bb[2] - bb[0] <= 262 and abs((bb[0] + bb[2]) / 2 - 136.5) <= 2)
    FCM.crest_image = lambda url, size: None
    ck("28.2 no crest stays no crest (the card then draws the letter)", FCM.crest_big("https://example.org/c.png", 273) is None)
finally:
    FCM.crest_image = _real
ck("28.3 the poster asks for the filled crest", "FC.crest_big(badge" in rd("match_poster.py"))

# ---- 25: Facebook's 4:5 article image with the headline (behind FB_ART_45)
import fb_art_image as A45                       # noqa: E402
buf = io.BytesIO()
Image.new("RGB", (1600, 900), (40, 90, 60)).save(buf, "JPEG")
out = A45.compose(buf.getvalue(), "ريال مدريد يسجل 13 هدفًا في آخر ربع ساعة بالدوري الإسباني")
im = Image.open(io.BytesIO(out)) if out else None
ck("25.1 the image is 1080x1350 (4:5)", im is not None and im.size == (1080, 1350))
ck("25.2 the article's image is whole across the top, the panel under it is ours",
   im is not None and abs(im.getpixel((540, 300))[1] - 90) < 12 and im.getpixel((20, 1000))[2] > im.getpixel((20, 1000))[0])
ck("25.3 a headline too long for readable type is not cut: no image", A45.compose(buf.getvalue(), " ".join(["كلمة"] * 90)) is None)
ck("25.4 no title or no image: nothing", A45.compose(buf.getvalue(), "") is None and A45.compose(b"", "عنوان") is None
   and A45.compose(b"not an image", "عنوان") is None)
os.environ.pop("FB_ART_45", None)
off = A45.on()
os.environ["FB_ART_45"] = "on"
ck("25.5 off until the variable says on", off is False and A45.on() is True)
os.environ.pop("FB_ART_45", None)
fp = rd("fb_post.py")
ck("25.6 the post uses it only for the photo post, and falls back to the article's own image",
   "_A45.on()" in fp and "if tall:" in fp and fp.index("_A45.on()") < fp.index("return post_photo(token, img, message)"))
ck("25.7 both workflows hand the switch to the run",
   all(rd(".github", "workflows", w).count("FB_ART_45: ${{ vars.FB_ART_45 }}") == 1 for w in ("fb-post.yml", "publish.yml")))

# ---- the meetings reel's rows: a name never runs over the score (owner's screenshot 2026-12-26)
import h2h_reel as HR                            # noqa: E402
import fb_cards as FCN                           # noqa: E402
room = HR.name_room(104)
dd = ImageDraw.Draw(Image.new("RGB", (1080, 200)))
f84 = FCN.font("ExtraBold", 84)
ck("h2h.1 a name's width ends before a two-digit score begins",
   HR.ROW_SCORE_HALF >= 74 + dd.textlength("10", font=f84) / 2 and room >= 200)
nm = FCN.ar("مولودية الجزائر")
ck("h2h.2 a long name fits its room at a readable size",
   dd.textlength(nm, font=FCN.fit(dd, nm, "ExtraBold", 42, room, 18)) <= room and FCN.fit(dd, nm, "ExtraBold", 42, room, 18).size >= 26)
ck("h2h.3 the row no longer borrows the results reel's crest places",
   "DR.HOME_X" not in rd("h2h_reel.py") and "DR.NAME_GAP" not in rd("h2h_reel.py"))
ck("h2h.4 the crest stays inside the row's card", 540 + HR.ROW_CREST_DX + 52 <= 1080 - 50)

# ---- 23: a crawler's fetch of a marked link is not a visit
import json as _json                             # noqa: E402
_probe = os.path.join(tmp, "bot.mjs")
_ua = {
    "Mozilla/5.0 (Linux; Android 13; SM-A536B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36": False,
    "Mozilla/5.0 (Linux; Android 13; SM-A536B Build/TP1A; wv) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/470.0.0.0;]": False,
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 [FBAN/FBIOS;FBAV/470.0]": False,
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36": False,
    "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)": True,
    "meta-externalagent/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler)": True,
    "WhatsApp/2.23.20.0 A": True,
    "TelegramBot (like TwitterBot)": True,
    "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)": True,
    "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)": True,
    "Twitterbot/1.0": True,
    "curl/8.4.0": True,
    "python-requests/2.31": True,
    "": True,
}
io.open(_probe, "w", encoding="utf-8").write(
    "import { isCrawler } from " + _json.dumps("file:///" + os.path.join(HERE, "worker.js").replace("\\", "/")) + ";\n"
    "const ua = " + _json.dumps(list(_ua)) + ";\nconsole.log(JSON.stringify(ua.map(isCrawler)));\n")
try:
    r = subprocess.run(["node", _probe], capture_output=True, text=True, timeout=60)
    got = _json.loads(r.stdout) if r.returncode == 0 else None
    ck("23.1 preview fetchers, crawlers and scripts are told from readers (Facebook's in-app browser is a reader)",
       got == list(_ua.values()))
except FileNotFoundError:
    print("  skip 23.1 (no node here)")
wj = rd("worker.js")
ck("23.2 a marked visit is counted only for a reader",
   '!isCrawler(request.headers.get("user-agent"))) ctx.waitUntil(countVisit(env, vk))' in wj)
print(f"\n{len(fails)} FAILED" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
