"""The page shell every page shares: <head> (SEO, Open Graph, ads, the
ticker), the footer (+ the live/related scripts), card thumbnails, and
writing pages into dist/ with the lastmod registry the sitemap reads.

TICKER_HTML, KO_SCRIPT and CSS_VER are set by build() on THIS module
(`_shell.TICKER_HTML = ...`) - build_site does not re-export them, so a
stale copy cannot be read by mistake.

Moved verbatim out of build_site.py (2026-09-26, tools/move_names.py):
source and comments exactly as they were there. Edit here; build_site
imports these back under the same names."""
import io
import os
import re
from site_lib.config import ADSENSE_CLIENT, ADSENSE_SLOT, ADSENSE_SLOT_TOP, CF_ANALYTICS_TOKEN, DIST, FB_PAGE_URL, HERE, LOCALE, OLD_SITE_BASES, SHOW_HEADLINES, SHOW_REELS, SHOW_STATS_PAGE, SHOW_VIDEOS, PREDICTIONS_ON, SITE_BASE, SITE_NAME, SITE_TAGLINE, TG_CHANNEL_URL, VAPID_PUBLIC_KEY, _src
from site_lib.text import esc, seo_desc, strip_tags


def _our_host(u):
    """A URL on one of our FORMER hosts, rewritten onto SITE_BASE. The stored
    article image_urls still say yallascore.site after the 2026-11-04 rebrand
    (_clean_urls fixes the HTML at output, but the helpers below compared the
    raw value against SITE_BASE and so saw every photo as "not ours": no
    640px thumbs, no og:image dims - site-check 2026-11-05)."""
    for old in OLD_SITE_BASES:
        if u.startswith(old + "/"):
            return SITE_BASE + u[len(old):]
    return u


def thumb_url(url, photo=False):
    """The 640px card copy of one of OUR photos, when it exists on disk.

    A MATCH PIECE in a list (2026-12-31, design item 17): the matchup card
    and a club's identity card were unreadable at 88x58, so a list slot gets
    the picture thumb_card.py draws for that size - two crests and the hour
    or the score; the club's crest on its colour. `photo=True` is for the
    slots that show the article's own image at a smaller size (the article
    page, the big «featured» slots with a srcset): they keep the plain copy.

    Lighthouse (2026-09-22) measured ~3 MB of the 3.9 MB home page as the
    full 1600px article photos rendered inside card slots. shrink_media.py
    writes media/thumbs/<same name> at 640px; every CARD slot goes through
    here, while the article hero, og:image and RSS keep the original.
    Anything not ours passes through untouched: external hotlinks (headline
    cards), the SVG placeholders, and a photo whose thumb is not in this
    checkout yet (same race as resolve_missing_media - the next run heals it;
    in publish.yml shrink_media runs BEFORE the build, so it never happens
    there)."""
    u = _our_host(str(url or ""))
    path = u[len(SITE_BASE):] if u.startswith(SITE_BASE) else u
    if not path.startswith("/media/") or path.lower().endswith(".svg") \
            or path.startswith("/media/thumbs/"):
        return url
    name = path.split("/media/", 1)[1].split("?")[0]
    if not photo:
        import thumb_card
        _drawn = thumb_card.url_for(name) if thumb_card.wants(name) else None
        if _drawn:
            return (SITE_BASE if u.startswith(SITE_BASE) else "") + _drawn
    if not os.path.exists(os.path.join(HERE, "media", "thumbs", name)):
        return url
    return (SITE_BASE if u.startswith(SITE_BASE) else "") + "/media/thumbs/" + name


def adsense_slot():
    """Left-column ad slot: the real AdSense unit when configured, else a placeholder."""
    if ADSENSE_CLIENT and ADSENSE_SLOT:
        return ('<ins class="adsbygoogle ad-unit" style="display:block"'
                f' data-ad-client="{ADSENSE_CLIENT}" data-ad-slot="{ADSENSE_SLOT}"'
                ' data-ad-format="auto" data-full-width-responsive="true"></ins>'
                '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>')
    # no placeholder before approval: empty dashed "ad space" frames read as an
    # unfinished site to a reviewer (AdSense low-value rejection, 2026-09-04)
    return ""


def page_head_ad(title_html, hint=""):
    """Page title on the start side, a leaderboard ad on the end side (the free
    left half in RTL). Desktop only - phones already get .ad-top above the page."""
    hint_html = f'<p class="hintline">{hint}</p>' if hint else ""
    return (f'<div class="page-head"><div class="page-head-t">{title_html}{hint_html}</div>'
            f'<div class="head-ad">{adsense_slot()}</div></div>')


