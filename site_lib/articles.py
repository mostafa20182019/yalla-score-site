"""Articles: bylines, data credits, URLs, moved-link fixing, embeds, the
match-article block, related articles, RSS dates, thin-article rule and
the missing-media placeholder.

Moved verbatim out of build_site.py (2026-09-26, tools/move_names.py):
source and comments exactly as they were there. Edit here; build_site
imports these back under the same names."""
import datetime
import os
import re
import store
from site_lib.clubs import TEAM_PAGES
from site_lib.competitions import COMP_SLUG, S365_COMPETITIONS
from site_lib.config import ARTICLE_MIN_WORDS, BYLINE_TEAM, DROP_HEADINGS, EDITOR_NAME, HOME_PIN, GENERIC_BYLINES, HERE, PLACEHOLDER_IMGS, SITE_BASE, SITE_NAME
from site_lib.media import EMBED_LABEL
from site_lib.names import _team_news
from site_lib.text import article_words, esc, jsonld, strip_tags
from site_lib.urls import article_href


def drop_headings(articles, headings=DROP_HEADINGS):
    """Remove each `<h2>heading</h2>` from every article body, in place - the
    heading only; the paragraphs under it stay and join the section before it.
    Runs once, right after the articles are loaded, so every reader of the
    body sees the same text. Returns how many articles changed."""
    if not headings:
        return 0
    pat = re.compile(
        r'\s*<h2[^>]*>\s*(?:' + '|'.join(re.escape(h) for h in headings) + r')\s*</h2>')
    n = 0
    for a in articles or []:
        body = a.get("body") or ""
        new = pat.sub("", body)
        if new != body:
            a["body"] = new
            n += 1
    return n


# /insights («التحليلات», 2026-10-07): which analytical kind an article is
def insight_kind(a):
    """Which analytical kind an article is, or None for plain news."""
    k = a.get("kind")
    if k == "analysis":
        return "analysis"
    if k in ("preview", "report") and a.get("match_id"):
        return k
    for s in a.get("sources") or []:
        if isinstance(s, dict) and str(s.get("note") or "").startswith("round:"):
            return "round"
    return None


# /insights league + round filters (2026-10-07)
def match_index(m_all, fixtures):
    """match_id -> (competition, round) from every source that has it: the
    match pages' pool (archive + day window), the fixtures rounds, the frozen
    results archive. The first source carrying a round wins."""
    import results_archive as RA
    idx = {}
    def put(mid, comp, rnd):
        mid = str(mid or "")
        if not mid or not comp:
            return
        old = idx.get(mid)
        if not old or (old[1] in (None, "") and rnd not in (None, "")):
            idx[mid] = (comp, rnd)
    for mid, m in (m_all or {}).items():
        put(mid, m.get("competition"), m.get("round"))
    for f in fixtures or []:
        for r in f.get("rounds", []):
            for m in r.get("matches", []):
                put(m.get("match_id"), f.get("competition"), r.get("round"))
    for mid, m in RA.load().items():
        put(mid, m.get("competition"), m.get("round"))
    return idx


def piece_place(a, k, idx):
    """(competition, round) of one analytical piece, or (None, None).
    A match piece: its match. A round article: its source note
    «round:<slug>:<n>». An editor analysis attached to no match: unknown."""
    if k in ("preview", "report"):
        return idx.get(str(a.get("match_id")), (None, None))
    if k == "round":
        by_slug = {v: c for c, v in COMP_SLUG.items()}
        for s in a.get("sources") or []:
            note = str((s or {}).get("note") or "") if isinstance(s, dict) else ""
            if note.startswith("round:"):
                _, slug, rnd = (note.split(":") + ["", ""])[:3]
                return by_slug.get(slug), rnd
    if a.get("match_id"):
        return idx.get(str(a.get("match_id")), (None, None))
    return None, None


def pinned_first(articles, pin=None, now=None):
    """The articles with HOME_PIN's article moved to the front while the pin
    is valid (see site_lib/config.py); unchanged otherwise."""
    pin = HOME_PIN if pin is None else pin
    if not pin or not articles:
        return articles
    now = now or datetime.datetime.now(datetime.timezone.utc)
    try:
        if now >= datetime.datetime.fromisoformat(pin["until"]):
            return articles
    except (KeyError, ValueError):
        return articles
    aid = str(pin.get("article_id"))
    top = [a for a in articles if str(a.get("article_id")) == aid]
    return top + [a for a in articles if str(a.get("article_id")) != aid] if top else articles


