#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Elgoon - the HEAD-TO-HEAD RACE reel (2026-12-08, the owner, on a TikTok
video he liked: «الفيديو ده ... شدنى الشغل اللى فيه يجذب، عايز نبقى نعمل
شبهه ريلز»; first sample: «الأهلي وبيراميدز»).

The idea, not the look: three boxes on top - wins of one side, draws, wins
of the other - and the meetings, oldest first, rise one by one as small
cards into the box of their result; the box's number ticks up, and the
side ahead wears gold and a crown (it moves when the lead changes). The end
holds the final count and who leads by how much. In our colours and type.

Same data and the same honesty as h2h_reel.py / the /h2h page: the
meetings we hold (site_lib/h2h.py), NEVER an all-time record - the reel
says «آخر N مواجهة» and since when. A result awarded by decision counts as
a result (its card says so); a shoot-out stays a draw.

15 s or less (user rule 2026-11-10) - EXCEPT the full record (--full):
2026-12-08 the owner asked for every meeting of the two, «مش مشكلة الفيديو
يزيد فى عدد الثوانى». The full list is hand-checked in data/h2h_full.json
(the feed keeps ~15 games); the reel then says «N مواجهة رسمية منذ <year>»,
never «كل», and names the club's old name where it played under one.

    python h2h_race_reel.py --pair al-ahly-pyramids --out race.mp4 --sheet race.png
    python h2h_race_reel.py --pair al-ahly-pyramids --full --out race-full.mp4
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
from PIL import ImageDraw                            # noqa: E402

import day_reel as DR                                # noqa: E402
import fb_cards as C                                 # noqa: E402
import fb_reel as R                                  # noqa: E402
import h2h_reel as HR                                # noqa: E402
import moment_reel as M                              # noqa: E402
from site_lib import h2h as H                        # noqa: E402

W, H_, FPS = M.W, M.H, M.FPS
GOLD = M.GOLD
MAX_SECS = 15.0
MAX_SECS_FULL = 30.0   # the full record (the owner, 2026-12-08)
GAP_FULL = 0.62        # one card every 0.62 s: 25 meetings in ~15 s of race

# the race: when the first card leaves, how far apart they leave, how long
# one takes to rise into its box
LEAD_IN = 0.7
TRAVEL = 2.2
HOLD = 0.6             # the last count stays a moment before the end
OUTRO = 3.2

# the three boxes (right = the pair's first side, as on the /h2h page)
BOX_TOP, BOX_BOT, BOX_W = 500, 810, 290
COLS = (0.80, 0.50, 0.20)
CARD_W, CARD_H = 300, 112
START_Y, END_Y = 1390, BOX_BOT + CARD_H / 2 + 18       # under the Reels caption band (R.SAFE_BOTTOM)


def outcome(g, pair, notes):
    """0 = the first side won, 1 = draw, 2 = the second side won - the same
    rule as H.tally (an awarded result counts, a shoot-out is a draw)."""
    w = H.winner(g)
    return 0 if w == pair["a"] else 2 if w == pair["b"] else 1


def plan(ctx):
    """The meetings oldest first with their leave / arrive times, and the
    gap between two cards so the race fits the 15 s."""
    games = list(reversed(ctx["all"]))
    n = len(games)
    cap = MAX_SECS_FULL if ctx.get("full") else MAX_SECS
    race = cap - 0.2 - LEAD_IN - TRAVEL - HOLD - OUTRO
    gap = min(GAP_FULL if ctx.get("full") else 0.75, race / max(1, n - 1))
    out = []
    for i, g in enumerate(games):
        t0 = LEAD_IN + i * gap
        out.append({"g": g, "col": outcome(g, ctx["pair"], ctx["notes"]), "t0": t0, "t1": t0 + TRAVEL})
    return out, gap


def counts_at(cards, t):
    c = [0, 0, 0]
    for k in cards:
        if t >= k["t1"]:
            c[k["col"]] += 1
    return c


def leader(c):
    if c[0] > c[2]:
        return 0
    if c[2] > c[0]:
        return 2
    return None


def glide(x):
    """Steady most of the way, slowing into the box: the cards read as a
    stream rising up the screen, not a jump."""
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 1.8


def crown(d, cx, top, w=64, fill=GOLD):
    """A small crown standing on y=top."""
    h = w * 0.62
    pts = [(cx - w / 2, top), (cx - w / 2, top - h * 0.55), (cx - w / 4, top - h * 0.25), (cx, top - h),
           (cx + w / 4, top - h * 0.25), (cx + w / 2, top - h * 0.55), (cx + w / 2, top)]
    d.polygon(pts, fill=fill)
    for x in (cx - w / 2, cx, cx + w / 2):
        y = top - (h if x == cx else h * 0.55)
        d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=fill)