def adsense_top_banner():
    """Slim full-width banner shown on MOBILE only, right at the top of every
    page (the classic 320x50-style slot). Real unit when configured, else a
    placeholder so the layout can be judged before AdSense approval."""
    if ADSENSE_CLIENT and ADSENSE_SLOT_TOP:
        inner = ('<ins class="adsbygoogle" style="display:block;height:60px"'
                 f' data-ad-client="{ADSENSE_CLIENT}" data-ad-slot="{ADSENSE_SLOT_TOP}"'
                 ' data-ad-format="horizontal" data-full-width-responsive="true"></ins>'
                 '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>')
    else:
        return ""      # nothing (not even the frame) until the real unit exists
    return f'<div class="ad-top">{inner}</div>'


_OG_DIMS = {}
def _og_dims(url):
    """(width, height) of one of OUR images (media/ or assets/ under SITE_BASE),
    (None, None) for anything remote or unreadable. Cached per build."""
    url = _our_host(url or "")
    if not url.startswith(SITE_BASE + "/"):
        return (None, None)
    if url in _OG_DIMS:
        return _OG_DIMS[url]
    rel = url[len(SITE_BASE) + 1:].split("?")[0]
    # dist/ too: the og images drawn at build time (og_card.py) live only there
    cand = [os.path.join(HERE, rel), os.path.join(DIST, rel)]
    if rel.startswith("assets/"):
        cand.append(os.path.join(HERE, "assets-src", rel[len("assets/"):]))
    dims = (None, None)
    for p in cand:
        try:
            from PIL import Image as _PILImage
            with _PILImage.open(p) as im:
                dims = im.size
            break
        except Exception:
            continue
    _OG_DIMS[url] = dims
    return dims


def seo_title(title, limit=62):
    """<title>: drop the « — الجون» brand suffix when the whole thing would
    exceed ~60 chars — Google truncates longer titles and the article headline
    (the part that carries the query words) matters more than the brand,
    which is already in og:site_name and the publisher schema."""
    t = " ".join((title or "").split())
    if len(t) <= limit:
        return t
    for suf in (f" — {SITE_NAME}", f" | {SITE_NAME}", f" - {SITE_NAME}"):
        if t.endswith(suf):
            return t[:-len(suf)]
    return t


_ROBOTS_INDEX = ('<meta name="robots" content="index, follow, max-image-preview:large, '
                 'max-snippet:-1, max-video-preview:-1">')


def noindex(html):
    """The page's ONE robots meta says noindex (thin match/article pages, the
    404). Until 2026-11-05 callers prepended a second meta and the page
    carried both index and noindex."""
    return html.replace(_ROBOTS_INDEX, '<meta name="robots" content="noindex">', 1)


def _og_banner_url():
    """The default share image, VERSIONED by its content (2026-11-16: Facebook
    still showed the tiger on news posts 9 days after the rebrand - it caches
    a picture by its URL, and /assets/og-banner.png kept the same URL when the
    file changed). A new banner = a new ?v=, so every share fetches it again."""
    import hashlib
    try:
        with open(os.path.join(HERE, "assets-src", "og-banner.png"), "rb") as f:
            v = hashlib.md5(f.read()).hexdigest()[:8]
    except OSError:
        return SITE_BASE + "/assets/og-banner.png"
    return SITE_BASE + "/assets/og-banner.png?v=" + v


OG_BANNER = _og_banner_url()


