"""Video categories and embed platform labels.

Moved verbatim out of build_site.py (slice 2, 2026-09-25) - the source
text and its comments are exactly what they were there. Edit here;
build_site imports these back under the same names."""

# fixed section order on /videos.html; a section with no videos is not rendered
VIDEO_CATS = [
    ("wc",     "🏆 فيديوهات كأس العالم 2026"),
    ("epl",    "🦁 فيديوهات الدوري الإنجليزي 2026-2027"),
    ("laliga", "🇪🇸 فيديوهات الدوري الإسباني 2026-2027"),
    ("misc",   "⚽ متنوعات كروية"),
]

# ---------------------------------------------------------------- build
# ---------------------------------------------------------------- تحليلات (rendering)
# Official-post embeds under an article (user ask 2026-09-13: «النقطة 1» -
# the club's own X / Instagram / Facebook post, the one legal way to show a
# professional photo of the event without a licence: the platform serves it).
# Rendered as a CARD that loads the platform's script only when the reader
# clicks - nothing third-party on page load (speed, AdSense, privacy). Without
# JS the card is a plain link to the post.
EMBED_LABEL = {"x": "X (تويتر)", "instagram": "إنستغرام", "facebook": "فيسبوك"}


# ---------------------------------------------------------------- highlights
# «أهداف المباراة» on a match row (user, 2026-11-02: «احنا ممكن نستغنى عن التاب
# ... فى الجزء بتاع المباريات ونحط زرار او لينك يعرض اهداف المباراة لو المباراة
# دى ليها اهداف عندنا»). data/highlights.json is written by highlights.py
# (beIN SPORTS / ON Sport YouTube uploads, each tied to one of our matches).
_HL_IDX = None
_HL_ROW = {}
# beIN SPORTS never plays on our pages (user 2026-12-10: «ماتشات bein خلينا
# دايما نروح على اليوتيوب»): 11 of its uploads passed YouTube's oEmbed check
# (embed True) and were still blocked in the player. Its videos open on
# YouTube; every other channel's embeddable video plays on the match page.
NO_EMBED_CHANNELS = {"bein"}
# the match pages that PLAY a video, for sitemap-videos.xml (user 2026-12-10:
# «عايز صفحات الفيديوهات تكون موجودة فى ال site maps عشان يحصلها index»):
# site_pages/matches.py adds one dict per page as it writes it, files.py
# writes the video sitemap from them
VIDEO_PAGES = []


def plays_here(v):
    """May this highlight row play on our page? embed True from YouTube and
    not a channel that blocks other sites anyway."""
    return bool(v) and v.get("embed") is True and v.get("ch") not in NO_EMBED_CHANNELS


def highlight_links():
    """{match_id (str): (youtube url, channel name, plays here)} - the
    summary («ملخص») over a goals-only upload of the same match. Read once
    per build. `plays here` (2026-12-10): the row's «الأهداف» opens our match
    page at its player instead of YouTube."""
    global _HL_IDX
    if _HL_IDX is None:
        import json
        import os
        from site_lib.config import DATA
        _HL_IDX, rank = {}, {}
        try:
            with open(os.path.join(DATA, "highlights.json"), encoding="utf-8") as f:
                rows = json.load(f).get("results") or []
        except (OSError, ValueError):
            rows = []
        for v in rows:
            mid, vid = str(v.get("match_id") or ""), v.get("vid")
            if not mid or not vid:
                continue
            r = 1 if "ملخص" in (v.get("title") or "") else 0
            if mid not in _HL_IDX or r > rank[mid]:
                _HL_IDX[mid] = (f"https://www.youtube.com/watch?v={vid}", v.get("channel") or "", plays_here(v))
                _HL_ROW[mid] = v
                rank[mid] = r
    return _HL_IDX


def highlight_video(match_id):
    """The match's highlight row when it may be PLAYED on our page - the
    rights holder allows embedding, as YouTube told highlights.py (`embed`
    is True) - else None, and the page keeps its link to YouTube."""
    highlight_links()
    v = _HL_ROW.get(str(match_id))
    return v if plays_here(v) else None

import os

_PHOTO_SUBJ = {}


def photo_subjects():
    """file name -> what the picture shows, from the photo library's record."""
    if not _PHOTO_SUBJ:
        import json
        try:
            with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "team_photos.json"), encoding="utf-8") as f:
                rows = json.load(f).get("photos") or []
        except (OSError, ValueError):
            rows = []
        _PHOTO_SUBJ.update({r["file"]: r["subject"] for r in rows if r.get("file") and r.get("subject")})
        _PHOTO_SUBJ.setdefault("", "")
    return _PHOTO_SUBJ
