#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""«مباريات اليوم» with a VOICE: one match a shot, each said aloud (user,
2026-12-25, after a reel of another page: «انا عايز معاه الصوت ... قال كل
ماتش»; then «أعرض كل المباريات المهمة (لحد 8) بالصوت، والريل يطول حسب
العدد» - up to 30 s, his exception to the 15 s rule for THIS reel only).

    opening   «مباريات اليوم» + the day + the competitions; the voice says
              «أهم مباريات اليوم» (plain words, after half a second)
    a shot    per match: the competition, the two crests on white tiles with
              the names under them, the kick-off, the ground and the channel;
              the voice says «الزمالك وطلائع الجيش، تمانية بالليل»
    outro     «تابع صفحة الجون»

Each shot lasts as long as its spoken line, so the voice sets the length:
a line is ~3.3 s, eight matches ~30 s. Our own look only - the brand
background and wordmark, never match or crowd footage.

The voice is Microsoft's free neural voice through edge-tts (ar-EG). The
service drops connections now and then: every line is retried, and a reel
whose voice could not be made is NOT published (a voiced reel with no voice
is the silent morning reel, which already exists).

THE morning reel since 2026-12-26 (user: «هنوقف ريل الصباح الساكت ... هنعتمد
على الريل الصوتى من بكرة»): reel_slots.py runs it in the 11:00 slot in place
of the silent day_reel.py --today; by hand too (fb-post.yml, daycard =
`voice`). Store claim: kind "reel" / "todayvoice:<date>" - once a day.

    python today_voice_reel.py --date 2026-12-26 --out r.mp4 --sheet r.png
    python today_voice_reel.py --publish
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding="utf-8")

from PIL import ImageDraw            # noqa: E402

import fb_cards as C                 # noqa: E402
import fb_reel as R                  # noqa: E402
import moment_reel as M              # noqa: E402
import day_reel as DR                # noqa: E402
import store                         # noqa: E402

W, H = M.W, M.H
MAX_MATCHES = 8                      # user 2026-12-25: «لحد 8»
MAX_SECS = 30.0                      # his exception for this reel
OUTRO = 1.8
GAP = 0.22                           # the breath after a line, on its shot
LEAD = 0.5                           # silence before the first word: a player swallows a reel's first instant
OPENING = "أهم مباريات اليوم"
VOICE = "ar-EG-ShakirNeural"
RATES = (12, 18, 24)                 # % faster than the voice's own pace; the next only when the reel is too long
# the dark band; the dots under it end inside R.SAFE_BOTTOM. 2026-12-26 (the
# designer's review, item 27; the owner: «اعمل 27»): the band held 43% of the
# frame - it starts higher now (560 -> 400), the logo is smaller above it, and
# the crests, the kick-off time and the names grew into the room.
BAND_T, BAND_B = 400, 1380
LOGO_Y, LOGO_H = 285, 112
NAVY = (8, 34, 66)

HOURS = {1: "واحدة", 2: "اتنين", 3: "تلاتة", 4: "أربعة", 5: "خمسة", 6: "ستة", 7: "سبعة", 8: "تمانية",
         9: "تسعة", 10: "عشرة", 11: "حداشر", 12: "اتناشر"}
COUNT = {2: "ماتشين", 3: "تلات ماتشات", 4: "أربع ماتشات", 5: "خمس ماتشات", 6: "ست ماتشات",
         7: "سبع ماتشات", 8: "تمن ماتشات"}


def say_time(hhmm):
    """«20:00» as it is said: «تمانية بالليل»; "" when the time is not a time."""
    try:
        h, mi = (int(x) for x in str(hhmm).split(":")[:2])
    except ValueError:
        return ""
    if not (0 <= h < 24 and 0 <= mi < 60):
        return ""
    part = "الصبح" if h < 12 else "الضهر" if h < 15 else "العصر" if h < 18 else "المغرب" if h < 19 else "بالليل"
    if mi == 45:
        h += 1
    h12 = (h - 1) % 12 + 1
    tail = {0: "", 15: " وربع", 30: " ونص", 45: " إلا ربع"}.get(mi, f" و{mi} دقيقة")
    return f"{HOURS[h12]}{tail} {part}"


def lines_of(ms):
    """What the voice says: the opening line, then one line a match."""
    # the opening is the title on the screen, in plain words the voice says
    # clearly (2026-12-26, the owner on the first reel: «النهاردة سبع ماتشات
    # تستاهل» came out «كلام مش مفهوم»)
    out = [OPENING]
    for m in ms:
        pair = f"{DR.team_name(m, 'home')} و{DR.team_name(m, 'away')}"
        when = say_time(m.get("koff_time"))
        out.append(f"{pair}، {when}" if when else pair)
    return out


