"""Site files that are not pages: robots.txt, sitemap, ads.txt, RSS, root
passthroughs, redirects for moved match pieces, mirrored crests,
uploaded media, build-info, the CSS asset and logo.

Moved verbatim out of build_site.py (2026-09-26, tools/move_names.py):
source and comments exactly as they were there. Edit here; build_site
imports these back under the same names."""
import datetime
import hashlib
import json
import os
import shutil
import site_lib.shell as _shell
import store
from site_lib.articles import _rfc822, article_url
from site_lib.config import ADSENSE_CLIENT, DIST, HERE, NEWLINE, REF_TODAY, SITE_BASE, SITE_DESC, SITE_NAME, SITE_TAGLINE
from site_lib.crests import CRESTS_CACHE, _CREST_MAP
from site_lib.loaders import build_info
from site_lib.shell import _LASTMOD, write, write_text
from site_lib.snippets import CSS, LEGENDS_CSS
from site_lib.text import esc, strip_tags


from site_lib.sitemap import SITEMAP_PARTS, sitemap_part  # noqa: E402


def robots_sitemap_ads(articles, urls):
    # ---- robots + sitemap + ads.txt ----
    # Disallow (2026-12-30): files that are not pages and were taking the
    # crawl - the 12-22 coverage export held 41 .ics files and several JSON
    # ones under «Crawled - not indexed». Only what no page needs to RENDER:
    # the calendar files, the line-up and squad JSON a tap opens (/lu, /sq)
    # and the counter endpoint (/e). /im, /pi and /matches/d|l stay open.
    write("robots.txt", f"User-agent: *\nAllow: /\nDisallow: /*.ics$\nDisallow: /lu/\nDisallow: /sq/\nDisallow: /e/\n"
                        f"Sitemap: {SITE_BASE}/sitemap.xml\n"
                        f"Sitemap: {SITE_BASE}/sitemap-news.xml\n"
                        f"Sitemap: {SITE_BASE}/sitemap-videos.xml\n")
    # VIDEO SITEMAP (2026-12-10, user): every match page that plays its
    # highlight on our site, with the video's title, thumbnail, player and
    # upload date - what Google needs to index the VIDEO, not only the page.
    # Its own file beside the news one (named in robots.txt, outside the
    # index), so every page still sits in exactly one file of sitemap.xml.
    from site_lib.media import VIDEO_PAGES
    vs = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
          'xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">']
    _seen = set()
    for v in VIDEO_PAGES:
        if v["loc"] in _seen:
            continue
        _seen.add(v["loc"])
        vs.append(f'  <url><loc>{esc(SITE_BASE + v["loc"])}</loc><video:video>'
                  f'<video:thumbnail_loc>https://i.ytimg.com/vi/{esc(v["vid"])}/hqdefault.jpg</video:thumbnail_loc>'
                  f'<video:title>{esc(v["title"])}</video:title>'
                  f'<video:description>{esc(v["desc"])}</video:description>'
                  f'<video:player_loc>https://www.youtube.com/embed/{esc(v["vid"])}</video:player_loc>'
                  + (f'<video:publication_date>{esc(v["published"])}</video:publication_date>' if v["published"] else "")
                  + '<video:family_friendly>yes</video:family_friendly>'
                  '</video:video></url>')
    vs.append("</urlset>")
    write("sitemap-videos.xml", "\n".join(vs))
    print(f"  + video sitemap: {len(_seen)} pages")
    # Google-News sitemap: only articles from the last 48h belong here (News
    # ignores older entries). An empty urlset is valid on quiet days.
    news_cut = (datetime.date.today() - datetime.timedelta(days=2)).isoformat()
    ns = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
          'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">']
    # one entry per URL: a match's preview and report share /m/<id>, and the
    # newest (the report) is first (SEO audit 2026-11-06: 2 duplicated URLs)
    _seen = set()
    for a in articles:
        if (a.get("pub_date") or "") >= news_cut and article_url(a) not in _seen:
            _seen.add(article_url(a))
            ns.append(f"  <url><loc>{esc(article_url(a))}</loc><news:news>"
                      f"<news:publication><news:name>{esc(SITE_NAME)}</news:name>"
                      "<news:language>ar</news:language></news:publication>"
                      f"<news:publication_date>{esc(a.get('pub_ts') or a['pub_date'])}</news:publication_date>"
                      f"<news:title>{esc(a['title'])}</news:title></news:news></url>")
    ns.append("</urlset>")
    write("sitemap-news.xml", "\n".join(ns))
    # RSS 2.0 feed: newest 30 articles (aggregators, Google News/Discover
    # discovery, and anyone following the site outside Facebook).
    rss = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" '
           'xmlns:media="http://search.yahoo.com/mrss/">', '<channel>',
           f'<title>{esc(SITE_NAME)} — {esc(SITE_TAGLINE)}</title>',
           f'<link>{SITE_BASE}/</link>',
           f'<description>{esc(strip_tags(SITE_DESC))}</description>',
           '<language>ar</language>',
           f'<atom:link href="{SITE_BASE}/feed.xml" rel="self" type="application/rss+xml"/>',
           f'<image><url>{SITE_BASE}/assets/logo.png</url><title>{esc(SITE_NAME)}</title>'
           f'<link>{SITE_BASE}/</link></image>']
    _lb = _rfc822(articles[0]) if articles else ""
    if _lb:
        rss.append(f'<lastBuildDate>{_lb}</lastBuildDate>')
    for a in articles[:30]:
        _u = article_url(a)
        _d = _rfc822(a)
        _img = a.get("image_url") or ""
        rss.append('<item>'
                   f'<title>{esc(a["title"])}</title>'
                   f'<link>{esc(_u)}</link>'
                   f'<guid isPermaLink="true">{esc(_u)}</guid>'
                   + (f'<pubDate>{_d}</pubDate>' if _d else "")
                   + f'<description>{esc(strip_tags(a.get("summary")))}</description>'
                   + (f'<media:content url="{esc(_img)}" medium="image"/>' if _img else "")
                   + '</item>')
    rss.append('</channel></rss>')
    write("feed.xml", "\n".join(rss))
    if ADSENSE_CLIENT:   # AdSense seller declaration (clears the ads.txt warning)
        write("ads.txt", f"google.com, {ADSENSE_CLIENT.replace('ca-', '')}, DIRECT, f08c47fec0942fa0\n")
    # <lastmod> tells Google which of the ~600 URLs actually changed since its
    # last crawl (it ignores changefreq/priority but uses lastmod). Listing,
    # team, standings and scorers pages are rebuilt with fresh data every
    # run -> today; legal/static pages carry none.
    _dyn = ("/", "/news.html", "/stats.html", "/analysis.html", "/insights.html", "/goals.html", "/leagues.html")
    # ONE FILE PER PAGE TYPE, sitemap.xml their index (2026-12-03, item 39 of
    # the rival-sites review): Search Console reports «indexed / not indexed»
    # per sitemap FILE, so one file of 2,000 mixed URLs could only say «some
    # pages are not indexed» - never whether they were matches, articles or
    # clubs. The address in robots.txt and in Search Console stays
    # /sitemap.xml. Every URL is in exactly one file; indexnow.sitemap_text()
    # reads the index and its files back as one text.
    # THE IMAGE SITEMAP (site review 2026-12-13, item 22): a page that an
    # article of ours is published on names that article's photo - our own
    # file under /media, never an SVG placeholder, never the site banner.
    # The newest article of a page wins (a match's report over its preview).
    def _pk(u):
        return u[:-5] if u.endswith(".html") else u
    page_img = {}
    for a in articles:
        _im = str(a.get("image_url") or "")
        _pu = article_url(a)
        _pu = _pu[len(SITE_BASE):] if _pu.startswith(SITE_BASE) else _pu
        if "/media/" in _im and _im.lower().split("?")[0].endswith((".jpg", ".jpeg", ".png", ".webp")):
            page_img.setdefault(_pk(_pu), _im if _im.startswith("http") else SITE_BASE + _im)
    parts = {k: [] for k, _ in SITEMAP_PARTS}
    for u in urls:
        lm = _LASTMOD.get(u)
        if not lm and (u in _dyn or u.startswith(("/news/", "/team/", "/standings/", "/scorers/", "/assists/", "/analysis/"))):
            lm = REF_TODAY
        parts[sitemap_part(u)].append((u, lm))
    index = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for k, _ in SITEMAP_PARTS:
        if not parts[k]:
            continue
        _has_img = any(_pk(u) in page_img for u, _ in parts[k])
        sm = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
              + (' xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"' if _has_img else "") + '>']
        for u, lm in parts[k]:
            sm.append(f"  <url><loc>{esc(SITE_BASE + u)}</loc>"
                      + (f"<lastmod>{esc(lm)}</lastmod>" if lm else "")
                      + (f"<image:image><image:loc>{esc(page_img[_pk(u)])}</image:loc></image:image>" if _pk(u) in page_img else "")
                      + "</url>")
        sm.append("</urlset>")
        write(f"sitemap-{k}.xml", "\n".join(sm))
        newest = max((lm for _, lm in parts[k] if lm), default="")
        index.append(f"  <sitemap><loc>{SITE_BASE}/sitemap-{k}.xml</loc>"
                     + (f"<lastmod>{esc(newest)}</lastmod>" if newest else "") + "</sitemap>")
    index.append("</sitemapindex>")
    write("sitemap.xml", "\n".join(index))
    print("  + sitemap: " + ", ".join(f"{k} {len(parts[k])}" for k, _ in SITEMAP_PARTS if parts[k]))


