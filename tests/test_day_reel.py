# -*- coding: utf-8 -*-
r"""The day's RESULTS reel (day_reel.py, 2026-11-09).

    python tests/test_day_reel.py      (from the repo root)

What it guards: «أمس» / «اليوم» from the Cairo clock, SIX results a shot
(user 2026-11-19: «النتائج ممكن اكتر من لقطة بس اللقطة الواحدة فيها ست
مباريات») between the intro and the outro, every frame 1080x1920, the rows
inside the Reels safe band and clear of the right-hand button column, the
home goals drawn on the RIGHT of the dash, and a caption naming every
result. No ffmpeg needed: frames only.
"""
import datetime
import os
import sys
from zoneinfo import ZoneInfo

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

import day_reel as D        # noqa: E402
import fb_reel as R         # noqa: E402

fails = 0


def check(cond, msg):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails += 1


now = datetime.datetime(2026, 11, 9, 0, 16, tzinfo=ZoneInfo("Africa/Cairo"))
check(D.rel_label("2026-11-08", now) == "نتائج أمس", "the night after: «نتائج أمس»")
check(D.rel_label("2026-11-09", now) == "نتائج اليوم", "same day: «نتائج اليوم»")
check(D.rel_label("2026-11-05", now).startswith("نتائج الخميس"), "older day: by name")


def match(i, hs, as_):
    return {"match_id": i, "home": "Liverpool FC", "away": "Chelsea FC", "home_score": hs, "away_score": as_,
            "competition": "Premier League", "home_badge": None, "away_badge": None}


ms = [match(i, 8, 1) for i in range(7)]   # 8 = lots of ink, 1 = little
scenes = D.build(ms, "2026-11-08", now)
check(len(scenes) == 2, f"7 matches -> ONE shot of four + outro, no one-match opening (2026-12-09) ({len(scenes)})")
# four a shot since 2026-11-20 (the designer's review: six rows were too small to read)
check(D.PER_SHOT == 4 and D.MAX_MATCHES == 8, "four results a shot, eight at most")
for _n, _want in ((3, [3]), (4, [4]), (6, [4]), (7, [4]), (8, [4, 4]), (12, [4, 4]), (20, [4, 4])):
    _ms = [match(i, 2, 1) for i in range(_n)]
    _sc = D.build(_ms, "2026-11-08", now)
    _got = [len(p) for p in D.shots(_ms)]
    check(_got == _want and len(_sc) == 1 + len(_want) and sum(s[1] for s in _sc) <= 15,
          f"{_n} matches: shots of {_got} - four a shot, full shots only - {sum(s[1] for s in _sc):.1f} s")
_h6, _ys6 = D.row_geometry(D.PER_SHOT)
check(_ys6[0] - _h6 / 2 >= D.BAND_TOP - 1 and _ys6[-1] + _h6 / 2 <= R.SAFE_BOTTOM, "a full shot's rows fill the safe band, no more")
check(scenes[-1][2] is False, "the outro is not pushed in twice")
secs = sum(s[1] for s in scenes)
check(10 <= secs <= 15, f"length {secs:.1f} s (15 s or less, user rule 2026-11-10)")

_h7, _ys7 = D.row_geometry(6)
last_row_bottom = _ys7[-1] + _h7 / 2
check(last_row_bottom <= R.SAFE_BOTTOM, f"rows end at {last_row_bottom:.0f} <= safe band {R.SAFE_BOTTOM}")
check(D.HOME_X + 52 < R.W * 0.91, "home crest clear of the like/comment column")

for draw, dur, _ in scenes:
    im = draw(dur - 0.05)
    check(im.size == (R.W, R.H), f"frame {im.size}")

# 2026-12-09 (user): the results reel opens on MANY results, whole on frame 0;
# shot two holds other matches; no red frame on any row
_ms8 = [match(i, 2, 1) for i in range(8)]
_p = D.shots(_ms8)
check(len(_p) == 2 and not ({id(m) for m in _p[0]} & {id(m) for m in _p[1]}), "shot two repeats nothing of shot one")
_sc8 = D.build(_ms8, "2026-11-08", now)
_f0 = _sc8[0][0](0).convert("RGB"); _fe = _sc8[0][0](_sc8[0][1] - 0.05).convert("RGB")
from PIL import ImageChops
_diff = ImageChops.difference(_f0.resize((270, 480)), _fe.resize((270, 480))).getbbox()
_red = sum(1 for x in range(0, R.W, 4) for y in range(300, R.H - 300, 4)
           if (lambda p: p[0] > 200 and p[1] < 60 and p[2] < 90)(_fe.getpixel((x, y))))
check(_red < 40, f"no red frame on a results row ({_red} red pixels)")
import inspect
check("first=i == 0" in inspect.getsource(D.build) and "t0 = -1.0 if first" in inspect.getsource(D.build),
      "the first shot's rows are whole on frame 0 (the cover)")