def tts(text, path, rate):
    """One spoken line as an audio file, the service's silence cut at both
    ends. Raises when the service gave nothing after every try."""
    import asyncio
    import edge_tts
    raw, err = path + ".raw.mp3", None
    for k in range(8):
        try:
            asyncio.run(edge_tts.Communicate(text, VOICE, rate=f"+{rate}%").save(raw))
            if os.path.getsize(raw) > 2000:
                cut = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03"
                subprocess.run([R.ffmpeg(), "-y", "-loglevel", "error", "-i", raw, "-af",
                                f"{cut},areverse,{cut},areverse", path], check=True)
                return path
        except Exception as e:                                  # noqa: BLE001
            err = e
        time.sleep(1.5 + k)
    raise RuntimeError(f"no voice for «{text}»: {err}")


def seconds_of(path):
    out = subprocess.run([R.ffmpeg(), "-i", path], capture_output=True, text=True, errors="replace").stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def voice(texts, tmp):
    """(clips, their seconds) at the slowest rate that keeps the reel inside
    MAX_SECS; the fastest rate when none does (the caller then drops a match)."""
    for rate in RATES:
        clips = [tts(t, os.path.join(tmp, f"l{rate}-{i}.wav"), rate) for i, t in enumerate(texts)]
        secs = [seconds_of(c) for c in clips]
        if total_secs(secs) <= MAX_SECS:
            break
    return clips, secs


def total_secs(line_secs):
    return LEAD + sum(s + GAP for s in line_secs) + OUTRO


def mix(video, clips, starts, out):
    """The reel's music lowered under the voice, each line at its shot."""
    cmd = [R.ffmpeg(), "-y", "-loglevel", "error", "-i", video]
    for c in clips:
        cmd += ["-i", c]
    f = ["[0:a]volume=0.22[m]"]
    for i, st in enumerate(starts):
        ms_ = int(st * 1000)
        f.append(f"[{i + 1}:a]adelay={ms_}|{ms_},volume=1.6[v{i}]")
    f.append("[m]" + "".join(f"[v{i}]" for i in range(len(clips)))
             + f"amix=inputs={len(clips) + 1}:normalize=0:duration=first[a]")
    cmd += ["-filter_complex", ";".join(f), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
            "-b:a", "160k", "-ar", str(R.SR), "-ac", "2", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)


def band(im):
    lay = M.layer()
    d = ImageDraw.Draw(lay)
    d.rectangle((0, BAND_T, W, BAND_B), fill=NAVY + (205,))
    d.rectangle((0, BAND_T, W, BAND_T + 8), fill=M.GOLD + (255,))
    d.rectangle((0, BAND_B - 8, W, BAND_B), fill=M.GOLD + (255,))
    M.put(im, lay, 1.0)


def comps_line(ms):
    from site_lib.names import comp_label
    seen = []
    for m in ms:
        lb = comp_label(m["competition"])
        if lb not in seen:
            seen.append(lb)
    if len(seen) <= 2:
        return " و".join(seen)
    return "، ".join(seen[:2]) + " وغيرهما"


def under_of(m):
    """Under the kick-off: the match's own ground (when the feed names it)
    and its verified channel."""
    from site_lib import venue as VN
    from site_lib.competitions import match_tv
    v = VN.for_match(m) or {}
    tv = m.get("channel") or match_tv(m)
    return " · ".join(x for x in (v.get("n"), tv) if x)