def copy_root_files():
    # ---- passthrough root files (Google Search Console verification, etc.) ----
    extras = os.path.join(HERE, "root-extras")
    if os.path.isdir(extras):
        for fn in os.listdir(extras):
            src = os.path.join(extras, fn)
            if os.path.isfile(src):
                shutil.copy(src, os.path.join(DIST, fn))
                print("  + root file:", fn)


# Retired hubs and a deleted duplicate that Google still asks for (GSC «Not
# found (404)», 2026-10-09): a permanent redirect to the nearest living page
# instead of a 404 - the equity and the crawl budget follow the redirect.
STATIC_REDIRECTS = [
    ("/scorers", "/scorers/egypt"),      # the old single scorers page -> the Egyptian hub
    ("/videos", "/"),                     # feature switched off (SHOW_VIDEOS)
    ("/reels", "/"),                      # feature switched off (SHOW_REELS)
    ("/headlines", "/"),                  # aggregated press headlines off since the AdSense review
    ("/a/573", "/a/567"),                 # the Shenawy triple-publish duplicate, deleted; its link text was Fathy's injury
]


def write_redirects(_moved):
    # ---- _redirects: the match pieces that moved into their match page ----
    # Cloudflare Workers static-asset routing reads this file. Both spellings
    # are listed because the extensionless form is the official URL (write()
    # normalizes every internal link) while published Facebook posts and old
    # Google results can still carry either.
    if True:
        lines = []
        for old_path, new_path in list(STATIC_REDIRECTS) + list(_moved or []):
            # the extensionless form is the canonical one; targeting the .html
            # name would make every redirect a 301 into a 307 (Workers assets
            # redirect /x.html -> /x), the chain that cost us indexing once
            new_path = new_path[:-5] if new_path.endswith(".html") else new_path
            lines.append(f"{old_path} {new_path} 301")
            lines.append(f"{old_path}.html {new_path} 301")
        from site_lib.config import PREDICTIONS_ON
        if not PREDICTIONS_ON:
            for p in ("/analysis", "/analysis.html", "/analysis/*", "/predictions", "/predictions.html"):
                lines.append(f"{p} / 302")     # /matches itself 301s to / - no chain
        write_text("_redirects", NEWLINE.join(lines) + NEWLINE)
        print(f"  + _redirects: {len(_moved or [])} match piece(s) 301 to their match page "
              f"+ {len(STATIC_REDIRECTS)} retired paths")


