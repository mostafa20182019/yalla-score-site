#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""«مواعيد مباريات <club> في <month>» as a card (2026-12-03, item 38 of the
rival-sites review). 1080x1350, the cards' family: the blue gradient, the
white crest discs, Almarai, the wordmark.

One row a match, in date order: the day number and the weekday on the RIGHT,
the opponent's crest and «أمام <opponent>» with the competition under it, the
Cairo time on the LEFT. Up to MAX_ROWS rows; the event never carries more.
Everything on the card is the event story_social.club_fixtures_month built
from the data files.

    python fixtures_card.py --club al-ahly --out x.jpg         # the current month, any day
"""
import argparse
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw          # noqa: E402

import og_card as OG                      # noqa: E402

W, H = 1080, 1350
MAX_ROWS = 8
X0, X1 = 56, W - 56


def render(ev):
    FC = OG._fc()
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(OG.TOP, OG.BOT)))
    rows = (ev.get("rows") or [])[:MAX_ROWS]
    # the club's crest, the two title lines
    OG._ring(img, d, W // 2, 118, 78, FC.crest_image(ev.get("badge"), 112) if ev.get("badge") else None)
    d = ImageDraw.Draw(img)
    OG._text_c(FC, d, W // 2, 214, "مواعيد مباريات", FC.font("Bold", 40), OG.SOFT)
    head = f"{ev['club']} في {ev['month_txt']}"
    OG._text_c(FC, d, W // 2, 264, head, OG._fit(FC, d, head, "ExtraBold", 62, X1 - X0, 34))
    top, bottom = 372, H - 130
    row_h = min(118, (bottom - top) // max(1, len(rows)))
    for i, r in enumerate(rows):
        y = top + i * row_h
        OG._rrect(img, [X0, y, X1, y + row_h - 12], 20, OG.PANEL, OG.PANEL_LINE)
        d = ImageDraw.Draw(img)
        cy = y + (row_h - 12) // 2
        # the day on the right: the number, the weekday under it
        fn = FC.font("ExtraBold", 46)
        d.text((X1 - 62 - d.textlength(str(r["day"]), font=fn) / 2, cy - 44), str(r["day"]), font=fn, fill=OG.WHITE)
        OG._text_c(FC, d, X1 - 62, cy + 10, r["weekday"], FC.font("Bold", 22), OG.SOFT)
        # the opponent
        cx = X1 - 170
        OG._ring(img, d, cx, cy, 36, FC.crest_image(r.get("badge"), 52) if r.get("badge") else None)
        d = ImageDraw.Draw(img)
        name = f"أمام {r['opponent']}"
        OG._text_r(FC, d, cx - 52, cy - 38, name, OG._fit(FC, d, name, "ExtraBold", 36, 470, 22))
        OG._text_r(FC, d, cx - 52, cy + 10, r["comp"], OG._fit(FC, d, r["comp"], "Bold", 23, 470, 16), OG.SOFT)
        # the time on the left
        if r.get("time"):
            d.text((X0 + 28, cy - 26), r["time"], font=FC.font("ExtraBold", 40), fill=OG.WHITE)
        else:
            d.text((X0 + 28, cy - 16), FC.ar("لم يُحدد"), font=FC.font("Bold", 24), fill=OG.SOFT)
    FC.wordmark_at(img, X1, H - 62, 70, anchor="rm")
    d = ImageDraw.Draw(img)
    d.text((X0, H - 96), FC.ar("المواعيد بتوقيت القاهرة"), font=FC.font("Bold", 26), fill=OG.SOFT)
    d.text((X0, H - 58), "elgoon.com", font=FC.font("Bold", 26), fill=OG.SOFT)
    return img


def render_bytes(ev):
    buf = io.BytesIO()
    render(ev).save(buf, "JPEG", quality=90, optimize=True)
    return buf.getvalue()


def main():
    import datetime
    import story_events as SE
    import story_social as SS
    ap = argparse.ArgumentParser()
    ap.add_argument("--club", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--date")
    a = ap.parse_args()
    d = SE.load_data()
    day = datetime.date.fromisoformat(a.date) if a.date else datetime.date.today()
    ev = SS.fixtures_month_event(a.club, d.get("matches"), d.get("fixtures"), day)
    if not ev:
        print("no event: fewer matches than the minimum this month")
        return 1
    with open(a.out, "wb") as f:
        f.write(render_bytes(ev))
    print(SE.render(ev) if hasattr(SE, "render") else ev.get("text"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