def build(ctx):
    bg = R.background()
    a, b = ctx["a"], ctx["b"]
    cards, gap = plan(ctx)
    end_race = cards[-1]["t1"] + HOLD
    since = H.ar_month_year(cards[0]["g"]["date"])
    if ctx.get("full"):
        sub = f"{ctx['n']} مواجهة رسمية منذ {cards[0]['g']['date'][:4]}"
    else:
        sub = f"آخر {HR._meetings(ctx['n'])} منذ {since}"
    labels = (f"فوز {a}", "تعادل", f"فوز {b}")
    sides = (a, None, b)

    def head(im, sub, small=""):
        R.logo_at(im, W / 2, DR.HEAD_LOGO_Y, DR.HEAD_LOGO_H)
        d = ImageDraw.Draw(im)
        C.draw_center(d, W / 2, DR.TITLE_Y, C.ar(sub), C.fit(d, C.ar(sub), "ExtraBold", 50, W - 140, 28), C.WHITE)
        if small:
            s = C.ar(small)
            d.text((W / 2, DR.TITLE_Y + 84), s, font=C.fit(d, s, "Bold", 34, W - 200, 22), fill=(255, 255, 255, 200), anchor="mm")

    def boxes(im, t):
        c = counts_at(cards, t)
        lead = leader(c)
        lay = M.layer()
        d = ImageDraw.Draw(lay)
        for i, fx in enumerate(COLS):
            x = W * fx
            on = lead == i
            d.rounded_rectangle((x - BOX_W / 2, BOX_TOP, x + BOX_W / 2, BOX_BOT), 34,
                                fill=(255, 255, 255, 40 if on else 26), outline=GOLD if on else (255, 255, 255, 90), width=6 if on else 3)
            if sides[i]:
                R.crest_at(lay, ctx["badges"].get(sides[i]), sides[i], 112, x, BOX_TOP + 82)
            else:
                d.text((x, BOX_TOP + 82), "=", font=C.font("ExtraBold", 96), fill=(255, 255, 255, 230), anchor="mm")
            s = C.ar(labels[i])
            d.text((x, BOX_TOP + 168), s, font=C.fit(d, s, "Bold", 32, BOX_W - 30, 20), fill=(255, 255, 255, 215), anchor="mm")
            # the number jumps a little when a card lands
            last = max([k["t1"] for k in cards if k["col"] == i and k["t1"] <= t] or [-9])
            bump = max(0.0, 1 - (t - last) / 0.35)
            d.text((x, BOX_TOP + 240), str(c[i]), font=C.font("ExtraBold", int(104 * (1 + 0.28 * bump))),
                   fill=GOLD if on else C.WHITE, anchor="mm")
            if on:
                crown(d, x, BOX_TOP - 10)
        M.put(im, lay)

    def card(lay, k, cx, cy, alpha):
        g = k["g"]
        d = ImageDraw.Draw(lay)
        on = k["col"] != 1
        a8 = int(255 * alpha)
        d.rounded_rectangle((cx - CARD_W / 2, cy - CARD_H / 2, cx + CARD_W / 2, cy + CARD_H / 2), 26,
                            fill=(14, 22, 48, int(225 * alpha)), outline=(*GOLD, a8) if on else (255, 255, 255, int(150 * alpha)), width=4)
        cs = 58
        # home on the RIGHT with its goals on the right (score_pill rule)
        R.crest_at(lay, ctx["badges"].get(g["home"]), g["home"], cs, cx + CARD_W / 2 - 46, cy, alpha=a8)
        R.crest_at(lay, ctx["badges"].get(g["away"]), g["away"], cs, cx - CARD_W / 2 + 46, cy, alpha=a8)
        yr = C.ar(H.ar_month_year(g["date"]))
        d.text((cx, cy - 30), yr, font=C.fit(d, yr, "Bold", 26, CARD_W - 140, 16), fill=(*GOLD, a8), anchor="mm")
        f = C.font("ExtraBold", 50)
        d.text((cx + 34, cy + 16), str(g["hg"]), font=f, fill=(255, 255, 255, a8), anchor="mm")
        d.text((cx - 34, cy + 16), str(g["ag"]), font=f, fill=(255, 255, 255, a8), anchor="mm")
        d.text((cx, cy + 14), "-", font=C.font("ExtraBold", 40), fill=(*GOLD, a8), anchor="mm")
        note = (ctx["notes"].get(g["date"]) or {}).get("note") or g.get("note")
        if g.get("era"):
            note = " · ".join(x for x in (f"باسم {g['era']}", note) if x)
        if note:
            s = C.ar(note)
            d.text((cx, cy + CARD_H / 2 + 20), s, font=C.fit(d, s, "Bold", 24, CARD_W, 14), fill=(*GOLD, a8), anchor="mm")

    def race(t):
        im = bg.copy()
        head(im, f"{a} × {b}", sub)
        lay = M.layer()
        for k in cards:
            if not k["t0"] <= t < k["t1"]:
                continue
            p = glide((t - k["t0"]) / TRAVEL)
            cy = START_Y + (END_Y - START_Y) * p
            alpha = min(1.0, (t - k["t0"]) / 0.2) * (1.0 if p < 0.88 else max(0.0, (1 - p) / 0.12))
            card(lay, k, W * COLS[k["col"]], cy, alpha)
        M.put(im, lay)
        boxes(im, t)
        return im

    def outro(t):
        im = bg.copy()
        head(im, f"{a} × {b}", sub)
        e = M.ease(t, 0.0, M.FADE + 0.1)
        lay = M.layer()
        d = ImageDraw.Draw(lay)
        c = counts_at(cards, 99)
        lead = leader(c)
        for side, fx in ((a, COLS[0]), (b, COLS[2])):
            R.crest_at(lay, ctx["badges"].get(side), side, 230, W * fx, 700)
            nm = C.ar(side)
            d.text((W * fx, 860), nm, font=C.fit(d, nm, "ExtraBold", 54, W * 0.36, 28), fill=C.WHITE, anchor="mm")
        for i, fx in enumerate(COLS):
            on = lead == i
            d.text((W * fx, 1020), str(c[i]), font=C.font("ExtraBold", 150), fill=GOLD if on else C.WHITE, anchor="mm")
            s = C.ar(("فوز", "تعادل", "فوز")[i])
            d.text((W * fx, 1120), s, font=C.font("Bold", 36), fill=(255, 255, 255, 200), anchor="mm")
        if lead is None:
            msg = "الحصيلة متعادلة"
        else:
            diff = abs(c[0] - c[2])
            msg = f"{sides[lead]} متقدم بفارق {'فوز واحد' if diff == 1 else 'فوزين' if diff == 2 else f'{diff} انتصارات' if diff <= 10 else f'{diff} فوزًا'}"
        s = C.ar(msg)
        f = C.fit(d, s, "ExtraBold", 50, W - 260, 28)
        tw = d.textlength(s, font=f)
        d.rounded_rectangle((W / 2 - tw / 2 - 46, 1205, W / 2 + tw / 2 + 46, 1305), 50, fill=GOLD)
        d.text((W / 2, 1255), s, font=f, fill=DR.INK, anchor="mm")
        gl = C.ar(f"الأهداف: {a} {ctx['goals'][a]} · {b} {ctx['goals'][b]}")
        d.text((W / 2, 1380), gl, font=C.fit(d, gl, "Bold", 38, W - 200, 22), fill=(255, 255, 255, 210), anchor="mm")
        if ctx.get("era_note"):
            en = C.ar(ctx["era_note"])
            d.text((W / 2, 1430), en, font=C.fit(d, en, "Bold", 30, W - 180, 20), fill=(255, 255, 255, 170), anchor="mm")
        M.put(im, lay, e, dy=M.SLIDE * (1 - e))
        return im

    return [(race, end_race, False), (outro, OUTRO, False)]