# home goals on the RIGHT: an 8-1 row has more ink right of centre in the score band
im = scenes[0][0](scenes[0][1] - 0.05).convert("L")
cy = int(_ys7[0])
def ink(x0, x1):
    return sum(1 for x in range(int(x0), int(x1), 2) for y in range(cy - 50, cy + 25, 2) if im.getpixel((x, y)) > 245)
right, left = ink(R.W / 2 + 20, R.W / 2 + 90), ink(R.W / 2 - 90, R.W / 2 - 20)
check(right > left, f"the «8» (home) is right of the dash, the «1» left (ink {right} vs {left})")

# designer review 2026-11-19: on a day that is neither today nor yesterday the
# title already carries the date - it must not be said a second time
_src = open("day_reel.py", encoding="utf-8").read()
check(D.rel_label("2026-11-05", now) == "نتائج " + D.day_name("2026-11-05")
      and 'title if when in title else f"{title} · {when}"' in _src
      and '[_n] if when in title else [f"{when} · {_n}"]' in _src,
      "an older day says its date once: in the title, not again beside it or under it")

# designer review 2026-11-19 (second list): the opening shot is the night's
# result, one row carries the logo's board, the head logo is small.
def _m(i, h, a, hs, as_, comp="Premier League"):
    return {"match_id": i, "home": h, "away": a, "home_score": hs, "away_score": as_, "competition": comp,
            "home_badge": None, "away_badge": None}


_night = [_m(1, "Everton FC", "Fulham FC", 5, 0), _m(2, "Liverpool FC", "Brentford FC", 1, 0),
          _m(3, "Arsenal FC", "Chelsea FC", 1, 1)]
check(D.hero_of(_night)["match_id"] == 3, "the night's result: two curated sides beat one, and beat a 5-0 between others")
check(D.hero_of(_night[:2])["match_id"] == 2, "...one curated side beats the widest margin")
check(D.hero_of([_m(1, "Everton FC", "Fulham FC", 5, 0), _m(2, "Fulham FC", "Brentford FC", 1, 0)])["match_id"] == 1
      and D.hero_of([]) is None, "...with no curated side: the widest margin; no results, no hero")
_q = "Africa Cup of Nations Qualification"
check(D.hero_of([_m(1, "توجو", "الجزائر", 0, 3, _q), _m(2, "مالاوي", "مصر", 0, 0, _q)])["match_id"] == 2,
      "...Egypt's match before another Arab nation's, whatever the score")
check(D.BAND_TOP < 420 and D.HEAD_LOGO_Y - D.HEAD_LOGO_H / 2 >= 195 and D.ROW_MAX_H >= 180,
      "the small head logo starts at the top safe line and the rows get the room")
_h6, _ = D.row_geometry(6)
_long = [_m(i, "Wolverhampton Wanderers FC", "Chelsea FC", 1, 0) for i in range(2)]
_h4, _ = D.row_geometry(4)
check(_h4 >= 250 and D.shot_name_size(_night, _h4) >= 36,
      f"four rows are {_h4:.0f} px tall and a normal name is drawn at 36 px or more (it was ~30 with six)")
check(24 <= D.shot_name_size(_long, _h6) <= D.shot_name_size(_night, _h6) <= 46,
      "one name size for a whole shot: the longest name sets it")
check("hero=False, fixtures=fixtures" in _src and "outline=RED + (255,) if hero" in _src and "max(26," in _src,
      "no row carries the red frame (2026-12-10; the code stays for a later use); the league label is never under 26 px")
# the first frame IS the match (designer review 2026-11-20): frame 0 is the
# cover and the moment the thumb decides - it used to be the wordmark alone
_f0 = D.build(_night, "2026-11-08", now)[0][0](0.0)
_f1 = D.build(_night, "2026-11-08", now)[0][0](2.0)
_box = (60, 560, 1020, 1000)
check(list(_f0.crop(_box).convert("RGB").getdata()) == list(_f1.crop(_box).convert("RGB").getdata()),
      "the opening shot's match is whole at 0 s - the same pixels as two seconds later")
cap = D.caption(ms[:3], "2026-11-08", now)
check(cap.count("8 - 1") == 3 and "https://elgoon.com/" + chr(10) in cap and "elgoon.com/matches" not in cap and "#الجون" in cap, "caption: every result, the link, the tag")

# ---------------------------------------------------------------- the MORNING reel (2026-11-20)
def _f(i, h, a, t, comp="Premier League"):
    return {"match_id": i, "home": h, "away": a, "home_score": None, "away_score": None, "status": "UPCOMING",
            "koff_time": t, "kickoff": "2026-11-22", "competition": comp, "home_badge": None, "away_badge": None}


