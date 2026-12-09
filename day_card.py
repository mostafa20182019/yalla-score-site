#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A day's fixtures of ONE competition as a 1080x1350 Facebook photo (user ask
2026-10-12: «اعمل صورة لمواجهات غدا فى دورى الابطال»).

Everything on it comes from data/matches.json: the clubs (Arabic names from
AR_TEAM), their crests, kick-off times (Cairo), the round, and the TV channel
from COMP_TV. Same blue, brand and card primitives as h2h_card.py.

    python day_card.py                                   # tomorrow, Champions League
    python day_card.py --date 2026-10-13 --comp "UEFA Champions League" --out day.jpg
    python day_card.py --date 2026-10-17 --comp all --pick "الأهلي,برشلونة,ليفربول"   # across competitions (2026-10-17)

`--comp all` (user ask 2026-10-17 «صورة بنتائج أبرز مباريات اليوم»): the whole
day across competitions, the competition named under each score, no round
line; with --pick the rows keep the order of the picked clubs.
"""
import argparse
import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image, ImageDraw, ImageFilter          # noqa: E402

W, H = 1080, 1350
TOP, BOT = (16, 62, 108), (5, 20, 40)
# SOFT and DIM were tuned for the old navy cards; on the light blue the small
# lines drawn in them (the footer, a legend, a league under a score) were
# faint (designer review 2026-11-20). Near-white now - still a step under
# WHITE, so a heading keeps its rank.
WHITE, SOFT, DIM = (255, 255, 255), (236, 244, 251), (206, 221, 236)
GOLD = (246, 192, 60)
CARD_FILL = (255, 255, 255, 22)
MAX_ROWS = 9           # one card; a bigger day gets the first nine by kick-off


def day_matches(matches, date, comp):
    out = [m for m in matches if (m.get("kickoff") or "")[:10] == date
           and (comp == "all" or m.get("competition") == comp)]
    out.sort(key=lambda m: (m.get("koff_time") or "", m.get("home") or ""))
    return out


def pick_matches(ms, tokens, keep_order=False):
    """Only the matches involving one of the picked clubs (substring on the
    Arabic names the card prints; user ask 2026-10-15 «أهم المباريات»)."""
    from site_lib.names import ar_team
    toks = [t.strip() for t in tokens if t.strip()]
    def rank(m):
        h, a = ar_team(m.get("home") or ""), ar_team(m.get("away") or "")
        return next((i for i, t in enumerate(toks) if t in h or t in a), None)
    out = [(rank(m), m) for m in ms]
    out = [(r, m) for r, m in out if r is not None]
    if keep_order:                       # the picked order = the card's order (2026-10-17, --comp all)
        out.sort(key=lambda x: x[0])
    return [m for _, m in out]


RED = (225, 29, 72)        # the red of the board in the logo
LIGHT_TOP, LIGHT_BOT = (31, 148, 211), (13, 78, 132)   # the reels' blue (theme="light")
_MARK = {}


def _mark(size):
    """The board-and-arrow of the logo, size px (None when the file is gone)."""
    if size not in _MARK:
        try:
            _MARK[size] = Image.open(os.path.join(HERE, "assets-src", "mark-512.png")).convert("RGBA").resize(
                (size, size), Image.LANCZOS)
        except OSError:
            _MARK[size] = None
    return _MARK[size]


def day_hero(rows):
    """THE match of the card - the row framed in the logo's red, first on the
    card (designer review 2026-11-19: «السهم على المباراة = اختيار الجون»): a
    match between TWO curated sides (ليفربول × مانشستر يونايتد beats برشلونة
    × فياريال), then one curated side, then Egypt's own team at any age, then
    an Arab national team; on a results card with none of them, the widest
    margin. The first of equals wins - the caller's order is a ranking."""
    from site_lib.clubs import CURATED_PAGES
    from site_lib.competitions import is_arab_nation_match
    from site_lib.names import _team_match
    rows = list(rows)

    def sides(m):
        return sum(1 for k in ("home", "away")
                   if any(_team_match(tp, {"home": m.get(k), "away": "", "competition": m.get("competition")})
                          for tp in CURATED_PAGES))

    def egypt(m):
        return any(str(m.get(k) or "").split(" تحت")[0].strip() == "مصر" for k in ("home", "away"))

    best = max(rows, key=lambda m: (sides(m), egypt(m), is_arab_nation_match(m), -rows.index(m)), default=None)
    if best is not None and (sides(best) or egypt(best) or is_arab_nation_match(best)):
        return best
    fin = [m for m in rows if (m.get("status") or "").upper() == "FINISHED" and m.get("home_score") is not None]
    if not fin:
        return None
    return max(fin, key=lambda m: (abs(int(m["home_score"]) - int(m["away_score"])),
                                   int(m["home_score"]) + int(m["away_score"]), -rows.index(m)))


