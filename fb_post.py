# -*- coding: utf-8 -*-
"""Post new articles to the Elgoon Facebook page via the Graph API.

Called by .github/workflows/publish.yml AFTER the site is deployed:

    python fb_post.py --auto

--auto posts every article in data/articles.json that (a) is not yet recorded in
the state store (store.py: D1 when configured, else the old json file) and
(b) was published within the last AUTO_MAX_AGE_H hours - oldest first, at most
AUTO_MAX_PER_RUN per run - so the first run never floods the page with old
articles, and two articles written in one slot both get posted.

CLAIM-THEN-POST (2026-09-09): the run INSERTs a claim keyed on the article id
BEFORE it posts, so a concurrent run loses on the primary key instead of
posting the same article twice - which is what happened to article 422 on
2026-09-07, when two overlapping publish runs both read a json state file that
neither had written yet. A claim with no post_id is released on any deferral
and expires after store.CLAIM_TTL_SEC, so a run that dies mid-post cannot
silence an article forever.

PREVIEW SAFETY (the two 404-preview incidents):
  * 2026-09-03, article 358: the post was made from daily-article.yml at commit
    time, 1-2 min BEFORE publish.yml deployed the page -> Facebook cached the
    404 page as the link preview. Fix: post from publish.yml after Deploy.
  * 2026-09-04, article 364: posted seconds AFTER a successful Deploy and still
    got the 404 preview - Cloudflare's asset deploy is eventually consistent
    across edges, so Facebook's (US) crawler fetched the previous version.
    Fix: (1) wait until the article URL itself serves the real page, (2) ask
    Facebook to scrape and CHECK the og:title it got back, retrying for up to
    ~a minute, (3) if it still looks like the 404 page, DEFER the post to the
    next run (state untouched) instead of publishing a broken preview,
    (4) a heal pass re-scrapes recently posted URLs whose preview was never
    confirmed good, so an existing post picks up the real preview.

Legacy form (kept for manual use):  python fb_post.py "<prev top article_id>"
posts the top article when its id differs from the argument, no state.

Silently skips when FB_PAGE_TOKEN is absent. Never fails the workflow.
FB_PAGE_TOKEN = long-lived PAGE token with pages_manage_posts, and the Meta
app MUST be published (Live): posts made while the app is in Development mode
are visible to the app's admins only (see FB_AUTOPOST_RUNBOOK.md).
"""
import datetime
import io
from zoneinfo import ZoneInfo
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import store  # noqa: E402 - needs HERE on sys.path first
SITE = "https://elgoon.com"
GRAPH = "https://graph.facebook.com/v23.0"
# the Elgoon page (2026-10-09): every post id on record starts with it.
# --whoami refuses a token that is not THIS page's - a page token of another
# page the same user manages posts green runs to the wrong page.
PAGE_ID = "104238901487012"
GRAPH_FEED = f"{GRAPH}/me/feed"
GRAPH_PHOTOS = f"{GRAPH}/me/photos"
MEDIA = os.path.join(HERE, "media")
# Growth plan week 1 (2026-10-08): Facebook reaches further with a PHOTO post
# than with a link post, so an article now goes out as its own image (the
# matchup card or the article photo) with the text as the caption and the
# link inside the text. A/B for two weeks: EVEN article ids = photo, ODD = the
# old link post; the variant is a function of the id, so Insights can be
# read per variant without storing anything. Set False to go back to links.
PHOTO_AB = True
# THE A/B ENDED 2026-11-20 (user: «ثبّت الصورة»): it had run since 2026-10-08,
# its read-out was due on 10-22 and was never read, and half the article
# posts were still going out as links. From this date EVERY article goes out
# as a photo post (post_variant); variant() - the id's parity - stays as the
# record of how the posts of the experiment's weeks went out, for
# growth_kpi.py and fb_ab_list.py. Set False to go back to link posts.
PHOTO_ALWAYS = True
# PREDICTION POSTS ARE OFF unless the repo variable FB_PREDICTIONS is "on"
# (user, 2026-10-18: «مش عايز بوستات للتوقعات على الفيس بوك الفترة دى»). Covers
# the prediction CARD post (--prediction), and the auto-posting of articles
# that ARE a prediction: kind=analysis, a preview titled «توقع الجون:», or
# any article whose fb_post text carries the model line. News and match
# reports (kind=report) always post. Flip: Settings > Secrets and variables > Actions >
# Variables > FB_PREDICTIONS = on (both workflows pass it through).
FB_PREDICTIONS = (os.environ.get("FB_PREDICTIONS", "") or "").strip().lower() == "on"
# ...and the site-wide switch (site_lib/config.py PREDICTIONS_ON, user 2026-10-25)
# wins over the variable: while it is off nothing about predictions is posted,
# whatever FB_PREDICTIONS says
from site_lib.config import PREDICTIONS_ON as _PRED_ON      # noqa: E402
from site_lib.pred_off import strip_lines as _strip_pred    # noqa: E402
if not _PRED_ON:
    FB_PREDICTIONS = False
PREDICTION_MARKS = ("توقع الجون", "نموذج الجون", "توقعات الجون",
                    "توقع يلا سكور", "نموذج يلا سكور", "توقعات يلا سكور")   # both names (rebrand 2026-11-04)


def is_prediction_post(art):
    """True when the article's Facebook post would be a prediction post.
    A match REPORT is never one (user, 2026-10-18: «التقارير تنزل على الفيس
    عادي، التوقعات بس هي اللي متنزلش مؤقتًا»), even when it says how our
    prediction fared."""
    if (art.get("kind") or "") == "report":
        return False
    if (art.get("kind") or "") == "analysis":
        return True
    title = (art.get("title") or "").strip()
    if (art.get("kind") or "") == "preview" and title.startswith(("توقع الجون", "توقع يلا سكور")):
        return True
    text = title + chr(10) + str(art.get("fb_post") or "")
    return any(k in text for k in PREDICTION_MARKS)
AUTO_MAX_AGE_H = 6       # --auto never posts an article older than this (10 articles/day: 12h re-posted a half-day backlog on 2026-09-03)
AUTO_MAX_PER_RUN = 1     # --auto posts at most this many per run (3 until 2026-11-20)
# THE DAILY CAP (user 2026-11-20, «اعمل 4», after the social review: the page
# took 6-16 article posts a day, 58 posts in all on 8 November, and 54 article
# posts in one October week left the followers flat). At most ARTICLE_DAILY_CAP
# article posts a Cairo day, ARTICLE_GAP_MIN apart, the Egyptian and Sudanese
# sides first, then the other curated clubs, then the rest. The 09-12 rule «an
# article on the site lands on Facebook» still holds: what the cap leaves out
# goes in ONE evening post, the digest (digest_due / post_digest below).
ARTICLE_DAILY_CAP = 5
ARTICLE_GAP_MIN = 60
# Of the day's ARTICLE_DAILY_CAP posts, at most this many go to match REPORTS
# of sides that are not ours (HOME_SLUGS). The reports of a European night are
# written 00:00-01:00, so on 23, 25 and 26 November all five posts were gone
# by 05:30 and the day's news - the Zamalek players' statement, Egypt out of
# the CAF shortlist - reached the page only as a line of the 21:00 digest.
# Such a match already has its full-time card, its reel and the results card.
FOREIGN_REPORT_CAP = 2
DIGEST_HOUR = 21         # Cairo: the digest goes out on the first run from this hour
DIGEST_MAX = 8           # titles in the digest; the rest are behind its /news link
HOME_SLUGS = ("al-ahly", "zamalek", "pyramids", "egypt", "sudan")   # الهلال السوداني out 2027-01-01
# POSTING WINDOW - OFF (2026-09-12, second decision of the day). A window of
# Cairo hours [open, close) was added in the morning to post only 13:00-01:00
# ("fewer runs"); by the afternoon the user restated the rule the page should
# follow: an article that lands on the site lands on Facebook - and the two
# morning slots (09:00, 11:00) were waiting up to four hours. None = post at
# any hour. The machinery (window_open / open_hours) stays for the tests and
# for the day someone wants a window again: set e.g. (13, 1). Runs are not
# affected either way - publish.yml dispatches the poster only when
# `--pending` finds an article.
POST_WINDOW = None
CAIRO = ZoneInfo("Africa/Cairo")
NOT_FOUND_MARK = "الصفحة غير موجودة"   # <title> of dist/404.html
LIVE_TRIES, LIVE_WAIT = 6, 10          # wait up to ~60s for the URL to serve the page
SCRAPE_TRIES, SCRAPE_WAIT = 4, 10      # then up to ~40s for Facebook's crawler to see it
HEAL_WINDOW_H = 4                      # re-scrape posts younger than this whose preview isn't confirmed


MAX_POST_ATTEMPTS = 3    # a permanently failing article must not eat a slot forever


def load_articles():
    """The articles as the SITE sees them. The committed export is a copy of
    D1 cut by the article run that published; when that copy is behind D1
    (2026-10-15: article 801 was live on the site for an hour with no export
    commit, so --pending counted 0 and nothing was dispatched - the user asked
    why the Hany story never reached the page), the poster must read D1 like
    the build does. Same one-row signature check as build_site: the full pull
    only when the export's sig is stale, so the read budget is untouched on a
    quiet cycle. json backend (laptop, tests): the file, unchanged."""
    with open(os.path.join(HERE, "data", "articles.json"), encoding="utf-8") as f:
        doc = json.load(f)
    items = doc["results"][0]["items"]
    if store.backend() == "json":
        return items
    try:
        sig = store.articles_sig()
        if sig and sig == doc.get("sig"):
            return items
        fresh = store.article_all()
        print(f"articles: export sig {doc.get('sig')!r} != store {sig!r} - read {len(fresh)} from D1", file=sys.stderr)
        return fresh
    except Exception as e:  # noqa: BLE001 - never block a post over the freshness check
        print(f"articles: D1 read failed ({e}) - using the export", file=sys.stderr)
        return items


def article_age_hours(art):
    ts = (art.get("pub_ts") or "").strip()
    try:
        t = datetime.datetime.fromisoformat(ts)
        if t.tzinfo is None:
            t = t.replace(tzinfo=datetime.timezone.utc)
        return (datetime.datetime.now(datetime.timezone.utc) - t).total_seconds() / 3600
    except Exception:
        return None       # unknown age (old articles have no pub_ts)


def _now():
    return datetime.datetime.now(datetime.timezone.utc)


def window_open(now=None):
    """Is the Facebook posting window open at `now` (Cairo clock)?"""
    if not POST_WINDOW:
        return True
    h = (now or _now()).astimezone(CAIRO).hour
    o, c = POST_WINDOW
    return (o <= h or h < c) if o > c else (o <= h < c)


def open_hours(since, now=None):
    """Hours between `since` and `now` during which the window was open.
    Walks the span hour by hour (it is at most a day or two long), so the
    freshness rule sees a night-time article as 0 h old when the page reopens."""
    now = now or _now()
    if not POST_WINDOW:
        return (now - since).total_seconds() / 3600
    if since >= now:
        return 0.0
    total, t = 0.0, since
    while t < now:
        step = min(now, (t + datetime.timedelta(hours=1)).replace(minute=0, second=0, microsecond=0))
        if step <= t:
            step = min(now, t + datetime.timedelta(hours=1))
        if window_open(t):
            total += (step - t).total_seconds() / 3600
        t = step
    return total


def article_pub_dt(art):
    ts = (art.get("pub_ts") or "").strip()
    try:
        t = datetime.datetime.fromisoformat(ts)
        return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)
    except Exception:
        return None


def article_link(art):
    # extensionless = the canonical URL form (build_site._clean_urls).
    # A match preview/report lives inside its match page since 2026-09-16
    # (build_site.article_href) - posting /a/<id> would share a redirect, and
    # Facebook would cache the redirect target's card under the wrong url.
    if art.get("kind") in ("preview", "report") and art.get("match_id"):
        return f"{SITE}/m/{str(art['match_id']).strip()}"
    return f"{SITE}/a/{str(art.get('article_id', '')).strip()}"


# the writer composes fb_post BEFORE the article has its number and leaves a
# stand-in in the link: /a/NEWID.html, /a/ID.html, /a/PLACEHOLDER.html ...
# 59 posts went out with such a link, a 404 (review 2026-11-26). Any /a/<word>
# that is not a number is the article's own link - and so is /a/0 (2026-12-09:
# four posts carried «/a/0.html», which opens an old Barcelona result; no
# article is number 0, so a zero is always a stand-in).
_STANDIN_LINK = re.compile(re.escape(SITE) + r"/a/(?:(?![0-9])[A-Za-z_]+|0+(?![0-9]))(?:\.html)?")


