#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The official line-ups on a pitch - the photo of the «📋 التشكيل الرسمي»
Facebook post (user, 2026-10-17: «ينفع تحط صورة ملعب واللاعيبة اللى فى
التشكيلة متوزعين فيها؟»).

    python lineup_card.py --game 4742043 --out xi.jpg
    python lineup_card.py --fixture tests/fixtures/game_4742043_lineups.json --out xi.jpg

Everything on the card comes from 365scores' game/ detail: each starter
carries `yardFormation {fieldLine 0..100, fieldSide 0..100}` (the feed's own
pitch coordinates), a jersey number and a short name; the competitor carries
its colours. A 1080x1350 portrait: header (competition, date), the two
clubs' bars (crest, name, formation), a vertical pitch with the home side in
the top half (keeper at the top edge) and the away side in the bottom half
(keeper at the bottom), one disc per starter in the kit colour with the
number inside and the name beneath, the brand row at the foot.

The Worker (liveposts.js) knows the moment both XIs are announced; it holds
the "xi" lock and dispatches fb-post.yml with `xi=<game id>`, and
`fb_post.py --xi` renders this and posts it.

2026-10-20 (user: «نزل صورة ملعب عليه اللاعيبة وصورهم ... زى 365scores»):
each disc is the player's photo from the feed's athlete images
(imagecache.365scores.com, the same host our crests come from), ringed in
the kit colour with the number in a small badge; a player the feed has no
photo of (it answers its default silhouette) keeps the numbered disc. And
a side the feed lists WITHOUT field positions (Zamalek that day: eleven
names, no formation yet) no longer sends the post out as text: the eleven
are laid out from the announced formation (4-3-3 -> rows of 4, 3, 3 in the
feed's order) or, with no formation either, from their position groups
(defenders / midfielders / attackers), and the foot of the card says the
arrangement is approximate. None only when a side is short of eleven names.

2026-12-05 (user: «الصورة دي مش عجباني… عايز تصميم وشكل أحسن من كده», and of
three samples he picked «C الكشف»): the pitch is gone. The card is the team
sheet in the match poster's style - two halves, each in its own club's
colour, the home side on the right; under each club (crest, name, formation)
its eleven in one column, keeper first, line by line: photo, shirt number,
name. Twenty-two faces on one pitch left 20 px names nobody read on a phone;
here a name is 40 px. Both columns share one grid of eleven rows, so the
photos line up whatever the two formations are, and a thin rule marks where
one line of the team ends. A player the feed has no photo of is a disc in
the club colour with his number.
"""
import argparse
import datetime
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image, ImageDraw, ImageFilter          # noqa: E402

W, H = 1080, 1350
WHITE, SOFT = (255, 255, 255), (205, 222, 238)
INK = (16, 34, 74)                                      # the poster's navy: text on a light club colour
FOOT = (8, 18, 40)                                      # the foot band
NEUTRAL_DARK = (58, 70, 92)                             # a half for a side with no colour of its own left
PHOTO_BG = (224, 232, 242)                              # behind every cut-out photo, both sides alike
EDGE = 44                                               # nothing is drawn nearer the card's edge
HEAD_RULE = 352                                         # the rule under the two clubs
LIST = (366, 1240)                                      # the eleven rows: first row's top, last row's bottom
ROW = (LIST[1] - LIST[0]) / 11                          # one grid for both columns
FOOT_Y = 1250                                           # the foot band's top
R = 33                                                  # the photo disc radius
NAME_SIZE, NAME_MIN = 40, 24
CLOSE = 130                                             # two fills nearer than this read as one colour
HEADSHOT = ("https://imagecache.365scores.com/image/upload/"
            "f_png,w_120,h_120,c_limit,q_auto:eco,dpr_2,d_Athletes:default.png,r_max,c_thumb,g_face,z_0.65/"
            "v{v}/Athletes/{id}")
POS_ROWS = ((2, "DF"), (3, "MF"), (4, "FW"))            # the feed's position ids, keeper = 1


def _s365_game(gid):
    """The game/ detail from 365scores (the runner's network; blocked at the
    office - use --fixture there)."""
    import fetch_data as fd
    return fd._s365(f"game/?appTypeId=5&langId=27&timezoneName=Africa/Cairo&gameId={gid}").get("game") or {}


def _badge(c):
    import fetch_data as fd
    return fd._s365_badge(c) if c.get("id") else None


def formation_rows(formation, n_out):
    """'4-2-3-1' -> [4, 2, 3, 1] when it accounts for exactly the n_out
    outfield players, else None."""
    try:
        rows = [int(x) for x in str(formation or "").replace("–", "-").split("-") if x.strip()]
    except ValueError:
        return None
    return rows if rows and all(r > 0 for r in rows) and sum(rows) == n_out else None


def derive_positions(players, formation):
    """Field coordinates for starters the feed lists without any: the keeper
    on the goal line, the outfield rows from the announced formation (in
    the feed's order, which runs defence -> attack) or, without one, from
    the position groups. Mutates the players (x, y) and returns True when
    it could place all of them."""
    gks = [p for p in players if p.get("pos") == 1]
    outs = [p for p in players if p.get("pos") != 1]
    if len(gks) != 1:
        return False
    rows = formation_rows(formation, len(outs))
    if rows:
        groups, i = [], 0
        for r in rows:
            groups.append(outs[i:i + r]); i += r
    else:
        groups = [[p for p in outs if p.get("pos") == pid] for pid, _ in POS_ROWS]
        groups = [g for g in groups if g]
        if sum(len(g) for g in groups) != len(outs):
            return False
    gks[0]["x"], gks[0]["y"] = 50.0, 0.0
    n = len(groups)
    for i, g in enumerate(groups):
        y = 100.0 * (i + 1) / n
        for j, p in enumerate(g):
            p["x"], p["y"] = 100.0 * (j + 0.5) / len(g), y
    return True


def parse(game):
    """{"comp", "comp_id", "start", "home": side, "away": side} or None.
    side = {"name", "formation", "colour", "alt", "badge", "derived",
    "players": [{"name", "no", "x", "y", "athlete", "img_v", "pos"}]} with
    exactly eleven named starters; positions from the feed when it has
    them, derived from the formation / position groups otherwise
    ("derived": True). None when a side is short of eleven names or the
    eleven cannot be placed."""
    members = {}
    for m in game.get("members") or []:
        members[m.get("id")] = m
    out = {"comp": (game.get("competitionDisplayName") or "").split(",")[-1].strip(),
           "comp_id": game.get("competitionId") or 0, "start": game.get("startTime") or ""}
    for key, side in (("home", "homeCompetitor"), ("away", "awayCompetitor")):
        c = game.get(side) or {}
        lu = c.get("lineups") or {}
        # a PROBABLE eleven is not a line-up (2026-12-05: the feed shows its own
        # guess, isProbable, hours before the clubs announce - one was posted
        # as «التشكيل الرسمي» with a starter who began on the bench)
        if not isinstance(lu, dict) or lu.get("isProbable"):
            return None
        players, positioned = [], bool(lu.get("hasFieldPositions"))
        for mm in lu.get("members") or []:
            if mm.get("status") != 1:
                continue
            m = members.get(mm.get("id") or mm.get("playerId") or mm.get("athleteId")) or {}
            name = (m.get("shortName") or m.get("name") or "").replace("\t", " ").strip()
            if not name:
                return None
            p = {"name": name, "no": m.get("jerseyNumber"), "athlete": m.get("athleteId"),
                 "img_v": m.get("imageVersion"), "pos": (mm.get("position") or {}).get("id")}
            yf = mm.get("yardFormation") or {}
            if yf.get("fieldLine") is None or yf.get("fieldSide") is None:
                positioned = False
            else:
                p["x"], p["y"] = float(yf["fieldSide"]), float(yf["fieldLine"])
            players.append(p)
        if len(players) != 11:
            return None
        formation = lu.get("formation") or ""
        if not positioned and not derive_positions(players, formation):
            return None
        out[key] = {"name": (c.get("name") or "").strip(), "formation": formation,
                    "colour": c.get("color"), "alt": c.get("awayColor"), "badge": _badge(c),
                    "derived": not positioned, "players": players}
    return out


def parse_names(game):
    """Like parse() but without positions - eleven named starters per side,
    for the text fallback. None when either side is short."""
    members = {m.get("id"): m for m in game.get("members") or []}
    out = {"comp": (game.get("competitionDisplayName") or "").split(",")[-1].strip()}
    for key, side in (("home", "homeCompetitor"), ("away", "awayCompetitor")):
        c = game.get(side) or {}
        lu = c.get("lineups") or {}
        # a PROBABLE eleven is not a line-up (2026-12-05: the feed shows its own
        # guess, isProbable, hours before the clubs announce - one was posted
        # as «التشكيل الرسمي» with a starter who began on the bench)
        if not isinstance(lu, dict) or lu.get("isProbable"):
            return None
        names = []
        for mm in lu.get("members") or []:
            if mm.get("status") != 1:
                continue
            m = members.get(mm.get("id") or mm.get("playerId") or mm.get("athleteId")) or {}
            n = (m.get("name") or m.get("shortName") or "").replace("\t", " ").strip()
            if n:
                names.append({"name": n})
        if len(names) != 11:
            return None
        out[key] = {"name": (c.get("name") or "").strip(), "formation": lu.get("formation") or "", "players": names}
    return out


# ------------------------------------------------------------------ drawing
def _hex(h):
    h = (h or "").strip().lstrip("#")
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) if len(h) == 6 else None
    except ValueError:
        return None


def _lum(c):
    return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255


def kit_colour(side, comp_id=None):
    """The club's main colour as one value: our KITS table when the club is
    in it (matchup_card), else the feed's main colour; a grass green takes
    the feed's alternate (from the pitch card - the team sheet draws from
    half_fills, which also keeps the two sides apart)."""
    import matchup_card as MC
    kit = MC.KITS.get(side["name"])
    col = kit[1][0] if kit else (_hex(side.get("colour")) or (235, 235, 235))
    if abs(col[1] - 115) < 45 and col[0] < 90 and col[2] < 100:     # a green kit on green grass
        col = _hex(side.get("alt")) or (255, 255, 255)
    return col


# ------------------------------------------------------------ headshots
_HS = {}                                                # url -> bytes | None, per process


def fetch_bytes(url, timeout=10):
    """GET -> bytes (tests replace this)."""
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                                            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                                               "Referer": "https://www.365scores.com/"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def headshot_url(p):
    return HEADSHOT.format(v=p.get("img_v") or 1, id=p["athlete"]) if p.get("athlete") else None


def headshots(players, size, workers=8):
    """{athlete id: RGBA disc of `size`} for the players the feed has a real
    photo of. The feed answers its default silhouette for the others
    (d_Athletes:default.png) - that is fetched once under athlete 0 and any
    photo identical to it counts as missing. A network error on a photo
    just leaves that player on the numbered disc."""
    from concurrent.futures import ThreadPoolExecutor
    want = [(p["athlete"], headshot_url(p)) for p in players if headshot_url(p)]
    if not want:
        return {}
    default_url = HEADSHOT.format(v=1, id=0)

    def get(url):
        if url not in _HS:
            try:
                _HS[url] = fetch_bytes(url)
            except Exception:                           # noqa: BLE001
                _HS[url] = None
        return _HS[url]
    with ThreadPoolExecutor(max_workers=workers) as ex:
        default = get(default_url)
        got = list(ex.map(get, [u for _, u in want]))
    out = {}
    for (aid, _), raw in zip(want, got):
        if not raw or raw == default:
            continue
        try:
            im = Image.open(io.BytesIO(raw)).convert("RGBA")
        except Exception:                               # noqa: BLE001
            continue
        im = im.resize((size, size), Image.LANCZOS)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
        disc = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        disc.paste(im, (0, 0), mask)
        out[aid] = disc
    return out


# ------------------------------------------------------------ the team sheet
def _dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def _light(c):
    return _lum(c) > 0.6


def _shade(c, k):
    return tuple(max(0, min(255, round(v * k))) for v in c)


def _mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def own_colours(side, comp=None):
    """(every colour the club owns, main first; True when it is in OUR kit
    table): the kit's pattern colours, its trim, its alternate kit's. A club
    we lack takes the feed's own two colours - never an invented one."""
    import matchup_card as MC
    kit = MC.kit_for(side.get("name"), comp, (side.get("colour"), side.get("alt")))
    ours = bool(MC.KITS.get(side.get("name")) or MC._kit_by_comp(comp, side.get("name")))
    if ours:
        cols = list(kit[1]) + ([kit[3]] if len(kit) > 3 and kit[3] else []) + list(kit[2][1])
    else:                                               # the feed's two, and only those it really gives
        cols = [c for c in (_hex(side.get("colour")), _hex(side.get("alt"))) if c] or list(kit[1])
    out = []
    for c in cols:
        c = tuple(c)
        if c not in out:
            out.append(c)
    return out, ours


def half_fills(data):
    """(home fill, away fill): each side stands on its OWN main colour. When
    the two would read as one colour (two reds, two whites) ONE side moves to
    another colour of its own that is far from the other half - the away
    side, unless it is in our kit table and the home side is not (the table's
    first colour is the club's identity by hand). A side with no such colour
    takes the neutral dark: the halves always differ, and no club ever wears
    a colour that is not its own."""
    comp = data.get("comp")
    (hc, h_ours), (ac, a_ours) = own_colours(data["home"], comp), own_colours(data["away"], comp)
    hf, af = hc[0], ac[0]
    if _dist(hf, af) >= CLOSE:
        return hf, af

    def another(cols, other):
        far = [c for c in cols[1:] if _dist(c, other) >= CLOSE]
        return (next((c for c in far if not _light(c)), None) or (far[0] if far else None)
                or (NEUTRAL_DARK if _dist(NEUTRAL_DARK, other) >= CLOSE else PHOTO_BG))
    if a_ours and not h_ours:
        hf = another(hc, af)
    else:
        af = another(ac, hf)
    return hf, af


def ink_on(c):
    return INK if _light(c) else WHITE


def lines_of(side):
    """The eleven by line, keeper first: one list per line of the formation
    (the feed's fieldLine), each across the pitch."""
    ys = sorted({p["y"] for p in side["players"]})
    return [sorted([p for p in side["players"] if p["y"] == y], key=lambda p: p["x"]) for y in ys]


def column_x(key):
    """The geometry of one half, the same build on both: (half's left edge,
    disc centre x, number centre x, name's right edge, name's widest)."""
    x0 = W // 2 if key == "home" else 0                 # home on the right, as on every card
    xr = x0 + W // 2 - EDGE
    cx = xr - R
    no_x = cx - R - 18 - 26
    name_r = no_x - 26 - 14
    return x0, cx, no_x, name_r, name_r - (x0 + EDGE)


def layout(data):
    """{"home"/"away": [(disc centre x, row centre y, player, True when a new
    line of the team starts above him)]} - the keeper first. Both columns on
    the one grid of eleven rows."""
    out = {}
    for key in ("home", "away"):
        cx = column_x(key)[1]
        rows, i = [], 0
        for li, line in enumerate(lines_of(data[key])):
            for j, p in enumerate(line):
                rows.append((cx, LIST[0] + ROW * (i + 0.5), p, li > 0 and j == 0))
                i += 1
        out[key] = rows
    return out


_MEASURE = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def text_width(s, f):
    import fb_cards as FC
    return _MEASURE.textlength(FC.ar(s), font=f)


def fit_font(s, weight, size, max_w):
    """The largest font from `size` down that holds s in max_w: a name is
    shrunk, never clipped and never ended in dots."""
    import fb_cards as FC
    f = FC.font(weight, size)
    while text_width(s, f) > max_w and size > 12:
        size -= 1
        f = FC.font(weight, size)
    return f


def name_font(name, max_w):
    return fit_font(name, "ExtraBold", NAME_SIZE, max_w)


def club_lines(name, max_w):
    """(lines, font) for the club's name: one line down to 34 px, then two
    lines (the split that leaves the two nearest in width) before it goes
    any smaller."""
    import fb_cards as FC
    f = FC.font("ExtraBold", 46)
    while text_width(name, f) > max_w and f.size > 34:
        f = FC.font("ExtraBold", f.size - 1)
    words = name.split()
    if text_width(name, f) <= max_w or len(words) < 2:
        return [name], fit_font(name, "ExtraBold", f.size, max_w)
    cuts = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
    f2 = FC.font("ExtraBold", 38)
    two = min(cuts, key=lambda c: max(text_width(c[0], f2), text_width(c[1], f2)))
    wide = max(two, key=lambda x: text_width(x, f2))
    return list(two), fit_font(wide, "ExtraBold", 38, max_w)


def _shadow(img, box, radius=None, blur=8, alpha=100, dy=5):
    x0, y0, x1, y1 = [int(v) for v in box]
    pad = blur * 3
    ov = Image.new("RGBA", (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    shape = [pad, pad + dy, pad + x1 - x0, pad + dy + y1 - y0]
    if radius is None:
        od.ellipse(shape, fill=(0, 0, 0, alpha))
    else:
        od.rounded_rectangle(shape, radius, fill=(0, 0, 0, alpha))
    ov = ov.filter(ImageFilter.GaussianBlur(blur))
    img.paste(ov, (x0 - pad, y0 - pad), ov)


def render(data, out, photos_on=True):
    import fb_cards as FC
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)

    def text(x, cy, s, f, fill, anchor="m", digits=False):
        # one line centred on cy: Arabic by the font's own metrics (a column
        # of names shares its spacing), digits by their ink box
        s2 = FC.ar(s)
        w = d.textlength(s2, font=f)
        x0 = x - w / 2 if anchor == "m" else (x - w if anchor == "r" else x)
        if digits:
            bx = d.textbbox((0, 0), s2, font=f)
            y0 = cy - (bx[1] + bx[3]) / 2
        else:
            asc, desc = f.getmetrics()
            y0 = cy - (asc + desc) / 2
        d.text((x0, y0), s2, font=f, fill=fill)

    # the two halves, each in its own club's colour, a little darker downwards
    hf, af = half_fills(data)
    fill = {"home": hf, "away": af}
    for key in ("home", "away"):
        x0, col = column_x(key)[0], fill[key]
        k0, k1 = (1.0, 0.86) if _light(col) else (1.04, 0.74)
        for y in range(H):
            d.line([(x0, y), (x0 + W // 2, y)], fill=_shade(col, k0 + (k1 - k0) * y / (H - 1)))
    seam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(seam).rectangle([W // 2 - 20, 0, W // 2 + 20, H], fill=(0, 0, 0, 60))
    seam = seam.filter(ImageFilter.GaussianBlur(20))
    img.paste(seam, (0, 0), seam)

    # the head, on the seam: our wordmark on a white pill, the headline on
    # navy with a white edge (both read on any two club colours)
    _shadow(img, [W // 2 - 140, 42, W // 2 + 140, 122], radius=40, alpha=80)
    d.rounded_rectangle([W // 2 - 140, 42, W // 2 + 140, 122], 40, fill=WHITE, outline=(214, 222, 232), width=3)
    FC.wordmark_at(img, W // 2, 82, 54)
    tf = FC.font("ExtraBold", 40)
    tw = text_width("التشكيل الرسمي", tf)
    d.rounded_rectangle([W // 2 - tw / 2 - 34, 134, W // 2 + tw / 2 + 34, 204], 35, fill=INK, outline=WHITE, width=4)
    text(W // 2, 168, "التشكيل الرسمي", tf, WHITE)

    photos = {} if not photos_on else headshots(data["home"]["players"] + data["away"]["players"], 2 * (R - 4))
    rows = layout(data)
    fno = FC.font("ExtraBold", 30)
    for key in ("home", "away"):
        side, col = data[key], fill[key]
        ink = ink_on(col)
        soft = _mix(ink, col, 0.30)
        x0, cx, no_x, name_r, name_w = column_x(key)
        xr = x0 + W // 2 - EDGE
        # the club: crest, name, formation - the same build in both halves
        cr, cy0 = 50, 276
        _shadow(img, [xr - 2 * cr, cy0 - cr, xr, cy0 + cr], alpha=90)
        d.ellipse([xr - 2 * cr, cy0 - cr, xr, cy0 + cr], fill=WHITE, outline=(214, 222, 232), width=3)
        im = None
        try:
            im = FC.crest_image(side.get("badge"), int(2 * cr * 0.76)) if side.get("badge") else None
        except Exception:                               # noqa: BLE001 - offline, an odd file
            im = None
        if im is not None:
            img.paste(im, (xr - cr - im.width // 2, cy0 - im.height // 2), im)
        else:
            text(xr - cr, cy0, FC.initial(side["name"]), FC.font("ExtraBold", int(cr * 0.9)), INK)
        nx = xr - 2 * cr - 20
        lines, f = club_lines(side["name"], nx - (x0 + EDGE))
        ff = FC.font("ExtraBold", 30)
        if len(lines) == 1:
            text(nx, cy0 - 18, lines[0], f, ink, anchor="r")
            text(nx, cy0 + 34, side["formation"], ff, soft, anchor="r", digits=True)
        else:
            text(nx, cy0 - 40, lines[0], f, ink, anchor="r")
            text(nx, cy0 + 4, lines[1], f, ink, anchor="r")
            text(nx, cy0 + 48, side["formation"], ff, soft, anchor="r", digits=True)
        d.line([(x0 + EDGE, HEAD_RULE), (xr, HEAD_RULE)], fill=_mix(ink, col, 0.55), width=3)

        for cx, cy, p, new_line in rows[key]:
            cx, cy = int(cx), int(cy)
            if new_line:                                # where one line of the team ends
                yy = int(cy - ROW / 2)
                d.line([(x0 + EDGE, yy), (xr, yy)], fill=_mix(ink, col, 0.70), width=2)
            no = str(p["no"]) if p.get("no") not in (None, "") else ""
            ring = WHITE if not _light(col) else INK
            _shadow(img, [cx - R, cy - R, cx + R, cy + R], blur=5, alpha=100, dy=4)
            ph = photos.get(p.get("athlete"))
            if ph is not None:
                d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=PHOTO_BG)
                img.paste(ph, (cx - ph.width // 2, cy - ph.height // 2), ph)
                d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=ring, width=3)
            else:
                # no photo: the club colour with his number - never an empty disc
                d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=_shade(col, 0.82 if not _light(col) else 1.0),
                          outline=ring, width=3)
                if no:
                    text(cx, cy, no, FC.font("ExtraBold", 28), ink, digits=True)
            if no:
                text(no_x, cy, no, fno, soft, digits=True)
            text(name_r, cy - 2, p["name"], name_font(p["name"], name_w), ink, anchor="r")

    # the foot: a dark band, the facts
    d.rectangle([0, FOOT_Y, W, H], fill=FOOT)
    when = ""
    try:
        from zoneinfo import ZoneInfo
        import matchup_card as MC
        dt = datetime.datetime.fromisoformat(data["start"].replace("Z", "+00:00")).astimezone(ZoneInfo("Africa/Cairo"))
        when = MC.when_ar(dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M"))
    except Exception:                                   # noqa: BLE001
        when = ""
    fy = (FOOT_Y + H - EDGE + 10) // 2
    fe = FC.font("Bold", 26)
    text(EDGE, fy, "elgoon.com", fe, SOFT, anchor="l")
    sub_ = " · ".join(x for x in (data["comp"] or "", when) if x)
    text(W - EDGE, fy, sub_, fit_font(sub_, "Bold", 29, W - 2 * EDGE - d.textlength("elgoon.com", font=fe) - 40),
         WHITE, anchor="r")
    if out:
        img.save(out, quality=90, optimize=True)
    return img


def render_bytes(data, photos_on=True):
    img = render(data, None, photos_on)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90, optimize=True)
    return buf.getvalue()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", help="365scores game id")
    ap.add_argument("--fixture", help="a saved game/ detail JSON instead of the network")
    ap.add_argument("--out", default=os.path.join(HERE, "data", "briefs", "xi.jpg"))
    ap.add_argument("--no-photos", action="store_true", help="numbered discs only (offline)")
    a = ap.parse_args()
    if a.fixture:
        with open(a.fixture, encoding="utf-8") as fh:
            game = json.load(fh).get("game") or {}
    elif a.game:
        game = _s365_game(a.game)
    else:
        sys.exit("--game or --fixture")
    data = parse(game)
    if not data:
        sys.exit("no full XI on both sides yet")
    render(data, a.out, not a.no_photos)
    print(a.out, data["home"]["name"], data["home"]["formation"], "x", data["away"]["name"], data["away"]["formation"])


if __name__ == "__main__":
    main()