def head(title, desc, url, image=None, og_type="website", active="",
         preload_img=None):
    # preload_img: the page's LCP image (the home hero is a CSS background,
    # so the browser only discovers it after the stylesheet - Lighthouse
    # 2026-09-22 measured the discovery delay inside an 8.2s local LCP).
    # Only the LCP image belongs here; preloading more steals its bandwidth.
    og_desc = strip_tags(desc)[:300]
    desc = seo_desc(desc)
    title = seo_title(title)
    # og:image must be a raster — Facebook/Twitter ignore SVG entirely (the
    # homepage once inherited a placeholder SVG from the hero article and FB
    # rendered no preview at all) — and at least 200px. The branded 1200x630
    # banner is both the default and the SVG-placeholder replacement.
    if not image or image.lower().endswith(".svg"):
        image = OG_BANNER
    img = image
    # og:image:width/height: without them Facebook renders the FIRST share of
    # a URL with NO image (it fetches the picture asynchronously and only later
    # shares get it) — article 371's post came out with an empty image box on
    # 2026-09-04. Known only for our own files (media/, assets/), read once.
    ogw, ogh = _og_dims(img)
    # Tiny images (club crests ~95px on match/team pages) are below Facebook's
    # 200px minimum and look broken in Discover/Twitter cards → use the banner.
    # A crest or a player picture the Worker serves (/im/, /pi/ - the feed's
    # images since 2026-12-09) is not a file of ours, so it has no size here
    # and slipped past that check: 1,276 match pages shared a 68px crest as
    # their preview (SEO review 2026-12-12).
    _small = _our_host(img).startswith((SITE_BASE + "/im/", SITE_BASE + "/pi/"))
    if (ogw and ogw < 400) or _small:
        img = OG_BANNER
        ogw, ogh = _og_dims(img)
    og_type_img = "png" if img.lower().split("?")[0].endswith(".png") else "jpeg"
    og_dims = (
        f'\n<meta property="og:image:width" content="{ogw}">'
        f'\n<meta property="og:image:height" content="{ogh}">'
        f'\n<meta property="og:image:type" content="image/{og_type_img}">'
    ) if ogw else ""
    preload = (f'\n<link rel="preload" as="image" href="{esc(preload_img)}">'
               if preload_img else "")
    # ONE tab set for phones and desktop since 2026-10-26 (FotMob): المباريات
    # = the home page (it IS the matches - user: «دى هتكون الرئيسية»), lit on
    # «/» and /matches · البطولات (/leagues + every league page) · أخبار =
    # the news list (/news, «الاخبار ... تظهر فى تاب اسمها اخبار») · التحليلات.
    # Phones turn the same <nav> into the bottom bar (style.css).
    ma = " is-active" if active in ("home", "matches") else ""
    la = " is-active" if active == "leagues" else ""
    # no «التحليلات» tab since 2026-10-26 (user: «دخل التحليلات جوه الاخبار
    # وحذف التاب الخاصة بالتحليلات») - /insights lights أخبار
    na = " is-active" if active in ("news", "insights") else ""
    aa = " is-active" if active == "analysis" else ""
    sa = " is-active" if active == "stats" else ""
    # the predictions switch (site_lib/config.py): no tab while it is off
    pred_tab = (f'    <a href="/analysis.html" class="navtab{aa}"><span class="ico" aria-hidden="true">📈</span> التوقعات<span class="nav-en"> | Predictions</span></a>' + "\n"
                if PREDICTIONS_ON else "")
    stats_tab = ('    <a href="/stats.html" class="navtab' + sa + '">'
                 '<span class="ico" aria-hidden="true">📊</span> إحصائيات<span class="nav-en"> | Stats</span></a>'
                 if SHOW_STATS_PAGE else "")
    va = " is-active" if active == "videos" else ""
    # «أهداف» tab → /goals («أهداف المباريات», 2026-11-02; «الملخصات» since
    # 2026-12-10, user - the address stays /goals). Removed the same
    # day when the goals moved onto the match rows, back on 2026-11-02 again
    # (user: «عايزك ترجعلى برضه تاب الأهداف») - the row buttons stay too
    ga = " is-active" if active == "goals" else ""
    ra = " is-active" if active == "reels" else ""
    vids_tab = (f'\n    <a href="/videos.html" class="navtab{va}"><span class="ico" aria-hidden="true">🎬</span> فيديوهات<span class="nav-en"> | Videos</span></a>'
                if SHOW_VIDEOS else "")
    reels_tab = (f'\n    <a href="/reels.html" class="navtab{ra}"><span class="ico" aria-hidden="true">⚡</span> ريلز<span class="nav-en"> | Reels</span></a>'
                 if SHOW_REELS else "")
    # web push (2026-09-27): manifest + theme colour + the header bell, all
    # only when the VAPID public key is configured (site_lib/config.py)
    push_head = ('\n<link rel="manifest" href="/manifest.webmanifest">'
                 '\n<meta name="theme-color" content="#1f94d3">'
                 '\n<link rel="apple-touch-icon" href="/assets/icon-192.png">'
                 if VAPID_PUBLIC_KEY else "")
    push_bell = (f'\n    {PUSH_BELL}' if VAPID_PUBLIC_KEY else "")
    # Facebook + Telegram next to the bell, on every page (user, 2026-10-26:
    # «حط ايقونات الفيس والتليجرام جنب ايقونة ال notifications») - they
    # used to sit on the match list's heading, which is gone
    from site_lib.cards import follow_pills
    social = follow_pills()
    # THE ADSENSE SCRIPT WAITS FOR THE READER (site review 2026-12-03, item 25):
    # it was a plain <script async> in every page's head - 164 KB that pulls
    # another 519 KB, four iframes and a recaptcha, with no ad unit on the
    # site to show (ADSENSE_SLOT is empty). The whole site's own script is
    # 128 KB. Now the page says whose account it is in a meta tag (the
    # ownership check AdSense reads, beside ads.txt) and the script is added
    # on the reader's first scroll / touch / key, or after five seconds.
    # A real ad unit later needs nothing changed here: its own push() waits in
    # the adsbygoogle queue until the script arrives.
    ads_head = ((f'<meta name="google-adsense-account" content="{ADSENSE_CLIENT}">'
                 '<script>(function(){var d=document,w=window,done=false;function go(){if(done)return;done=true;'
                 'var s=d.createElement("script");s.async=true;s.crossOrigin="anonymous";'
                 f's.src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}";'
                 'd.head.appendChild(s);}'
                 '["scroll","touchstart","keydown","mousemove"].forEach(function(e){w.addEventListener(e,go,{once:true,passive:true});});'
                 'setTimeout(go,5000);})();</script>')
                if ADSENSE_CLIENT else "")
    t = f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<script>(function(c){{c.add('js');try{{var v=document.createElement('canvas');if(v.getContext&&v.toBlob)c.add('shot-on')}}catch(e){{}}}})(document.documentElement.classList)</script>
