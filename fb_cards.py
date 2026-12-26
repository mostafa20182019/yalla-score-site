#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Elgoon - Facebook result-card generator.

Renders one 1200x630 PNG per FINISHED match of the curated clubs (TICKER_TEAMS)
from OUR data (data/matches.json + data/goal_events.json): club crests, final
score, scorers, competition, date, and the site brand. Everything on the card
is our own data and design (crests come from the same cache the site serves),
so there is nothing to license. Facebook ranks a native image far above a bare
link post, so the link goes in the post text / first comment.

Usage (from this folder, full python path on this machine):
  python fb_cards.py                    # curated clubs, finished in the last 36h
  python fb_cards.py --hours 72         # widen the window
  python fb_cards.py --match 4804606    # one match, any status/club
  python fb_cards.py --all-finished     # every finished curated match (testing)
  python fb_cards.py --out some/dir     # default: media/cards (git-ignored)
  python fb_cards.py --post --hours 6   # CI: render + publish each new card to the
                                        # Facebook page (Graph API /me/photos);
                                        # inert without FB_PAGE_TOKEN, dedup via
                                        # store.py (D1 when configured)

Publishing verifies the score first (never publish a possibly-wrong number),
then CLAIMS the match in the store before rendering, so two overlapping runs
cannot post the same card twice - the same fix fb_post.py got for articles.