def copy_crests():
    # ---- mirrored crests (downloaded by local_crest during rendering) ----
    if _CREST_MAP:
        dest = os.path.join(DIST, "assets", "crests")
        os.makedirs(dest, exist_ok=True)
        n = 0
        for local in set(_CREST_MAP.values()):
            if not local.startswith("/assets/crests/"):
                continue                      # remote fallback, nothing to copy
            fn = local.rsplit("/", 1)[-1]
            src = os.path.join(CRESTS_CACHE, fn)
            if os.path.exists(src):
                shutil.copy(src, os.path.join(dest, fn))
                n += 1
        print(f"  + crests mirrored: {n}")


def copy_media_and_build_info(_preds, articles, matches):
    # ---- uploaded media (article images added via the admin page) ----
    media = os.path.join(HERE, "media")
    if os.path.isdir(media):
        os.makedirs(os.path.join(DIST, "media"), exist_ok=True)
        n = 0
        for fn in os.listdir(media):
            src = os.path.join(media, fn)
            if os.path.isfile(src):
                shutil.copy(src, os.path.join(DIST, "media", fn))
                n += 1
        thumbs = os.path.join(media, "thumbs")
        if os.path.isdir(thumbs):                 # the 640px card copies
            os.makedirs(os.path.join(DIST, "media", "thumbs"), exist_ok=True)
            for fn in os.listdir(thumbs):
                src = os.path.join(thumbs, fn)
                if os.path.isfile(src):
                    shutil.copy(src, os.path.join(DIST, "media", "thumbs", fn))
                    n += 1
        if n:
            print(f"  + media files: {n}")

    write_text("build-info.json", json.dumps(build_info(articles, _preds),
                                             ensure_ascii=False))

    try:
        _rw, _st = store.writes()
        _rr, _ = store.reads()
        if _st:
            print(f"  · D1: {_rw} rows written, {_rr} rows read in {_st} statements "
                  f"this run (free tier per DAY, shared with every workflow and "
                  f"the Worker: 100,000 written / 5,000,000 read)")
    except Exception:                                        # noqa: BLE001
        pass
    print(f"Built {len(articles)} articles, {len(matches)} matches -> {DIST}")
    print(f"SITE_BASE = {SITE_BASE}  (edit build_site.py to change, then rebuild)")