def own_link_text(message, art):
    """The post text with a stand-in link replaced by the article's real one,
    and the old «.html» form by the canonical one."""
    link = article_link(art)
    return _STANDIN_LINK.sub(link, message or "").replace(link + ".html", link)


def page_is_live(link):
    """True when OUR site serves the real article at `link` (200 + not the 404 title)."""
    try:
        req = urllib.request.Request(link + f"?cb={int(time.time())}",
                                     headers={"User-Agent": "yalla-score-fbpost/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read(20000).decode("utf-8", "replace")
        return r.status == 200 and NOT_FOUND_MARK not in body
    except Exception:
        return False


def wait_live(link):
    for i in range(LIVE_TRIES):
        if page_is_live(link):
            return True
        print(f"  {link} not live yet (try {i + 1}/{LIVE_TRIES}) - waiting {LIVE_WAIT}s")
        time.sleep(LIVE_WAIT)
    return False


def scrape(token, link):
    """Ask Facebook to (re)fetch the URL now. Returns the og dict ({} on error)."""
    data = urllib.parse.urlencode({"id": link, "scrape": "true", "access_token": token}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(GRAPH + "/", data=data), timeout=30) as r:
            og = json.load(r)
        print(f"  scraped {link}: title={og.get('title', '')!r}")
        return og if isinstance(og, dict) else {}
    except Exception as e:  # noqa: BLE001
        print(f"  scrape failed ({e})")
        return {}


def og_ok(og):
    title = (og.get("title") or "").strip()
    return bool(title) and NOT_FOUND_MARK not in title


def scrape_until_ok(token, link):
    """Scrape, and if Facebook still sees the 404 page retry a few times.
    Returns (ok, og)."""
    og = {}
    for i in range(SCRAPE_TRIES):
        og = scrape(token, link)
        if og_ok(og):
            return True, og
        if i < SCRAPE_TRIES - 1:
            print(f"  preview not ready (try {i + 1}/{SCRAPE_TRIES}) - waiting {SCRAPE_WAIT}s")
            time.sleep(SCRAPE_WAIT)
    return False, og


def variant(art):
    """"photo" or "link" for this article - by id parity while the A/B runs."""
    if not PHOTO_AB:
        return "link"
    try:
        return "photo" if int(str(art.get("article_id", "")).strip()) % 2 == 0 else "link"
    except ValueError:
        return "link"


def post_variant(art):
    """How an article goes out NOW: a photo post (PHOTO_ALWAYS), else what
    the experiment's parity says."""
    return "photo" if PHOTO_ALWAYS else variant(art)


def image_bytes(art):
    """The article's image as bytes: media/<name> from the checkout first, else
    downloaded; None for our SVG placeholders (Facebook refuses SVG) or when
    nothing can be read - the caller then falls back to a link post."""
    url = (art.get("image_url") or "").strip()
    if not url or url.lower().endswith(".svg"):
        return None
    name = os.path.basename(urllib.parse.urlparse(url).path)
    local = os.path.join(MEDIA, name)
    try:
        if name and os.path.isfile(local):
            with open(local, "rb") as f:
                return f.read()
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "yallascore-fb"}),
                                    timeout=30) as r:
            data = r.read()
        return data if len(data) > 1000 else None
    except Exception as e:                              # noqa: BLE001
        print(f"  image unavailable ({e}) - link post instead")
        return None


def _multipart(fields, files):
    boundary = "----yallascore" + str(int(time.time() * 1000))
    out = []
    for k, v in fields.items():
        out += [f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n".encode("utf-8"),
                str(v).encode("utf-8"), b"\r\n"]
    for k, (fn, data, ctype) in files.items():
        out += [f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{fn}\"\r\n"
                f"Content-Type: {ctype}\r\n\r\n".encode("utf-8"), data, b"\r\n"]
    out.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(out), f"multipart/form-data; boundary={boundary}"


# «which post brought the visit?» (link_tag.py, 2026-12-03): every link to the
# site in a caption carries ?f=<kind>. The two functions every post goes
# through mark what is not marked yet with the kind in _TAG - post_event and
# post_article set it for their own posts, anything else is the general "fb".
_TAG = ["fb"]


def _marked(text):
    import link_tag as LT
    from site_lib.clubs import shown            # the reader's spelling of a club (2026-12-03)
    return shown(LT.tag_text(text, _TAG[0]))


def post_photo(token, img, caption):
    """Upload the image as a page photo with the post text as its caption.
    Returns the Graph post id, raises on failure."""
    caption = _marked(caption)
    body, ctype = _multipart({"caption": caption, "access_token": token},
                             {"source": ("article.jpg", img, "image/jpeg")})
    req = urllib.request.Request(GRAPH_PHOTOS, data=body,
                                 headers={"Content-Type": ctype, "Content-Length": str(len(body))})
    with urllib.request.urlopen(req, timeout=60) as r:
        resp = json.load(r)
    return resp.get("post_id") or resp.get("id")


# ---- THE SHORT-POST TEST (2026-12-26, item 18 of the 12-25 review; the owner:
# «جهّز التجربة على نص المقالات لمدة أسبوعين»). His 09-05 rule makes an
# article's post the whole article condensed (median 668 characters) and it
# brings 15 visits a post against 25 for a highlight or calculator post. For
# two weeks HALF the articles (an even article id) go out short: the first
# line, the next two facts, one line that says how many more facts the page
# holds, the link and the hashtags. Nothing is rewritten - lines are only
# dropped - and the writer's prompts do not change. A short post's visits are
# counted as `art-short`, the others stay `art`. Off unless the repo variable
# FB_ART_SHORT is "on"; over by itself after ART_SHORT_UNTIL.
ART_SHORT_FROM, ART_SHORT_UNTIL = "2026-12-26", "2027-01-09"
ART_SHORT_FACTS = 2
ART_SHORT_MIN_DROPPED = 2        # dropping one line is not a different post


def art_short_on(today=None):
    if (os.environ.get("FB_ART_SHORT", "") or "").strip().lower() != "on":
        return False
    if today is None:
        from zoneinfo import ZoneInfo
        today = datetime.datetime.now(ZoneInfo("Africa/Cairo")).strftime("%Y-%m-%d")
    return ART_SHORT_FROM <= str(today)[:10] <= ART_SHORT_UNTIL


def _more_facts(n):
    return {1: "معلومة أخرى", 2: "معلومتان أخريان"}.get(n) or (f"{n} معلومات أخرى" if n <= 10 else f"{n} معلومة أخرى")


def art_short_text(message):
    """The short form of a post text, or None when it cannot be cut (fewer
    than ART_SHORT_MIN_DROPPED lines would go). Kept as written: the first
    line, the next ART_SHORT_FACTS lines, every line with a link to the site
    and the hashtag lines. The writer's own «... على الموقع 👇» line is
    replaced by the count of what was left out."""
    lines = [ln.strip() for ln in (message or "").split("\n") if ln.strip()]
    tags = [ln for ln in lines if ln.startswith("#")]
    links = [ln for ln in lines if "https://" in ln and not ln.startswith("#")]
    body = [ln for ln in lines if ln not in tags and ln not in links and "👇" not in ln]
    dropped = len(body) - 1 - ART_SHORT_FACTS
    if dropped < ART_SHORT_MIN_DROPPED or not links:
        return None
    out = [body[0], ""] + body[1:1 + ART_SHORT_FACTS] + ["", f"على الموقع: {_more_facts(dropped)} والتفاصيل الكاملة 👇"]
    return "\n".join(out + links + ([""] + tags if tags else []))


def art_short(message, art, today=None):
    """(text, True) when THIS article is in the test's short half and its
    text can be cut, else (message, False)."""
    try:
        even = int(str(art.get("article_id", "")).strip()) % 2 == 0
    except ValueError:
        even = False
    if not even or not art_short_on(today):
        return message, False
    short = art_short_text(message)
    return (short, True) if short else (message, False)


def post_article(token, art):
    """Publish the post (page already verified live by the caller): a PHOTO
    post when the image can be read (every article since 2026-11-20), else
    the classic link post."""
    link = article_link(art)
    _TAG[0] = "art"                    # an article's post (reset by the next post_event)
    title = (art.get("title") or "").strip()
    summary = (art.get("summary") or "").strip()
    # the article task writes a crafted fb_post (same text the user copies
    # from /fb.html) - prefer it; fall back to the plain generated format
    message = (art.get("fb_post") or "").strip() or f"⚽ {title}\n\n{summary}\n\n\U0001f449 {link}"
    # the stored post text may carry the old «/a/<id>.html» form, which only
    # redirects to the canonical link - share the canonical one (2026-11-13)
    message = own_link_text(message, art)
    if not _PRED_ON:
        # a report written while the model was on can still carry its line
        # («🤖 …», «هل أصاب توقع الجون») - those lines never go out now
        message = _strip_pred(message)
    message, is_short = art_short(message, art)
    if is_short:
        _TAG[0] = "art-short"
        print("  short-post test: this article goes out short")
    if post_variant(art) == "photo":
        img = image_bytes(art)
        if img:
            # Facebook only: the image 4:5 with the headline on it (item 25 of
            # the 12-25 review) when FB_ART_45 is on; any failure = the
            # article's own image, as before
            import fb_art_image as _A45
            if _A45.on():
                tall = _A45.compose(img, title)
                if tall:
                    img = tall
                    print("  image: 4:5 with the headline")
            if link not in message:
                message += f"\n{link}"          # a photo post has no link card: the URL lives in the text
            print(f"  variant=photo ({len(img) // 1024} KB)")
            return post_photo(token, img, message)
    print("  variant=link")
    import link_tag as _LT
    data = urllib.parse.urlencode({"message": _marked(message), "link": _LT.tag_url(link, _TAG[0]),
                                   "access_token": token}).encode()
    with urllib.request.urlopen(urllib.request.Request(GRAPH_FEED, data=data), timeout=30) as r:
        resp = json.load(r)
    return resp.get("id")


def try_post(token, art, og_verified=None):
    """Post one article and record it. Returns True on success. Never raises.
    The caller must already hold the claim (see auto())."""
    aid = str(art.get("article_id", "")).strip()
    try:
        pid = post_article(token, art)
        print(f"posted article {aid} to Facebook: post id {pid}")
        store.record_post("article", aid, pid, title=art.get("title"),
                          og_ok=bool(og_verified))
        return True
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:500]
        print(f"Facebook post FAILED (article {aid}): HTTP {e.code} {body}")
        store.bump_failed("article", aid, f"HTTP {e.code} {body[:200]}")
    except Exception as e:  # noqa: BLE001 - never block the publish over a social post
        print(f"Facebook post FAILED (article {aid}): {e}")
        store.bump_failed("article", aid, str(e)[:200])
    return False


def heal_previews(token):
    """Re-scrape recently posted URLs whose preview was never confirmed good.
    Facebook refreshes the existing post's preview from the new scrape."""
    by_id = {str(a.get("article_id")): a for a in load_articles()}
    for rec in store.unconfirmed("article", HEAL_WINDOW_H):
        aid = rec["ref_id"]
        if "seeded" in str(rec.get("post_id") or ""):
            continue
        link = article_link(by_id.get(str(aid)) or {"article_id": aid})
        print(f"heal: re-scraping {link}")
        if og_ok(scrape(token, link)):
            store.set_og_ok("article", aid)
            print(f"  preview for article {aid} is good now")


def article_rank(art):
    """0 = about an Egyptian or Sudanese side we follow, 1 = another curated
    club, 2 = the rest. The site's own matcher (names._team_news), so the Saudi
    «الأهلي» never ranks as the Egyptian club."""
    try:
        from site_lib.clubs import TEAM_PAGES
        from site_lib.names import _team_news
        hit = [tp["slug"] for tp in TEAM_PAGES if _team_news(tp, art)]
    except Exception:            # noqa: BLE001 - a ranking must never stop a post
        return 2
    return 0 if any(s in HOME_SLUGS for s in hit) else 1 if hit else 2


def foreign_report(art):
    """A match report about no side of ours (see FOREIGN_REPORT_CAP)."""
    return art.get("kind") == "report" and article_rank(art) > 0


def _day_start(now=None):
    """Epoch seconds of 00:00 today on the Cairo clock."""
    n = (now or _now()).astimezone(CAIRO)
    return int(n.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())


def posted_today(now=None):
    """Today's article posts (Cairo day), newest first. Bounded at both ends:
    a post stamped after `now`'s day is not today's (a clock passed in by a
    test, or a run started just before midnight)."""
    start = _day_start(now)
    return [r for r in store.posted_since("article", start) if r["posted_at"] < start + 86400]


