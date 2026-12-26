# -*- coding: utf-8 -*-
r"""«مباريات اليوم» with a voice (today_voice_reel.py, 2026-12-25).

    python tests/test_today_voice_reel.py      (from the repo root)

What it guards: the hour as it is said, one spoken line a match after the
opening line, eight matches and 30 seconds at most (the user's exception for
THIS reel), one shot a match as long as its line, every frame 1080x1920, the
dots inside the Reels safe band, its own store reference, and the workflow
branch that runs it by hand. No network and no ffmpeg: frames only.
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

import fb_reel as R                 # noqa: E402
import today_voice_reel as V        # noqa: E402

fails = 0


def check(cond, msg):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails += 1


check(V.say_time("20:00") == "تمانية بالليل", "20:00 = «تمانية بالليل»")
check(V.say_time("14:30") == "اتنين ونص الضهر", "14:30 = «اتنين ونص الضهر»")
check(V.say_time("17:00") == "خمسة العصر", "17:00 = «خمسة العصر»")
check(V.say_time("21:45") == "عشرة إلا ربع بالليل", "21:45 = «عشرة إلا ربع بالليل»")
check(V.say_time("00:15") == "اتناشر وربع الصبح", "00:15 = «اتناشر وربع الصبح»")
check(V.say_time("--:--") == "" and V.say_time(None) == "" and V.say_time("25:00") == "", "no time: nothing said")


def match(i, t="20:00"):
    return {"match_id": 9000 + i, "home": f"فريق {i}", "away": f"ضيف {i}", "competition": "Egyptian Premier League",
            "koff_time": t, "kickoff": "2026-12-26T18:00:00Z", "status": "UPCOMING", "home_badge": None, "away_badge": None}


ms = [match(i) for i in range(7)]
ls = V.lines_of(ms)
check(len(ls) == 8 and ls[0] == "أهم مباريات اليوم" == V.OPENING, "the opening line is the title, in plain words (owner 2026-12-26)")
check(V.LEAD >= 0.4, "the first word waits for the player (owner 2026-12-26: the opening was not understood)")
check(ls[1] == "فريق 0 وضيف 0، تمانية بالليل", "a match line: the two names, then the hour")
check(V.lines_of([match(1, None)])[1] == "فريق 1 وضيف 1", "no kick-off time: the names alone")
check(V.MAX_MATCHES == 8 and V.MAX_SECS == 30.0, "eight matches and 30 seconds at most (user 2026-12-25)")
check(abs(V.total_secs([2.0, 3.0, 3.0]) - (V.LEAD + 8.0 + 3 * V.GAP + V.OUTRO)) < 1e-6,
      "the length = the lead-in + the lines + a breath each + the outro")

secs = [2.2] + [3.5] * 7
scenes = V.build(ms, "2026-12-26", secs)
check(len(scenes) == 9, "the opening, ONE shot a match, the outro")
check([s[1] for s in scenes[:-1]] == secs, "each shot lasts as long as its line")
im0, im1 = scenes[0][0](1.0), scenes[1][0](1.0)
check(im0.size == (1080, 1920) and im1.size == (1080, 1920), "frames are 1080x1920")
check(V.BAND_B + 58 <= R.SAFE_BOTTOM, "the dots end inside the Reels safe band")
gold = sum(1 for x in range(0, 1080, 2) for y in range(V.BAND_B + 40, V.BAND_B + 58, 2)
           if im1.getpixel((x, y))[:3] == V.M.GOLD)
check(gold > 20, "one gold dot marks the match on screen")
check(im1.getpixel((540 + 265 + 155, 760))[:3] == (255, 255, 255), "the crests sit on white tiles")
check(V.BAND_B - V.BAND_T >= 950, "the band fills half the frame and more (designer review 12-25, item 27)")

# the pick (user 2026-12-25): the curated clubs' matches first, in ANY competition, the others fill the reel
def pm(i, comp, t, ours=False):
    return {"match_id": i, "home": f"h{i}", "away": f"a{i}", "competition": comp, "koff_time": t, "ours": ours}


todo = ([pm(i, "Premier League", "17:00") for i in range(9)]
        + [pm(20, "CAF Champions League", "21:00", True), pm(21, "Egypt Cup", "15:00", True),
           pm(30, "Some Other Cup", "12:00")])
got = V.pick(todo, lambda m: m["ours"], lambda m: False, ("Premier League",), ["Egypt Cup", "Premier League"])
check(len(got) == 8, "eight matches at most")
check([m["match_id"] for m in got[:2]] == [21, 20], "the curated clubs' matches lead, by the clock, whatever the competition")
check(all(m["competition"] == "Premier League" for m in got[2:]), "other matches fill the rest: the big leagues before an unlisted cup")
few = V.pick(todo[9:], lambda m: m["ours"], lambda m: False, ("Premier League",), [])
check([m["match_id"] for m in few] == [21, 20, 30], "few curated matches: the others are added after them")

src = open("today_voice_reel.py", encoding="utf-8").read()
check('f"todayvoice:{date}"' in src and "store.claim(R.KIND, ref" in src, "its own store reference, claim before post")
check("NOT made" in src and "return 1" in src, "no voice = no reel (never a silent one)")
wf = open(".github/workflows/fb-post.yml", encoding="utf-8").read()
check('[ "$DAYCARD" = "voice" ]' in wf and "python today_voice_reel.py --publish" in wf, "fb-post.yml: daycard=voice runs it")
check("edge-tts" in open("requirements.txt", encoding="utf-8").read(), "edge-tts is installed on the runner")

print("\nall good" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