<script>{_DARK.HEAD_JS}</script>
<script>{_MOTION.VT_JS}</script>
<script>try{{window.__livePromise=fetch('/live.json?b='+Math.floor(Date.now()/1e4),{{cache:'no-store'}})}}catch(e){{}}</script>
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(url)}">{preload}
{_ROBOTS_INDEX}
<meta name="google-site-verification" content="mMvVRBkeRXu37K-dU3QCrngUUJs9a2FfwpJNX3CHcpk">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{esc(SITE_NAME)}">
<meta property="og:locale" content="{LOCALE}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(og_desc)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{esc(img)}">{og_dims}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(og_desc)}">
<meta name="twitter:image" content="{esc(img)}">
<link rel="alternate" type="application/rss+xml" title="{esc(SITE_NAME)}" href="/feed.xml">
<link rel="icon" type="image/png" sizes="192x192" href="/assets/favicon.png">{push_head}
<link rel="preload" href="/assets/fonts/almarai-regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/almarai-extrabold.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/style.css?v={CSS_VER}">
{ads_head}
</head>
<body>
<header class="site-head">
  <div class="wrap head-in">
    <a class="brand" href="/"><img class="logo" src="/assets/brand-logo.png" alt="{esc(SITE_NAME)}" width="113" height="46"></a>
    <nav class="site-nav" aria-label="الأقسام"><div class="nav-in">
    <a href="/" class="navtab nt-match{ma}"><span class="ico" aria-hidden="true"></span> المباريات<span class="nav-en"> | Matches</span></a>
    <a href="/leagues.html" class="navtab nt-leagues{la}"><span class="ico" aria-hidden="true"></span> البطولات<span class="nav-en"> | Leagues</span></a>
    <a href="/news.html" class="navtab nt-news{na}"><span class="ico" aria-hidden="true"></span> أخبار<span class="nav-en"> | News</span></a>
    <a href="/goals.html" class="navtab nt-goals{ga}"><span class="ico" aria-hidden="true"></span> الملخصات<span class="nav-en"> | Highlights</span></a>
    <a href="/#pick" class="navtab nt-my"><span class="ico" aria-hidden="true"></span> فريقي</a>
{pred_tab}{stats_tab}{vids_tab}{reels_tab}
    </div></nav><span class="head-social">{social}</span>
    {_SEARCH.BUTTON}{_FOLLOW.STAR}{push_bell}
    {_DARK.BUTTON}
  </div>