def match_rows_by_id(matches, fixtures=None):
    """match_id -> match row, the day window over the season fixtures (the
    helper held_analyses/stale_analyses share; match_index() below is the
    insights page's league/round index - a different thing)."""
    by_id = {}
    for comp in (fixtures or []):
        for rd in (comp.get("rounds") or []):
            for m in (rd.get("matches") or []):
                if m.get("match_id"):
                    by_id[str(m["match_id"])] = m
    for m in (matches or []):
        if m.get("match_id"):
            by_id[str(m["match_id"])] = m          # the fresher window wins
    return by_id


def _published(a, cairo):
    """The article's publication moment (pub_ts, else pub_date at midnight)."""
    for key in ("pub_ts", "pub_date"):
        v = a.get(key)
        if not v:
            continue
        try:
            d = datetime.datetime.fromisoformat(str(v))
        except ValueError:
            continue
        return d if d.tzinfo else d.replace(tzinfo=cairo)
    return None


def _kickoff(m, cairo):
    try:
        return datetime.datetime.fromisoformat(f"{m['kickoff']}T{m.get('koff_time') or '00:00'}:00").replace(tzinfo=cairo)
    except (KeyError, TypeError, ValueError):
        return None


def stale_analyses(articles, matches, now=None, fixtures=None, over_after=3.0, report_after=24.0,
                   pub_after=48.0):
    """Article ids of match pieces that have had their moment (user,
    2026-10-15: «التوقعات تبدأ تبعد في الترتيب لما المباراة تخلص، والتقارير
    تبعد بعد المباراة بـ24 ساعة»): a preview or an analysis once its match is
    over (FINISHED, or `over_after` hours past kick-off), a report
    `report_after` hours after the match ended (kick-off + 2 h). A piece whose
    match we cannot find (round pieces, old matches) goes by its own age:
    stale `pub_after` hours after publication. Unordered set of ids."""
    from zoneinfo import ZoneInfo
    cairo = ZoneInfo("Africa/Cairo")
    now = now or datetime.datetime.now(cairo)
    by_id = match_rows_by_id(matches, fixtures)
    out = set()
    for a in articles:
        if not insight_kind(a):
            continue
        kind = a.get("kind")
        m = by_id.get(str(a["match_id"])) if a.get("match_id") else None
        if not m:
            # no match to read (a round piece, an editor analysis, or a match
            # that left the data window weeks ago): the piece's own age
            # decides - `pub_after` hours after publication it has had its
            # moment (first build showed a 4-0 report from September and a
            # played-out preliminary preview sitting 3rd and 4th)
            pub = _published(a, cairo)
            if pub is not None and now >= pub + datetime.timedelta(hours=pub_after):
                out.add(str(a["article_id"]))
            continue
        ko = _kickoff(m, cairo)
        finished = (m.get("status") or "").upper() == "FINISHED"
        if kind in ("preview", "analysis"):
            over = finished or (ko is not None and now >= ko + datetime.timedelta(hours=over_after))
            if over:
                out.add(str(a["article_id"]))
        else:
            if ko is not None and now >= ko + datetime.timedelta(hours=2 + report_after):
                out.add(str(a["article_id"]))
    return out


def held_analyses(articles, matches, now=None, hours_after=3.0, fixtures=None):
    """Article ids of ANALYSIS pieces whose match has not ended yet (user,
    2026-10-09: «عايز التحليل يفضل هنا ... لحد نهاية المباراة» - the Liverpool
    x City analysis must not be pushed out of the home block by newer
    previews). A match is over when the data says FINISHED or when
    `hours_after` hours have passed since kick-off (Cairo). Order = kick-off."""
    from zoneinfo import ZoneInfo
    cairo = ZoneInfo("Africa/Cairo")
    now = now or datetime.datetime.now(cairo)
    # matches.json is a day window that can LOSE a league when its fetch
    # degrades (2026-10-09: the Premier League vanished from it for one refresh
    # and the Liverpool x City analysis dropped out of the home block), so the
    # season fixtures - merged, guarded - are searched too
    by_id = match_rows_by_id(matches, fixtures)
    out = []
    for a in articles:
        if a.get("kind") != "analysis" or not a.get("match_id"):
            continue
        m = by_id.get(str(a["match_id"]))
        if not m or (m.get("status") or "").upper() == "FINISHED":
            continue
        try:
            ko = datetime.datetime.fromisoformat(f"{m['kickoff']}T{m.get('koff_time') or '00:00'}:00").replace(tzinfo=cairo)
        except (KeyError, TypeError, ValueError):
            continue
        if now < ko + datetime.timedelta(hours=hours_after):
            out.append((ko, str(a["article_id"])))
    return [aid for _, aid in sorted(out, key=lambda x: x[0])]


