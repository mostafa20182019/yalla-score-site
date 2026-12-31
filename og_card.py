#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Link-preview images (og:image, 1200x630) for pages that had none of their
own and shared the site banner: the head-to-head pages and the league hubs.

Designed by the graphic-designer review of 2026-11-13 (samples approved by
the user the same day: «الشكل عاجبني»): the matchup card's canvas - our blue
top to bottom, white ring crests, the «الجون» wordmark right and elgoon.com
left on the bottom row. No red but the wordmark's own dart board, so nothing
reads as a club colour. Everything sits inside x 60..1140, so a 16:9 crop
(Google Discover) loses nothing.

Drawn at BUILD time into dist/og/ (never into git) from the same numbers the
page shows:

    h2h(a, b, n, since, wins_a, draws, wins_b, crest_a, crest_b, out)
    match(home, away, comp, day, crest_h, crest_a, out, score=, time=, pens=, note=)
    league(label, kind, rows, unit, season, stamp, out, head="المركز · الفريق")
    day(matches, day, out_dir, today=)          # «مباريات اليوم»: three fixtures
    upcoming(label, matches, today, out)        # a competition's next three
    team(name, slug, crest, row, label, out)    # a club page, in the club's colour
    challenge(out)                              # «تحدّى صاحبك»

Shaping, fonts, the wordmark and the crest cache are fb_cards' own (one
engine on Windows and on the Linux runner). A failure returns None and the
page keeps the banner - a preview image never breaks a build.

    python og_card.py            # two samples into data/briefs/ (needs local data)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image, ImageDraw, ImageFilter          # noqa: E402

W, H = 1200, 630
TOP, BOT = (31, 148, 211), (12, 66, 104)          # matchup_card.TOP / BOT
WHITE, SOFT = (255, 255, 255), (220, 236, 248)
INK = (12, 66, 104)
X0, X1 = 60, 1140                                 # the 16:9-safe band
PANEL, PANEL_LINE = (8, 44, 74, 150), (255, 255, 255, 46)


def _fc():
    import fb_cards as FC
    return FC


_GRAD = {}