</header>
<main class="wrap">
{adsense_top_banner()}
"""
    return t


def cf_beacon():
    """Cloudflare Web Analytics beacon — one deferred script, no cookies, no
    consent banner needed; inert while CF_ANALYTICS_TOKEN is empty."""
    if not CF_ANALYTICS_TOKEN:
        return ""
    return ('<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
            f"data-cf-beacon='{{\"token\": \"{CF_ANALYTICS_TOKEN}\"}}'></script>")


def foot():
    """The footer, in four named groups (user, 2026-12-20: one long dotted line
    read as a jumble on the phone, and «المباريات» repeated «الرئيسية» - both
    are /). A link is written ONCE; the header's tabs are not repeated here
    except the home link."""
    year = "2026"

    def a(href, label, out=False):
        ext = ' target="_blank" rel="noopener"' if out else ""
        return f'<li><a href="{href}"{ext}>{label}</a></li>'

    site = [a("/", "الرئيسية"), a("/news.html", "كل الأخبار")]
    if SHOW_HEADLINES:
        site.append(a("/headlines.html", "عناوين الصحف"))
    site += [a("/goals.html", "ملخصات المباريات"), a("/tv.html", "القنوات الناقلة"),
             a("/abroad.html", "المحترفون في الخارج")]
    if SHOW_VIDEOS:
        site.append(a("/videos.html", "فيديوهات"))
    if SHOW_REELS:
        site.append(a("/reels.html", "ريلز"))

    comp = [a("/standings/egypt.html", "ترتيب الدوري المصري"), a("/scorers/egypt.html", "هدافو الدوري المصري"),
            a("/team/al-ahly.html", "أخبار الأهلي"), a("/team/zamalek.html", "أخبار الزمالك")]
    if SHOW_STATS_PAGE:
        comp.append(a("/stats.html", "إحصائيات"))

    play = [a("/challenge.html", "تحدّى صاحبك"), a("/quiz.html","اختبار اليوم")]
    # «حصاد <year>» (2026-12-20): linked while data/year_wrap.json holds a year
    from site_lib.yearwrap import latest_year as _wy
    _y = _wy()
    if _y:
        play.append(a(f"/wrap/{_y}.html", f"حصاد {_y}"))
    if PREDICTIONS_ON:
        play += [a("/analysis.html", "التوقعات"), a("/predictions.html", "سجل التوقعات")]
    play.append(a(FB_PAGE_URL, "فيسبوك", out=True))
    try:                                   # the footer's Telegram link, as the header's icon
        import tg_post as _tgp
        if not getattr(_tgp, "CHANNEL_PAUSED", False):
            play.append(a(TG_CHANNEL_URL, "تيليجرام", out=True))
    except Exception:                                     # noqa: BLE001
        pass
    # the WhatsApp channel (item 59, 2026-12-03): shown the day its address is
    # written in config.WA_CHANNEL_URL - the channel is the owner's to open
    from site_lib.config import WA_CHANNEL_URL as _wa
    if _wa:
        play.append(a(_wa, "قناة واتساب", out=True))

    about = [a("/about.html", "من نحن"), a("/editors.html", "فريق التحرير"), a("/editorial.html", "السياسة التحريرية"), a("/method.html", "كيف نحسب"),
             a("/contact.html", "اتصل بنا"), a("/terms.html", "شروط الاستخدام"), a("/privacy.html", "سياسة الخصوصية")]

    def col(title, items):
        return f'<nav class="foot-col" aria-label="{title}"><h2>{title}</h2><ul>{"".join(items)}</ul></nav>'

    cols = (col("الموقع", site) + col("بطولات وأندية", comp)
            + col("تفاعل وتابعنا", play) + col("عن الجون", about))
    return f"""</main>
<footer class="site-foot"><div class="wrap">
  <p class="foot-brand">{esc(SITE_NAME)} — {esc(SITE_TAGLINE)}</p>
  <div class="foot-links">{cols}</div>
  <p class="credit">صور عبر Wikimedia Commons / Unsplash — رخص حرة / المجال العام · صور لاعبي منتخب مصر 2026: Bryan Berlin، CC BY-SA 4.0</p>
  <p class="credit">© {year} {esc(SITE_NAME)}</p>