def byline(a):
    """The name to print (and to put in schema) for one article."""
    au = (a.get("author") or "").strip()
    if BYLINE_TEAM and (au in GENERIC_BYLINES or au == EDITOR_NAME):
        return BYLINE_TEAM
    return EDITOR_NAME if au in GENERIC_BYLINES else au


def author_ld(a):
    """schema.org author of one article: the editorial team as an
    Organization when the byline is the team, a Person otherwise."""
    name = byline(a)
    if BYLINE_TEAM and name == BYLINE_TEAM:
        return {"@type": "Organization", "name": f"{BYLINE_TEAM} — {SITE_NAME}",
                "url": SITE_BASE + "/editors.html"}
    return {"@type": "Person", "name": name, "url": SITE_BASE + "/editors.html"}


def match_data_sources(a, comp):
    """The data credit a match preview/report carries when its writer left the
    `sources` field empty.

    The match-article prompt asks for it, yet 23 of the pieces published since
    2026-09-05 shipped with no sources at all - and an article with no source
    line, under an editorial policy that promises one, is exactly the
    contradiction a reviewer reads as a broken promise (ChatGPT's site audit,
    2026-09-16, found it on /a/397). So the RENDERER guarantees the line, the
    way byline() guarantees the signature: nothing stored is rewritten, and a
    writer that does supply real sources still wins - this only fills a void.

    Honest by competition: 365scores is always named because every match page
    is built from its game data; football-data.org is added only for the
    competitions we actually read from it.
    """
    url = f"{SITE_BASE}/m/{a['match_id']}.html" if a.get("match_id") else None
    def entry(name, note):
        return {"name": name, "url": url, "note": note} if url else {"name": name, "note": note}
    out = [entry("بيانات المباريات — 365scores",
                 "النتائج والتشكيلات وأهداف المباريات والمواجهات المباشرة")]
    if comp and comp not in S365_COMPETITIONS:
        out.append(entry("football-data.org", "ترتيب الدوري وأرقام الفريقين هذا الموسم"))
    return out


def resolve_missing_media(articles, media_dir=None, base=None):
    """An article whose image_url points at OUR /media/ but whose file is not in
    this checkout gets a placeholder FOR THIS BUILD (and no credit line, since
    the placeholder needs none). Returns the list of missing file names.

    Why (2026-09-13, article 497 «طرابزون سبور يستبعد جوارديولا»): D1 is written
    by article_put.py BEFORE the image file reaches git, so a 15-minute refresh
    run that starts inside that window builds the article from D1 with an image
    its checkout does not have -> a blank card on the live site until the
    article's own run deploys ~10 min later. Resolving it here, once, covers
    every render site (home blocks, article page, club pages, RSS, OG image);
    the next build has the file and heals itself without anyone touching it."""
    import hashlib
    media_dir = media_dir or os.path.join(HERE, "media")
    base = SITE_BASE if base is None else base
    missing = []
    for a in articles or []:
        u = a.get("image_url") or ""
        if "/media/" not in u:
            continue
        name = u.split("/media/", 1)[1].split("?")[0]
        if not name or os.path.exists(os.path.join(media_dir, name)):
            continue
        missing.append(name)
        pick = int(hashlib.md5(str(a.get("article_id", "")).encode()).hexdigest(), 16) % len(PLACEHOLDER_IMGS)
        a["_image_missing"] = u
        a["image_url"] = base + PLACEHOLDER_IMGS[pick]
        a["image_credit"] = ""
    return missing


