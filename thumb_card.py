#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The small picture of a match piece in a NEWS LIST (design review
2026-12-31, item 17).

A list slot is 88x58 on a phone. The article's image for a match is the
matchup card - two crests, two names, the competition, our wordmark - and a
club's story is its identity card; shrunk into that slot both became a blue
smudge. The list now gets a picture drawn for its size:

  matchup-*            two big crests, and between them the kick-off hour (a
                       preview) or the score (a report). No names, no
                       competition, no wordmark - the headline beside it
                       says all three.
  <slug>-identity-card the club's crest filling the picture, on the club's
                       own colour (og_card.team_colours: by the page's slug,
                       never by a name; navy for a club outside that list).

THE ARTICLE'S OWN IMAGE DOES NOT CHANGE: the article page, og:image, the RSS
and the big «featured» slots keep the card (thumb_url(..., photo=True)).

640x400, not 4:3: the slots measure 1.5:1 (the list) to 1.8:1 (the shelf
card), so a 4:3 picture lost its top and bottom in every one of them. The
crests stay inside the middle 180px of the height, which every slot shows.

Drawn at BUILD time into dist/og/th/ (never into git), only when a list asks
for it, and only for the newest MAX_DRAWN match pieces: the deploy has a cap
of 20,000 files, and an old article is seen in the archive alone, where it
keeps the plain 640px copy. Nothing is invented: the hour and the score are
the match's own row (data/matches.json, fixtures.json, matches_archive.json);
a match the data does not hold keeps the plain copy too.

    python thumb_card.py --out-dir /tmp/th            # a local look: every picture a build would draw
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image, ImageDraw                        # noqa: E402

W, H = 640, 400
CY = 192                # a little above the middle: the shelf card shows the picture from 22% down
TOP, BOT = (31, 148, 211), (12, 66, 104)          # og_card / matchup_card
WHITE, INK = (255, 255, 255), (12, 66, 104)
MAX_DRAWN = 150         # the newest match pieces that get one (+ the identity cards, 15 today)
REL = "og/th"           # under dist/

_PLAN = None            # {file name: spec} - what COULD be drawn this build
_DONE = {}              # {file name: url path or None} - what was asked for


def _fc():
    import fb_cards as FC
    return FC


def _bg(colour=None):
    img = Image.new("RGB", (W, H), colour or TOP)
    d = ImageDraw.Draw(img)
    if colour is None:
        for y in range(H):
            t = y / (H - 1)
            d.line([(0, y), (W, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOT)))
    return img, d


def _num_c(d, cx, cy, s, f, fill=WHITE):
    bx = d.textbbox((0, 0), s, font=f)
    d.text((cx - (bx[0] + bx[2]) / 2, cy - (bx[1] + bx[3]) / 2), s, font=f, fill=fill)


def _save(img, out):
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    img.save(out, "JPEG", quality=84, optimize=True)
    return out