def _no_post_yet():
    return set(store.posted_ids("article")) | set(store.posted_ids("digest_item"))


def digest_items(items, now=None):
    """Today's articles the daily cap left without a post: published on
    today's Cairo date, and either too old for a post of their own or the
    cap is already used up. Home sides first, then the newest."""
    now = now or _now()
    today = now.astimezone(CAIRO).date()
    capped = len(posted_today(now)) >= ARTICLE_DAILY_CAP
    done = _no_post_yet()
    out = []
    for art in items:
        aid = str(art.get("article_id", "")).strip()
        pub = article_pub_dt(art)
        if not aid or aid in done or not pub or pub.astimezone(CAIRO).date() != today:
            continue
        if not FB_PREDICTIONS and is_prediction_post(art):
            continue
        if capped or open_hours(pub, now) > AUTO_MAX_AGE_H:
            out.append(art)
    out.sort(key=lambda a: (article_rank(a), -article_pub_dt(a).timestamp()))
    return out


def digest_due(items, now=None):
    """The digest's articles when it is time for it and it has not gone out, else []."""
    now = now or _now()
    c = now.astimezone(CAIRO)
    if c.hour < DIGEST_HOUR or store.get_post("digest", c.date().isoformat()):
        return []
    return digest_items(items, now)


def digest_text(arts):
    """«أخبار اليوم على الجون»: each title with its link, then the news page."""
    lines = ["📰 أخبار اليوم على الجون", ""]
    for a in arts[:DIGEST_MAX]:
        lines += [f"▪️ {(a.get('title') or '').strip()}", article_link(a), ""]
    lines.append(f"كل الأخبار: {SITE}/news")
    return "\n".join(lines)


def post_digest(token, items, now=None, dry=False):
    """One post for the articles the cap left out. Claimed by the Cairo date,
    so two runs never post it twice; each article is recorded as a
    digest_item, so it never gets a post of its own afterwards."""
    _TAG[0] = "digest"                 # its visits counted apart from the general «fb» (2026-12-31)
    now = now or _now()
    arts = digest_due(items, now)
    if not arts:
        return None
    text = digest_text(arts)
    if dry or not token:
        print(text)
        return None
    day = now.astimezone(CAIRO).date().isoformat()
    if not store.claim("digest", day, title=f"{len(arts)} articles"):
        return None
    try:
        pid = post_text(token, text)
    except Exception as e:       # noqa: BLE001 - give the claim back, the next run retries
        store.release("digest", day)
        print(f"digest failed: {e}")
        return None
    store.record_post("digest", day, pid, title=f"{len(arts)} articles")
    for a in arts:
        aid = str(a.get("article_id", "")).strip()
        if store.claim("digest_item", aid, title=a.get("title")):
            store.record_post("digest_item", aid, pid, title=a.get("title"))
    print(f"digest posted: {len(arts)} article(s) -> {pid}")
    return pid


def pending(items, now=None):
    """The article(s) to post NOW: not yet posted, young enough, inside the
    day's cap and the gap since the last one; home sides first, then the
    oldest. Shared by --auto and --pending. This is a filter, not a lock -
    auto() still has to win the claim before it posts anything."""
    now = now or _now()
    today = posted_today(now)
    if len(today) >= ARTICLE_DAILY_CAP:
        print(f"daily cap: {len(today)} article posts today - the rest go in the digest", file=sys.stderr)
        return []
    if today and 0 <= now.timestamp() - today[0]["posted_at"] < ARTICLE_GAP_MIN * 60:
        return []                # the last article post is under an hour old
    posted = _no_post_yet()
    by_id = {str(a.get("article_id", "")).strip(): a for a in items}
    foreign_out = sum(1 for r in today if foreign_report(by_id.get(str(r.get("ref_id")).strip()) or {}))
    todo = []
    for art in items:
        aid = str(art.get("article_id", "")).strip()
        if not aid or aid in posted:
            continue
        if foreign_out >= FOREIGN_REPORT_CAP and foreign_report(art):
            continue          # its line is in the 21:00 digest; the slot stays for the day's news
        pub = article_pub_dt(art)
        age = open_hours(pub, now) if pub else None
        if age is None or age > AUTO_MAX_AGE_H:
            continue          # undated / old (in OPEN hours): never auto-posted
        if store.failed_count("article", aid) >= MAX_POST_ATTEMPTS:
            continue          # gave up on this one; don't burn a slot on it
        if not FB_PREDICTIONS and is_prediction_post(art):
            print(f"article {aid}: a prediction post - skipped (FB_PREDICTIONS is off)", file=sys.stderr)
            continue
        todo.append((age, art))
    todo.sort(key=lambda t: (article_rank(t[1]), -t[0]))   # home sides first, then the oldest
    return [art for _, art in todo][:min(AUTO_MAX_PER_RUN, ARTICLE_DAILY_CAP - len(today))]


def auto(token, items):
    print(f"state backend: {store.backend()}")
    todo = pending(items)
    if token:
        post_digest(token, items)
    if not todo:
        print("no new article to post")
    elif not token:
        print(f"FB_PAGE_TOKEN not set - {len(todo)} article(s) would be posted, skipping")
        return 0
    for art in todo:
        aid = str(art.get("article_id", "")).strip()
        # CLAIM BEFORE POSTING. This one line is the duplicate fix: the claim is
        # an INSERT on PRIMARY KEY (kind, ref_id), so a concurrent run loses
        # here instead of posting the same article a second time - which is what
        # happened to article 422 on 2026-09-07. The claim is held through the
        # waits below, because that gap is exactly where the race used to live.
        if not store.claim("article", aid, title=art.get("title")):
            print(f"article {aid}: already posted, or claimed by another run - skipping")
            continue
        link = article_link(art)
        if not wait_live(link):
            store.release("article", aid)
            print(f"article {aid}: page not live yet - deferred to the next run")
            continue
        ok, og = scrape_until_ok(token, link)
        if not ok:
            store.release("article", aid)
            print(f"article {aid}: Facebook still sees the 404 page - deferred to the next run")
            continue
        if not try_post(token, art, og_verified=True):
            # try_post already counted the failure; drop the claim so a later
            # run may retry, up to MAX_POST_ATTEMPTS
            store.release("article", aid)
    if token:
        heal_previews(token)
        try:                                        # the weekly H2H card (growth plan week 4)
            h2h_post(token, "auto")
        except Exception as e:                      # noqa: BLE001 - never fail the article run over it
            print(f"h2h auto failed: {e}")
    return 0


def post_exists(token, post_id):
    """True / False from the Graph API; None when it could not tell."""
    url = f"{GRAPH}/{post_id}?" + urllib.parse.urlencode({"fields": "id", "access_token": token})
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return bool(json.load(r).get("id"))
    except urllib.error.HTTPError as e:
        return False if e.code in (400, 404) else None     # 400 = "does not exist" on Graph
    except Exception:  # noqa: BLE001
        return None


def repost(token, aid):
    """Post ONE article again, by hand (2026-10-08: the derby analysis's post
    kept Facebook's cached preview of the replaced photo, so the user deleted
    it). No age limit - the person asked for this article - but it refuses
    while the recorded post still exists on the page: a repost must never
    become a duplicate."""
    aid = str(aid).strip()
    art = next((a for a in load_articles() if str(a.get("article_id", "")).strip() == aid), None)
    if not art:
        print(f"repost: article {aid} not found"); return 1
    if not token:
        print("repost: FB_PAGE_TOKEN not set"); return 1
    rec = store.get_post("article", aid) or {}
    old = rec.get("post_id")
    if old and not str(old).startswith("seeded"):
        alive = post_exists(token, old)
        if alive is not False:
            print(f"repost: article {aid}'s post {old} "
                  f"{'is still on the page - delete it first' if alive else 'could not be checked'}"
                  " - nothing posted")
            return 1
        print(f"repost: old post {old} is gone from the page")
    if not store.reopen("article", aid):
        print(f"repost: article {aid} is claimed by another run - nothing posted"); return 1
    link = article_link(art)
    ok, _ = scrape_until_ok(token, link)        # a fresh scrape = the CURRENT og:image
    if not ok:
        store.release("article", aid)
        print(f"repost: Facebook still sees the 404 page for {link} - nothing posted"); return 1
    if try_post(token, art, og_verified=True):
        return 0
    store.release("article", aid)
    return 1


# ---------------------------------------------------------------- prediction post
# Growth plan 2026-10-08, week 0: an ENGAGEMENT post before a big match - our
# matchup card as the photo (photo posts reach further than link posts), the
# model's numbers only (user rule: never the betting disclaimer in a post),
# and a question that invites comments. Dispatched by hand from the Facebook
# Post workflow (`prediction` input) until the slots automate it.

def _tag(name):
    from site_lib.text import hashtag
    return hashtag(name)


def prediction_text(m, pr, tv=None):
    """The post text for match `m` (matches.json shape) and its prediction
    block (match_brief.prediction_block). Numbers only, no disclaimer."""
    import matchup_card as MC
    from site_lib.names import ar_team, comp_label
    h, a = ar_team(m.get("home")), ar_team(m.get("away"))
    when = MC.when_ar(m.get("kickoff"), m.get("koff_time"))
    comp = comp_label(m.get("competition"))
    top = (pr.get("likely_scores") or [{}])[0]
    lines = [f"توقع الجون قبل المباراة: {h} × {a}",
             "⚽ " + " · ".join(x for x in (when, comp, f"على {tv}" if tv else "") if x),
             f"🤖 النموذج: {h} {pr['home_win']} · تعادل {pr['draw']} · {a} {pr['away_win']}"]
    extra = []
    if top.get("score_home_away"):
        extra.append(f"النتيجة الأرجح {top['score_home_away']} ({top['prob']})")
    if pr.get("over_2_5"):
        extra.append(f"أكثر من 2.5 هدف {pr['over_2_5']}")
    if extra:
        lines.append("🎯 " + " · ".join(extra))
    rec = (pr.get("record") or {}).get("all")
    if rec:
        lines.append(f"📊 سجل النموذج هذا الموسم: أصاب {rec['hits']} من {rec['scored']} توقعًا")
    lines += ["توقعك إيه؟ اكتبه في التعليقات 👇",
              f"التوقع الكامل بالأرقام: {SITE}/m/{m.get('match_id')}",
              " ".join(("#الجون", _tag(h), _tag(a)))]
    return "\n".join(lines)


def prediction_post(token, mid, dry=False):
    """Post the prediction card for one match. 0 = posted or dry-run, 1 = nothing to post."""
    if not FB_PREDICTIONS and not dry:
        print("prediction: prediction posts are OFF (user, 2026-10-18) - set the repo variable FB_PREDICTIONS=on to post them again")
        return 1
    import tempfile
    import match_brief as MB
    import matchup_card as MC
    import fb_cards
    from site_lib.competitions import COMP_TV
    d = MB.load_all()
    m = next((x for x in d["matches"] if str(x.get("match_id")) == str(mid)), None)
    if not m:
        print(f"prediction: match {mid} is not in matches.json")
        return 1
    if (m.get("status") or "").upper() == "FINISHED":
        print(f"prediction: match {mid} is already finished - nothing to predict")
        return 1
    pr = MB.prediction_block(d, m)
    if not pr:
        print(f"prediction: the model has nothing for {m.get('competition')}")
        return 1
    text = prediction_text(m, pr, tv=m.get("channel") or COMP_TV.get(m.get("competition")))
    out = os.path.join(tempfile.gettempdir(), f"pred-{mid}.jpg")
    venue, feed = "", None
    try:
        gid = MB.resolve_s365_game(m)
        hb = MB.h2h_block(gid) if gid else {}
        venue, feed = hb.get("venue") or "", hb.get("colors")
    except Exception:                                   # noqa: BLE001 - offline: names + our kits
        pass
    MC.for_match(m, out, venue=venue, top_label="توقع الجون", feed=feed)
    print(text)
    print(f"[card: {out}]")
    if dry:
        return 0
    if not token:
        print("FB_PAGE_TOKEN not set - skipping")
        return 0
    if not store.claim("pred", mid, title=text.split("\n", 1)[0]):
        print(f"prediction {mid}: already posted, or claimed by another run - skipping")
        return 0
    try:
        with open(out, "rb") as f:
            pid = fb_cards.post_photo(token, f.read(), text)
        store.record_post("pred", mid, pid, title=text.split("\n", 1)[0])
        print(f"posted prediction {mid} to Facebook: post id {pid}")
    except Exception as e:                              # noqa: BLE001
        store.release("pred", mid)
        print(f"prediction post FAILED ({mid}): {e}")
        return 1
    return 0