def is_thin(a):
    return article_words(a) < ARTICLE_MIN_WORDS


def article_url(a):
    return SITE_BASE + article_href(a)


# article_id -> match page, for the pieces that moved (filled by build()).
# An article body written before the move can link a piece as /a/<id>;
# that still works through the 301, but an internal link should name the
# destination, not a redirect to it.
_MOVED_LINKS = {}
_A_HREF = re.compile(r'href="/a/(\d+)(?:\.html)?"')
def fix_moved_links(body):
    if not _MOVED_LINKS or not body:
        return body
    return _A_HREF.sub(
        lambda m: 'href="%s"' % _MOVED_LINKS.get(m.group(1), "/a/" + m.group(1)),
        body)


# A link to an article that no longer exists (SEO review 2026-11-20: 51 dead
# /a/<id> targets, linked from 80-odd older articles - the pieces were removed
# since, the links inside other bodies stayed). The WORDS stay, the link goes:
# done when the page is built, so the stored article is never edited and a
# piece removed tomorrow is handled the same way.
_A_TAG = re.compile(r'<a\b[^>]*\bhref="/a/(\d+)(?:\.html)?"[^>]*>(.*?)</a>', re.S)


def drop_dead_links(body, live_ids):
    """`body` with every link to an /a/<id> that is neither live nor moved
    replaced by its own text."""
    if not body or "/a/" not in body:
        return body
    live = {str(i) for i in live_ids}
    return _A_TAG.sub(lambda m: m.group(0) if (m.group(1) in live or m.group(1) in _MOVED_LINKS) else m.group(2),
                      body)


def ensure_match_image(m, art, status, media_dir=None):
    """A match piece always shows OUR matchup card when its own image is
    missing or a placeholder (2026-10-18: the Brentford x Liverpool report
    shipped with ph-pitch.svg, and the Facebook link preview of /m/560611
    showed the site banner - the match page's og:image was the 95px crest).

    Returns the absolute image URL for the page's og:image (and sets it on the
    article dict so the embedded block shows the same picture), or None when a
    card cannot be drawn. The card is drawn into media/ at build time when the
    writer's run did not commit one; the name is deterministic, so every build
    agrees and nothing needs committing."""
    url = str(art.get("image_url") or "")
    if url and not any(p in url for p in ("ph-pitch", "ph-ball")):
        return url if url.startswith("http") else SITE_BASE + url
    try:
        import matchup_card as MC
        mm = dict(m, status="FINISHED" if (status or "").upper() == "FINISHED" else "UPCOMING")
        fname = MC.card_name(mm)
        mdir = media_dir or os.path.join(HERE, "media")
        path = os.path.join(mdir, fname)
        if not os.path.exists(path):
            os.makedirs(mdir, exist_ok=True)
            MC.for_match(mm, path)
    except Exception as ex:                                 # noqa: BLE001
        print(f"  ! matchup card for match {m.get('match_id')} not drawn: {ex}")
        return None
    full = f"{SITE_BASE}/media/{fname}"
    art["image_url"] = full
    if not art.get("image_credit"):
        art["image_credit"] = "الصورة: تصميم الجون"
    return full