def build(ms, date, secs, now=None):
    """The scenes as (draw(t) -> frame, seconds, push_in). secs = the opening
    shot's seconds, then one number a match."""
    from site_lib.names import ar_team, comp_label
    bg = R.background()
    ctx = M.context({"home": {"name": ""}, "away": {"name": ""}})
    title = DR.today_label(date, now)
    n = len(ms)

    # the opening shot shows WHO plays today: the crests of the first matches,
    # a pair a match, the first match on the right (item 27: it was text only)
    pairs = ms[:4]

    def intro(t):
        im = bg.copy()
        R.logo_at(im, W / 2, LOGO_Y, LOGO_H)
        band(im)
        d = ImageDraw.Draw(im)
        C.draw_center(d, W / 2, 435, C.ar(title), C.fit(d, C.ar(title), "ExtraBold", 128, W * 0.9, 60), C.WHITE)
        C.draw_center(d, W / 2, 590, C.ar(DR.day_name(date)), C.font("ExtraBold", 68), M.GOLD)
        tile, cs, gap, pair_gap = 190, 150, 14, 46
        rows = [pairs[:2], pairs[2:]] if len(pairs) > 2 else [pairs]
        y0 = 930 if len(rows) == 1 else 822
        for r, row in enumerate(rows):
            cy = y0 + r * (tile + 34)
            pw = 2 * tile + gap
            total = len(row) * pw + (len(row) - 1) * pair_gap
            for k, m in enumerate(row):
                right = W / 2 + total / 2 - k * (pw + pair_gap)          # the row runs right to left
                for j, side in enumerate(("home", "away")):
                    x = right - tile / 2 - j * (tile + gap)
                    d.rounded_rectangle((x - tile / 2, cy - tile / 2, x + tile / 2, cy + tile / 2), 24, fill=(255, 255, 255))
                    R.crest_at(im, m.get(f"{side}_badge"), ar_team(m[side]), cs, x, cy)
        cl = C.ar(comps_line(ms))
        d.text((W / 2, 1212), cl, font=C.fit(d, cl, "Bold", 56, W * 0.86, 30), fill=C.WHITE, anchor="mm")
        C.draw_center(d, W / 2, 1275, C.ar("بتوقيت القاهرة"), C.font("Bold", 44), (255, 255, 255))
        return im

    def shot(m, i):
        under = under_of(m)

        def draw(t):
            im = bg.copy()
            R.logo_at(im, W / 2, LOGO_Y, LOGO_H)
            band(im)
            e = M.ease(t, 0.0, M.FADE)
            lay = M.layer()
            d = ImageDraw.Draw(lay)
            lb = C.ar(comp_label(m["competition"]))
            d.text((W / 2, 490), lb, font=C.fit(d, lb, "ExtraBold", 64, W * 0.86, 32), fill=M.GOLD + (255,), anchor="mm")
            tile, cs, cy = 340, 280, 760
            for side, x in (("home", W / 2 + 265), ("away", W / 2 - 265)):       # home on the RIGHT
                d.rounded_rectangle((x - tile / 2, cy - tile / 2, x + tile / 2, cy + tile / 2), 28, fill=(255, 255, 255, 255))
                R.crest_at(lay, m.get(f"{side}_badge"), ar_team(m[side]), cs, x, cy)
                nm = C.ar(DR.team_name(m, side))
                d.text((x, cy + tile / 2 + 62), nm, font=C.fit(d, nm, "ExtraBold", 66, 500, 32), fill=C.WHITE, anchor="mm")
            d.text((W / 2, cy), "×", font=C.font("ExtraBold", 80), fill=M.GOLD + (255,), anchor="mm")
            d.text((W / 2, 1180), str(m.get("koff_time") or "--:--"), font=C.font("ExtraBold", 200),
                   fill=M.GOLD + (255,), anchor="mm")
            if under:
                u = C.ar(under)
                d.text((W / 2, 1318), u, font=C.fit(d, u, "Bold", 46, W * 0.88, 28), fill=(255, 255, 255, 235), anchor="mm")
            M.put(im, lay, e, dy=M.SLIDE * (1 - e))
            # where we are in the list: dots under the band, the first on the right
            dd = ImageDraw.Draw(im)
            for k in range(n):
                x = W / 2 - (k - (n - 1) / 2) * 44
                dd.ellipse((x - 9, BAND_B + 40, x + 9, BAND_B + 58), fill=M.GOLD if k == i else (255, 255, 255))
            return im
        return draw

    def outro(t):
        sc = {"kind": "cta", "secs": OUTRO, "lines": ["تابع صفحة الجون", "المباريات كل صباح والنتائج كل ليلة"]}
        return M.scene(sc, t, ctx)

    return ([(intro, secs[0], True)] + [(shot(m, i), secs[i + 1], True) for i, m in enumerate(ms)]
            + [(outro, OUTRO, False)])


def matches_of(matches, date):
    """The day's matches still to be played, eight at most (user 2026-12-25:
    «عايز الريل مباريات الفرق المميزة ولو مفيش ما يكفى ... نزود مباريات
    لفرق اخرى ... فى اى بطولة ليهم»): the curated clubs' matches FIRST, in
    whatever competition they play (names._is_ticker_team - the club's own
    scope, so a namesake or a reserve side is not it), then other matches to
    fill the reel: the nine big leagues, the Arab national teams, the rest in
    the site's competition order. Each group by the clock. Not the morning
    card's pick: on a day of big-league matches that one never looks outside
    those leagues, and a curated club's CAF night was left out."""
    import day_card as DC
    from site_lib.competitions import COMP_ORDER, LEAGUE_BAR, is_arab_nation_match
    from site_lib.names import _is_ticker_team
    todo = [m for m in DC.day_matches(matches, date, "all")
            if (m.get("status") or "").upper() in ("UPCOMING", "TIMED", "SCHEDULED") and m.get("home_score") is None
            and m.get("koff_time")]
    return pick(todo, _is_ticker_team, is_arab_nation_match, LEAGUE_BAR, COMP_ORDER)