# ---------------------------------------------------------------- the weekly H2H card
# Growth plan week 4 (2026-10-08): one head-to-head infographic a week for the
# biggest match coming up (h2h_card.py), posted as a photo. `auto` picks the
# match and keeps to one card per H2H_EVERY_DAYS; a match id posts that match
# (once - the fb_posted lock, kind "h2h").
H2H_EVERY_DAYS = 6
# the card rides on the ARTICLE run, so it went out whenever an article did:
# 03:05 on 13 October, 01:05 on 7 November. Cairo hours [from, to).
H2H_HOURS = (12, 22)
H2H_WINDOW_H = (20.0, 96.0)       # kick-off 20h..4 days away: close enough to matter, early enough to be read


def h2h_text(m, r, when=""):
    from site_lib.names import ar_team, ar_team_in, comp_label
    h, a = ar_team(m.get("home")), ar_team(m.get("away"))       # the record's keys
    # what is WRITTEN: «الأهلي السعودي», never «الأهلي» with #الأهلي on a
    # Saudi league match (posted so on 2026-11-16)
    shown = {h: ar_team_in(m.get("home"), m.get("competition")), a: ar_team_in(m.get("away"), m.get("competition"))}
    lines = [f"📊 آخر {r['n']} مواجهات بين {shown[h]} و{shown[a]}" + (f" قبل لقاء {when}" if when else ""),
             f"🏆 {shown[h]} فاز {r['wins'][h]} · تعادل {r['draws']} · {shown[a]} فاز {r['wins'][a]}",
             f"⚽ الأهداف: {shown[h]} {r['goals'][h]} · {shown[a]} {r['goals'][a]}"
             + (f" (في {r['played']} مباريات لُعبت داخل الملعب)" if r.get("played") and r["played"] < r["n"] else "")]
    if r.get("finals"):
        lines.append(f"🏟️ {r['finals']}")
    for name in (h, a):
        if r["last"].get(name):
            import h2h_card as HC
            lines.append(f"🗓️ آخر فوز لـ{shown[name]}: {HC.ar_date(r['last'][name])}")
    # predictions are off since 2026-10-25: the link promises what the page holds
    # the pair's own page when it has one (SEO review 2026-12-12: /h2h is the
    # page that takes search clicks and no post sent a reader to it). New
    # wording, so behind the repo variable FB_H2H_PAGE until the owner reads it.
    _pg = None
    if (os.environ.get("FB_H2H_PAGE", "") or "").strip().lower() == "on":
        from site_lib import h2h as _HH
        _pg = _HH.pair_of_match(m.get("home"), m.get("away"), m.get("competition"))
    lines += [f"{comp_label(m.get('competition'))} · تاريخ المواجهات كاملًا: {SITE}/h2h/{_pg['slug']}" if _pg else
              f"{comp_label(m.get('competition'))} · آخر المواجهات وتفاصيل المباراة: {SITE}/m/{m.get('match_id')}",
              " ".join(("#الجون", _tag(shown[h]), _tag(shown[a])))]
    return "\n".join(lines)


def h2h_pick(d, now=None):
    """The biggest upcoming match: both sides featured, kick-off inside
    H2H_WINDOW_H, Egyptian league first, then the soonest. None when nothing fits."""
    import match_brief as MB
    now = now or _now()
    cands = []
    for m in d["matches"]:
        if (m.get("status") or "").upper() != "UPCOMING" or not m.get("match_id"):
            continue
        ko = MB._kick(m)
        if not ko:
            continue
        hrs = (ko - now).total_seconds() / 3600
        if not (H2H_WINDOW_H[0] <= hrs <= H2H_WINDOW_H[1]):
            continue
        if MB.featured_sides(m) < 2:
            continue
        cands.append((0 if m.get("competition") == "Egyptian Premier League" else 1, hrs, m))
    cands.sort(key=lambda x: (x[0], x[1]))
    return cands[0][2] if cands else None


def h2h_post(token, which, dry=False):
    """0 = posted / dry / nothing due, 1 = asked for a match that cannot be done."""
    import tempfile
    import match_brief as MB
    _TAG[0] = "h2h"                    # counted apart from the general «fb» (2026-12-31)
    import matchup_card as MC
    import h2h_card as HC
    d = MB.load_all()
    if which == "auto":
        if not (H2H_HOURS[0] <= _now().astimezone(CAIRO).hour < H2H_HOURS[1]):
            print(f"h2h: outside {H2H_HOURS[0]}:00-{H2H_HOURS[1]}:00 Cairo - the next article run asks again")
            return 0
        recent = store.posted_since("h2h", time.time() - H2H_EVERY_DAYS * 86400)
        if recent:
            print(f"h2h: a card went out {((time.time() - recent[0]['posted_at']) / 86400):.1f} days ago - not yet")
            return 0
        m = h2h_pick(d)
        if not m:
            print("h2h: no big match in the window")
            return 0
    else:
        m = next((x for x in d["matches"] if str(x.get("match_id")) == str(which)), None)
        if not m:
            print(f"h2h: match {which} is not in matches.json")
            return 1
    ref = str(m["match_id"])
    if store.get_post("h2h", ref):
        print(f"h2h: match {ref} already has its card")
        return 0
    out = os.path.join(tempfile.gettempdir(), f"h2h-{ref}.jpg")
    r = HC.for_match(m, out)
    if not r:
        print(f"h2h: too few meetings on record for {ref} (or the feed is unreachable)")
        return 0 if which == "auto" else 1
    text = h2h_text(m, r, MC.when_ar(m.get("kickoff"), m.get("koff_time")))
    print(text)
    print(f"[card: {out}]")
    if dry:
        return 0
    if not token:
        print("FB_PAGE_TOKEN not set - skipping")
        return 0
    if not store.claim("h2h", ref, title=text.split("\n", 1)[0]):
        print(f"h2h {ref}: claimed by another run - skipping")
        return 0
    try:
        with open(out, "rb") as f:
            pid = post_photo(token, f.read(), text)
        store.record_post("h2h", ref, pid, title=text.split("\n", 1)[0])
        print(f"posted h2h card {ref} to Facebook: post id {pid}")
    except Exception as e:                              # noqa: BLE001
        store.release("h2h", ref)
        print(f"h2h post FAILED ({ref}): {e}")
        return 1
    return 0


def whoami(token):
    """Print who the token is and refuse anything but the Elgoon page.
    0 = the page token; 1 = no token, a user token, another page, or a dead
    token (HTTP 190). Run first in the workflow so a wrong secret fails the
    job loudly instead of posting to the wrong page for a day."""
    if not token:
        print("whoami: FB_PAGE_TOKEN not set")
        return 1
    try:
        url = f"{GRAPH}/me?fields=id,name&access_token={urllib.parse.quote(token)}"
        with urllib.request.urlopen(urllib.request.Request(url), timeout=30) as r:
            me = json.load(r)
    except urllib.error.HTTPError as e:
        print(f"whoami: Facebook refused the token: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:200]}")
        return 1
    except Exception as e:                                # noqa: BLE001
        print(f"whoami: could not reach Facebook ({e})")
        return 1
    who = f"{me.get('name')!r} (id {me.get('id')})"
    if str(me.get("id")) != PAGE_ID:
        print(f"whoami: the token belongs to {who}, NOT the Elgoon page (id {PAGE_ID}) - "
              "paste the page's own access_token from me/accounts")
        return 1
    print(f"whoami: page token OK - {who}")
    return 0


# What the link of a live card promises (2026-12-31, review item 31): the goal
# card sent 1.8 visits a post against the line-up's 6.1 with the SAME sentence
# - the goal card already tells the whole goal, so «المباراة لحظة بلحظة» gave
# no reason to open the page. Each kind names what the page holds beyond its
# card. liveposts.js writes the same sentences (the text fallback).
LIVE_LINK_SAY = {"xi": "المباراة لحظة بلحظة", "ko": "المباراة لحظة بلحظة", "sh": "المباراة لحظة بلحظة",
                 "goal": "كل أحداث المباراة دقيقة بدقيقة",
                 "ht": "ما حدث في الشوط الأول دقيقة بدقيقة",
                 "ft": "تفاصيل المباراة والهدافون"}


def xi_caption(data, names=True):
    """The «📋 التشكيل الرسمي» text. With the card the caption carries no
    names (user, 2026-10-20: «نكتفى بالصورة فقط ... التشكيل الرسمى لمباراة»);
    names=True is the text-only post, the same lines liveposts.js writes."""
    comp = data.get("comp") or ""
    if names:
        lines = [f"📋 التشكيل الرسمي: {data['home']['name']} × {data['away']['name']}", comp]
        for side in (data["home"], data["away"]):
            f = f" ({side['formation']})" if side.get("formation") else ""
            lines.append(f"▪️ {side['name']}{f}:")
            lines.append("، ".join(p["name"] for p in side["players"]))
    else:
        lines = [f"📋 التشكيل الرسمي لمباراة {data['home']['name']} × {data['away']['name']}", comp]
    lines.append(f"{LIVE_LINK_SAY['xi']}: {_game_url({'id': data['gid'], 'h': data['home']['name'], 'a': data['away']['name'], 'd': data.get('d')})}")
    tag = _tag
    lines.append(f"#الجون {tag(data['home']['name'])} {tag(data['away']['name'])}")
    return "\n".join(x for x in lines if x)


def xi_post(token, gid, dry=False, redo=False):
    """Draw the line-up card for a 365scores game and post it as a photo
    (user, 2026-10-17). The Worker holds the "xi" claim and dispatched us;
    run by hand, we take the claim ourselves. Since 2026-10-20 a side the
    feed lists without field positions is laid out from its formation, so
    the card goes out whenever both XIs are named; the text post remains
    only for a detail with names the card cannot place.

    redo (2026-10-20, user: «عايز اعدل بوست الزمالك واحط ليه صورة التشكيل»):
    Facebook cannot add a photo to a published text post, so the recorded
    post is DELETED from the page and the card goes out as a new photo post
    - only once the card can be drawn, so the page is never left without
    the line-up."""
    import lineup_card as LC
    gid = str(gid).strip()
    if not gid:
        print("--xi needs a 365scores game id"); return 1
    _TAG[0] = "xi"
    rec = store.get_post("xi", gid)
    if rec and rec.get("post_id") and not redo:
        print(f"xi {gid}: already posted ({rec['post_id']})"); return 0
    game = LC._s365_game(gid)
    data = LC.parse(game)
    if data:
        data["gid"] = gid
        caption = xi_caption(data, names=False)
    else:
        caption = None
    if dry:
        print(caption or f"xi {gid}: no full XI yet"); return 0
    if not token:
        print("FB_PAGE_TOKEN not set - skipping"); return 0
    if redo:
        if not data:
            print(f"xi {gid}: redo refused - the card cannot be drawn yet, the old post stays"); return 1
        old = (rec or {}).get("post_id")
        if old:
            alive = post_exists(token, old)
            if alive and not delete_post(token, old):
                print(f"xi {gid}: redo refused - could not delete the old post {old}"); return 1
            print(f"xi {gid}: old post {old} {'deleted' if alive else 'already gone'}")
            if not store.reopen("xi", gid):
                print(f"xi {gid}: claimed by another run - nothing posted"); return 1
            rec = {"post_id": None}
    if not rec and not store.claim("xi", gid, title=f"xi {gid}"):
        print(f"xi {gid}: claimed by another run - nothing posted"); return 0
    try:
        if data:
            pid = post_photo(token, LC.render_bytes(data), caption)
            print(f"posted the line-up card for {gid}: {pid}")
        else:
            # no positions: the plain text, from the detail's member names
            lu = LC.parse_names(game)
            if not lu:
                print(f"xi {gid}: no full XI in the detail - nothing posted (the Worker retries)")
                if not rec:
                    store.release("xi", gid)
                return 0
            lu["gid"] = gid
            pid = post_text(token, xi_caption(lu))
            print(f"posted the line-up text for {gid}: {pid}")
        store.record_post("xi", gid, pid, title=f"xi {gid}")
    except Exception as e:  # noqa: BLE001 - never fail the workflow over a social post
        print(f"xi {gid}: post FAILED: {e}")
        if not rec:
            store.release("xi", gid)
        return 1
    return 0


GOAL_COMP_AR = {552: "الدوري المصري", 624: "دوري أبطال أفريقيا", 627: "كأس الكونفدرالية الأفريقية",
                588: "تصفيات كأس أمم أفريقيا", 7: "الدوري الإنجليزي", 11: "الدوري الإسباني",
                17: "الدوري الإيطالي", 25: "الدوري الألماني", 35: "الدوري الفرنسي", 78: "الدوري التركي",
                649: "الدوري السعودي", 572: "دوري أبطال أوروبا", 573: "الدوري الأوروبي", 7016: "دوري الأمم الأوروبية"}