def match_article_block(a, comp, page_title=None, status=None):
    """The AI preview/report, rendered inside its match page (layer 3).

    page_title / status (SEO audit 2026-11-06): the NewsArticle headline is the
    page's own <title> («نتيجة مباراة X وY 2-0 — …»), not the writer's title
    («تقرير: …») - the two disagreed on all 176 finished pages, a split
    Top-Stories signal. A PREVIEW shown on a FINISHED page (14 pages where no
    report was written) is labelled as the pre-match reading and emits no
    NewsArticle at all, so «الموعد والقناة» is never offered as news about a
    result.

    Two pages about one match - prose with no numbers at /a/, numbers with no
    prose at /m/ - is the thin, templated pattern that got the site rejected
    twice. This puts the story, the photo, the named byline, the sources and
    the computed readings on ONE url.

    The FAQ is rendered WITHOUT its FAQPage schema on purpose: the match page
    emits its own from the reading below, and two FAQPage blocks on one page
    is a structured-data conflict. The visible questions still help a reader.
    """
    src = [x for x in (a.get("sources") or []) if isinstance(x, dict) and x.get("name")]
    if not src:
        src = match_data_sources(a, comp)
    img = a.get("image_url")
    _stale = a.get("kind") == "preview" and (status or "").upper() == "FINISHED"
    out = ['<section class="minfo marticle">']
    out.append(f'<h2>{esc(("قراءة ما قبل المباراة: " + a["title"]) if _stale else a["title"])}</h2>')
    # «بمعلومات وقت النشر»: a report written the night Al Ahly topped the
    # table sits on the same page as a reading computed from TODAY's table
    # (3rd, level with Zamalek) - both are right, and without the label they
    # read as a contradiction (outside audit, 2026-09-22). The article is a
    # dated snapshot BY POLICY (published pieces are never rewritten); the
    # computed reading is the current state.
    out.append(f'<p class="a-meta"><a class="a-by" href="/editors.html">{esc(byline(a))}</a>'
               f' · <time datetime="{esc(a.get("pub_date"))}">{esc(a.get("pub_date"))}</time>'
               f' · <span class="a-tnote">بمعلومات وقت النشر</span></p>')
    if img:
        # width/height (site-check 2026-11-12): the browser reserves the
        # picture's box before it loads, so the text under it does not jump
        from site_lib.shell import _og_dims
        _iw, _ih = _og_dims(img)
        _wh = f' width="{_iw}" height="{_ih}" style="--ar:{_iw}/{_ih}"' if _iw and _ih else ""
        out.append(f'<figure class="a-fig"><img class="a-img" src="{esc(img)}" '
                   f'alt="{esc(a["title"])}"{_wh} loading="lazy">')
        if a.get("image_credit"):
            out.append(f'<figcaption class="a-credit">{esc(a["image_credit"])}</figcaption>')
        out.append('</figure>')
    if a.get("summary"):
        out.append(f'<p class="lead">{esc(a["summary"])}</p>')
    # a REPORT on a finished page is folded on a phone after about two
    # paragraphs (five-agent review 2026-12-31, item 21: 4,700px of text stood
    # between the score and the events). A checkbox and its label - no script,
    # so with CSS off or on a wide screen the whole report simply shows.
    _fold = (status or "").upper() == "FINISHED" and not _stale
    if _fold:
        out.append('<input type="checkbox" id="rf-c" class="rf-c" hidden>')
    out.append(f'<div class="a-body">{fix_moved_links(a.get("body")) or ""}</div>')
    if _fold:
        out.append('<label class="rf-more" for="rf-c">اقرأ التقرير كاملًا</label>')
    faq = [f for f in (a.get("faq") or []) if isinstance(f, dict) and f.get("q") and f.get("a")]
    if faq:
        out.append('<div class="a-faq"><h3>أسئلة شائعة</h3>'
                   + "".join(f'<details><summary>{esc(f["q"])}</summary><p>{esc(f["a"])}</p></details>'
                             for f in faq) + '</div>')
    out.append('<div class="a-sources"><h3>المصادر</h3><ul>'
               + "".join((f'<li><a href="{esc(x["url"])}" target="_blank" rel="noopener nofollow">{esc(x["name"])}</a>'
                          if x.get("url") else f'<li>{esc(x["name"])}')
                         + (f' — {esc(shown_note(x["note"]))}' if shown_note(x.get("note")) else "") + '</li>' for x in src)
               + '</ul></div>')
    out.append(embeds_block(a.get("embeds")))
    out.append('</section>')
    if _stale:
        return "".join(out)
    ld = {"@context": "https://schema.org", "@type": "NewsArticle",
          "headline": page_title or a["title"], "description": strip_tags(a.get("summary")),
          "datePublished": a.get("pub_ts") or a.get("pub_date"),
          "dateModified": a.get("updated_ts") or a.get("pub_ts") or a.get("pub_date"),
          "inLanguage": "ar", "isAccessibleForFree": True, "articleSection": "كرة القدم",
          "mainEntityOfPage": SITE_BASE + article_href(a),
          "author": author_ld(a),
          "publisher": {"@type": "Organization", "@id": SITE_BASE + "/#org",
                        "name": SITE_NAME, "url": SITE_BASE + "/",
                        "logo": {"@type": "ImageObject", "url": SITE_BASE + "/assets/logo.png"}}}
    if img:
        ld["image"] = [img]
    out.append(jsonld(ld))
    return "".join(out)