</div></footer>
{_FOLLOW.pick_dialog_html(push=bool(VAPID_PUBLIC_KEY))}
{cf_beacon()}{KO_SCRIPT}{app_js_tag()}</body></html>"""


# ---- web push (2026-09-27) ----
# The bell: rendered [hidden]; push_js.html reveals it only in a browser that
# can subscribe (or on an iPhone, where the tap explains the home-screen step).
PUSH_BELL = ('<button type="button" class="push-btn head-bell" hidden aria-pressed="false" '
             'aria-label="فعّل إشعارات الأخبار" title="فعّل إشعارات الأخبار">'
             '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="bell-fill" fill="none" '
             'stroke="currentColor" stroke-width="2" stroke-linejoin="round" '
             'd="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path fill="none" stroke="currentColor" '
             'stroke-width="2" stroke-linecap="round" d="M10 21a2 2 0 0 0 4 0"/></svg></button>')
# the line under every article: same [hidden] rule, same script
PUSH_CTA = ('<div class="push-cta" hidden><span>🔔 تابع الأخبار أولًا بأول: فعّل الإشعارات '
            'ليصلك كل خبر جديد فور نشره.</span><button type="button" class="push-btn push-cta-btn" '
            'hidden aria-pressed="false"><span class="push-lbl">فعّل الإشعارات</span></button></div>')
PUSH_JS = _src("snippets/push_js.html")


def push_js():
    """The subscribe/unsubscribe script, with the public key filled in."""
    if not VAPID_PUBLIC_KEY:
        return ""
    return PUSH_JS.replace("__VAPID_PUBLIC_KEY__", VAPID_PUBLIC_KEY)


_BELL = ('<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path fill="currentColor" d="M12 22a2.5 2.5 0 0 0 2.45-2h-4.9A2.5 2.5 0 0 0 12 22zm7-6v-5a7 7 0 0 0-5.5-6.84V3.5a1.5 1.5 0 0 0-3 0v.66A7 7 0 0 0 5 11v5l-2 2v1h18v-1l-2-2z"/></svg>')


def push_cta(club=None, chip=False, other=None):
    """The article-end line, or "" while push is dark.

    `chip` (the match page, user 2026-12-31: «واخدين مساحة كبيرة ... ممكن تكون
    جرس»): the same club button as a bell of one tap's size, to stand in the
    row of the page's own buttons - its words stay for a screen reader.
    `other` (chip only, user 2027-01-01): the match's second club with a page.
    Still ONE bell: push_js.html names it after whichever of the two is
    followed, or both.

    With `club` ({"slug", "name", "live"}) the line asks for THAT club's
    notifications (2026-12-03, item 64 of the rival-sites review): one tap
    follows the club and subscribes (push_js.html). It promises only what
    push_team.py sends: goals and results for a club whose matches get the
    live posts (`live`), its matches and news for any other club with a page."""
    if not VAPID_PUBLIC_KEY:
        return ""
    if not club:
        return PUSH_CTA
    import html as _h
    slug, name = _h.escape(str(club["slug"]), quote=True), _h.escape(str(club["name"]), quote=True)
    what = "أهدافه ونتائجه وأخباره" if club.get("live") else "مواعيد مبارياته وأخباره"
    if chip:
        two = ""
        if other:
            two = (f' data-slug2="{_h.escape(str(other["slug"]), quote=True)}"'
                   f' data-name2="{_h.escape(str(other["name"]), quote=True)}"')
        return (f'<span class="push-cta push-chip" hidden data-slug="{slug}" data-name="{name}"{two}>'
                f'<button type="button" class="push-btn push-cta-btn" data-slug="{slug}" data-name="{name}" '
                f'hidden aria-pressed="false" title="فعّل إشعارات {name}">{_BELL}'
                f'<span class="push-lbl sr-only">فعّل إشعارات {name}</span></button></span>')
    return (f'<div class="push-cta" hidden data-slug="{slug}" data-name="{name}">'
            f'<span>🔔 إشعارات {name}: {what} تصلك أولًا بأول.</span>'
            f'<button type="button" class="push-btn push-cta-btn" data-slug="{slug}" data-name="{name}" '
            f'hidden aria-pressed="false"><span class="push-lbl">فعّل إشعارات {name}</span></button></div>')


# Live-scores ticker: still built by build() (its contract feeds the live
# card) but no longer EMITTED - it had been display:none since the one-row
# header, 10 KB of hidden markup on every page (site-check 2026-11-05).
TICKER_HTML = ""
CSS_VER = "1"   # cache-buster for /assets/style.css, set from CSS content hash in build()
# window.__koTs = epoch-ms of nearby kickoffs (set by build(), injected in
# foot()) — LIVE_JS uses it to wake its polling right before a match starts
# instead of sleeping through kickoff on the idle 5-minute cadence.
KO_SCRIPT = ""
# Client-side live layer: polls /live.json (edge-cached 15s) and patches
# scores/minute into the ticker + match rows IN PLACE. Matching is by
# normalized Arabic team-name pair; anything unmatched just stays on the
# 15-minute static refresh - the site never depends on this script.
LIVE_JS = _src("snippets/live_js.html")
SWIPE_JS = _src("snippets/swipe_js.html")     # desktop arrows for the swipe rows (2026-10-22)
# sitemap <lastmod> per URL path (set where the page's real change date is
# known: articles = publish time, match pages = kickoff/today). Pages that
# are rebuilt with fresh data every run default to today in the writer;
# static legal pages get none.
_LASTMOD = {}
# The official URL form is EXTENSIONLESS (/news, /a/307, /m/551993): Cloudflare
# Workers assets 307-redirect /x.html -> /x, so .html canonicals/sitemap URLs
# made Google see every URL as a temporary redirect whose target pointed back
# at the redirect (1/500 pages indexed). Files on disk keep their .html names —
# only emitted URLs are normalized here, at the single output choke point.
# Matches internal URLs only: absolute ones starting with SITE_BASE, or
# root-relative ones right after a delimiter ("'>=( or whitespace) so external
# publisher links like https://example.com/foo.html are never touched.
_HTML_URL = re.compile(
    r'(?P<pre>' + re.escape(SITE_BASE) + r'|["\'>=(\s])'
    r'(?P<path>/[A-Za-z0-9_\-/]+)\.html')
def _clean_urls(text):
    # the rebrand (2026-11-04): links into our former hosts become links into
    # this one BEFORE the .html rule, so they get the same extensionless form
    for old in OLD_SITE_BASES:
        if old in text:
            text = text.replace(old + "/", SITE_BASE + "/").replace(old + '"', SITE_BASE + '"')
    return _HTML_URL.sub(lambda m: m.group("pre") + m.group("path"), text)


def write_text(rel, content):
    """A raw file in dist/: no URL normalisation, no .html handling."""
    with io.open(os.path.join(DIST, rel), "w", encoding="utf-8", newline="") as f:
        f.write(content)


# {league slug: the state of its table when its image was drawn} - the ?v= of
# the image's address (og_card.table_version), set by the standings page
OG_VER = {}


def league_og(slug):
    """The link preview of a league's OTHER pages (2026-12-03, design review):
    /calc/<slug> (17 of 17), /fixtures/<slug> (25 of 25) and 93 of 105 club
    pages shared with the site's general banner, while the league's standings
    page has its own card - the top of the table, drawn at build time
    (og_card.league -> dist/og/standings/<slug>.jpg). The same card serves
    them: it is that league, today. None when the build drew no card."""
    if slug and os.path.exists(os.path.join(DIST, "og", "standings", f"{slug}.jpg")):
        return f"{SITE_BASE}/og/standings/{slug}.jpg" + (f"?v={OG_VER[slug]}" if OG_VER.get(slug) else "")
    return None


_KEEP_FEED = re.compile(r'\bdata-(?:h|a)="[^"]*"')


def show_names(text, keep_keys=True):
    """A page's text with the reader's spelling of a club instead of the
    feed's (clubs.DISPLAY_SPELLINGS). The attributes the live layer pairs with
    the feed (data-h, data-a) keep the feed's spelling."""
    from site_lib.clubs import DISPLAY_SPELLINGS
    for feed, shown in DISPLAY_SPELLINGS.items():
        if feed not in text:
            continue
        text = text.replace(feed, shown)
        if keep_keys:
            text = _KEEP_FEED.sub(lambda m: m.group(0).replace(shown, feed), text)
    return text