_day = [_f(1, "Everton FC", "Fulham FC", "14:00"), _f(2, "Brentford FC", "Burnley FC", "16:00"),
        _f(3, "Liverpool FC", "Manchester United FC", "18:30"), _f(4, "Leeds United FC", "Sunderland AFC", "20:00")]
_now2 = datetime.datetime(2026, 11, 22, 9, 1, tzinfo=ZoneInfo("Africa/Cairo"))
check(D.today_label("2026-11-22", _now2) == "مباريات اليوم" and D.today_label("2026-11-23", _now2) == "مباريات الغد"
      and D.today_label("2026-11-25", _now2).startswith("مباريات الأربعاء"), "the morning reel: «مباريات اليوم» from the Cairo clock")
_sc = D.build(_day, "2026-11-22", _now2, fixtures=True)
check(len(_sc) == 2 and abs(sum(s[1] for s in _sc) - (D.RES_PAGE + D.OUTRO)) < 1e-9 and sum(s[1] for s in _sc) <= 15,
      "four fixtures: one shot of the four (no one-match opening since 2026-12-10), the outro - inside 15 s")
_fr = [draw(dur - 0.05) for draw, dur, _ in _sc]
check(all(f.size == (R.W, R.H) for f in _fr), "every frame of the morning reel is 1080x1920")
_twelve = [_f(i, f"Team {i} FC", f"Side {i} FC", f"{10 + i}:00") for i in range(12)]
_sc12 = D.build(_twelve, "2026-11-22", _now2, fixtures=True)
check(len(_sc12) == 4 and sum(s[1] for s in _sc12) <= 15, f"twelve fixtures: three shots of four, inside 15 s ({sum(s[1] for s in _sc12):.1f} s)")
check([len(p) for p in D.shots(_twelve[:7], True)] == [4, 3] and [len(p) for p in D.shots(_twelve[:9], True)] == [3, 3, 3]
      and [len(p) for p in D.shots(_twelve[:5], True)] == [3, 2] and [len(p) for p in D.shots(_twelve[:3], True)] == [3]
      and sum(len(p) for p in D.shots(_twelve + _twelve, True)) == 12,
      "the morning reel: every match, at most four a shot, the shots even (7 = 4+3, 9 = 3+3+3), twelve at most")
for _k in range(1, 13):
    _scn = D.build(_twelve[:_k], "2026-11-22", _now2, fixtures=True)
    if sum(s[1] for s in _scn) > 15:
        check(False, f"{_k} fixtures: {sum(s[1] for s in _scn):.1f} s - over 15")
check(D.under_line(dict(_day[2], channel="beIN Sports 1"), True).endswith("· beIN Sports 1")
      and "·" not in D.under_line(dict(_day[2], competition="No Such League"), True)
      and "beIN" not in D.under_line(dict(_day[2], channel="beIN Sports 1"), False),
      "the channel stands beside the league under a kick-off - only a channel we hold, never under a result")
check(D.team_name({"home": "الأهلي", "competition": "Saudi Pro League"}, "home") == "الأهلي السعودي"
      and D.team_name({"home": "الأهلي", "competition": "Egyptian Premier League"}, "home") == "الأهلي",
      "the Saudi «الأهلي» is written «الأهلي السعودي» on a reel; the bare name is the Egyptian club")
import fb_post as _P        # noqa: E402
_pool = [dict(_f(i, f"Team {i} FC", f"Side {i} FC", f"{10 + i % 9}:00"), kickoff="2026-11-22") for i in range(9)]
_orig = _P.todaycard_matches
_P.todaycard_matches = lambda matches, date, limit=None: sorted(matches[:limit or 9], key=lambda m: m["koff_time"])
try:
    check(len(D.today_matches(_pool, "2026-11-22")) == 9 and len(D.today_matches(_pool[:4], "2026-11-22")) == 4
          and len(D.today_matches(_pool[:7], "2026-11-22")) == 7 and len(D.today_matches(_pool + _pool + _pool, "2026-11-22")) == 12,
          "every fixture goes in (2026-12-10): nine show nine, seven seven, four four - twelve at most")
finally:
    _P.todaycard_matches = _orig
_wf = open(".github/workflows/fb-post.yml", encoding="utf-8").read()
_rs = open("reel_slots.py", encoding="utf-8").read()
check("--daycard today" in _wf and "day_reel.py --today --publish" not in _wf
      and '("today", 11)' in _rs and '"today_voice_reel.py"), "--publish"' in _rs,   # the VOICED reel has the slot since 2026-12-26
      "the morning run posts the card; the reel has the 11:00 slot of reel_slots.py (2026-11-26), not the same minute")
check('f"today:{date}"' in _src or "today:{date}" in open("day_reel.py", encoding="utf-8").read(),
      "the morning reel has its own store key (today:<date>): once a day, apart from the night's")

print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