def _game_url(g):
    """The game's page: football-data's id for the European leagues, the 365 id
    otherwise (site_lib/game_page.py - /m/<365 id> of a Premier League game is
    a 404, 2026-12-06)."""
    from site_lib.game_page import page_url
    return page_url(g)


def for_team(name):
    """«لهال سيتي» / «للأهلي»: the «ل» that joins a club's name."""
    n = (name or "").strip()
    return "لل" + n[2:] if n.startswith("ال") else "ل" + n


def goal_head(g, ev):
    """WHOSE goal, first (user 2026-12-26: «عشان يبقى واضح ده هدف لفريق ايه»):
    [«⚽ هدف لهال سيتي!», «هال سيتي 1 - 1 ليفربول»] - the same two lines
    liveposts.js writes (goalHead). A goal whose side the feed did not give
    keeps the old one-line head."""
    score = f"{g['h']} {g['hs']} - {g['as']} {g['a']}"
    side = {"h": g.get("h"), "a": g.get("a")}.get((ev or {}).get("s"))
    return [f"⚽ هدف {for_team(side)}!", score] if side else [f"⚽ هدف! {score}"]


def goal_caption(g, ev):
    """The «⚽ هدف!» text - the same lines liveposts.js writes (goalMessage)."""
    import goal_card
    tag = _tag
    lines = goal_head(g, ev)
    who = []
    if ev.get("p"): who.append(ev["p"])
    if goal_card.minute_text(ev.get("m")): who.append(f"الدقيقة {ev['m']}")
    if ev.get("t") == "ج": who.append("ركلة جزاء")
    if ev.get("t") == "عكسية": who.append("هدف عكسي")
    if who: lines.append("🥅 " + " · ".join(who))
    comp = GOAL_COMP_AR.get(int(g.get("c") or 0), "")
    lines.append((f"{comp} · " if comp else "") + f"{LIVE_LINK_SAY['goal']}: {_game_url(g)}")
    lines.append(f"#الجون {tag(g['h'])} {tag(g['a'])}")
    return "\n".join(lines)


def goal_stands(game, g, ev):
    """True / False / None: does the live detail's score still carry the goal
    the Worker dispatched? None when the detail says nothing usable (no
    game, score -1 before kick-off) - then the payload is trusted as before."""
    side = ev.get("s") or "h"
    comp = (game or {}).get("homeCompetitor" if side == "h" else "awayCompetitor") or {}
    cur = comp.get("score")
    if not isinstance(cur, (int, float)) or cur < 0:
        return None
    claimed = g.get("hs" if side == "h" else "as")
    if claimed is None:
        return None
    return cur >= claimed


def goal_post(token, payload, dry=False):
    """Draw the goal card and post it as a photo (user, 2026-10-17: «صورة زي
    دي مع الهدف»). `payload` = the JSON the Worker dispatched:
    {"g": {id, c, h, a, hs, as}, "seq": n, "ev": {s, p, m, t}}. The Worker
    holds the "goal" claim (ref "<game>:<seq>"); we post and record. If the
    picture cannot be drawn, the text goes out instead - a goal must never
    wait."""
    import goal_card as GC
    try:
        d = json.loads(payload)
        g, ev, seq = d["g"], d.get("ev") or {}, d.get("seq")
    except Exception as e:  # noqa: BLE001
        print(f"--goal: bad payload ({e})"); return 1
    ref = f"{g['id']}:{seq}"
    # each live card's visits under its own kind (2026-12-26, item 19 of the
    # 12-25 review: they were all counted as the general "fb" - 40% of the
    # page's posts and nobody could say which kind brings a visit)
    _TAG[0] = "goal"
    if d.get("fix"):
        return goal_fix(token, g, ev, seq, d["fix"], dry=dry)
    rec = store.get_post("goal", ref)
    if rec and rec.get("post_id"):
        print(f"goal {ref}: already posted ({rec['post_id']})"); return 0
    import fetch_data as _FD
    if not (ev.get("p") or "").strip() or _FD.is_status_text(ev.get("p")):
        # user, 2026-10-24: every goal post names its scorer (2026-12-06: and
        # «الهدف الغي» is no scorer); a nameless
        # dispatch is refused here too, and its claim released
        print(f"goal {ref}: no scorer named - not posted")
        if rec:
            store.release("goal", ref)
        return 0
    caption = goal_caption(g, ev)
    if dry:
        print(caption); return 0
    if not token:
        print("FB_PAGE_TOKEN not set - skipping"); return 0
    if not rec and not store.claim("goal", ref, title=caption.split("\n")[0]):
        print(f"goal {ref}: claimed by another run - nothing posted"); return 0
    # the Worker's claim: lock it before drawing, or its text fallback can
    # publish the same goal while the card is being made (store.take)
    if rec and rec.get("claimed_at") is not None and not store.take("goal", ref, rec["claimed_at"]):
        print(f"goal {ref}: the text fallback (or another run) took it first - nothing posted"); return 0
    # the live detail is fetched for the crests anyway; it is also the one
    # check that a dispatched goal still STANDS. 2026-10-24: the list showed
    # Pyramids 2-1 El Merrikh Bentiu for one refresh, the Worker dispatched
    # the phantom goal, and the match ended 4-0. A side whose current score
    # is below the one the goal claims has not scored it - nothing to draw.
    try:
        game = GC._s365_game(g["id"])
    except Exception:  # noqa: BLE001 - no detail: draw from the payload as before
        game = {}
    if goal_stands(game, g, ev) is False:
        print(f"goal {ref}: the live score no longer carries it - not posted")
        if not rec:
            store.release("goal", ref)
        return 0
    try:
        try:
            hb, ab = GC.badges_for(game)
            img = GC.render_bytes({"side": ev.get("s") or "h", "player": ev.get("p") or "", "minute": ev.get("m") or "",
                                   "tag": ev.get("t") or "", "home": g["h"], "away": g["a"], "hs": g["hs"], "as": g["as"],
                                   "comp": g.get("c") or 0, "home_badge": hb, "away_badge": ab})
            pid = post_photo(token, img, caption)
            print(f"posted the goal card for {ref}: {pid}")
        except Exception as e:  # noqa: BLE001 - the picture failed: the text, now
            print(f"goal {ref}: card failed ({e}) - posting the text")
            img = None
            pid = post_text(token, caption)
            print(f"posted the goal text for {ref}: {pid}")
        store.record_post("goal", ref, pid, title=caption.split("\n")[0])
        _tg_card("goal", ref, img, caption)
    except Exception as e:  # noqa: BLE001
        print(f"goal {ref}: post FAILED: {e}")
        if not rec:
            store.release("goal", ref)
        return 1
    return 0


def goal_fix(token, g, ev, seq, fix, dry=False):
    """The feed gave a posted goal to another player (worker.js storeApply's
    fixes, user 2026-12-06: حوريا × بيراميدز, «إبراهيما كابا» posted, the feed
    then said «عبد الرحمن مجدي»). His pick: the card is drawn again under the
    right name and posted, the record points at the new post, and the wrong
    post is DELETED. The Worker holds a claim per (goal, new scorer), so this
    runs once per correction. A recorded post that is no longer the one the
    Worker saw (fix.pid) was already replaced - nothing to do."""
    import goal_card as GC
    ref = f"{g['id']}:{seq}"
    old_pid = str((fix or {}).get("pid") or "")
    old = (fix or {}).get("old") or {}
    rec = store.get_post("goal", ref)
    if not (ev.get("p") or "").strip() or not old_pid:
        print(f"goal fix {ref}: no scorer or no old post - nothing to do"); return 0
    if not rec or str(rec.get("post_id") or "") != old_pid:
        print(f"goal fix {ref}: the recorded post is not {old_pid} any more - already replaced"); return 0
    caption = goal_caption(g, ev)
    print(f"goal fix {ref}: «{old.get('p')}» -> «{ev['p']}»")
    if dry:
        print(caption); return 0
    if not token:
        print("FB_PAGE_TOKEN not set - skipping"); return 0
    try:
        game = GC._s365_game(g["id"])
    except Exception:  # noqa: BLE001
        game = {}
    img = None
    try:
        try:
            hb, ab = GC.badges_for(game)
            img = GC.render_bytes({"side": ev.get("s") or "h", "player": ev["p"], "minute": ev.get("m") or "",
                                   "tag": ev.get("t") or "", "home": g["h"], "away": g["a"], "hs": g["hs"], "as": g["as"],
                                   "comp": g.get("c") or 0, "home_badge": hb, "away_badge": ab})
            pid = post_photo(token, img, caption)
        except Exception as e:  # noqa: BLE001 - the picture failed: the text, now
            print(f"goal fix {ref}: card failed ({e}) - posting the text")
            img = None
            pid = post_text(token, caption)
    except Exception as e:  # noqa: BLE001 - nothing new went out: the old post stays, edited
        print(f"goal fix {ref}: new post FAILED ({e}) - editing the old caption instead")
        try:
            edit_post(token, old_pid, f"✏️ تصحيح: سجّل الهدف {ev['p']} وليس {old.get('p')}\n" + caption)
        except Exception as e2:  # noqa: BLE001
            print(f"  edit failed too: {e2}")
        return 1
    print(f"goal fix {ref}: posted {pid}")
    store.record_post("goal", ref, pid, title=caption.split("\n")[0])
    if delete_post(token, old_pid):
        print(f"goal fix {ref}: deleted the wrong post {old_pid}")
    else:
        print(f"::warning::goal fix {ref}: could not delete the wrong post {old_pid} - delete it by hand")
    _tg_card("goal", f"{ref}:fix", img, caption)
    return 0


def _tg_card(kind, ref, img, caption):
    """The same card on the Telegram channel (tg_post.send_card; football-
    social review 2026-11-12). Never raises."""
    try:
        import tg_post
        tg_post.send_card(kind, ref, img, caption)
    except Exception as e:  # noqa: BLE001
        print(f"telegram {kind} {ref}: not mirrored ({e})")


def pens_line(g):
    """«🥅 فاز X بركلات الترجيح 4-3» when the Worker sent the shoot-out's score
    (g["ph"] / g["pa"], home / away), else '' - liveposts.js's pensLine."""
    hp, ap = g.get("ph"), g.get("pa")
    if not isinstance(hp, int) or not isinstance(ap, int) or hp == ap:
        return ""
    return f"🥅 فاز {g['h'] if hp > ap else g['a']} بركلات الترجيح {max(hp, ap)}-{min(hp, ap)}"


def whistle_caption(kind, g, goals):
    """The «⏸️ نهاية الشوط الأول» / «🏁 انتهت المباراة» text - liveposts.js's lines."""
    tag = _tag
    if kind == "ko":          # the kick-off (2026-10-18): no score yet, no scorers
        head = "🔔 انطلقت المباراة"
        lines = [f"{head}: {g['h']} × {g['a']}"]
        goals = []
    else:
        head = {"ht": "⏸️ نهاية الشوط الأول", "sh": "▶️ انطلق الشوط الثاني"}.get(kind, "🏁 انتهت المباراة")
        lines = [f"{head}: {g['h']} {g['hs']} - {g['as']} {g['a']}"]
        if kind == "ft" and pens_line(g):
            lines.append(pens_line(g))
    by = {"h": [], "a": []}
    for ev in goals or []:
        if not ev.get("p"):
            continue
        t = {"ج": " (ض.ج)", "عكسية": " (هدف عكسي)"}.get(ev.get("t") or "", "")
        by.setdefault(ev.get("s"), by["h"]).append(f"{ev['p']} {ev['m']}'{t}" if ev.get("m") else f"{ev['p']}{t}")
    if by["h"]: lines.append(f"{g['h']}: " + "، ".join(by["h"]))
    if by["a"]: lines.append(f"{g['a']}: " + "، ".join(by["a"]))
    comp = GOAL_COMP_AR.get(int(g.get("c") or 0), "")
    link = LIVE_LINK_SAY.get(kind, LIVE_LINK_SAY["ft"])
    lines.append((f"{comp} · " if comp else "") + f"{link}: {_game_url(g)}")
    lines.append(f"#الجون {tag(g['h'])} {tag(g['a'])}")
    return "\n".join(lines)