def write(rel, content):
    path = os.path.join(DIST, rel)
    if rel.endswith((".html", ".xml")):
        content = _clean_urls(content)
    if rel.endswith(".html"):
        content = show_names(content)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


# client-side relative time ("منذ X") - always accurate to the visitor's clock.
REL_JS = _src("snippets/rel_js.html")
# the standings tables' team card (2026-11-13) - any page with a table
TEAM_CARD_JS = _src("snippets/team_card_js.html")
# «تابع فريقك» (2026-11-19): the club page's button + the home page's block
FOLLOW_JS = _src("snippets/follow_js.html")
# the live table (2026-11-13): standings recalculated while matches are on
LIVE_TABLE_JS = _src("snippets/live_table_js.html")
# the live scorers / assists charts (2026-11-14)
LIVE_SCORERS_JS = _src("snippets/live_scorers_js.html")
# the league view's «الأرقام» tab (2026-11-14)
LIVE_LEAGUE_JS = _src("snippets/live_league_js.html")
MP_STICK_JS = _src("snippets/mp_stick_js.html")   # the match page's sticky score line (2026-12-03)
VOTE_JS = _src("snippets/vote_js.html")           # «من يفوز؟» on a match page (2026-12-03)
INSTALL_JS = _src("snippets/install_js.html")     # «ثبّت الجون» from the second visit (2026-12-03)
SHOT_JS = _src("snippets/shot_js.html")      # the «صورة» button: day list, tables, charts (2026-11-25)
LIVE_FX_JS = _src("snippets/live_fx_js.html")   # the rounds list, live (2026-11-15)