def matchup(crest_h, crest_a, out, score=None, time=None, home="", away=""):
    """Two crests and what stands between them. The HOME side on the right;
    each number of the score in its own place, never one «2-1» string.
    score = (home, away) or None; time = «21:00» or None (then the crests
    alone - never an invented hour)."""
    FC = _fc()
    img, d = _bg()
    r = 88
    for cx, url, name in ((W - 30 - r, crest_h, home), (30 + r, crest_a, away)):
        d.ellipse([cx - r, CY - r, cx + r, CY + r], fill=WHITE)
        im = FC.crest_image(url, int(r * 1.42)) if url else None
        if im is not None:
            img.paste(im, (cx - im.width // 2, CY - im.height // 2), im)
        elif name:
            f = FC.font("ExtraBold", r)
            ch = FC.ar(FC.initial(name))
            _num_c(d, cx, CY, ch, f, INK)
    mx = W // 2
    if score is not None:
        f = FC.font("ExtraBold", 112 if max(score) < 10 else 84)
        hs, as_ = str(score[0]), str(score[1])
        gap = 26
        _num_c(d, mx + gap + d.textlength(hs, font=f) / 2, CY, hs, f)             # home: right of the dash
        _num_c(d, mx - gap - d.textlength(as_, font=f) / 2, CY, as_, f)
        d.line([(mx - 13, CY), (mx + 13, CY)], fill=WHITE, width=9)
    elif time:
        _num_c(d, mx, CY, str(time), FC.font("ExtraBold", 72))
    return _save(img, out)


def identity(crest, slug, out, name=""):
    """A club's crest filling the picture, on the club's own colour. A white
    club stays white, with its own trim under the crest - never a rival's red."""
    import og_card as OG
    FC = _fc()
    band, trim, two = OG.team_colours(slug)
    img, d = _bg(band)
    if trim:
        if two:
            d.rectangle([0, H - 44, W, H - 30], fill=trim)
            d.rectangle([0, H - 16, W, H], fill=trim)
        else:
            d.rectangle([0, H - 16, W, H], fill=trim)
    r = 150
    light = OG._lum(band) > 0.6
    d.ellipse([W // 2 - r, CY - r, W // 2 + r, CY + r], fill=WHITE,
              outline=(206, 214, 224) if light else None, width=4)
    im = FC.crest_big(crest, int(r * 1.44), frac=0.96) if crest else None
    if im is not None:
        img.paste(im, (W // 2 - im.width // 2, CY - im.height // 2), im)
    elif name:
        _num_c(d, W // 2, CY, FC.ar(FC.initial(name)), FC.font("ExtraBold", r), INK)
    return _save(img, out)


# ------------------------------------------------------------------ the plan
def _kind(name):
    if name.startswith("matchup-"):
        return "m"
    if "-identity-card." in name:
        return "i"
    return ""


def wants(name):
    """True for a file name this module may have a picture for."""
    return bool(_kind(name or ""))


def _pool():
    """Every match row the data holds, by id: the day window first (the
    freshest state), then the season files, then the archive."""
    from site_lib.config import load
    pool = {}
    for m in load("matches.json") or []:
        pool.setdefault(str(m.get("match_id")), m)
    for fx in load("fixtures.json") or []:
        for r in fx.get("rounds") or []:
            for m in r.get("matches") or []:
                pool.setdefault(str(m.get("match_id")), m)
    try:
        for m in load("matches_archive.json") or []:
            pool.setdefault(str(m.get("match_id")), m)
    except Exception:                                       # noqa: BLE001 - no archive in this checkout
        pass
    return pool


def plan(articles=None, pool=None):
    """{file name: spec}: the newest MAX_DRAWN matchup images whose match the
    data holds, and every identity card whose club has a crest in the data."""
    from site_lib.clubs import TEAM_PAGES
    from site_lib.config import load
    from site_lib.names import _team_match
    articles = articles if articles is not None else (load("articles.json") or [])
    pool = pool if pool is not None else _pool()
    out, n = {}, 0
    for a in sorted(articles, key=lambda a: str(a.get("pub_ts") or a.get("pub_date") or ""), reverse=True):
        name = str(a.get("image_url") or "").split("?")[0].rsplit("/", 1)[-1]
        k = _kind(name)
        if not k or name in out:
            continue
        if k == "m":
            m = pool.get(str(a.get("match_id") or ""))
            if not m or n >= MAX_DRAWN:
                continue
            n += 1
            fin = (m.get("status") or "").upper() == "FINISHED" and m.get("home_score") is not None \
                and m.get("away_score") is not None
            # a preview keeps the hour even after the whistle: its headline is «موعد مباراة ...»
            score = (int(m["home_score"]), int(m["away_score"])) if fin and a.get("kind") != "preview" else None
            out[name] = {"k": "m", "h": m.get("home_badge"), "a": m.get("away_badge"), "score": score,
                         "time": None if score else (m.get("koff_time") or None),
                         "home": m.get("home") or "", "away": m.get("away") or ""}
        else:
            slug = name.split("-identity-card.")[0]
            tp = next((t for t in TEAM_PAGES if t["slug"] == slug), None)
            if not tp:
                continue
            crest = None
            for m in pool.values():
                if m.get("home") and _team_match(tp, m):
                    crest = next((m.get(s + "_badge") for s in ("home", "away")
                                  if any(t in (m.get(s) or "") for t, _ in tp["match_tokens"])), None)
                    if crest:
                        break
            if crest:
                out[name] = {"k": "i", "slug": slug, "crest": crest, "name": tp["name"]}
    return out


def _version(spec):
    import hashlib
    return hashlib.md5(repr(sorted(spec.items())).encode("utf-8")).hexdigest()[:6]


def draw(name, spec, out_dir):
    out = os.path.join(out_dir, os.path.splitext(name)[0] + ".jpg")
    if spec["k"] == "m":
        return matchup(spec["h"], spec["a"], out, score=spec["score"], time=spec["time"],
                       home=spec["home"], away=spec["away"])
    return identity(spec["crest"], spec["slug"], out, name=spec["name"])


def url_for(name, dist=None):
    """The list picture's path («/og/th/<name>.jpg?v=...») for one of our
    image file names, drawn on the first ask; None when there is none - the
    caller keeps the plain 640px copy. Never raises: a picture never breaks
    a build."""
    global _PLAN
    if not wants(name):
        return None
    try:
        if dist is None:
            from site_lib.config import DIST as dist
        key = (os.path.abspath(dist), name)
        if key in _DONE and (_DONE[key] is None or os.path.exists(os.path.join(dist, REL, os.path.splitext(name)[0] + ".jpg"))):
            return _DONE[key]
        if _PLAN is None:
            _PLAN = plan()
        spec = _PLAN.get(name)
        _DONE[key] = None
        if spec and draw(name, spec, os.path.join(dist, REL)):
            _DONE[key] = f"/{REL}/{os.path.splitext(name)[0]}.jpg?v={_version(spec)}"
        return _DONE[key]
    except Exception as ex:                                 # noqa: BLE001
        print(f"  ! list picture {name} not drawn: {ex}")
        return None


def main():
    import argparse
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    p = plan()
    names = list(p)[:a.limit] if a.limit else list(p)
    for name in names:
        draw(name, p[name], a.out_dir)
    print(f"{len(names)} picture(s) in {a.out_dir}  ({sum(1 for n in p if p[n]['k'] == 'm')} matchup, "
          f"{sum(1 for n in p if p[n]['k'] == 'i')} identity in the plan)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