def whistle_post(token, payload, dry=False):
    """Half-time / full-time as a CARD (user, 2026-10-17). payload = the JSON
    the Worker dispatched: {"kind": "ht"|"ft", "g": {...}, "goals": [...]}.
    Same contract as goal_post: the Worker holds the claim, we post and
    record; the text goes out if the picture fails."""
    import goal_card as GC
    try:
        d = json.loads(payload)
        kind, g, goals = d["kind"], d["g"], d.get("goals") or []
        assert kind in ("ht", "ft", "ko", "sh")      # sh = the second half (2026-11-22)
    except Exception as e:  # noqa: BLE001
        print(f"--whistle: bad payload ({e})"); return 1
    ref = str(g["id"])
    _TAG[0] = kind                      # ko / ht / sh / ft, each counted apart
    rec = store.get_post(kind, ref)
    if rec and rec.get("post_id"):
        print(f"{kind} {ref}: already posted ({rec['post_id']})"); return 0
    caption = whistle_caption(kind, g, goals)
    if dry:
        print(caption); return 0
    if not token:
        print("FB_PAGE_TOKEN not set - skipping"); return 0
    if not rec and not store.claim(kind, ref, title=caption.split("\n")[0]):
        print(f"{kind} {ref}: claimed by another run - nothing posted"); return 0
    # the Worker's claim: lock it before drawing (store.take, as goal_post)
    if rec and rec.get("claimed_at") is not None and not store.take(kind, ref, rec["claimed_at"]):
        print(f"{kind} {ref}: the text fallback (or another run) took it first - nothing posted"); return 0
    try:
        try:
            game = GC._s365_game(g["id"])
            hb, ab = GC.badges_for(game)
            img = GC.render_whistle_bytes({"kind": kind, "home": g["h"], "away": g["a"], "hs": g["hs"], "as": g["as"],
                                           "comp": g.get("c") or 0, "home_badge": hb, "away_badge": ab, "goals": goals,
                                           "feed": GC.colors_for(game),
                                           # the shoot-out's score, when the Worker sent one (full time only)
                                           "hp": g.get("ph"), "ap": g.get("pa")})
            pid = post_photo(token, img, caption)
            print(f"posted the {kind} card for {ref}: {pid}")
        except Exception as e:  # noqa: BLE001
            print(f"{kind} {ref}: card failed ({e}) - posting the text")
            img = None
            pid = post_text(token, caption)
            print(f"posted the {kind} text for {ref}: {pid}")
        store.record_post(kind, ref, pid, title=caption.split("\n")[0])
        if kind == "ft":                 # the result; kick-off / half-time stay on Facebook
            _tg_card("ft", ref, img, caption)
    except Exception as e:  # noqa: BLE001
        print(f"{kind} {ref}: post FAILED: {e}")
        if not rec:
            store.release(kind, ref)
        return 1
    return 0


# ---------------------------------------------------------------- the day's results card
# User, 2026-10-22 (more spotlight on the global clubs' results): every night
# the day's finished matches of the home page's nine leagues go out as ONE
# results card (day_card.py, `--comp all`), the curated clubs' matches first.
# Dispatched by the Worker's 15-minute cron at 22:46 UTC (00:46 / 01:46
# Cairo, 2026-12-09; retry 23:16 UTC) with `daycard=results`; the store key "card" / "day:<date>" makes
# a second dispatch a no-op. Fewer than three finished matches = no post.
DAYCARD_MIN = 3


def daycard_date(now=None):
    """The Cairo date whose results we post: before 04:00 Cairo the previous
    day (the late European kick-offs end after midnight)."""
    from zoneinfo import ZoneInfo
    now = now or datetime.datetime.now(ZoneInfo("Africa/Cairo"))
    if now.tzinfo is None:
        now = now.replace(tzinfo=ZoneInfo("Africa/Cairo"))
    return (now - datetime.timedelta(hours=4)).strftime("%Y-%m-%d")


def daycard_matches(matches, date, limit=None):
    """The day's FINISHED matches of the nine leagues, the curated clubs'
    first, then the leagues' order, then kick-off - at most nine (one card;
    `limit` raises it for the reel, which shows two shots of six).

    A day on which the nine leagues give fewer than DAYCARD_MIN results (an
    international break, a cup week) takes its results from EVERYTHING that
    was played - the Africa qualifiers, the Nations League, the Egypt Cup, the
    Arab leagues... - in the site's own competition order (user 2026-11-19:
    «نجيب من اللى بيتلعب ... بحيث نحافظ عليه يوميا»; from 11-15 to 11-18 the
    job ran every night and posted nothing, 3 to 26 finished matches a day)."""
    import day_card as DC
    from site_lib.competitions import COMP_ORDER, LEAGUE_BAR
    from site_lib.names import _is_ticker_team
    done = [m for m in DC.day_matches(matches, date, "all")
            if (m.get("status") or "").upper() == "FINISHED" and m.get("home_score") is not None]
    ms = [m for m in done if m.get("competition") in LEAGUE_BAR]
    if len(ms) >= DAYCARD_MIN:
        ms.sort(key=lambda m: (0 if _is_ticker_team(m) else 1, LEAGUE_BAR.index(m["competition"]), m.get("koff_time") or ""))
        return by_competition(ms[:limit or DC.MAX_ROWS])
    # ... the curated first, then the Arab national teams (17 November: 18
    # qualifiers, and by kick-off alone the card showed Burundi and Lesotho
    # while Algeria, Tunisia and Morocco stayed out), then the rest
    from site_lib.competitions import is_arab_nation_match
    _rank = lambda c: COMP_ORDER.index(c) if c in COMP_ORDER else len(COMP_ORDER)
    done.sort(key=lambda m: (0 if _is_ticker_team(m) else 1 if is_arab_nation_match(m) else 2,
                             _rank(m.get("competition")), m.get("koff_time") or ""))
    return by_competition(done[:limit or DC.MAX_ROWS])


def by_competition(ms):
    """The picked matches put together by competition (user 2026-12-09:
    «رتب المباريات بالبطولة وليس بالتوقيت»): the pick above decides WHICH
    matches go out (the curated clubs first); this decides their ORDER on the
    card, the reel and the caption - a competition's matches side by side, the
    competitions in the order they first appear in the pick (so the curated
    clubs' competition still leads), inside one the pick's own order."""
    comps = []
    for m in ms:
        if m.get("competition") not in comps:
            comps.append(m.get("competition"))
    return sorted(ms, key=lambda m: comps.index(m.get("competition")))   # stable: the pick's order inside a group


def daycard_caption(ms, date):
    from site_lib.names import ar_team, ar_team_in, comp_label
    from site_lib.dates import day_month as _dm
    lines = [f"📊 نتائج أبرز مباريات {_dm(date, weekday=True)}"]     # the day by name, not an ISO date (2026-11-20)
    for m in ms:
        # ar_team_in: «الأهلي السعودي» here too, as the morning caption writes it
        lines.append(f"{ar_team_in(m['home'], m['competition'])} {m['home_score']} - {m['away_score']} "
                     f"{ar_team_in(m['away'], m['competition'])} · {comp_label(m['competition'])}")
    lines.append(f"كل النتائج والمواعيد: {SITE}/")   # the «المباريات» tab = home (2026-11-17)
    lines.append("#الجون #نتائج_المباريات")
    return "\n".join(lines)