Output per match: media/cards/<match_id>.png + a ready post text in
media/cards/<match_id>.txt (title line, hashtags, link to the match page).
"""
import argparse, datetime, io, json, os, sys, time, uuid
import urllib.error, urllib.request
from zoneinfo import ZoneInfo

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_site as b                      # data loaders, crest cache, Arabic names
import store                                # dedup/claim state (D1, else json)

from PIL import Image, ImageDraw, ImageFont, ImageFilter
import arabic_reshaper
from bidi.algorithm import get_display

# ---------------------------------------------------------------- brand
W, H = 1200, 630
BLUE = (31, 148, 211)        # #1f94d3 — site brand
BLUE_DARK = (12, 78, 118)
WHITE = (255, 255, 255)
INK = (20, 32, 44)
MUTED = (96, 112, 128)
RED = (214, 40, 57)
FONTS = os.path.join(HERE, "assets-src", "fonts")
CAIRO = ZoneInfo("Africa/Cairo")

# Almarai ships NO isolated presentation forms (U+FE8D etc. render as boxes),
# so the reshaper must emit the plain base letter for isolated positions;
# initial/medial/final forms are all present.
_reshaper = arabic_reshaper.ArabicReshaper({
    "delete_harakat": True, "support_ligatures": True,
    "use_unshaped_instead_of_isolated": True,
})

def font(weight, size):
    # BASIC layout on every platform. Linux Pillow wheels ship libraqm, which
    # shapes + reorders Arabic ITSELF; fed our already-reshaped, already-
    # reversed string it reversed it again — the first card posted from the
    # GitHub runner (Ahly 1-0 Smouha, 2026-09-03) came out mirrored with
    # disconnected letters while the same code rendered fine on Windows (no
    # raqm). One engine + our own reshaper/bidi = identical output everywhere.
    return ImageFont.truetype(os.path.join(FONTS, f"Almarai-{weight}.ttf"), size,
                              layout_engine=ImageFont.Layout.BASIC)

_WORDMARK = {}


def wordmark_at(img, x, y, h, anchor="mm"):
    """The «الجون» wordmark (assets-src/wordmark-1024.png: the sticker with the
    dart board in the و), h px high. anchor "mm" centres it on (x, y); "rm"
    puts its RIGHT edge on x, centred on y (the cards' brand corner). User,
    2026-11-07: the wordmark replaces the plain-text name + a separate dart."""
    if h not in _WORDMARK:
        src = Image.open(os.path.join(HERE, "assets-src", "wordmark-1024.png")).convert("RGBA")
        _WORDMARK[h] = src.resize((round(src.width * h / src.height), h), Image.LANCZOS)
    t = _WORDMARK[h]
    x0 = x - t.width if anchor == "rm" else x - t.width / 2
    img.paste(t, (int(round(x0)), int(round(y - h / 2))), t)
    return t.width


def ar(text):
    """Shape + reorder Arabic for PIL (which draws logical order verbatim).
    Latin/digit-only strings pass through unchanged."""
    text = str(text or "")
    if not any("؀" <= ch <= "ۿ" for ch in text):
        return text
    # every card and every reel draws its words through here: the reader's
    # spelling of a club, not the feed's (clubs.shown, 2026-12-03)
    from site_lib.clubs import shown
    return get_display(_reshaper.reshape(shown(text)))

def text_w(draw, s, f):
    l, t, r, bt = draw.textbbox((0, 0), s, font=f)
    return r - l

def draw_center(draw, cx, y, s, f, fill):
    draw.text((cx - text_w(draw, s, f) / 2, y), s, font=f, fill=fill)

def fit(draw, s, weight, size, max_w, min_size=24):
    """Largest font size (<= size) that fits max_w."""
    while size > min_size:
        f = font(weight, size)
        if text_w(draw, s, f) <= max_w:
            return f
        size -= 2
    return font(weight, min_size)

# ---------------------------------------------------------------- crests
def crest_image(url, size):
    """Club crest from the site's crest cache (downloading through build_site's
    local_crest when absent). SVG crests can't be rasterised here → None."""
    if not url:
        return None
    b.local_crest(url)                       # ensures the file is cached when possible
    path = os.path.join(b.CRESTS_CACHE, b._crest_name(url))
    if not os.path.exists(path) or path.lower().endswith(".svg"):
        return None
    try:
        im = Image.open(path).convert("RGBA")
    except Exception:
        return None
    im.thumbnail((size, size), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(im, ((size - im.width) // 2, (size - im.height) // 2), im)
    return canvas

def crest_big(url, size, frac=0.94):
    """A crest that FILLS a big box (2026-12-26, designer review item 28: the
    poster's crest was a 100-149px file in a 273px box, a dot in its disc).
    The 365scores image cache serves the size the address asks for, so the
    300px copy is asked first; whatever comes back is then scaled so its
    longer side takes `frac` of the box. None exactly when crest_image is."""
    import re
    big = re.sub(r"w_\d+,h_\d+", "w_300,h_300", url) if url and "imagecache.365scores.com" in url else url
    im = None
    if big != url:
        try:
            im = crest_image(big, size)
        except Exception:                                   # noqa: BLE001 - offline: the cached small copy below
            im = None
    im = im or crest_image(url, size)
    if im is None:
        return None
    bb = im.getchannel("A").getbbox()
    if not bb:
        return im
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    if max(w, h) >= size * frac:
        return im
    k = size * frac / max(w, h)
    inner = im.crop(bb).resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(inner, ((size - inner.width) // 2, (size - inner.height) // 2), inner)
    return out


def initial(name):
    """The letter that stands for a club with no crest: the first letter of
    its NAME, past «ال» and «نادي» - الزمالك, المصري, الأهلي and الهلال all
    drew the same «ا» disc (design review 2026-11-26). «?» without a name."""
    n = (name or "").strip()
    for lead in ("نادي ", "النادي "):
        if n.startswith(lead) and len(n) > len(lead):
            n = n[len(lead):].strip()
    if n.startswith("ال") and len(n) > 3:
        n = n[2:]
    return n[:1] or "?"


def crest_placeholder(name, size):
    """White disc with the club's first letter — for clubs whose crest is SVG."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, size - 1, size - 1), fill=WHITE)
    letter = ar(initial(name))
    f = font("ExtraBold", int(size * 0.5))
    l, t, r, bt = d.textbbox((0, 0), letter, font=f)
    d.text(((size - (r - l)) / 2 - l, (size - (bt - t)) / 2 - t), letter, font=f, fill=BLUE)
    return im

# ---------------------------------------------------------------- data
def finished_matches(matches, hours=None, only_curated=True):
    now = datetime.datetime.now(CAIRO)
    out = []
    for m in matches:
        if (m.get("status") or "") != "FINISHED":
            continue
        if m.get("home_score") is None or m.get("away_score") is None:
            continue
        if only_curated and not b._is_ticker_team(m):
            continue
        # the national team (TICKER_TEAMS, NT_SCOPE) gets cards like the
        # curated clubs - user ask 2026-09-27 «فعل كروت نتايج المنتخب»
        if hours is not None:
            try:
                ko = datetime.datetime.fromisoformat(
                    f"{m['kickoff']}T{m.get('koff_time') or '00:00'}:00").replace(tzinfo=CAIRO)
            except Exception:
                continue
            if (now - ko).total_seconds() > hours * 3600:
                continue
        out.append(m)
    out.sort(key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or ""), reverse=True)
    return out

def scorers_for(m, ge_idx):
    """[(side, 'player  min'), ...] from goal_events, via build_site's matcher
    (handles the reversed home/away disagreement between sources)."""
    goals = b.match_goals(ge_idx, m) or []
    return group_goals(goals)


def group_goals(goals):
    """One row per SCORER, his minutes side by side («برادلي باركولا 24' 37' 66'»),
    the way a TV graphic lists a hat-trick (2026-10-15: LASK 3-6 Liverpool
    showed four of nine goals and the fourth was cut by the panel edge). Order
    = first goal of each scorer; a tag rides with its minute."""
    order, by = [], {}
    for g in goals:
        player = " ".join((g.get("player") or "").split())     # the feed doubles spaces at times
        key = (g["side"], player)
        if key not in by:
            by[key] = []
            order.append(key)
        mn = f"{g['minute']}'" if g.get("minute") else ""      # ASCII ' — Almarai has no U+2032 prime
        tag = f"({g['tag']})" if g.get("tag") else ""
        by[key].append(" ".join(x for x in (mn, tag) if x))
    rows = []
    for side, player in order:
        mins = " ".join(x for x in by[(side, player)] if x)
        rows.append((side, f"{player} {mins}".strip()))
    return rows


# crest size, scorer font size, scorer line height - tried in this order until
# every row of the busier side fits above the panel's bottom edge
LAYOUTS = ((170, 27, 36), (140, 25, 30), (140, 23, 27), (120, 22, 26))
MORE = "+{n}"                      # the overflow line when even the tightest layout cannot hold them all


def layout_for(rows, panel_top=118 + 36, panel_bottom=630 - 96):
    """(crest_sz, font_size, line_h, y0, max_rows) for these scorer rows:
    the first layout whose busiest side fits; max_rows is how many rows a side
    may draw (an overflow line counts as one of them)."""
    n = max([sum(1 for r in rows if r[0] == side) for side in ("h", "a")] or [0])
    for crest_sz, fs, lh in LAYOUTS:
        y0 = panel_top + crest_sz + 18 + 52 + 14
        room = (panel_bottom - 12 - y0) // lh
        if n <= room:
            return crest_sz, fs, lh, y0, n
    crest_sz, fs, lh = LAYOUTS[-1]
    y0 = panel_top + crest_sz + 18 + 52 + 14
    return crest_sz, fs, lh, y0, max(1, (panel_bottom - 12 - y0) // lh)

def ar_date(kick):
    try:
        d = datetime.date.fromisoformat(kick)
    except Exception:
        return kick or ""
    return f"{b._AR_DAYS[d.weekday()]} {d.day} {b._AR_MONTHS[d.month]}"

# ---------------------------------------------------------------- card
def render_card(m, ge_idx):
    im = Image.new("RGB", (W, H), BLUE)
    # vertical gradient: brand blue at the top → deep blue at the bottom
    grad = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / (H - 1)
        grad.putpixel((0, y), tuple(int(BLUE[i] * (1 - t) + BLUE_DARK[i] * t) for i in range(3)))
    im.paste(grad.resize((W, H)))
    d = ImageDraw.Draw(im)

    # soft white "pitch" panel
    panel = (48, 118, W - 48, H - 96)
    d.rounded_rectangle(panel, radius=28, fill=WHITE)

    # header: competition (right, RTL start) + date (left)
    comp = ar(b.comp_label(m.get("competition") or ""))
    f_h = font("Bold", 34)
    d.text((W - 60 - text_w(d, comp, f_h), 48), comp, font=f_h, fill=WHITE)
    date = ar(ar_date(m.get("kickoff")))
    d.text((60, 52), date, font=font("Regular", 30), fill=(225, 238, 247))

    # teams: HOME on the right (RTL), AWAY on the left
    home, away = b.ar_team(m.get("home")), b.ar_team(m.get("away"))
    rows = scorers_for(m, ge_idx)
    crest_sz, f_gs, lh, y0, max_rows = layout_for(rows, panel[1] + 36, panel[3])
    cx_home, cx_away = W - 48 - 260, 48 + 260
    top = panel[1] + 36
    for cx, name, url in ((cx_home, home, m.get("home_badge")), (cx_away, away, m.get("away_badge"))):
        cr = crest_image(url, crest_sz) or crest_placeholder(name, crest_sz)
        im.paste(cr, (int(cx - crest_sz / 2), top), cr)
        f_n = fit(d, ar(name), "Bold", 40, 380)
        draw_center(d, cx, top + crest_sz + 18, ar(name), f_n, INK)

    # score pill in the middle
    hs, aws = int(m["home_score"]), int(m["away_score"])
    f_s = font("ExtraBold", 132)
    # RTL card: HOME sits on the right, so its number must be on the right too
    score = f"{aws}  -  {hs}" if hs < 10 and aws < 10 else f"{aws} - {hs}"
    sw = text_w(d, score, f_s)
    pill = (W / 2 - sw / 2 - 34, top + 14, W / 2 + sw / 2 + 34, top + 14 + 168)
    d.rounded_rectangle(pill, radius=40, fill=(238, 245, 250))
    d.text((W / 2 - sw / 2, top + 14 + 8), score, font=f_s, fill=INK)
    ft = ar("انتهت المباراة")
    f_ft = font("Regular", 26)
    draw_center(d, W / 2, pill[3] + 10, ft, f_ft, MUTED)

    # scorers under each team: one row per scorer, the layout chosen above so
    # every row stays inside the panel; an overflow line only past the tightest
    f_g = font("Regular", f_gs)
    for side, cx in (("h", cx_home), ("a", cx_away)):
        y = y0
        mine = [r for r in rows if r[0] == side]
        if len(mine) > max_rows:
            extra = len(mine) - (max_rows - 1)
            mine = mine[:max_rows - 1] + [(side, MORE.format(n=extra))]
        for s, txt in mine:
            line = ar(txt)
            dot = y + lh // 2 - 6
            d.ellipse((cx + 186, dot, cx + 198, dot + 12), fill=RED)  # goal dot on the right edge
            d.text((cx + 176 - text_w(d, line, f_g), y), line, font=f_g, fill=INK)
            y += lh

    # footer brand
    f_b = font("ExtraBold", 40)
    brand = ar("الجون")
    bw = text_w(d, brand, f_b)
    bx = W - 60 - bw
    d.text((bx, H - 74), brand, font=f_b, fill=WHITE)
    d.ellipse((bx - 56, H - 70, bx - 16, H - 30), fill=WHITE)      # brand disc (favicon v3)
    d.text((60, H - 66), "elgoon.com", font=font("Bold", 30), fill=(225, 238, 247))
    return im

def whistle_event(m, ge_idx):
    """The publish-path result card in the LIVE family's design (2026-10-18:
    Nottingham x Arsenal's result went out on the old light card while the
    Worker's full-time card - the same match state - looks different; the
    user asked why). Builds goal_card.render_whistle's event for kind "ft":
    scorers from goal_events via build_site's matcher, the competition id the
    card's label map expects (looked up by the Arabic label, so football-data
    competitions resolve too), the crests from the match row."""
    import goal_card as GC
    goals = []
    for g in (b.match_goals(ge_idx, m) or []):
        goals.append({"s": g.get("side") or "h", "p": g.get("player") or "", "m": g.get("minute") or "", "t": g.get("tag") or ""})
    label = b.comp_label(m.get("competition") or "")
    cid = next((k for k, v in GC.COMP_AR.items() if v == label), 0)
    return {"kind": "ft", "home": b.ar_team(m.get("home")), "away": b.ar_team(m.get("away")),
            "hs": m.get("home_score"), "as": m.get("away_score"), "comp": cid,
            "comp_label": label, "date": m.get("kickoff"), "feed": _feed_colors(m),
            "home_badge": m.get("home_badge"), "away_badge": m.get("away_badge"), "goals": goals,
            # a tie settled on penalties: the shoot-out's score (fetch_data), else None
            "hp": m.get("home_pens"), "ap": m.get("away_pens")}


def _feed_colors(m):
    """The two clubs' own colours from the 365scores game detail (for a club
    our KITS table lacks); {} offline or when the match cannot be resolved -
    the card then falls back to our table and the neutral slate."""
    try:
        import goal_card as GC
        import match_brief as MB
        gid = MB.resolve_s365_game(m)
        return GC.colors_for(GC._s365_game(gid)) if gid else {}
    except Exception:                                   # noqa: BLE001 - offline / feed shape
        return {}


def whistle_png(m, ge_idx):
    import goal_card as GC
    img = GC.render_whistle(whistle_event(m, ge_idx))
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def post_text(m, ge_idx=None):
    """The same text as the Worker's full-time post (liveposts.ftMessage /
    fb_post.whistle_caption): «🏁 انتهت المباراة», the scorers per side, the
    competition and the match page, the hashtags."""
    home, away = b.ar_team(m.get("home")), b.ar_team(m.get("away"))
    comp = b.comp_label(m.get("competition") or "")
    lines = [f"🏁 انتهت المباراة: {home} {m['home_score']} - {m['away_score']} {away}"]
    if ge_idx is not None:
        by = {"h": [], "a": []}
        for g in (b.match_goals(ge_idx, m) or []):
            if not g.get("player"):
                continue
            t = {"ج": " (ض.ج)", "عكسية": " (هدف عكسي)"}.get(g.get("tag") or "", "")
            by.setdefault(g.get("side") or "h", by["h"]).append(
                f"{g['player']} {g['minute']}'{t}" if g.get("minute") else f"{g['player']}{t}")
        if by["h"]: lines.append(f"{home}: " + "، ".join(by["h"]))
        if by["a"]: lines.append(f"{away}: " + "، ".join(by["a"]))
    lines.append(f"{comp} · تفاصيل المباراة والهدافون: {b.SITE_BASE}{b.match_url(m)}")
    from site_lib.text import hashtag
    tags = ["#الجون"] + [hashtag(t) for t in (home, away)] + [hashtag(comp)]
    lines.append(" ".join(tags))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- Facebook
GRAPH_PHOTOS = "https://graph.facebook.com/v23.0/me/photos"
STATE_KEEP_DAYS = 7
MAX_ATTEMPTS = 3
LIVE_JSON_URL = "https://elgoon.com/live.json"
STABLE_MIN = 25          # a score /live.json cannot confirm must sit unchanged this long before posting

def fetch_live():
    """Our own /live.json (365scores, detail-verified). {} on any failure."""
    try:
        req = urllib.request.Request(f"{LIVE_JSON_URL}?b={int(time.time())}",
                                     headers={"User-Agent": "yalla-score-fbcards/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            games = json.load(r).get("games") or []
    except Exception as e:  # noqa: BLE001
        print(f"  live.json unavailable ({e})")
        return {}
    out = {}
    for g in games:
        out[(b._gnorm(g.get("h")), b._gnorm(g.get("a")))] = g
    return out

def live_game_for(live, m):
    """The /live.json game for this match (either orientation), or None."""
    h, a = b._gnorm(b.ar_team(m.get("home"))), b._gnorm(b.ar_team(m.get("away")))
    return live.get((h, a)) or live.get((a, h))


def live_score_for(live, m):
    """(hs, as, live_flag) from /live.json for this match, or None when the
    pair is not there. Handles the reversed home/away disagreement."""
    h, a = b._gnorm(b.ar_team(m.get("home"))), b._gnorm(b.ar_team(m.get("away")))
    g = live.get((h, a))
    if g is not None:
        return g.get("hs"), g.get("as"), bool(g.get("live"))
    g = live.get((a, h))
    if g is not None:
        return g.get("as"), g.get("hs"), bool(g.get("live"))
    return None


def whistle_posted(live, m):
    """True when the Worker already posted this match's final whistle
    («🏁 انتهت المباراة», liveposts.js, 2026-10-17). The live game id is the
    365scores id, which only /live.json can map to our fixture, so the
    lookup goes through the same name pairing the score check uses. Then the
    result card - the same score and scorers, 30 minutes later - is a second
    post about the same whistle, and the page gets one."""
    g = live_game_for(live, m)
    if not g or not g.get("id"):
        return False
    try:
        return bool(store.get_post("ft", str(g["id"])))
    except Exception:  # noqa: BLE001 - the store falling over must not stop cards
        return False

def score_verified(m, live, now=None):
    """Only a confirmed final score may go on a card (user rule: never publish a
    possibly-wrong number). Confirmed = /live.json shows the same pair finished
    with the same score; or, when /live.json has no such pair, the same score
    has been seen for STABLE_MIN minutes across runs. Returns (ok, reason).

    The stability timer lives in the store (fb_seen), so it survives a run that
    loses a git push - which used to reset the clock and re-delay a card."""
    now = now or time.time()
    mid = str(m["match_id"])
    ours = f"{m['home_score']}-{m['away_score']}"
    ls = live_score_for(live, m)
    if ls is not None:
        hs, aws, is_live = ls
        if is_live:
            return False, f"365scores still live ({hs}-{aws})"
        if (hs, aws) != (m["home_score"], m["away_score"]):
            return False, f"score mismatch: ours {ours}, 365scores {hs}-{aws}"
        return True, "confirmed by 365scores"
    seen_score, seen_ts = store.seen_get(mid)
    if seen_score != ours:
        store.seen_set(mid, ours, now=now)
        return False, f"not in live.json; first seen {ours}, waiting {STABLE_MIN} min"
    if now - (seen_ts or 0) < STABLE_MIN * 60:
        return False, f"not in live.json; {ours} stable for {int((now - (seen_ts or 0)) / 60)} min"
    return True, f"stable {ours} for {STABLE_MIN}+ min"

def multipart(fields, files):
    """Minimal multipart/form-data encoder (stdlib only, like fb_post.py).
    files = {name: (filename, bytes, content_type)}."""
    boundary = "----yalla" + uuid.uuid4().hex
    out = io.BytesIO()
    for k, v in fields.items():
        out.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n'.encode())
        out.write(str(v).encode("utf-8") + b"\r\n")
    for k, (fn, data, ctype) in files.items():
        out.write((f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; '
                   f'filename="{fn}"\r\nContent-Type: {ctype}\r\n\r\n').encode())
        out.write(data + b"\r\n")
    out.write(f"--{boundary}--\r\n".encode())
    return out.getvalue(), f"multipart/form-data; boundary={boundary}"

def post_photo(token, png_bytes, caption):
    """Upload the card as a page photo with the post text as caption.
    Returns the Graph post/photo id, raises on failure."""
    import link_tag as _LT
    caption = _LT.tag_text(caption, "card")        # a result card's visits (link_tag.py, 2026-12-03)
    from site_lib.clubs import shown
    caption = shown(caption)
    body, ctype = multipart({"caption": caption, "access_token": token},
                            {"source": ("card.png", png_bytes, "image/png")})
    req = urllib.request.Request(GRAPH_PHOTOS, data=body,
                                 headers={"Content-Type": ctype, "Content-Length": str(len(body))})
    with urllib.request.urlopen(req, timeout=60) as r:
        resp = json.load(r)
    return resp.get("post_id") or resp.get("id")

def post_cards(picked, ge_idx, out_dir):
    """CI entry: render + publish every not-yet-posted card in `picked`.
    Never raises - a social error must not fail the publish workflow."""
    token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    print(f"fb cards: state backend {store.backend()}")
    posted = store.posted_ids("card")
    todo = [m for m in picked
            if str(m["match_id"]) not in posted
            and store.failed_count("card", m["match_id"]) < MAX_ATTEMPTS]
    if not todo:
        print("fb cards: nothing new to post")
        return
    if not token:
        # inert until the FB_PAGE_TOKEN secret exists; state untouched so the
        # first run WITH a token posts only what is still inside the window
        print(f"FB_PAGE_TOKEN not set - {len(todo)} card(s) would be posted, skipping")
        return
    os.makedirs(out_dir, exist_ok=True)
    live = fetch_live()
    for m in todo:
        mid = str(m["match_id"])
        # verify the score BEFORE claiming: a deferral is the common path here
        # (a card waits for 365scores to agree), and claiming first would mean
        # claim-then-release on almost every run
        ok, why = score_verified(m, live)
        if not ok:
            print(f"card {mid} deferred: {why}")
            continue
        if whistle_posted(live, m):
            print(f"card {mid} skipped: the Worker posted the final whistle for this match")
            continue
        # then claim, so only one run can render and publish this card even if
        # two of them verified the same score at the same moment
        if not store.claim("card", mid, title=f'{m.get("home")} - {m.get("away")}',
                           score=f'{m["home_score"]}-{m["away_score"]}'):
            print(f"card {mid}: already posted, or claimed by another run - skipping")
            continue
        print(f"card {mid}: {why}")
        try:
            # the live family's full-time card, not the old light result card
            png = whistle_png(m, ge_idx)
            with open(os.path.join(out_dir, f"{mid}.png"), "wb") as fh:
                fh.write(png)
            pid = post_photo(token, png, post_text(m, ge_idx))
            store.record_post("card", mid, pid,
                              title=f'{m.get("home")} - {m.get("away")}',
                              score=f'{m["home_score"]}-{m["away_score"]}')
            store.clear_failed("card", mid)
            store.seen_clear(mid)
            print(f"posted card {mid} {b.ar_team(m['home'])} {m['home_score']}-{m['away_score']} "
                  f"{b.ar_team(m['away'])} -> {pid}")
        except urllib.error.HTTPError as e:
            store.bump_failed("card", mid, f"HTTP {e.code}")
            store.release("card", mid)
            print(f"card {mid} FAILED: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:300]}")
        except Exception as e:  # noqa: BLE001
            store.bump_failed("card", mid, str(e)[:200])
            store.release("card", mid)
            print(f"card {mid} FAILED: {e}")
    store.fb_prune(STATE_KEEP_DAYS)

# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Facebook result cards from Elgoon data")
    ap.add_argument("--hours", type=float, default=36, help="finished within the last N hours (default 36)")
    ap.add_argument("--match", type=int, help="render this match_id only (any club/status)")
    ap.add_argument("--all-finished", action="store_true", help="ignore the time window")
    ap.add_argument("--out", default=os.path.join(HERE, "media", "cards"))
    ap.add_argument("--post", action="store_true",
                    help="publish new cards to the Facebook page (needs FB_PAGE_TOKEN; dedup in the D1 store)")
    args = ap.parse_args()

    matches = b.load("matches.json")
    ge_idx = b.goals_index()
    if args.match:
        picked = [m for m in matches if m.get("match_id") == args.match]
    elif args.all_finished:
        picked = finished_matches(matches, None)
    else:
        picked = finished_matches(matches, args.hours)
    if args.post:
        post_cards(picked, ge_idx, args.out)
        return 0
    if not picked:
        print("no matches to render")
        return 0
    os.makedirs(args.out, exist_ok=True)
    for m in picked:
        card = render_card(m, ge_idx)
        png = os.path.join(args.out, f"{m['match_id']}.png")
        card.save(png, "PNG", optimize=True)
        with open(os.path.join(args.out, f"{m['match_id']}.txt"), "w", encoding="utf-8") as f:
            f.write(post_text(m))
        print(f"{m['match_id']}  {b.ar_team(m['home'])} {m['home_score']}-{m['away_score']} "
              f"{b.ar_team(m['away'])}  -> {png}")
    print(f"{len(picked)} card(s) in {args.out}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