def pick(todo, is_ours, is_arab_nation, league_bar, comp_order):
    def rank(m):
        c = m.get("competition")
        grp = 0 if is_ours(m) else 1 if c in league_bar else 2 if is_arab_nation(m) else 3
        return (grp, 0 if grp == 0 else comp_order.index(c) if c in comp_order else len(comp_order))
    ms = sorted(todo, key=lambda m: (rank(m), m["koff_time"], m.get("home") or ""))[:MAX_MATCHES]
    # on screen: ours first, then the others - each by the clock
    return sorted(ms, key=lambda m: (0 if is_ours(m) else 1, m["koff_time"], m.get("home") or ""))


def setup_grounds():
    """The coming matches' grounds (data/venues.json) for under_of()."""
    import json
    from site_lib import venue as VN
    try:
        v = json.load(open(os.path.join(HERE, "data", "venues.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    for key in ("results", "items"):
        if isinstance(v, dict):
            v = v.get(key, v)
    return VN.setup([], v if isinstance(v, list) else [])


def render(ms, date, out, sheet=None, now=None):
    """Write the voiced MP4. Returns (seconds, the matches it shows) - a match
    is dropped from the end while the voice runs past MAX_SECS. Raises when
    there is no ffmpeg or no voice."""
    if not R.ffmpeg():
        raise RuntimeError("no ffmpeg")
    tmp = tempfile.mkdtemp(prefix="voice-")
    try:
        ms = list(ms)
        while True:
            texts = lines_of(ms)
            clips, line_secs = voice(texts, tmp)
            if total_secs(line_secs) <= MAX_SECS or len(ms) <= 2:
                break
            ms = ms[:-1]
        per = [s + GAP for s in line_secs]
        per[0] += LEAD                                  # the opening shot waits, then speaks
        starts, at = [], 0.0
        for i, x in enumerate(per):
            starts.append(at + (LEAD if i == 0 else 0.12))
            at += x
        scenes = build(ms, date, per, now)
        secs = sum(s[1] for s in scenes)
        raw = os.path.join(tmp, "raw.mp4")
        if not M.encode({"id": f"todayvoice-{date}"}, None, raw, secs, frame_iter=DR.frames(scenes)):
            raise RuntimeError("the video was not written")
        mix(raw, clips, starts, out)
        if sheet:
            M.contact_sheet([draw(dur - 0.05) for draw, dur, _ in scenes], sheet, cols=len(scenes))
        for t in texts:
            print("  voice:", t)
        return seconds_of(out), ms
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


def publish(path, ms, date):
    """Claim-then-post, kind 'reel' / 'todayvoice:<date>': once a day."""
    token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not token:
        print("FB_PAGE_TOKEN not set: rendered, not published")
        return 0
    ref, what = f"todayvoice:{date}", "voiced fixtures reel"
    if not store.claim(R.KIND, ref, title=f"{what} {date}"):
        print(f"{what} {date}: already published or held by another run")
        return 0
    try:
        vid = R.post_reel(token, path, DR.caption_today(ms, date))
        store.record_post(R.KIND, ref, vid, title=f"{what} {date}")
        print(f"{what} {date}: published as {vid} ({len(ms)} matches)")
        return 0
    except Exception as e:                                   # noqa: BLE001
        store.release(R.KIND, ref)
        print(f"{what} {date} FAILED: {e}")
        return 1


def main():
    import fb_post as P
    import match_brief as MB
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="YYYY-MM-DD (default: today in Cairo, as the morning card)")
    ap.add_argument("--out", help="the MP4 (default media/reels/todayvoice-<date>.mp4)")
    ap.add_argument("--sheet", help="also write a contact sheet PNG (one frame per scene)")
    ap.add_argument("--publish", action="store_true", help="upload to the page (needs FB_PAGE_TOKEN)")
    args = ap.parse_args()
    date = args.date or P.todaycard_date()
    if args.publish:
        rec = store.get_post(R.KIND, f"todayvoice:{date}")
        if rec and rec.get("post_id"):
            print(f"voiced reel {date}: already posted ({rec['post_id']})")
            return 0
    ms = matches_of(MB.load_all()["matches"], date)
    if len(ms) < P.TODAY_MIN:
        print(f"voiced reel {date}: only {len(ms)} match(es) to play - no reel")
        return 0
    setup_grounds()
    out = args.out or os.path.join(HERE, "media", "reels", f"todayvoice-{date}.mp4")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    try:
        secs, ms = render(ms, date, out, args.sheet)
    except Exception as e:                                   # noqa: BLE001
        print(f"voiced reel {date}: NOT made - {e}")
        return 1
    print(f"{out}: {secs:.1f}s, {len(ms)} matches, UPLOADABLE")
    print(DR.caption_today(ms, date))
    if secs > MAX_SECS + 0.5:
        print(f"voiced reel {date}: {secs:.1f}s is over {MAX_SECS:.0f}s - not published")
        return 1
    if args.publish:
        return publish(out, ms, date)
    return 0


if __name__ == "__main__":
    sys.exit(main())