def daycard_post(token, what="results", dry=False):
    """Render and post the day's results card; 0 = done or nothing to do.
    what="today" is the MORNING card - the day's fixtures (todaycard_post)."""
    import day_card as DC
    import match_brief as MB
    if what == "today":
        return todaycard_post(token, dry=dry)
    if what != "results":
        print(f"daycard: unknown kind {what}"); return 1
    _TAG[0] = "day-results"            # counted apart from the general «fb» (2026-12-31)
    date = daycard_date()
    ref = f"day:{date}"
    rec = store.get_post("card", ref)
    if rec and rec.get("post_id"):
        print(f"daycard {date}: already posted ({rec['post_id']})"); return 0
    ms = daycard_matches(MB.load_all()["matches"], date)
    if len(ms) < DAYCARD_MIN:
        print(f"daycard {date}: only {len(ms)} finished match(es) in every competition - nothing posted"); return 0
    caption = daycard_caption(ms, date)
    out = os.path.join(HERE, "data", "briefs", f"day-{date}.jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    DC.render(ms, date, "all", out, title="أبرز مباريات")
    if dry:
        print(caption); print(out); return 0
    if not token:
        print("FB_PAGE_TOKEN not set - skipping"); return 0
    if not store.claim("card", ref, title=f"day {date}"):
        print(f"daycard {date}: claimed by another run - nothing posted"); return 0
    try:
        with open(out, "rb") as fh:
            pid = post_photo(token, fh.read(), caption)
        store.record_post("card", ref, pid, title=f"day {date}")
        print(f"posted the day card for {date} ({len(ms)} matches): {pid}")
    except Exception as e:  # noqa: BLE001
        print(f"daycard {date}: post FAILED: {e}")
        store.release("card", ref)
        return 1
    return 0


# ---------------------------------------------------------------- the morning card: today's fixtures
# User, 2026-11-19 (step 4 of «محتوى يخلى المستخدم يرجعلك تانى» - a fixed
# appointment every day): «مباريات اليوم والقنوات» in the morning, the results
# at night. The same picking rule as the night card (the nine leagues; a day
# on which they give too few takes every competition, curated first, then the
# Arab national teams), on the matches still to be played. The card shows
# them by kick-off; the caption adds each match's verified channel
# (competitions.match_tv) - a match with none gets none, never a guess.
TODAY_MIN = 2


def todaycard_date(now=None):
    from zoneinfo import ZoneInfo
    now = now or datetime.datetime.now(ZoneInfo("Africa/Cairo"))
    if now.tzinfo is None:
        now = now.replace(tzinfo=ZoneInfo("Africa/Cairo"))
    return now.astimezone(ZoneInfo("Africa/Cairo")).strftime("%Y-%m-%d")


def todaycard_matches(matches, date, limit=None):
    """The day's matches still to be played - picked like the night card's
    results, then put in kick-off order (a schedule is read by the clock).
    limit = how many of the picked ones are kept (the card's nine by
    default; the morning reel asks for the six or twelve its shots hold)."""
    import day_card as DC
    from site_lib.competitions import COMP_ORDER, LEAGUE_BAR, is_arab_nation_match
    from site_lib.names import _is_ticker_team
    todo = [m for m in DC.day_matches(matches, date, "all")
            if (m.get("status") or "").upper() in ("UPCOMING", "TIMED", "SCHEDULED") and m.get("home_score") is None
            and m.get("koff_time")]
    ms = [m for m in todo if m.get("competition") in LEAGUE_BAR]
    if len(ms) >= DAYCARD_MIN:
        ms.sort(key=lambda m: (0 if _is_ticker_team(m) else 1, LEAGUE_BAR.index(m["competition"]), m["koff_time"]))
    else:
        _rank = lambda c: COMP_ORDER.index(c) if c in COMP_ORDER else len(COMP_ORDER)
        ms = sorted(todo, key=lambda m: (0 if _is_ticker_team(m) else 1 if is_arab_nation_match(m) else 2,
                                         _rank(m.get("competition")), m["koff_time"]))
    return sorted(ms[:limit or DC.MAX_ROWS], key=lambda m: (m["koff_time"], m.get("home") or ""))


def todaycard_caption(ms, date):
    from site_lib.competitions import match_tv
    from site_lib.dates import day_month
    from site_lib.names import ar_team_in, comp_label
    lines = [f"📅 مباريات اليوم — {day_month(date, weekday=True)}", ""]
    for m in ms:
        tv = m.get("channel") or match_tv(m)
        # ar_team_in: the Saudi «الأهلي» is written «الأهلي السعودي» - on this
        # page the bare name is the Egyptian club
        c = m["competition"]
        lines.append(f"🕗 {m['koff_time']} · {ar_team_in(m['home'], c)} × {ar_team_in(m['away'], c)} · {comp_label(c)}"
                     + (f" · 📺 {tv}" if tv else ""))
    # a question in every caption that had none (social review 2026-11-20)
    lines += ["", "المواعيد بتوقيت القاهرة.", "", "هتتفرج على أنهي ماتش النهارده؟ قولنا في الكومنتات 👇", "",
              f"كل المباريات لحظة بلحظة: {SITE}/", "#الجون #مباريات_اليوم"]
    return "\n".join(lines)


def todaycard_post(token, dry=False):
    """Render and post the morning fixtures card; 0 = done or nothing to do."""
    import day_card as DC
    import match_brief as MB
    _TAG[0] = "day-today"              # counted apart from the general «fb» (2026-12-31)
    date = todaycard_date()
    ref = f"today:{date}"
    rec = store.get_post("card", ref)
    if rec and rec.get("post_id"):
        print(f"todaycard {date}: already posted ({rec['post_id']})"); return 0
    ms = todaycard_matches(MB.load_all()["matches"], date)
    if len(ms) < TODAY_MIN:
        print(f"todaycard {date}: only {len(ms)} match(es) to play today - nothing posted"); return 0
    caption = todaycard_caption(ms, date)
    out = os.path.join(HERE, "data", "briefs", f"today-{date}.jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    DC.render(ms, date, "all", out, title="أبرز مباريات")
    if dry:
        print(caption); print(out); return 0
    if not token:
        print("FB_PAGE_TOKEN not set - skipping"); return 0
    if not store.claim("card", ref, title=f"today {date}"):
        print(f"todaycard {date}: claimed by another run - nothing posted"); return 0
    try:
        with open(out, "rb") as fh:
            pid = post_photo(token, fh.read(), caption)
        store.record_post("card", ref, pid, title=f"today {date}")
        print(f"posted the fixtures card for {date} ({len(ms)} matches): {pid}")
    except Exception as e:  # noqa: BLE001
        print(f"todaycard {date}: post FAILED: {e}")
        store.release("card", ref)
        return 1
    return 0


# ---------------------------------------------------------------- a plain text post from a file
# User, 2026-11-08 (a one-off post the editor words himself - «يونايتد يخسر
# ويبقى في مراكز الهبوط»): the text lives in git under drafts/fb/<name>.txt,
# the workflow input `text` names the file, and the store key "text" / <name>
# makes a second run a no-op. A file in git rather than the text in the
# workflow input: the Actions input box is one line, and the text is read in
# the diff before anyone clicks Run.
def text_post(token, path, dry=False):
    """Post the UTF-8 text of one file as a plain post; 0 = done or already posted."""
    name = os.path.splitext(os.path.basename(path or ""))[0]
    try:
        with open(path, encoding="utf-8") as fh:
            message = fh.read().strip()
    except OSError as e:
        print(f"--text: cannot read {path!r} ({e})"); return 1
    if not message:
        print(f"--text: {path} is empty - nothing posted"); return 1
    title = message.split("\n")[0][:80]
    rec = store.get_post("text", name)
    if rec and rec.get("post_id"):
        print(f"text {name}: already posted ({rec['post_id']})"); return 0
    if dry:
        print(message); return 0
    if not token:
        print("FB_PAGE_TOKEN not set - skipping"); return 0
    if not store.claim("text", name, title=title):
        print(f"text {name}: claimed by another run - nothing posted"); return 0
    try:
        pid = post_text(token, message)
        store.record_post("text", name, pid, title=title)
        print(f"posted the text {name}: {pid}")
    except Exception as e:  # noqa: BLE001
        print(f"text {name}: post FAILED: {e}")
        store.release("text", name)
        return 1
    return 0


# ---------------------------------------------------------------- news from the data (story_events.py)
# User, 2026-11-08: «عايزك تطلع أخبار من الداتا» - a cup round that ended (the
# next round's pairings), the first half of a league (the table), a coach
# who left the national team (his record in our archive), «في مثل هذا
# اليوم». story_events.detect() reads the data files and returns events with
# a stable ref; each goes out ONCE through the store (kind = the event kind,
# ref = its ref), so the nightly daycard dispatch runs this every night and a
# quiet night posts nothing. --dry prints the texts: the user reads the
# wording before anything goes live.
FORM_KINDS = ("club-form", "club-streak")      # story_events.KIND_FORM / KIND_STREAK: a CARD, not a text post
# The form post is the CARD alone, two a Cairo day at most (user 2026-11-20,
# «اعمل 10»): the page already carries the morning, results, scorers, movers
# and head-to-head reels. form_reel.py stays for a hand-made reel.
FORM_REEL = False
FORM_DAILY_MAX = 2
# the social review's kinds (story_social.py, 2026-11-19): «رقم الليلة», «سيناريو
# الجولة», «ركن السودان», «سؤال الجون». Their own switch, FB_SOCIAL, for the
# same reason FB_FORM exists: he reads a new kind's wording before it is live.
SOCIAL_KINDS = ("night-number", "round-scenario", "sudan-corner", "goon-question", "abroad-week")


SOCIAL_CARD_KINDS = ("night-number", "goon-question")       # social_card.CARD_KINDS


# «أرقام قبل المباراة» (story_events.KIND_FACTS, 2026-11-26): its own switch
# too - FB_FACTS - until he has read the wording of a few real ones
FACTS_KINDS = ("match-facts", "match-after")      # before a match / after it - three of each a day
# «نتيجة الجولة» (story_social.round_result, 2026-12-03): a new wording, so
# its own switch - FB_ROUND - until he has read a few real ones
ROUND_KINDS = ("round-result",)


# «ملخصات الجولة» (story_social.KIND_ROUND_HL, 2026-12-26): one post for an
# Egyptian round's videos, linking /goals. Its own switch - FB_ROUND_HL.
ROUND_HL_KINDS = ("round-highlights",)


def round_hl_on():
    return (os.environ.get("FB_ROUND_HL", "") or "").strip().lower() == "on"


def round_on():
    return (os.environ.get("FB_ROUND", "") or "").strip().lower() == "on"


# «مواعيد مباريات الشهر» (story_social.club_fixtures_month, 2026-12-03): a new
# wording and a new card, so its own switch - FB_MONTH - until he has read one
MONTH_KINDS = ("club-fixtures-month",)


def month_on():
    return (os.environ.get("FB_MONTH", "") or "").strip().lower() == "on"


def scenario_card_on():
    """FB_SCENARIO_CARD = on: the round scenario goes out as a card
    (social_card.render_scenario) with its text as the caption. Off (the
    default): the text post, as before."""
    return (os.environ.get("FB_SCENARIO_CARD", "") or "").strip().lower() == "on"
FACTS_DAILY_MAX = 3
# «ملخص المباراة» (story_events.KIND_HL, 2026-12-12): a match whose video plays
# on our page - never a beIN one. Prints until the repo variable
# FB_HIGHLIGHTS is "on"; at most HL_DAILY_MAX a day, a club of ours first.
HL_KINDS = ("match-highlight",)
HL_DAILY_MAX = 6
# one a run: the day the switch goes on, or a night of six videos, must not
# put six link posts on the page in the same minute - the next refresh
# (a quarter of an hour) posts the next one
HL_PER_RUN = 1


def highlights_on():
    return (os.environ.get("FB_HIGHLIGHTS", "") or "").strip().lower() == "on"


def highlight_image(ev):
    """The post's picture (user, 2026-12-12: «البوست نزل من غير صورة، عايز معاه
    صورة عشان يجذب المشاهد» - a text post with a link gets no preview from
    the Graph): OUR result card of the match (matchup_card.render - crests,
    score, competition) headed «ملخص المباراة», with a play button drawn
    above it. Never the rights holder's thumbnail. JPEG bytes."""
    import tempfile
    import matchup_card as MC
    from PIL import Image, ImageDraw
    from site_lib.names import comp_label
    c, comp = ev["card"], ev.get("competition")
    fd, path = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    try:
        MC.render(c["home"], c["away"], path, comp=comp, comp_label=comp_label(comp),
                  round_label=(f"الجولة {c['round']}" if c.get("round") else ""),
                  when=MC.when_ar(c.get("kickoff"), c.get("koff_time")), score=tuple(c["score"]),
                  top_label=f"{c['what']} المباراة", home_badge=c.get("home_badge"), away_badge=c.get("away_badge"))
        img = Image.open(path).convert("RGB")
        d = ImageDraw.Draw(img)
        cx, cy, r = img.width // 2, 82, 40                  # the play button, above the heading
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255))
        d.polygon([(cx - 12, cy - 19), (cx - 12, cy + 19), (cx + 20, cy)], fill=(13, 71, 161))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=90, optimize=True)
        return buf.getvalue()
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def highlights_full():
    return sum(len(store.posted_since(k, _day_start())) for k in HL_KINDS) >= HL_DAILY_MAX


def facts_on():
    return (os.environ.get("FB_FACTS", "") or "").strip().lower() == "on"


def form_on():
    return (os.environ.get("FB_FORM", "") or "").strip().lower() == "on"


def facts_full(ev):
    """Are this kind's FACTS_DAILY_MAX posts out? Before a match: the posts
    made today. After a match: the posts about matches of the SAME match day
    (the event's day_refs) - a post that waited for midnight belongs to its
    own day, not to the new one."""
    kind = ev["kind"]
    if ev.get("day_refs"):
        out = {str(r["ref_id"]) for r in store.posted_since(kind, _day_start() - 3 * 86400)}
        return sum(1 for r in ev["day_refs"] if str(r) in out) >= FACTS_DAILY_MAX
    return len(store.posted_since(kind, _day_start())) >= FACTS_DAILY_MAX


def would_post(ev):
    """Would the events run POST this event now - not print it, not skip it?
    `--events --pending` counts only these: a kind whose switch is off, or
    whose posts for the day are all out, dispatched the posting workflow on
    every refresh only to print itself (social review 2026-11-26: on a day a
    club of ours played, a run every quarter of an hour for nothing)."""
    kind = ev["kind"]
    if (store.get_post(kind, ev["ref"]) or {}).get("post_id"):
        return False
    if (kind in SOCIAL_KINDS and not social_on()) or (kind in FACTS_KINDS and not facts_on()) \
            or (kind in FORM_KINDS and not form_on()) or (kind in ROUND_KINDS and not round_on()) \
            or (kind in MONTH_KINDS and not month_on()) or (kind in HL_KINDS and not highlights_on()) \
            or (kind in ROUND_HL_KINDS and not round_hl_on()):
        return False
    if kind in HL_KINDS and highlights_full():
        return False
    if kind in FORM_KINDS and sum(len(store.posted_since(k, _day_start())) for k in FORM_KINDS) >= FORM_DAILY_MAX:
        return False
    if kind in FACTS_KINDS and facts_full(ev):
        return False
    return True


def social_on():
    return (os.environ.get("FB_SOCIAL", "") or "").strip().lower() == "on"


def event_text(ev):
    """The post's text; «سؤال الجون» opens with yesterday's answer when
    yesterday's question is on record."""
    if not ev.get("prev_ref"):
        return ev["text"]
    import story_social as SS
    return SS.with_prev(ev, lambda k, r: bool((store.get_post(k, r) or {}).get("post_id")))


def post_event(token, ev):
    """A club-form / club-streak event goes out as the form CARD
    (form_card.py) with the text as its caption, the text alone when the
    card cannot be drawn; every other kind as a text post."""
    _TAG[0] = str(ev.get("kind") or "fb")[:24]      # the visit is counted under the event's own kind
    if ev.get("kind") in FORM_KINDS:
        try:
            import form_card as FCard
            return post_photo(token, FCard.render_bytes(ev), ev["text"])
        except Exception as e:  # noqa: BLE001
            import traceback
            where = traceback.extract_tb(e.__traceback__)[-1]
            print(f"{ev['kind']} {ev['ref']}: card failed ({e} at {os.path.basename(where.filename)}:{where.lineno}) - posting the text")
    # «ملخص المباراة»: our result card with the play button, the text as its caption
    if ev.get("kind") in HL_KINDS and ev.get("card"):
        try:
            return post_photo(token, highlight_image(ev), ev["text"])
        except Exception as e:  # noqa: BLE001
            print(f"{ev['kind']} {ev['ref']}: card failed ({e}) - posting the text")
    # «أرقام قبل / بعد المباراة» as a CARD (facts_card.py, 2026-11-26)
    if ev.get("kind") in FACTS_KINDS and ev.get("card"):
        try:
            import facts_card as XCard
            return post_photo(token, XCard.render_bytes(ev), ev["text"])
        except Exception as e:  # noqa: BLE001
            print(f"{ev['kind']} {ev['ref']}: card failed ({e}) - posting the text")
    # «ساعة الأهداف»: the dial (goal_clock.py) with the scorers as its caption
    if ev.get("kind") == "goal-clock":
        try:
            import io
            import goal_clock as GClock
            buf = io.BytesIO()
            GClock.render(ev["match"], ev["goals"]).save(buf, "JPEG", quality=90, optimize=True)
            return post_photo(token, buf.getvalue(), event_text(ev))
        except Exception as e:  # noqa: BLE001
            print(f"{ev['kind']} {ev['ref']}: card failed ({e}) - posting the text")
    # «ساعة أهداف الشهر»: the club's month on the dial (club_clock.py)
    if ev.get("kind") == "club-month-clock":
        try:
            import club_clock as CClock
            return post_photo(token, CClock.render_bytes(ev["info"]), event_text(ev))
        except Exception as e:  # noqa: BLE001
            print(f"{ev['kind']} {ev['ref']}: card failed ({e}) - posting the text")
    # «مواعيد مباريات الشهر»: the list as a card (fixtures_card.py)
    if ev.get("kind") in MONTH_KINDS:
        try:
            import fixtures_card as XFix
            return post_photo(token, XFix.render_bytes(ev), event_text(ev))
        except Exception as e:  # noqa: BLE001
            print(f"{ev['kind']} {ev['ref']}: card failed ({e}) - posting the text")
    # «الجولة N: اختر نتائجك» as a card - a new LOOK for an approved post, so
    # its own switch (FB_SCENARIO_CARD) until he has seen a real one
    if ev.get("kind") == "round-scenario" and scenario_card_on():
        try:
            import social_card as SCard
            return post_photo(token, SCard.render_scenario_bytes(ev), event_text(ev))
        except Exception as e:  # noqa: BLE001
            print(f"{ev['kind']} {ev['ref']}: card failed ({e}) - posting the text")
    # «رقم الليلة» and «سؤال الجون» as a CARD (social_card.py) with the text as
    # its caption; the text alone when the card cannot be drawn
    if ev.get("kind") in SOCIAL_CARD_KINDS:
        try:
            import social_card as SCard
            return post_photo(token, SCard.render_bytes(ev), event_text(ev))
        except Exception as e:  # noqa: BLE001
            print(f"{ev['kind']} {ev['ref']}: card failed ({e}) - posting the text")
    return post_text(token, event_text(ev))