def article_moved_stub(a):
    """What stays at the old /a/ URL of a piece that moved into its match page.

    The _redirects file should answer 301 long before this file is ever served.
    It exists because 43 of the 44 moved pieces have a published Facebook post
    pointing at /a/<id>, and a redirect rule that silently fails to apply would
    turn all of them into 404s. Belt to that pair of braces: noindex so the URL
    leaves the index, canonical so whatever signal it still holds is credited
    to the match page, and a refresh plus a real link so a human always lands
    in the right place.
    """
    to = article_href(a)
    return (f'<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            f'<meta name="robots" content="noindex,follow">'
            f'<link rel="canonical" href="{esc(SITE_BASE + to)}">'
            f'<meta http-equiv="refresh" content="0;url={esc(to)}">'
            f'<title>{esc(a.get("title") or "")}</title></head>'
            f'<body><p>انتقلت هذه الصفحة إلى '
            f'<a href="{esc(to)}">صفحة المباراة</a>.</p></body></html>')


_ART_CLUBS = {}
def article_clubs(a):
    """TEAM_PAGES entries an article talks about (cached per article id)."""
    k = a.get("article_id")
    if k not in _ART_CLUBS:
        _ART_CLUBS[k] = [tp for tp in TEAM_PAGES if _team_news(tp, a)]
    return _ART_CLUBS[k]


_KW_STOP = {"مباراة", "الدوري", "أمام", "بعد", "قبل", "خلال", "اليوم", "المصري",
            "الفريق", "نادي", "لاعب", "الجولة", "موعد", "نتيجة", "تقرير", "المباراة",
            "بطولة", "دوري", "أبطال", "الموسم", "الجديد", "يعلن", "رسميًا", "رسميا"}
def _art_kw(a):
    return {w.strip("،:.,؟!\"'()«»") for w in (a.get("title") or "").split()
            if len(w.strip("،:.,؟!\"'()«»")) >= 4} - _KW_STOP


def related_articles(a, articles, n=4):
    """Articles worth linking from `a`: same match (preview <-> report),
    shared curated club(s), shared title words; newest first on ties, then
    padded with the newest articles so every page links to n others."""
    my_clubs = {tp["slug"] for tp in article_clubs(a)}
    my_kw = _art_kw(a)
    scored = []
    for i, b in enumerate(articles):
        if b.get("article_id") == a.get("article_id"):
            continue
        s = 0
        if a.get("match_id") and b.get("match_id") == a.get("match_id"):
            s += 10
        s += 3 * len(my_clubs & {tp["slug"] for tp in article_clubs(b)})
        s += min(3, len(my_kw & _art_kw(b)))
        if s:
            scored.append((s, -i, b))
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    out = [b for _, _, b in scored[:n]]
    for b in articles:
        if len(out) >= n:
            break
        if b.get("article_id") != a.get("article_id") and b not in out:
            out.append(b)
    return out


def _rfc822(a):
    """RSS pubDate from pub_ts (full ISO) or pub_date (noon Cairo)."""
    ts = a.get("pub_ts") or ""
    try:
        dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        try:
            from zoneinfo import ZoneInfo
            dt = datetime.datetime.fromisoformat(f"{a.get('pub_date')}T12:00:00").replace(
                tzinfo=ZoneInfo("Africa/Cairo"))
        except Exception:
            return ""
    return dt.strftime("%a, %d %b %Y %H:%M:%S %z")


def embed_platform(url):
    return store.embed_platform(url)


def embeds_block(urls):
    items = [(u, embed_platform(u)) for u in (urls or []) if isinstance(u, str)]
    items = [(u, p) for u, p in items if p]
    if not items:
        return ""
    cards = []
    for u, p in items:
        short = re.sub(r"^https://(www\.)?", "", u)
        short = short if len(short) <= 60 else short[:57] + "…"
        cards.append(f'<div class="emb" data-p="{p}" data-u="{esc(u)}">'
                     f'<div class="emb-h"><span class="emb-ico emb-{p}"></span><b>منشور رسمي على {EMBED_LABEL[p]}</b></div>'
                     f'<a class="emb-l" href="{esc(u)}" target="_blank" rel="noopener nofollow">{esc(short)}</a>'
                     f'<button type="button" class="emb-b">عرض المنشور</button></div>')
    return ('<section class="a-embeds"><h2>من الحسابات الرسمية</h2>'
            '<p class="hintline">يُحمَّل المنشور من منصته عند الضغط فقط، وتنطبق عليه سياسة خصوصية تلك المنصة.</p>'
            + "".join(cards) + '</section>' + EMBED_JS)