def _canvas(pitch=True):
    if "g" not in _GRAD:                                # the same gradient under every card: painted once
        g = Image.new("RGB", (W, H))
        gd = ImageDraw.Draw(g)
        for y in range(H):
            t = y / (H - 1)
            gd.line([(0, y), (W, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOT)))
        _GRAD["g"] = g
    img = _GRAD["g"].copy()
    d = ImageDraw.Draw(img)
    if pitch:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.line([(W // 2, 0), (W // 2, H)], fill=(255, 255, 255, 30), width=3)
        od.ellipse([W // 2 - 215, H // 2 - 215, W // 2 + 215, H // 2 + 215],
                   outline=(255, 255, 255, 30), width=3)
        img.paste(ov, (0, 0), ov)
    return img, ImageDraw.Draw(img)


def _rrect(img, box, r, fill, outline=None, width=2):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle(box, r, fill=fill, outline=outline, width=width)
    img.paste(ov, (0, 0), ov)


def _fit(FC, d, s, weight, size, max_w, min_size=22):
    f = FC.font(weight, size)
    while d.textlength(FC.ar(s), font=f) > max_w and size > min_size:
        size -= 2
        f = FC.font(weight, size)
    return f


def _text_c(FC, d, cx, y, s, f, fill=WHITE):
    t = FC.ar(s)
    d.text((cx - d.textlength(t, font=f) / 2, y), t, font=f, fill=fill)


def _text_r(FC, d, xr, y, s, f, fill=WHITE):
    t = FC.ar(s)
    d.text((xr - d.textlength(t, font=f), y), t, font=f, fill=fill)


def _ring(img, d, cx, cy, r, im):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - r + 4, cy - r + 10, cx + r + 4, cy + r + 10], fill=(0, 0, 0, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    img.paste(sh, (0, 0), sh)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE)
    if im is not None:
        img.paste(im, (cx - im.width // 2, cy - im.height // 2), im)


def _brand_row(FC, img, d):
    """The bottom row. The wordmark is black letters: straight on the card's
    deep blue it was the least readable thing on it (design review
    2026-12-31, item 18). It now sits on a white pill, as on the match poster,
    and the address beside it went from 28 to 34."""
    h, px, py, cy = 52, 26, 11, H - 58
    w = round(1024 * h / 416)                           # wordmark-1024.png is 1024x416
    d.rounded_rectangle([X1 - w - 2 * px, cy - h // 2 - py, X1, cy + h // 2 + py], (h + 2 * py) // 2, fill=WHITE)
    FC.wordmark_at(img, X1 - px, cy, h, anchor="rm")
    d.text((X0, cy - 24), "elgoon.com", font=FC.font("Bold", 34), fill=WHITE)


def _save(img, out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out, quality=88, optimize=True, progressive=True)
    return out


def shared_ranks(values):
    """1, 2, 2, 2, 5 for 10, 9, 9, 9, 8: equal values share a rank, so the
    image never orders players the numbers do not order."""
    out = []
    for i, v in enumerate(values):
        out.append(out[-1] if i and v == values[i - 1] else i + 1)
    return out


def _games_ar(n):
    """«15 مباراة» / «6 مباريات» - the count as the page words it."""
    return f"{n} مباريات" if 3 <= n <= 10 else f"{n} مباراة"


def h2h(a, b, n, since, wins_a, draws, wins_b, crest_a, crest_b, out):
    """The head-to-head page's image: both crests, the title, the tally.
    Club A on the RIGHT (the page's order). No goals on it: awarded results
    and shoot-outs make a goals line need a footnote the image has no room for."""
    try:
        FC = _fc()
        img, d = _canvas()
        title = f"مواجهات {a} و{b}"
        _text_c(FC, d, W // 2, 44, title, _fit(FC, d, title, "ExtraBold", 68, 1000))
        _text_c(FC, d, W // 2, 132, f"آخر {_games_ar(n)} في كل البطولات · منذ {since}",
                FC.font("Bold", 30), SOFT)
        cy, r = 318, 92
        for cx, club, url in ((1010, a, crest_a), (190, b, crest_b)):
            _ring(img, d, cx, cy, r, FC.crest_image(url, 128) if url else None)
            _text_c(FC, d, cx, cy + r + 14, club, _fit(FC, d, club, "ExtraBold", 46, 250))
        _rrect(img, [330, 214, 870, 438], 28, PANEL, PANEL_LINE)
        d = ImageDraw.Draw(img)
        fnum = FC.font("ExtraBold", 120)
        for cx, k, label in ((780, wins_a, f"فوز {a}"), (600, draws, "تعادل"), (420, wins_b, f"فوز {b}")):
            s = str(k)
            d.text((cx - d.textlength(s, font=fnum) / 2, 226), s, font=fnum, fill=WHITE)
            # a long name («فوز طرابزون سبور») shrinks to stay inside its third
            _text_c(FC, d, cx, 372, label, _fit(FC, d, label, "Bold", 30, 156, 14), SOFT)
        d.line([(510, 250), (510, 402)], fill=(255, 255, 255, 70), width=2)
        d.line([(690, 250), (690, 402)], fill=(255, 255, 255, 70), width=2)
        _brand_row(FC, img, d)
        return _save(img, out)
    except Exception as ex:                                 # noqa: BLE001
        print(f"  ! og image {os.path.basename(out)} not drawn: {ex}")
        return None


def _lines(FC, d, text, weight, size, max_w, max_lines, max_h, min_size=36):
    """`text` broken into at most max_lines lines no wider than max_w, at the
    largest size from `size` down whose block is no taller than max_h. Still
    too long at min_size: cut at max_lines and ended with «…»."""
    words = (text or "").split()
    lines, f = [], FC.font(weight, min_size)
    for sz in range(size, min_size - 1, -4):
        f = FC.font(weight, sz)
        lines, cur = [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if not cur or d.textlength(FC.ar(t), font=f) <= max_w:
                cur = t
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        if len(lines) <= max_lines and len(lines) * round(sz * 1.42) <= max_h:
            return lines, f, sz
    lines = lines[:max_lines]
    lines[-1] = lines[-1].rstrip("،.؛: ") + "…"
    return lines, f, min_size


def title(text, out, kicker=""):
    """A page's own headline on the card's canvas (2026-12-26, the designer's
    review of 12-25, item 26): «تحدّى صاحبك», the «حصاد» index and an article
    whose image is a placeholder all previewed as the same site banner. Words
    only - no photo and no crest, so the preview never shows a person or a
    club the page is not about."""
    try:
        FC = _fc()
        img, d = _canvas(pitch=False)
        top = 60
        if kicker:
            _text_c(FC, d, W // 2, 54, kicker, _fit(FC, d, kicker, "Bold", 36, 900), SOFT)
            top = 120
        room = (H - 110) - top
        # three lines when the headline fits them at a readable size, else four
        lines, f, sz = _lines(FC, d, text.strip(), "ExtraBold", 84, X1 - X0, 3, room, min_size=60)
        if lines[-1].endswith("…") and not text.strip().endswith("…"):
            lines, f, sz = _lines(FC, d, text.strip(), "ExtraBold", 72, X1 - X0, 4, room)
        gap = round(sz * 1.42)
        y = top + (room - gap * len(lines)) / 2
        for i, ln in enumerate(lines):
            _text_c(FC, d, W // 2, y + i * gap, ln, f)
        _brand_row(FC, img, d)
        return _save(img, out)
    except Exception as ex:                                 # noqa: BLE001
        print(f"  ! og image {os.path.basename(out)} not drawn: {ex}")
        return None


def wrap(name, year, played, wins, draws, losses, gf, ga, crest, out):
    """A club's «حصاد» page: its crest, the year, and the four numbers the
    page opens with (site_lib/yearwrap.py - the same numbers, never others)."""
    try:
        FC = _fc()
        img, d = _canvas(pitch=False)
        head = f"حصاد {name} في {year}"
        cim = FC.crest_image(crest, 108) if crest else None
        xr = X1
        if cim is not None:                               # no crest = no empty ring
            _ring(img, d, 1040, 120, 78, cim)
            xr = 930
        _text_r(FC, d, xr, 62, head, _fit(FC, d, head, "ExtraBold", 72, xr - X0 - 20))
        _text_r(FC, d, xr, 156, f"{wins} فوز · {draws} تعادل · {losses} خسارة — في كل البطولات",
                FC.font("Bold", 30), SOFT)
        _rrect(img, [X0, 236, X1, 500], 28, PANEL, PANEL_LINE)
        d = ImageDraw.Draw(img)
        fnum = FC.font("ExtraBold", 124)
        cells = ((played, "مباراة"), (wins, "فوز"), (gf, "هدف له"), (ga, "هدف عليه"))
        cw = (X1 - X0) / len(cells)
        for i, (k, label) in enumerate(cells):
            cx = X1 - cw * (i + 0.5)                       # the first number on the right
            s = str(k)
            d.text((cx - d.textlength(s, font=fnum) / 2, 250), s, font=fnum, fill=WHITE)
            _text_c(FC, d, cx, 412, label, FC.font("Bold", 34), SOFT)
            if i:
                d.line([(cx + cw / 2, 276), (cx + cw / 2, 460)], fill=(255, 255, 255, 70), width=2)
        _brand_row(FC, img, d)
        return _save(img, out)
    except Exception as ex:                                 # noqa: BLE001
        print(f"  ! og image {os.path.basename(out)} not drawn: {ex}")
        return None


def text_version(*parts):
    """A short stamp of what the card says, for its address («?v=») - Facebook
    and WhatsApp keep a picture by its address."""
    import hashlib
    return hashlib.md5("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:8]


_MATCH_BASE = {}


def match_name(mid, state):
    """The file name carries the match's STATE, so a preview Facebook or
    WhatsApp cached before kick-off is asked for again after the whistle:
    m-<id>-pre-2100.jpg -> m-<id>-2-1.jpg (-p4-3 after a shoot-out)."""
    import re
    return f"m-{mid}-{re.sub(r'[^0-9a-z-]+', '', str(state).lower()) or 'pre'}.jpg"


def match(home, away, comp, day, crest_h, crest_a, out, score=None, time=None, pens=None, note=""):
    """A match page's image (2026-12-03, item 29 of the rival-sites review:
    2,037 of 2,285 match links were shared with the site's general banner,
    while FotMob and OneFootball draw the fixture). One layout in two states:
    the kick-off TIME before the match, the SCORE after it. The home side on
    the RIGHT (the page's order); each number of the score is drawn on its
    own, beside its own side - never one «2-1» string a bidi run could turn
    round. Everything that matters sits in the middle 630 px: WhatsApp shows
    a square cut of this image.
      score = (home goals, away goals) or None;  time = «21:00» or None;
      pens  = (home, away) of a shoot-out;       note = «مؤجلة» ..."""
    try:
        FC = _fc()
        cy, r = 296, 96
        sides = ((W // 2 + 215, home, crest_h), (W // 2 - 215, away, crest_a))
        # the canvas with its two empty rings is the same for every match:
        # drawn once a build (the blurred shadows are most of an image's cost)
        if "base" not in _MATCH_BASE:
            base, bd = _canvas()
            for cx, _c, _u in sides:
                _ring(base, bd, cx, cy, r, None)
            _MATCH_BASE["base"] = base
        img = _MATCH_BASE["base"].copy()
        d = ImageDraw.Draw(img)
        _text_c(FC, d, W // 2, 40, comp, _fit(FC, d, comp, "ExtraBold", 46, 600, 26))
        _text_c(FC, d, W // 2, 104, day, _fit(FC, d, day, "Bold", 30, 600, 20), SOFT)
        for cx, club, url in sides:
            im = FC.crest_image(url, 136) if url else None
            if im is not None:
                img.paste(im, (cx - im.width // 2, cy - im.height // 2), im)
            else:                                   # no crest: the club's letter, as the cards do
                fi = FC.font("ExtraBold", 96)
                ch = FC.ar(FC.initial(club))
                d.text((cx - d.textlength(ch, font=fi) / 2, cy - 78), ch, font=fi, fill=INK)
            _text_c(FC, d, cx, cy + r + 24, club, _fit(FC, d, club, "ExtraBold", 44, 300, 22))
        mx = W // 2
        if score is not None:
            fnum = FC.font("ExtraBold", 132)
            hs, as_ = str(score[0]), str(score[1])
            d.text((mx + 26, cy - 92), hs, font=fnum, fill=WHITE)                              # home: right of the dash
            d.text((mx - 26 - d.textlength(as_, font=fnum), cy - 92), as_, font=fnum, fill=WHITE)
            d.line([(mx - 12, cy + 2), (mx + 12, cy + 2)], fill=WHITE, width=8)
            sub = note or "انتهت"
            if pens:
                # «ركلات الترجيح» with its two numbers as separate runs, home on the right
                fp, word = FC.font("Bold", 28), FC.ar("ركلات الترجيح")
                ww = d.textlength(word, font=fp)
                d.text((mx - ww / 2, cy + 78), word, font=fp, fill=SOFT)
                d.text((mx + ww / 2 + 14, cy + 78), str(pens[0]), font=fp, fill=WHITE)
                d.text((mx - ww / 2 - 14 - d.textlength(str(pens[1]), font=fp), cy + 78), str(pens[1]), font=fp, fill=WHITE)
            else:
                _text_c(FC, d, mx, cy + 78, sub, FC.font("Bold", 28), SOFT)
        elif time:
            ft = FC.font("ExtraBold", 96)
            d.text((mx - d.textlength(time, font=ft) / 2, cy - 74), time, font=ft, fill=WHITE)
            _text_c(FC, d, mx, cy + 50, note or "بتوقيت القاهرة", FC.font("Bold", 26), SOFT)
        else:
            _text_c(FC, d, mx, cy - 40, note or "×", FC.font("ExtraBold", 64 if note else 110), WHITE)
        _brand_row(FC, img, d)
        return _save(img, out)
    except Exception as ex:                                 # noqa: BLE001
        print(f"  ! og image {os.path.basename(out)} not drawn: {ex}")
        return None


def table_stamp(table, date_txt):
    """The line under the season on a table's image (2026-12-03, item 41 of
    the rival-sites review): «بعد الجولة 13» when every club has played the
    same number of matches - a round is then whole - else «حتى <date>». A
    table's image used to say only «تحديث <date>», which a shared copy keeps
    long after it stopped being true; the round does not go stale."""
    played = {r.get("played") for r in table or []}
    if len(played) == 1 and (list(played)[0] or 0) > 0:
        return f"بعد الجولة {list(played)[0]}"
    return f"حتى {date_txt}"


def table_version(table):
    """A short state of the table for the image's address: the matches played
    and the points, summed - it changes whenever a result enters the table."""
    return f"{sum(int(r.get('played') or 0) for r in table or [])}-{sum(int(r.get('pts') or 0) for r in table or [])}"


def league(label, kind, rows, unit, season, stamp, out, head="المركز · الفريق"):
    """A league hub's image. kind = the page («جدول الترتيب» / «الهدافون»);
    rows = the first lines of the list that page leads with:
    [(position, crest url, name, value)], at most five."""
    try:
        FC = _fc()
        rows = list(rows)[:5]
        if not rows:
            return None
        img, d = _canvas(pitch=False)
        rx, dy = X1, 34
        pf = FC.font("Bold", 30)
        pw = d.textlength(FC.ar(kind), font=pf) + 48
        _rrect(img, [rx - pw, 118 + dy, rx, 174 + dy], 28, (255, 255, 255, 255))
        d = ImageDraw.Draw(img)
        _text_r(FC, d, rx - 24, 126 + dy, kind, pf, INK)
        _text_r(FC, d, rx, 200 + dy, label, _fit(FC, d, label, "ExtraBold", 92, 470, 40))
        # the season in TWO runs: python-bidi turns «موسم 2026-2027» into
        # «2027-2026» (the hyphen splits the number run), so the digits are
        # drawn as their own left-to-right run, left of the word
        fs = FC.font("Bold", 38)
        word = FC.ar("موسم")
        wx = rx - d.textlength(word, font=fs)
        d.text((wx, 322 + dy), word, font=fs, fill=SOFT)
        d.text((wx - 14 - d.textlength(str(season), font=fs), 322 + dy), str(season), font=fs, fill=SOFT)
        if stamp:
            _text_r(FC, d, rx, 378 + dy, stamp, FC.font("Regular", 30), SOFT)

        px0, px1, py0, rh = X0, 620, 62, 84
        _rrect(img, [px0, py0, px1, py0 + 44 + len(rows) * rh + 16], 26, PANEL, PANEL_LINE)
        d = ImageDraw.Draw(img)
        _text_r(FC, d, px1 - 28, py0 + 12, head, FC.font("Bold", 22), SOFT)
        d.text((px0 + 28, py0 + 12), FC.ar(unit), font=FC.font("Bold", 22), fill=SOFT)
        for i, (pos, crest, name, value) in enumerate(rows):
            y = py0 + 48 + i * rh
            if i:
                d.line([(px0 + 24, y), (px1 - 24, y)], fill=(255, 255, 255, 40), width=1)
            cy = y + rh // 2
            fp = FC.font("ExtraBold", 34)
            s = str(pos)
            d.text((px1 - 52 - d.textlength(s, font=fp) / 2, cy - 22), s, font=fp, fill=SOFT)
            d.ellipse([px1 - 148, cy - 31, px1 - 86, cy + 31], fill=WHITE)
            im = FC.crest_image(crest, 46) if crest else None
            if im is not None:
                img.paste(im, (px1 - 117 - im.width // 2, cy - im.height // 2), im)
            _text_r(FC, d, px1 - 166, cy - 24, name, _fit(FC, d, name, "ExtraBold", 36, 270))
            s = str(value)
            fv = FC.font("ExtraBold", 44)
            d.text((px0 + 58 - d.textlength(s, font=fv) / 2, cy - 28), s, font=fv, fill=WHITE)
        _brand_row(FC, img, d)
        return _save(img, out)
    except Exception as ex:                                 # noqa: BLE001
        print(f"  ! og image {os.path.basename(out)} not drawn: {ex}")
        return None


# ---------------------------------------------------------------------------
# 2026-12-31, the design review's items 16, 19 and 20: the day's matches, a
# league's next matches, a club's page and «تحدّى صاحبك» get a card of their
# own. One row primitive draws a fixture everywhere: the HOME side on the
# right, the kick-off (or each number of the score, in its own place) in the
# middle, the away side on the left.
# ---------------------------------------------------------------------------
_OFF = ("POSTPONED", "CANCELLED", "SUSPENDED")


def row_of(m, note=""):
    """A data row (matches.json / fixtures.json) as the card's row. A match
    that is over shows its score; one still to come shows its hour - and no
    hour at all when the data holds none."""
    from site_lib.names import ar_team
    st = (m.get("status") or "").upper()
    fin = st == "FINISHED" and m.get("home_score") is not None and m.get("away_score") is not None
    return {"home": ar_team(m.get("home") or ""), "away": ar_team(m.get("away") or ""),
            "crest_h": m.get("home_badge"), "crest_a": m.get("away_badge"),
            "score": (int(m["home_score"]), int(m["away_score"])) if fin else None,
            "time": (m.get("koff_time") or None) if not fin and st not in _OFF else None,
            "note": "مؤجلة" if st in _OFF else note}


def _disc(FC, img, d, cx, cy, r, url, name, edge=None):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE, outline=edge, width=3 if edge else 0)
    im = FC.crest_image(url, int(r * 1.46)) if url else None
    if im is not None:
        img.paste(im, (cx - im.width // 2, cy - im.height // 2), im)
    else:                                               # no crest: the club's letter, as the cards do
        f = FC.font("ExtraBold", int(r * 0.95))
        ch = FC.ar(FC.initial(name))
        bx = d.textbbox((0, 0), ch, font=f)
        d.text((cx - (bx[0] + bx[2]) / 2, cy - (bx[1] + bx[3]) / 2), ch, font=f, fill=INK)


def _num_c(d, cx, cy, s, f, fill=WHITE):
    """Digits centred on (cx, cy) by their own ink box (a font's line box
    sits them low)."""
    bx = d.textbbox((0, 0), s, font=f)
    d.text((cx - (bx[0] + bx[2]) / 2, cy - (bx[1] + bx[3]) / 2), s, font=f, fill=fill)


def _match_row(FC, img, d, cy, row, big=False):
    """One fixture across the card, centred on cy."""
    r, fn, ft, fs, half = (54, 52, 84, 30, 150) if big else (38, 40, 58, 24, 122)
    mx, pad = W // 2, 30
    hx, ax = X1 - pad - r, X0 + pad + r
    _disc(FC, img, d, hx, cy, r, row.get("crest_h"), row["home"])
    _disc(FC, img, d, ax, cy, r, row.get("crest_a"), row["away"])
    room = (hx - r - 20) - (mx + half)
    f = _fit(FC, d, row["home"], "ExtraBold", fn, room, 24)
    _text_r(FC, d, hx - r - 20, cy - f.size * 0.72, row["home"], f)
    f = _fit(FC, d, row["away"], "ExtraBold", fn, room, 24)
    d.text((ax + r + 20, cy - f.size * 0.72), FC.ar(row["away"]), font=f, fill=WHITE)
    note = row.get("note") or ""
    up = (fs * 0.62) if note else 0                     # the number moves up to leave the note its line
    fnum = FC.font("ExtraBold", ft)
    if row.get("score") is not None:
        gap = ft * 0.36
        hs, as_ = str(row["score"][0]), str(row["score"][1])
        _num_c(d, mx + gap + d.textlength(hs, font=fnum) / 2, cy - up, hs, fnum)            # home: right of the dash
        _num_c(d, mx - gap - d.textlength(as_, font=fnum) / 2, cy - up, as_, fnum)
        d.line([(mx - ft * 0.14, cy - up), (mx + ft * 0.14, cy - up)], fill=WHITE, width=max(5, ft // 11))
    elif row.get("time"):
        _num_c(d, mx, cy - up, str(row["time"]), fnum)
    elif note:                                          # no hour in the data: the note alone, never an invented hour
        up = -fs * 0.9
    if note:
        fno = _fit(FC, d, note, "Bold", fs if (row.get("score") is not None or row.get("time")) else int(fs * 1.25),
                   2 * half - 16, 16)
        y = cy + (ft * 0.36 if up >= 0 else -fno.size * 0.75)
        _text_c(FC, d, mx, y, note, fno, SOFT)


def fixture_list(head, sub, rows, out):
    """«مباريات اليوم» / «المباريات القادمة»: the title, one line under it and
    at most THREE fixtures. Nothing drawn for an empty list - the page keeps
    the banner."""
    try:
        FC = _fc()
        rows = list(rows)[:3]
        if not rows:
            return None
        img, d = _canvas(pitch=False)
        _text_c(FC, d, W // 2, 30, head, _fit(FC, d, head, "ExtraBold", 68, 900, 40))
        if sub:
            _text_c(FC, d, W // 2, 120, sub, _fit(FC, d, sub, "Bold", 32, 1000, 22), SOFT)
        rh = 112
        top = 184 + (3 - len(rows)) * rh // 2
        _rrect(img, [X0, top, X1, top + len(rows) * rh], 26, PANEL, PANEL_LINE)
        d = ImageDraw.Draw(img)
        for i, row in enumerate(rows):
            if i:
                d.line([(X0 + 26, top + i * rh), (X1 - 26, top + i * rh)], fill=(74, 118, 156), width=2)
            _match_row(FC, img, d, top + i * rh + rh // 2, row)
        _brand_row(FC, img, d)
        return _save(img, out)
    except Exception as ex:                                 # noqa: BLE001
        print(f"  ! og image {os.path.basename(out)} not drawn: {ex}")
        return None


def day_pick(matches, day, n=3):
    """(the day's first n matches, how many it has): our clubs first, then the
    competitions' order, then the hour - the order «تحدّى صاحبك» offers them
    in (site_lib/duel._rank). A match that is off is counted, never picked
    while another can be."""
    from site_lib import duel as DU
    day = str(day)[:10]
    todays = [m for m in (matches or []) if (m.get("kickoff") or "")[:10] == day and m.get("home") and m.get("away")]
    todays.sort(key=lambda m: ((m.get("status") or "").upper() in _OFF,) + tuple(DU._rank(m)))
    return todays[:n], len(todays)


def day_name(day):
    """The file's name carries the DATE: tomorrow's link is another address,
    so no reader is shown yesterday's matches from a cache."""
    return f"day-{str(day)[:10]}.jpg"


_DAY_DONE = {}


def day(matches, day_, out_dir, today=None):
    """The day's card (the home page and /day/<date>): (file name, version)
    or None on a day without matches. `version` goes in the address: it moves
    when a score or an hour on the card does. Drawn once a build: the home
    page and the day's own page ask for the same file."""
    key = (os.path.abspath(out_dir), str(day_)[:10], str(today)[:10])
    if key not in _DAY_DONE:
        _DAY_DONE[key] = _day(matches, day_, out_dir, today)
    return _DAY_DONE[key]


def _day(matches, day_, out_dir, today=None):
    from site_lib.dates import fmt_day
    from site_lib.names import comp_label
    import datetime
    day_ = str(day_)[:10]
    picked, n = day_pick(matches, day_)
    if not picked:
        return None
    rows = [row_of(m, comp_label(m.get("competition") or "")) for m in picked]
    head = "مباريات اليوم"
    try:
        gap = (datetime.date.fromisoformat(day_) - datetime.date.fromisoformat(str(today or day_)[:10])).days
        head = {0: "مباريات اليوم", 1: "مباريات الغد", -1: "مباريات الأمس"}.get(
            gap, "مباريات " + fmt_day(day_).split()[0])
    except ValueError:
        pass
    sub = fmt_day(day_) + (f" · {_games_ar(n)}" if n > len(rows) else "")
    name = day_name(day_)
    if not fixture_list(head, sub, rows, os.path.join(out_dir, name)):
        return None
    return name, text_version(head, sub, *[(r["home"], r["away"], r["score"], r["time"], r["note"]) for r in rows])


def next_pick(matches, today, n=3):
    """A competition's next matches, by the clock: the first n still to be
    played from `today` on. The ones of the FIRST such round when the data
    numbers its rounds, so the card is one round and can say which."""
    up = sorted((m for m in (matches or [])
                 if (m.get("status") or "").upper() in ("UPCOMING", "LIVE", "TIMED", "SCHEDULED")
                 and (m.get("kickoff") or "") >= str(today)[:10] and m.get("home") and m.get("away")),
                key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or "99:99"))
    if up and isinstance(up[0].get("round"), int):
        same = [m for m in up if m.get("round") == up[0]["round"]]
        return same[:n], up[0]["round"]
    return up[:n], None


def upcoming(label, matches, today, out):
    """/fixtures/<slug>: «المباريات القادمة» of one competition - three
    fixtures with their day and hour. (path, version) or None."""
    from site_lib.dates import day_month
    picked, rnd = next_pick(matches, today)
    if not picked:
        return None
    rows = [row_of(m, day_month(m.get("kickoff"), weekday=True)) for m in picked]
    sub = label + (f" · الجولة {rnd}" if rnd else "")
    if not fixture_list("المباريات القادمة", sub, rows, out):
        return None
    return out, text_version(sub, *[(r["home"], r["away"], r["time"], r["note"]) for r in rows])


# The club pages that get their own colour, by the page's SLUG - never by a
# name: Libya has an «الهلال» and an «النصر», Jeddah an «الأهلي». The value is
# the club's line in matchup_card.KITS. A page outside this list gets the
# card's own navy, never a guessed colour.
TEAM_KIT = {"al-ahly": "الأهلي", "zamalek": "الزمالك", "pyramids": "بيراميدز",
            "real-madrid": "ريال مدريد", "barcelona": "برشلونة", "man-united": "مانشستر يونايتد",
            "man-city": "مانشستر سيتي", "arsenal": "أرسنال", "liverpool": "ليفربول", "chelsea": "تشيلسي",
            "trabzonspor": "طرابزون سبور", "al-hilal-sudan": "الهلال السوداني",
            "al-hilal-saudi": "الهلال", "al-nassr": "النصر"}
NAVY_BAND = (9, 48, 80)


def team_colours(slug):
    """(band, trim or None, two lines?) for a club page's card."""
    import matchup_card as MC
    kit = MC.KITS.get(TEAM_KIT.get(slug) or "")
    if not kit:
        return NAVY_BAND, None, False
    cols = kit[1]
    trim = cols[1] if len(cols) > 1 else (kit[3] if len(kit) > 3 else None)
    return tuple(cols[0]), (tuple(trim) if trim else None), kit[0] == "bands"


def _lum(c):
    return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255


def team(name, slug, crest, row, label, out):
    """A club page's card: a band in the club's OWN colour with its crest and
    name, and under it one big line - its next match (the opponent, the day,
    the hour) or its last result. `row` = row_of(match, the day);
    `label` = «المباراة القادمة · الدوري المصري»."""
    try:
        FC = _fc()
        img, d = _canvas(pitch=False)
        band, trim, two = team_colours(slug)
        bh = 236
        d.rectangle([0, 0, W, bh], fill=band)
        light = _lum(band) > 0.6
        ink = (20, 32, 44) if light else WHITE
        if trim:
            if two:                                     # the two lines of the shirt
                d.rectangle([0, bh - 40, W, bh - 26], fill=trim)
                d.rectangle([0, bh - 14, W, bh], fill=trim)
            else:
                d.rectangle([0, bh - 14, W, bh], fill=trim)
        cy = (bh - (40 if trim and two else 14 if trim else 0)) // 2
        xr = X1
        if crest:
            r = 78
            d.ellipse([X1 - 2 * r, cy - r, X1, cy + r], fill=WHITE,
                      outline=(206, 214, 224) if light else None, width=3)
            cim = FC.crest_image(crest, 114)
            if cim is not None:
                img.paste(cim, (X1 - r - cim.width // 2, cy - cim.height // 2), cim)
            xr = X1 - 2 * r - 34
        f = _fit(FC, d, name, "ExtraBold", 96, xr - X0, 48)
        _text_r(FC, d, xr, cy - f.size * 0.74, name, f, ink)
        if row:
            _text_c(FC, d, W // 2, bh + 26, label, _fit(FC, d, label, "Bold", 32, 1000, 22), SOFT)
            _rrect(img, [X0, bh + 84, X1, bh + 84 + 190], 26, PANEL, PANEL_LINE)
            d = ImageDraw.Draw(img)
            _match_row(FC, img, d, bh + 84 + 95, row, big=True)
        _brand_row(FC, img, d)
        return _save(img, out)
    except Exception as ex:                                 # noqa: BLE001
        print(f"  ! og image {os.path.basename(out)} not drawn: {ex}")
        return None


def team_page(tp, up_next, last_res, out_dir):
    """The card of one club page (site_pages/clubs.py): its next match when
    the data holds one, else its last result. (file name, version) or None -
    the page then keeps the image it had. The crest is the club's own side of
    that match, found by the page's own tokens."""
    from site_lib.dates import day_month
    from site_lib.names import comp_label
    m, what = (up_next[0], "المباراة القادمة") if up_next else ((last_res[0], "آخر نتيجة") if last_res else (None, ""))
    if not m:
        return None
    crest = next((m.get(side + "_badge") for side in ("home", "away")
                  if any(t in (m.get(side) or "") for t, _ in tp.get("match_tokens") or [])), None)
    row = row_of(m, day_month(m.get("kickoff"), weekday=True))
    label = f"{what} · {comp_label(m.get('competition') or '')}"
    name = f"{tp['slug']}.jpg"
    if not team(tp["name"], tp["slug"], crest, row, label, os.path.join(out_dir, name)):
        return None
    return name, text_version(label, row["home"], row["away"], row["score"], row["time"], row["note"])


_SHADDA = "\u0651"


def _text_shadda(FC, img, d, cx, y, text, f, fill=WHITE):
    """A line with its SHADDAS. FC.ar() takes every mark off (the engine has
    no mark positioning, and a mark drawn as a letter pushes the word apart),
    so «تحدّى» came out «تحدى». The line is drawn without them and each shadda
    is then put over its own letter, measured from the drawn line."""
    marks, k = [], -1                                   # the index, among the letters, of each one that carries a shadda
    for ch in text:
        if ch == _SHADDA:
            if k >= 0:
                marks.append(k)
        elif not ("\u064b" <= ch <= "\u0652"):
            k += 1
    plain = "".join(ch for ch in text if not ("\u064b" <= ch <= "\u0652"))
    vis = FC.ar(plain)
    x0 = cx - d.textlength(vis, font=f) / 2
    d.text((x0, y), vis, font=f, fill=fill)
    if len(vis) != len(plain):                          # a ligature changed the count: no mark rather than a wrong one
        return
    size = f.size
    tile = Image.new("L", (size * 2, size * 2), 0)
    ImageDraw.Draw(tile).text((size, size), _SHADDA, font=f, fill=255)
    bb = tile.getbbox()
    if not bb:
        return
    mark = tile.crop(bb)
    for k in marks:
        i = len(vis) - 1 - k                            # right-to-left: the k-th letter is drawn i-th
        gx0 = x0 + d.textlength(vis[:i], font=f)
        gx1 = x0 + d.textlength(vis[:i + 1], font=f)
        lb = d.textbbox((gx0, y), vis[i], font=f)
        mx = (gx0 + gx1) / 2 - mark.width / 2
        my = lb[1] - mark.height - size * 0.05
        img.paste(Image.new("RGB", mark.size, fill), (int(round(mx)), int(round(my))), mark)


def challenge(out, sub="توقّع مباريات اليوم"):
    """/challenge: the name on one big line, the three calls under it - one of
    them made - and what to do. The home side's «1» on the RIGHT, as the home
    side is on every card."""
    try:
        FC = _fc()
        img, d = _canvas(pitch=False)
        _text_shadda(FC, img, d, W // 2, 56, "تحدّى صاحبك", FC.font("ExtraBold", 128))
        pw, ph, gap, py = 190, 132, 36, 268
        fnum = FC.font("ExtraBold", 84)
        for i, s in enumerate(("1", "X", "2")):
            cx = W // 2 + (1 - i) * (pw + gap)          # 1 right, X middle, 2 left
            box = [cx - pw // 2, py, cx + pw // 2, py + ph]
            if i == 0:                                  # the call that was made
                _rrect(img, box, 34, (255, 255, 255, 255))
            else:
                _rrect(img, box, 34, PANEL, (255, 255, 255, 120), 3)
            d = ImageDraw.Draw(img)
            _num_c(d, cx, py + ph // 2, s, fnum, INK if i == 0 else WHITE)
        _text_shadda(FC, img, d, W // 2, 436, sub, FC.font("Bold", 44), SOFT)
        _brand_row(FC, img, d)
        return _save(img, out)
    except Exception as ex:                                 # noqa: BLE001
        print(f"  ! og image {os.path.basename(out)} not drawn: {ex}")
        return None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    from site_lib import h2h as HH
    from site_lib.config import load
    from site_lib.names import ar_team
    out = os.path.join(HERE, "data", "briefs")
    st = next(s for s in load("standings.json") if s.get("competition") == "Egyptian Premier League")
    cu = {ar_team(r["team"]): r.get("crest") for r in st["table"]}
    p = HH.PAIRS[0]
    hist = HH.load_history(p)
    g = HH.meetings(p, hist, {})
    t = HH.tally(g, p, HH.notes_for(p, hist))
    print(h2h(p["a"], p["b"], len(g), HH.ar_month_year(g[-1]["date"]), t["wins"][p["a"]], t["draws"],
              t["wins"][p["b"]], cu.get(p["a"]), cu.get(p["b"]), os.path.join(out, "og-h2h.jpg")))
    print(league("الدوري المصري", "جدول الترتيب",
                 [(r["pos"], r.get("crest"), ar_team(r["team"]), r.get("pts")) for r in st["table"][:5]],
                 "نقطة", "2026-2027", "", os.path.join(out, "og-league.jpg")))