def event_reel(ev, token):
    """The form REEL after the card (form_reel.py): behind FB_REELS like
    every reel, once per ref through the store, never fails the run."""
    if ev.get("kind") != "club-form" or not FORM_REEL:
        return
    try:
        import form_reel as FR
        FR.publish(ev, token)
    except Exception as e:  # noqa: BLE001
        print(f"{ev['kind']} {ev['ref']}: reel skipped ({e})")


def events_post(token, dry=False, today=None):
    """Post every event story_events finds that is not yet on record;
    0 = done or nothing to do, 1 = a post failed."""
    import story_events as SE
    try:
        evs = SE.detect(today=today)
    except Exception as e:  # noqa: BLE001 - a data file that will not parse must not fail the daycard run
        print(f"events: detector failed ({e}) - nothing posted"); return 1
    if not evs:
        print("events: nothing new in the data"); return 0
    # THE SWITCH (user rule: no post goes live before he has read its wording).
    # Until the repo variable FB_EVENTS is "on" the nightly run only PRINTS
    # the texts into the Actions summary - he reads them there, then flips
    # the variable (Settings > Secrets and variables > Actions > Variables).
    armed = (os.environ.get("FB_EVENTS", "") or "").strip().lower() == "on"
    # the club-form / club-streak CARDS have their own switch (2026-11-09):
    # FB_EVENTS was already on when they were built, and the user reads a
    # new kind's captions and images before it goes live - so they print
    # until the repo variable FB_FORM is "on" too.
    armed_form = (os.environ.get("FB_FORM", "") or "").strip().lower() == "on"
    if not dry and not armed:
        print("events: FB_EVENTS is not on - the texts are printed, nothing is posted")
    elif not dry and not armed_form and any(ev["kind"] in FORM_KINDS for ev in evs):
        print("events: FB_FORM is not on - the club-form / club-streak captions are printed, not posted")
    armed_social = social_on()
    if not dry and armed and not armed_social and any(ev["kind"] in SOCIAL_KINDS for ev in evs):
        print("events: FB_SOCIAL is not on - the social kinds are printed, not posted")
    armed_facts = facts_on()
    if not dry and armed and not armed_facts and any(ev["kind"] in FACTS_KINDS for ev in evs):
        print("events: FB_FACTS is not on - the pre-match facts are printed, not posted")
    armed_round = round_on()
    if not dry and armed and not armed_round and any(ev["kind"] in ROUND_KINDS for ev in evs):
        print("events: FB_ROUND is not on - «نتيجة الجولة» is printed, not posted")
    armed_round_hl = round_hl_on()
    if not dry and armed and not armed_round_hl and any(ev["kind"] in ROUND_HL_KINDS for ev in evs):
        print("events: FB_ROUND_HL is not on - «ملخصات الجولة» is printed, not posted")
    armed_month = month_on()
    if not dry and armed and not armed_month and any(ev["kind"] in MONTH_KINDS for ev in evs):
        print("events: FB_MONTH is not on - «مواعيد مباريات الشهر» is printed, not posted")
    armed_hl = highlights_on()
    if not dry and armed and not armed_hl and any(ev["kind"] in HL_KINDS for ev in evs):
        print("events: FB_HIGHLIGHTS is not on - «ملخص المباراة» is printed, not posted")
    rc = 0
    hl_out = 0
    for ev in evs:
        kind, ref, title = ev["kind"], ev["ref"], (ev.get("title") or "")[:80]
        rec = store.get_post(kind, ref)
        if rec and rec.get("post_id"):
            print(f"{kind} {ref}: already posted ({rec['post_id']})"); continue
        if (dry or not armed or (kind in FORM_KINDS and not armed_form) or (kind in SOCIAL_KINDS and not armed_social)
                or (kind in FACTS_KINDS and not armed_facts) or (kind in ROUND_KINDS and not armed_round)
                or (kind in MONTH_KINDS and not armed_month) or (kind in HL_KINDS and not armed_hl)
                or (kind in ROUND_HL_KINDS and not armed_round_hl)):
            how = " (the form card as a photo; the reel behind FB_REELS)" if kind in FORM_KINDS else ""
            print(f"--- {kind} / {ref}{how}\n{event_text(ev)}\n"); continue
        if not token:
            print(f"{kind} {ref}: FB_PAGE_TOKEN not set - skipping"); continue
        if kind in FORM_KINDS and sum(len(store.posted_since(k, _day_start())) for k in FORM_KINDS) >= FORM_DAILY_MAX:
            print(f"{kind} {ref}: {FORM_DAILY_MAX} form cards are out today - not posted"); continue
        if kind in FACTS_KINDS and facts_full(ev):
            print(f"{kind} {ref}: {FACTS_DAILY_MAX} posts of this kind are out for the day - not posted"); continue
        if kind in HL_KINDS and highlights_full():
            print(f"{kind} {ref}: {HL_DAILY_MAX} highlight posts are out today - not posted"); continue
        if kind in HL_KINDS and hl_out >= HL_PER_RUN:
            print(f"{kind} {ref}: waits for the next run ({HL_PER_RUN} a run)"); continue
        if not store.claim(kind, ref, title=title):
            print(f"{kind} {ref}: claimed by another run - nothing posted"); continue
        try:
            pid = post_event(token, ev)
            store.record_post(kind, ref, pid, title=title)
            print(f"posted {kind} {ref}: {pid}")
            hl_out += kind in HL_KINDS
        except Exception as e:  # noqa: BLE001
            print(f"{kind} {ref}: post FAILED: {e}")
            store.release(kind, ref)
            rc = 1
            continue
        event_reel(ev, token)
    return rc


def delete_post(token, post_id):
    """Remove one of the page's posts. True when Graph confirms."""
    url = f"{GRAPH}/{post_id}?" + urllib.parse.urlencode({"access_token": token})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="DELETE"), timeout=30) as r:
            return bool(json.load(r).get("success"))
    except Exception as e:  # noqa: BLE001
        print(f"delete {post_id} failed: {e}")
        return False


def edit_post(token, post_id, message):
    """Replace a post's text (a photo post: its caption). Raises on failure."""
    data = urllib.parse.urlencode({"message": _marked(message), "access_token": token}).encode()
    with urllib.request.urlopen(urllib.request.Request(f"{GRAPH}/{post_id}", data=data), timeout=30) as r:
        return json.load(r)


def post_text(token, message):
    data = urllib.parse.urlencode({"message": _marked(message), "access_token": token}).encode()
    with urllib.request.urlopen(urllib.request.Request(GRAPH_FEED, data=data), timeout=30) as r:
        resp = json.load(r)
    return resp.get("id")


def main() -> int:
    token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    items = load_articles()
    if not items and not any(f in sys.argv[1:] for f in ("--prediction", "--h2h", "--whoami", "--xi", "--goal", "--whistle", "--daycard", "--text", "--events")):
        print("no articles - skipping")
        return 0
    if "--pending" in sys.argv[1:] and "--events" in sys.argv[1:]:
        # how many story events are not yet on record - publish.yml dispatches
        # fb-post.yml daycard=events when the answer is not 0, so a cup round
        # that ended this evening posts on the next refresh, not at midnight
        import story_events as SE
        try:
            evs = SE.detect()
        except Exception as e:  # noqa: BLE001
            print(f"events: detector failed ({e})", file=sys.stderr); print(0); return 0
        # a social kind that is still switched off is not "pending": it would
        # dispatch the posting workflow on every refresh only to print itself
        n = sum(1 for ev in evs if would_post(ev))
        print(n); return 0
    if "--pending" in sys.argv[1:]:
        # how many articles WOULD be posted - lets publish.yml dispatch the
        # posting workflow only when there is something to do. The backend goes
        # to stderr so stdout stays a bare number the workflow can read, while
        # the log still says which store answered.
        print(f"store backend: {store.backend()}", file=sys.stderr)
        if not window_open():
            print(f"posting window {POST_WINDOW[0]:02d}:00-{POST_WINDOW[1]:02d}:00 Cairo is closed "
                  f"(now {_now().astimezone(CAIRO):%H:%M}) - nothing to dispatch", file=sys.stderr)
            print(0)
            return 0
        # the digest counts as work to do, or a capped evening never dispatches the run
        print(len(pending(items)) + (1 if digest_due(items) else 0))
        return 0
    if "--auto" in sys.argv[1:]:
        return auto(token, items)
    if "--whoami" in sys.argv[1:]:
        return whoami(token)
    if "--h2h" in sys.argv[1:]:
        i = sys.argv.index("--h2h")
        return h2h_post(token, sys.argv[i + 1] if i + 1 < len(sys.argv) else "auto",
                        dry="--dry" in sys.argv[1:])
    if "--prediction" in sys.argv[1:]:
        i = sys.argv.index("--prediction")
        return prediction_post(token, sys.argv[i + 1] if i + 1 < len(sys.argv) else "",
                               dry="--dry" in sys.argv[1:])
    if "--whistle" in sys.argv[1:]:
        i = sys.argv.index("--whistle")
        return whistle_post(token, sys.argv[i + 1] if i + 1 < len(sys.argv) else "", dry="--dry" in sys.argv[1:])
    if "--goal" in sys.argv[1:]:
        i = sys.argv.index("--goal")
        return goal_post(token, sys.argv[i + 1] if i + 1 < len(sys.argv) else "", dry="--dry" in sys.argv[1:])
    if "--text" in sys.argv[1:]:
        i = sys.argv.index("--text")
        return text_post(token, sys.argv[i + 1] if i + 1 < len(sys.argv) else "", dry="--dry" in sys.argv[1:])
    if "--events" in sys.argv[1:]:
        i = sys.argv.index("--events")
        d = sys.argv[i + 1] if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith("--") else ""
        return events_post(token, dry="--dry" in sys.argv[1:],
                           today=datetime.date.fromisoformat(d) if d else None)
    if "--daycard" in sys.argv[1:]:
        i = sys.argv.index("--daycard")
        return daycard_post(token, sys.argv[i + 1] if i + 1 < len(sys.argv) else "results", dry="--dry" in sys.argv[1:])
    if "--xi" in sys.argv[1:]:
        i = sys.argv.index("--xi")
        return xi_post(token, sys.argv[i + 1] if i + 1 < len(sys.argv) else "", dry="--dry" in sys.argv[1:],
                       redo="--redo" in sys.argv[1:])
    if "--repost" in sys.argv[1:]:
        i = sys.argv.index("--repost")
        return repost(token, sys.argv[i + 1] if i + 1 < len(sys.argv) else "")

    # legacy: post the top article when its id differs from the argument
    art = items[0]
    aid = str(art.get("article_id", "")).strip()
    prev_id = next((a for a in sys.argv[1:] if not a.startswith("--")), "").strip()
    if not aid or aid == prev_id:
        print(f"top article unchanged (id {aid or '?'}) - skipping")
        return 0
    if not token:
        print("FB_PAGE_TOKEN not set - skipping Facebook post")
        return 0
    ok, _ = scrape_until_ok(token, article_link(art))
    try_post(token, art, og_verified=ok)
    return 0


if __name__ == "__main__":
    sys.exit(main())