EMBED_JS = r"""<script>(function(){if(window.__ye)return;window.__ye=1;
var L={};function need(src,id,done){if(L[src]){done();return}var s=document.createElement('script');s.src=src;s.async=true;s.onload=function(){L[src]=1;done()};document.head.appendChild(s)}
document.addEventListener('click',function(e){var b=e.target.closest('.emb-b');if(!b)return;var c=b.closest('.emb'),p=c.getAttribute('data-p'),u=c.getAttribute('data-u');
b.disabled=true;b.textContent='جارٍ التحميل…';var box=document.createElement('div');box.className='emb-box';c.appendChild(box);
if(p==='x'){box.innerHTML='<blockquote class="twitter-tweet" dir="rtl"><a href="'+u+'"></a></blockquote>';need('https://platform.twitter.com/widgets.js','x',function(){if(window.twttr&&twttr.widgets)twttr.widgets.load(box)})}
else if(p==='instagram'){box.innerHTML='<blockquote class="instagram-media" data-instgrm-permalink="'+u+'" data-instgrm-version="14" style="margin:0 auto;max-width:540px;width:100%"></blockquote>';need('https://www.instagram.com/embed.js','ig',function(){if(window.instgrm)instgrm.Embeds.process()})}
else if(p==='facebook'){if(!document.getElementById('fb-root')){var r=document.createElement('div');r.id='fb-root';document.body.appendChild(r)}box.innerHTML='<div class="fb-post" data-href="'+u+'" data-width="500" data-show-text="true"></div>';need('https://connect.facebook.net/ar_AR/sdk.js#xfbml=1&version=v20.0','fb',function(){if(window.FB&&FB.XFBML)FB.XFBML.parse(box)})}
b.remove();});})();</script>"""


def official_reference(sources):
    """The competition's own site for a DATA article, or None.

    A data piece names one source, ours (its key is in the note:
    «data:<kind>:<subject>:<n>» from data_brief, «round:<league>:<n>» from
    round_brief). The reader gets the competition's official page beside it,
    to check the numbers against. Added when the page is RENDERED - the way
    match_data_sources fills a void - so the whole archive has it and nothing
    stored is rewritten. Nothing is added when the article already links that
    host, when the subject is a pair (two clubs can sit in two competitions)
    or when we hold no address for the competition."""
    from urllib.parse import urlsplit
    from site_lib.clubs import TEAM_PAGES
    from site_lib.competitions import COMP_SLUG, OFFICIAL_NOTE, OFFICIAL_SITE
    comp = None
    for s in sources or []:
        parts = str((s.get("note") if isinstance(s, dict) else "") or "").split(":")
        if parts[0] == "round" and len(parts) >= 2:
            slug = parts[1]
        elif parts[0] == "data" and len(parts) >= 3 and parts[1] != "h2h":
            slug = parts[2]
        else:
            continue
        comp = (next((c for c, sl in COMP_SLUG.items() if sl == slug), None)
                or next((t.get("league") for t in TEAM_PAGES if t["slug"] == slug), None))
        if comp:
            break
    if comp not in OFFICIAL_SITE:
        return None
    name, url = OFFICIAL_SITE[comp]
    host = urlsplit(url).hostname
    if any(isinstance(s, dict) and urlsplit(s.get("url") or "").hostname == host for s in sources):
        return None
    return {"name": name, "url": url, "note": OFFICIAL_NOTE}


def shown_note(note):
    """A source's note as the READER sees it. A data piece keeps its dedup key
    in the note («data:number:england:15», «round:france:14» - data_brief and
    round_brief read it back); that key is ours, not the reader's, and it was
    printed under «المصادر» on every data article (seen 2026-12-20)."""
    note = str(note or "").strip()
    return "" if note.startswith(("data:", "round:")) else note