# /assets/app.js (site-check 2026-11-12): REL_JS + LIVE_JS + SWIPE_JS were
# 16 KB of inline script on EVERY page, downloaded again with each one. They
# are the same bytes everywhere, so they ship once as a file the browser
# caches (?v= is the content hash, set by write_assets). `defer` keeps the
# old timing: they still run after the whole page is parsed, and after the
# inline KO_SCRIPT that LIVE_JS reads. The push script stays inline - it
# carries the VAPID key and is empty while push is dark.
APP_JS_VER = "1"


def _js_body(snippet):
    s = snippet.strip()
    if s.startswith("<script>"):
        s = s[len("<script>"):]
    if s.endswith("</script>"):
        s = s[:-len("</script>")]
    return s.strip()


from site_lib import dark as _DARK      # noqa: E402  «الوضع الليلي» (2026-11-27)
from site_lib import motion as _MOTION  # noqa: E402  the move between pages (2026-12-31)
from site_lib import search_ui as _SEARCH   # noqa: E402  the header's search (2026-12-26)
from site_lib import follow as _FOLLOW  # noqa: E402  the header's star and its dialog (2026-11-29)


def app_js():
    """The file's content: each snippet in its own try, so one that throws
    cannot stop the next (they were separate <script> blocks before)."""
    # the push script first (2026-11-27): it was INLINE in every page - 7 KB
    # times 3,000 pages, never cached - and ran before this file, so it keeps
    # that place here. Same code, same moment (the file is deferred: the whole
    # page is parsed, as it was at the end of <body>).
    _push = ("try{" + _js_body(push_js()) + "\n}catch(e){}\n") if push_js() else ""
    return _push + "\n".join("try{" + _js_body(s) + "\n}catch(e){}"
                     for s in (REL_JS, LIVE_JS, SWIPE_JS, TEAM_CARD_JS, LIVE_TABLE_JS, LIVE_SCORERS_JS, LIVE_LEAGUE_JS, LIVE_FX_JS)) + "\n" \
        + "try{" + _js_body(SHOT_JS) + "\n}catch(e){}\n" \
        + "try{" + _js_body(MP_STICK_JS) + "\n}catch(e){}\n" \
        + "try{" + _js_body(INSTALL_JS) + "\n}catch(e){}\n" \
        + "try{" + _js_body(VOTE_JS) + "\n}catch(e){}\n" \
        + _FOLLOW.pick_data_js() + "\n" \
        + "try{" + _js_body(FOLLOW_JS) + "\n}catch(e){}\n" \
        + "try{" + _js_body(_DARK.BUTTON_JS) + "\n}catch(e){}\n" \
        + "try{" + _js_body(_SEARCH.JS) + "\n}catch(e){}\n"   # the header's search, every page (site_lib/search_ui.py)
    # (SHOT_JS = the «صورة» button, 2026-11-25: on its own line, the tuple above is pinned by tests)


def app_js_tag():
    return f'<script defer src="/assets/app.js?v={APP_JS_VER}"></script>'


def tg_live():
    """The Telegram channel's address while it posts; "" while it is paused
    (tg_post.CHANNEL_PAUSED) - a policy page does not send a reader to «لحظة
    بلحظة» on a channel that says nothing (2026-12-20; the footer and the
    share row already do the same)."""
    try:
        import tg_post as _tgp                               # noqa: PLC0415
        return "" if getattr(_tgp, "CHANNEL_PAUSED", False) else TG_CHANNEL_URL
    except Exception:                                        # noqa: BLE001
        return TG_CHANNEL_URL