def day_groups(rows, hero=None):
    """[(competition, [matches])]: the hero's competition first and the hero
    first in it, the others in the order they first appear."""
    comps = []
    for m in rows:
        if m.get("competition") not in comps:
            comps.append(m.get("competition"))
    if hero is not None:
        comps.remove(hero.get("competition"))
        comps.insert(0, hero.get("competition"))
    out = []
    for c in comps:
        g = [m for m in rows if m.get("competition") == c]
        if hero is not None and hero in g:
            g.remove(hero)
            g.insert(0, hero)
        out.append((c, g))
    return out


def pens_note(m, home, away):
    """«الزمالك بالترجيح 4-3» for a finished match settled on penalties (the
    shoot-out's score from the match row), else ''. A cup tie that ended 1-1
    read on the results card as a draw with no winner (design review
    2026-11-26)."""
    hp, ap = m.get("home_pens"), m.get("away_pens")
    if (m.get("status") or "").upper() != "FINISHED" or not isinstance(hp, int) or not isinstance(ap, int) or hp == ap:
        return ""
    return f"{home if hp > ap else away} بالترجيح {max(hp, ap)}-{min(hp, ap)}"


def render(ms, date, comp, out, part=None, parts=1, title=None, theme="light"):
    """part/parts (2026-10-15, the Europa League's 18-match Thursdays): page
    `part` of `parts`, nine matches each, the subtitle says which."""
    import fb_cards as FC
    import matchup_card as MC
    from site_lib.names import ar_team, comp_label
    from site_lib.competitions import COMP_TV, COMP_LOGO
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(round(p + (q - p) * t)
                                            for p, q in zip(*((LIGHT_TOP, LIGHT_BOT) if theme == "light" else (TOP, BOT)))))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([W // 2 - 420, 60, W // 2 + 420, 700], fill=(31, 148, 211, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img.paste(glow, (0, 0), glow)

    def text_c(cx, y, s, f, fill=WHITE):
        s = FC.ar(s); d.text((cx - d.textlength(s, font=f) / 2, y), s, font=f, fill=fill)
    def text_r(xr, y, s, f, fill=WHITE):
        s = FC.ar(s); d.text((xr - d.textlength(s, font=f), y), s, font=f, fill=fill)
    def text_l(xl, y, s, f, fill=WHITE):
        d.text((xl, y), FC.ar(s), font=f, fill=fill)
    def rrect(box, r, fill, outline=None, width=2):
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).rounded_rectangle(box, r, fill=fill, outline=outline, width=width)
        img.paste(ov, (0, 0), ov)
    def fit(s, weight, size, max_w, min_size=18):
        f = FC.font(weight, size)
        while d.textlength(FC.ar(s), font=f) > max_w and size > min_size:
            size -= 2; f = FC.font(weight, size)
        return f
    def crest(cx, cy, r, name, url):
        im = None
        try:
            im = FC.crest_image(url, int(2 * r * 0.78)) if url else None
        except Exception:                               # noqa: BLE001
            im = None
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE)
        if im is not None:
            img.paste(im, (cx - im.width // 2, cy - im.height // 2), im)
        else:
            f = FC.font("ExtraBold", int(r * 0.9))
            s = FC.ar(FC.initial(name))
            d.text((cx - d.textlength(s, font=f) / 2, cy - r * 0.6), s, font=f, fill=(16, 62, 108))

    # ------------------------------------------------------------------
    # THE DAY ACROSS COMPETITIONS (the nightly results card and the morning
    # fixtures card), redrawn after the designer review of 2026-11-19:
    #   * one header: a red tag saying what the card is, a two-word title,
    #     the date ONCE (it was in the corner, in the title and under it);
    #   * the matches under their competition's name, said once per group,
    #     not under every score;
    #   * ONE match framed in the logo's red with the board beside its score;
    #   * a fixture's kick-off on a white pill like a score, its verified
    #     channel under it (the morning reader's question).
    # A single competition's card keeps the layout below.
    if comp == "all" and not part:
        from zoneinfo import ZoneInfo
        from site_lib.competitions import match_tv
        when = MC.when_ar(date, None)                       # «الثلاثاء 17 نوفمبر»
        wd, _, dm = when.partition(" ")
        try:
            delta = (datetime.date.fromisoformat(date) - datetime.datetime.now(ZoneInfo("Africa/Cairo")).date()).days
        except ValueError:
            delta = None
        rel = {0: "اليوم", 1: "الغد", -1: "أمس"}.get(delta)
        rows = list(ms[:MAX_ROWS])
        sts = [(m.get("status") or "").upper() for m in rows]
        done = any(x == "FINISHED" for x in sts)
        FC.wordmark_at(img, W - 40, 66, 64, anchor="rm")
        tag = "نتائج" if done else "مواعيد"
        ftag = FC.font("ExtraBold", 30)
        tw = d.textlength(FC.ar(tag), font=ftag)
        rrect([40, 40, 40 + tw + 44, 94], 27, RED + (255,))
        text_l(62, 47, tag, ftag, WHITE)
        big = ("نتائج " if done else "مباريات ") + (rel or wd)
        text_c(W // 2, 118, big, fit(big, "ExtraBold", 96, W - 80, 56))
        sub = (when if rel else dm) + ("" if done else " · بتوقيت القاهرة")
        text_c(W // 2, 238, sub, FC.font("Bold", 30), SOFT)

        # 2026-12-09 (user): no red frame / board on the RESULTS card - the
        # morning fixtures card keeps its match of the day
        hero = None if done else day_hero(rows)
        groups = day_groups(rows, hero)
        n, GAP, HEAD, Y0, YB = max(len(rows), 1), 8, 48, 296, 1262
        CH = min(140, (YB - Y0 - len(groups) * HEAD - GAP * n) // n)
        grouped = CH >= 76
        if not grouped:                 # too many competitions for nine rows: the name goes back under each score
            # rows in their given order (2026-12-09: by competition) - the hero
            # keeps its red frame where it stands instead of jumping to the top
            groups = [(None, rows)]
            CH = min(140, (YB - Y0 - GAP * n) // n)
        used = (len(groups) * HEAD if grouped else 0) + n * (CH + GAP)
        y = Y0 + max(0, (YB - Y0 - used) // 2)
        R = 44 if CH >= 120 else 36 if CH >= 90 else 30
        fn = FC.font("ExtraBold", 36 if CH >= 120 else 31 if CH >= 90 else 27)
        fs = FC.font("ExtraBold", 36 if CH >= 90 else 30)
        fc = FC.font("Bold", 18)
        for cname, gms in groups:
            if grouped:
                lb = comp_label(cname)
                lx = W - 40
                lurl = COMP_LOGO.get(cname)
                lim = None
                if lurl:
                    try:
                        lim = FC.crest_image(lurl, 30)
                    except Exception:                       # noqa: BLE001
                        lim = None
                if lim is not None:
                    d.ellipse([lx - 40, y + 4, lx, y + 44], fill=WHITE)
                    img.paste(lim, (lx - 20 - lim.width // 2, y + 24 - lim.height // 2), lim)
                    lx -= 52
                text_r(lx, y + 6, lb, FC.font("ExtraBold", 28), GOLD)
                y += HEAD
            for m in gms:
                is_hero = m is hero
                rrect([40, y, W - 40, y + CH], 18, (255, 255, 255, 40) if is_hero else CARD_FILL,
                      RED + (255,) if is_hero else None, 5 if is_hero else 1)
                cy = y + CH // 2
                h, a = ar_team(m.get("home")), ar_team(m.get("away"))
                crest(W - 40 - 16 - R, cy, R, h, m.get("home_badge"))
                crest(40 + 16 + R, cy, R, a, m.get("away_badge"))
                st = (m.get("status") or "").upper()
                fin = st == "FINISHED" and m.get("home_score") is not None
                live_now = st == "LIVE" and m.get("home_score") is not None
                under = "" if grouped else comp_label(m.get("competition"))
                if not (fin or live_now) and grouped:
                    under = str(m.get("channel") or match_tv(m) or "")
                under = pens_note(m, h, a) or under      # who went through, under the score
                py = cy - (10 if under or live_now else 0)
                # HOME sits on the right of the card, so its goals are the right-hand number
                t = f"{m.get('away_score')} - {m.get('home_score')}" if (fin or live_now) else (m.get("koff_time") or "--:--")
                rrect([W // 2 - 66, py - 23, W // 2 + 66, py + 23], 12,
                      (200, 16, 46, 235) if live_now else (255, 255, 255, 235))
                ink = WHITE if live_now else (16, 62, 108)
                bx = d.textbbox((0, 0), t, font=fs)
                d.text((W // 2 - (bx[0] + bx[2]) / 2, py - (bx[1] + bx[3]) / 2), t, font=fs, fill=ink)
                if live_now:
                    text_c(W // 2, py + 26, "مباشر", fc, (255, 120, 140))
                elif under:
                    text_c(W // 2, py + 27, under, fit(under, "Bold", 18, 300, 13), SOFT)
                side_w = W // 2 - 66 - (40 + 16 + 2 * R + 14) - 10
                away_w = side_w
                if is_hero:
                    mk = _mark(40)
                    if mk is not None:
                        img.paste(mk, (W // 2 - 66 - 12 - 40, py - 20), mk)
                        away_w = side_w - 56
                fh = fit(h, "ExtraBold", fn.size, side_w, 18)
                fa = fit(a, "ExtraBold", fn.size, away_w, 18)
                text_r(W - 40 - 16 - 2 * R - 14, cy - fh.size * 0.62, h, fh, WHITE)   # home RIGHT
                text_l(40 + 16 + 2 * R + 14, cy - fa.size * 0.62, a, fa, WHITE)       # away LEFT
                y += CH + GAP
        if len(ms) > MAX_ROWS:
            text_c(W // 2, YB + 2, f"و{len(ms) - MAX_ROWS} مباريات أخرى في الموقع", FC.font("Bold", 22), DIM)
        text_l(40, H - 46, "elgoon.com", FC.font("Bold", 24), SOFT)
        live_n = sum(1 for x in sts if x == "LIVE")
        still = {1: "ومباراة واحدة مستمرة", 2: "ومباراتان مستمرتان"}.get(live_n, f"و{live_n} مباريات مستمرة")
        foot = ("النتائج النهائية" if all(x == "FINISHED" for x in sts) else
                f"نتائج نهائية · {still}" if (done and live_n) else
                "المواعيد: الجدول الرسمي · قد تتغير")
        text_r(W - 40, H - 44, foot, FC.font("Regular", 22), DIM)
        img.save(out, quality=90, optimize=True)
        return {"n": len(ms), "rows": len(rows), "hero": (hero or {}).get("match_id"), "grouped": grouped,
                "groups": len(groups)}

    # brand + title
    FC.wordmark_at(img, W - 40, 62, 60, anchor="rm")     # the brand: the wordmark
    when = MC.when_ar(date, None)
    text_l(40, 46, when, FC.font("Bold", 26), SOFT)
    every = comp == "all"
    if every:
        # «اليوم» / «الغد» relative to the Cairo clock at render time (a card
        # drawn the evening before says الغد, 2026-10-18); other days by name
        from zoneinfo import ZoneInfo
        today = datetime.datetime.now(ZoneInfo("Africa/Cairo")).date()
        try:
            delta = (datetime.date.fromisoformat(date) - today).days
        except ValueError:
            delta = 0
        rel = {0: "اليوم", 1: "الغد", -1: "أمس"}.get(delta)
        label = f"مباريات {rel}" if rel else f"مباريات {MC.when_ar(date, None)}"
    else:
        label = comp_label(comp)
    sts = [(m.get("status") or "").upper() for m in ms]
    all_done = bool(ms) and all(x == "FINISHED" for x in sts)
    any_done = any(x == "FINISHED" for x in sts)
    if every and title == "أبرز مباريات":
        title = "أبرز " + label
    if title and (all_done or any_done) and "نتائج" not in title:
        title = ("نتائج أبرز " + label) if "أبرز" in title else ("نتائج " + label)
    title = title or (("نتائج " + label.split(" ", 1)[1] if every else f"نتائج {label}") if (all_done or any_done) else label if every else f"مباريات {label}")
    text_c(W // 2, 96, title, fit(title, "ExtraBold", 72, W - 80, 40))
    rnd = None if every else next((m.get("round") for m in ms if m.get("round")), None)
    sub = " · ".join(x for x in (when, f"الجولة {rnd}" if rnd else "",
                                  f"الجزء {part} من {parts}" if parts > 1 else "",
                                  "" if (all_done or any_done) else "التوقيت بتوقيت القاهرة") if x)
    text_c(W // 2, 192, sub, FC.font("Bold", 30), GOLD)

    # the rows
    rows = ms[(part - 1) * MAX_ROWS:part * MAX_ROWS] if part else ms[:MAX_ROWS]
    n = max(len(rows), 1)
    GAP = 8
    # a short day gets taller rows and bigger crests instead of a half-empty
    # card (2026-10-17: five Premier League results on a nine-row layout)
    CH = min(132, (936 - GAP * n) // n)
    y = 262
    R = 44 if CH >= 120 else 34
    fn = FC.font("ExtraBold", 34 if CH >= 120 else 30)
    ft = FC.font("ExtraBold", 28)
    for m in rows:
        rrect([40, y, W - 40, y + CH], 18, CARD_FILL, None, 1)
        cy = y + CH // 2
        h, a = ar_team(m.get("home")), ar_team(m.get("away"))
        crest(W - 40 - 16 - R, cy, R, h, m.get("home_badge"))
        crest(40 + 16 + R, cy, R, a, m.get("away_badge"))
        # time pill in the middle
        st = (m.get("status") or "").upper()
        done = st == "FINISHED" and m.get("home_score") is not None
        live_now = st == "LIVE" and m.get("home_score") is not None
        # a finished match shows its score: HOME sits on the right of the card,
        # so its goals are the right-hand number (RTL-safe, like fb_cards); a
        # match still in play shows its running score on a red pill with
        # «مباشر» under it (2026-10-17: a results card asked for while one
        # match was still on)
        t = f"{m.get('away_score')} - {m.get('home_score')}" if (done or live_now) else (m.get("koff_time") or "--:--")
        fp = FC.font("ExtraBold", 34) if (done or live_now) else ft
        fill = (255, 255, 255, 230) if done else (200, 16, 46, 235) if live_now else (0, 0, 0, 90)
        rrect([W // 2 - 62, cy - 22, W // 2 + 62, cy + 22], 12, fill)
        ink = (16, 62, 108) if done else WHITE if live_now else GOLD
        # centre the INK of the digits in the pill, not the font box: PIL draws
        # from the top of the ascender box, so a fixed offset left the score
        # sitting low (user, 2026-10-17: «ليه النتيجة مش في منتصف الجزء الأبيض»)
        bx = d.textbbox((0, 0), t, font=fp)
        d.text((W // 2 - (bx[0] + bx[2]) / 2, cy - (bx[1] + bx[3]) / 2), t, font=fp, fill=ink)
        _pn = pens_note(m, h, a)
        if live_now:
            text_c(W // 2, cy + 24, "مباشر", FC.font("Bold", 18), (255, 120, 140))
        elif _pn:                        # who went through on penalties, under the score
            text_c(W // 2, cy + 24, _pn, FC.font("Bold", 17), SOFT)
        elif every:                      # the competition under the score, the day spans several
            text_c(W // 2, cy + 24, comp_label(m.get("competition")), FC.font("Bold", 17), SOFT)
        side_w = W // 2 - 62 - (40 + 16 + 2 * R + 14) - 10
        away_w = side_w
        if every:
            # the competition's emblem beside the score (user, 2026-10-17:
            # «حط شعار البطولة جنب المباراة عشان يتعرف الماتش كان في بطولة إيه»):
            # a white disc left of the pill, the away name gives up that width
            LG = 24
            lurl = COMP_LOGO.get(m.get("competition"))
            lim = None
            if lurl:
                try:
                    lim = FC.crest_image(lurl, int(2 * LG * 0.84))
                except Exception:                       # noqa: BLE001
                    lim = None
            if lim is not None:
                lx = W // 2 - 62 - 12 - LG
                d.ellipse([lx - LG, cy - LG, lx + LG, cy + LG], fill=WHITE)
                img.paste(lim, (lx - lim.width // 2, cy - lim.height // 2), lim)
                away_w = side_w - (2 * LG + 16)
        fh = fit(h, "ExtraBold", fn.size, side_w, 18)
        fa = fit(a, "ExtraBold", fn.size, away_w, 18)
        text_r(W - 40 - 16 - 2 * R - 14, cy - fh.size * 0.62, h, fh, WHITE)   # home RIGHT
        text_l(40 + 16 + 2 * R + 14, cy - fa.size * 0.62, a, fa, WHITE)       # away LEFT
        y += CH + GAP
    if len(ms) > MAX_ROWS and not part:
        text_c(W // 2, y + 4, f"و{len(ms) - MAX_ROWS} مباريات أخرى في الموقع", FC.font("Bold", 24), DIM)

    # footer: the channel + the site
    fy = 262 + 9 * (96 + GAP) + 10
    tv = None if (all_done or any_done) else COMP_TV.get(comp)      # a results card has no «القنوات الناقلة» line
    if tv:
        rrect([40, fy, W - 40, fy + 60], 18, (246, 192, 60, 26), (246, 192, 60, 120), 2)
        text_c(W // 2, fy + 10, f"القنوات الناقلة: {tv}", FC.font("Bold", 30), WHITE)
    text_l(40, H - 46, "elgoon.com", FC.font("Bold", 24), SOFT)
    live_n = sum(1 for x in sts if x == "LIVE")
    still = {1: "ومباراة واحدة مستمرة", 2: "ومباراتان مستمرتان"}.get(live_n, f"و{live_n} مباريات مستمرة")
    foot = ("النتائج النهائية" if all_done else
            f"نتائج نهائية · {still}" if (any_done and live_n) else
            "المواعيد: الجدول الرسمي · قد تتغير")
    text_r(W - 40, H - 44, foot, FC.font("Regular", 22), DIM)
    img.save(out, quality=90, optimize=True)
    return {"n": len(ms), "rows": len(rows)}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="YYYY-MM-DD (default: tomorrow, Cairo)")
    ap.add_argument("--comp", default="UEFA Champions League", help="a competition name as matches.json spells it, or `all`")
    ap.add_argument("--out", default=os.path.join(HERE, "data", "briefs", "day.jpg"))
    ap.add_argument("--pick", help="comma-separated club names (Arabic, as the site writes them): only their matches, titled «أبرز مباريات …»")
    ap.add_argument("--part", type=int, help="page N of a day bigger than nine matches (default: every page, <out>-N.jpg)")
    args = ap.parse_args()
    import match_brief as MB
    from site_lib.config import load
    date = args.date
    if not date:
        from zoneinfo import ZoneInfo
        date = (datetime.datetime.now(ZoneInfo("Africa/Cairo")) + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    dd = MB.load_all()
    ms = day_matches(dd["matches"], date, args.comp)
    if not ms:
        sys.exit(f"no {args.comp} matches on {date} in matches.json")
    title = None
    if args.pick:
        ms = pick_matches(ms, args.pick.split(","), keep_order=args.comp == "all")
        if not ms:
            sys.exit("none of the picked clubs play that day")
        from site_lib.names import comp_label
        title = "أبرز مباريات" if args.comp == "all" else f"أبرز مباريات {comp_label(args.comp)}"   # all: render() appends اليوم/الغد
    parts = -(-len(ms) // MAX_ROWS)
    if parts == 1:
        print(args.out, render(ms, date, args.comp, args.out, title=title))
    elif args.part:
        print(args.out, render(ms, date, args.comp, args.out, args.part, parts, title))
    else:
        stem, ext = os.path.splitext(args.out)
        for k in range(1, parts + 1):
            out = f"{stem}-{k}{ext}"
            print(out, render(ms, date, args.comp, out, k, parts, title))