def write_assets():
    # ---- assets: css + logo ----
    from site_lib.text import css_min
    _css = css_min(CSS + "\n" + LEGENDS_CSS)
    # «الوضع الليلي» (2026-11-27): the dark theme is generated from the light
    # sheet, rule by rule (site_lib/dark.py), and rides in the same file
    from site_lib.dark import dark_css
    _css += dark_css(_css)
    _shell.CSS_VER = hashlib.md5(_css.encode("utf-8")).hexdigest()[:8]   # changes only when CSS changes
    with open(os.path.join(DIST, "assets", "style.css"), "w", encoding="utf-8") as f:
        f.write(_css)
    # the shared scripts as one cached file (shell.app_js says why)
    _js = _shell.app_js()
    _shell.APP_JS_VER = hashlib.md5(_js.encode("utf-8")).hexdigest()[:8]
    with open(os.path.join(DIST, "assets", "app.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write(_js)
    # /favicon.ico at the site root — the legacy fallback path some crawlers
    # (and Google's favicon fetcher) request directly; was a 404 before
    _ico = os.path.join(HERE, "assets-src", "favicon.ico")
    if os.path.exists(_ico):
        shutil.copy(_ico, os.path.join(DIST, "favicon.ico"))
    _fav = os.path.join(HERE, "assets-src", "favicon.png")
    if os.path.exists(_fav):
        shutil.copy(_fav, os.path.join(DIST, "assets", "favicon.png"))
    # web push (2026-09-27): the notification icon + badge and the home-screen
    # icons the manifest names, and the header wordmark - all from tools/make_brand.py
    for _pi in ("icon-192.png", "icon-512.png", "badge-96.png", "brand-logo.png"):
        _pp = os.path.join(HERE, "assets-src", _pi)
        if os.path.exists(_pp):
            shutil.copy(_pp, os.path.join(DIST, "assets", _pi))
    # the self-hosted Almarai (2026-11-12): the three woff2 the stylesheet names
    _fdir = os.path.join(HERE, "assets-src", "fonts")
    os.makedirs(os.path.join(DIST, "assets", "fonts"), exist_ok=True)
    for _fn in sorted(os.listdir(_fdir)):
        if _fn.endswith(".woff2"):
            shutil.copy(os.path.join(_fdir, _fn), os.path.join(DIST, "assets", "fonts", _fn))
    _ogb = os.path.join(HERE, "assets-src", "og-banner.png")
    if os.path.exists(_ogb):
        shutil.copy(_ogb, os.path.join(DIST, "assets", "og-banner.png"))
    for _logo in (os.path.join(HERE, "assets-src", "logo.png"),
                  os.path.join(HERE, "..", "shared-components", "static-files", "icons", "app-icon-192.png")):
        if os.path.exists(_logo):
            shutil.copy(_logo, os.path.join(DIST, "assets", "logo.png"))
            break

    urls = ["/"]   # /matches 301s to / since 2026-11-17 (worker.js)
    return urls
