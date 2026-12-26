# -*- coding: utf-8 -*-
"""The article's image as Facebook shows it best: 4:5 with the headline on it
(2026-12-26, designer review of 12-25, item 25).

An article post went out with the site's 16:9 image: on a phone's feed that is
a thin strip, and the headline is only in the text under «See more». This
makes ONE taller image for Facebook only - the site, og:image and RSS keep
the article's own image (style C, news_image.py) untouched:

    the article's image, whole, across the top   (never re-cropped: its
                                                  framing around the face is
                                                  news_image's work)
    the headline on our navy under it            (the article's own title,
                                                  word for word)
    the «الجون» wordmark and elgoon.com at the foot

Nothing is cut out and no club mark or colour is added. Behind the repo
variable FB_ART_45 (off until the user has read samples). A failure returns
None and the post goes out with the article's own image, as before.

    python fb_art_image.py <article id> <out.jpg>      # a sample, from data/articles.json
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image, ImageDraw          # noqa: E402

W, H = 1080, 1350
NAVY, NAVY_D = (12, 40, 74), (7, 24, 46)
BLUE = (31, 148, 211)
WHITE, SOFT = (255, 255, 255), (214, 226, 240)
PAD = 64
FOOT = 150                       # the brand row's room at the bottom
MAX_PHOTO_H = 760                # a tall source image never squeezes the headline out
MIN_SIZE = 44                    # a headline that needs smaller type than this is left to the old image


def on():
    return (os.environ.get("FB_ART_45") or "").strip().lower() in ("on", "1", "true", "yes")


def compose(img_bytes, title):
    """JPEG bytes of the 4:5 image, or None when it cannot be made well
    (unreadable image, no title, a headline too long for readable type)."""
    title = " ".join((title or "").split())
    if not img_bytes or not title:
        return None
    try:
        import fb_cards as FC
        import og_card as OG
        photo = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        ph = round(photo.height * W / photo.width)
        photo = photo.resize((W, ph), Image.LANCZOS)
        if ph > MAX_PHOTO_H:                               # a tall image: keep its upper-middle
            top = round((ph - MAX_PHOTO_H) * 0.3)
            photo = photo.crop((0, top, W, top + MAX_PHOTO_H))
            ph = MAX_PHOTO_H
        img = Image.new("RGB", (W, H), NAVY)
        d = ImageDraw.Draw(img)
        for y in range(ph, H):                             # the panel: navy, a shade darker to the foot
            t = (y - ph) / max(1, H - ph - 1)
            d.line([(0, y), (W, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(NAVY, NAVY_D)))
        img.paste(photo, (0, 0))
        d.rectangle([0, ph, W, ph + 10], fill=BLUE)
        room = H - FOOT - (ph + 10) - 2 * 36
        lines, f, sz = OG._lines(FC, d, title, "ExtraBold", 104, W - 2 * PAD, 4, room, min_size=MIN_SIZE)
        if lines[-1].endswith("…") and not title.endswith("…"):
            return None                                    # never a cut headline on the image
        gap = round(sz * 1.42)
        y = ph + 10 + 36 + (room - gap * len(lines)) / 2
        for i, ln in enumerate(lines):
            t = FC.ar(ln)
            d.text((W - PAD - d.textlength(t, font=f), y + i * gap), t, font=f, fill=WHITE)   # right-aligned, as Arabic reads
        d.line([(PAD, H - FOOT + 14), (W - PAD, H - FOOT + 14)], fill=(52, 82, 118), width=2)
        FC.wordmark_at(img, W - PAD, H - 66, 68, anchor="rm")
        d.text((PAD, H - 84), "elgoon.com", font=FC.font("Bold", 32), fill=SOFT)
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=90, optimize=True)
        return buf.getvalue()
    except Exception as ex:                                 # noqa: BLE001
        print(f"  4:5 article image not made ({ex}) - the article's own image instead")
        return None


def main():
    import json
    import fb_post as FP
    aid, out = sys.argv[1], sys.argv[2]
    arts = json.load(io.open(os.path.join(HERE, "data", "articles.json"), encoding="utf-8"))["results"][0]["items"]
    art = next(a for a in arts if str(a["article_id"]) == str(aid))
    data = compose(FP.image_bytes(art), art.get("title"))
    if not data:
        print("not made")
        return 1
    with open(out, "wb") as fo:
        fo.write(data)
    print(out, len(data) // 1024, "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