def full_record(slug):
    """The hand-checked full list of a pair (data/h2h_full.json), or None."""
    import json
    path = os.path.join(HERE, "data", "h2h_full.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return (json.load(f).get("pairs") or {}).get(slug)


def context(pair, pool, full=False):
    ctx = HR.context(pair, pool)
    if not ctx:
        return None
    ctx["all"] = H.meetings(pair, H.load_history(pair), pool)       # newest first, every one we hold
    if full:
        rec = full_record(pair["slug"])
        if not rec:
            return None
        games = sorted(rec["games"], key=lambda g: g["date"], reverse=True)
        # the feed's newer meetings the hand list does not hold yet join it
        known = {g["date"] for g in games}
        games = sorted(games + [g for g in ctx["all"] if g["date"] not in known], key=lambda g: g["date"], reverse=True)
        t = H.tally(games, pair, {})
        ctx.update(all=games, n=len(games), wins=t["wins"], draws=t["draws"], goals=t["goals"],
                   full=True, era_note=rec.get("since_note") or "")
    return ctx


def render(ctx, out, sheet=None):
    scenes = build(ctx)
    secs = sum(s[1] for s in scenes)
    assert secs <= (MAX_SECS_FULL if ctx.get("full") else MAX_SECS), secs
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    ok = M.encode({"id": f"h2h-race-{ctx['pair']['slug']}"}, None, out, secs, frame_iter=DR.frames(scenes))
    if sheet:
        race, dur, _ = scenes[0]
        M.contact_sheet([race(0.0), race(dur * 0.35), race(dur * 0.7), race(dur - 0.05), scenes[1][0](OUTRO - 0.05)], sheet, cols=5)
    return ok, secs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", required=True, help="a site_lib.h2h pair slug, e.g. al-ahly-pyramids")
    ap.add_argument("--out", required=True)
    ap.add_argument("--sheet")
    ap.add_argument("--full", action="store_true", help="every meeting in data/h2h_full.json (may pass 15 s)")
    a = ap.parse_args()
    pair = next((p for p in H.all_pairs() if p["slug"] == a.pair), None)
    if not pair:
        print("no such pair:", a.pair)
        return 1
    ctx = context(pair, HR.load_pool(), full=a.full)
    if not ctx:
        print("no full record in data/h2h_full.json" if a.full else f"fewer than {HR.MIN_MEETINGS} meetings on record")
        return 1
    ok, secs = render(ctx, a.out, a.sheet)
    print(f"{a.out}: {secs:.1f} s, {ctx['n']} meetings, ok={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
