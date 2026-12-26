# -*- coding: utf-8 -*-
"""«ملخصات الجولة» (2026-12-26, item 20 of the 12-25 review): one post for a
finished Egyptian round that links /goals - story_social.round_highlights,
behind FB_ROUND_HL. Fixture data only."""
import datetime
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)
sys.stdout.reconfigure(encoding="utf-8")
import story_social as SS      # noqa: E402

fails = []


def ck(name, ok):
    print(("  ok   " if ok else "  FAIL ") + name)
    if not ok:
        fails.append(name)


EPL = "Egyptian Premier League"
SCORES = [(4, 0), (1, 0), (2, 1), (1, 1)]


def rnd(scores=SCORES, last="2026-12-16", status="FINISHED"):
    ms = [{"match_id": 100 + i, "home": f"H{i}", "away": f"A{i}", "home_score": h, "away_score": a,
           "status": status, "kickoff": last if i == len(scores) - 1 else "2026-12-15"}
          for i, (h, a) in enumerate(scores)]
    return [{"competition": EPL, "rounds": [{"round": 11, "matches": ms}]}]


def vids(n):
    return [{"vid": f"v{i}", "match_id": str(100 + i)} for i in range(n)]


def det(scores=SCORES, who=None):
    out = []
    for i, (h, a) in enumerate(scores):
        goals = [{"side": "h", "player": (who or {}).get((i, k), f"لاعب {i}{k}"), "minute": str(10 + k)} for k in range(h)]
        goals += [{"side": "a", "player": f"ضيف {i}{k}", "minute": str(50 + k)} for k in range(a)]
        out.append({"match_id": 100 + i, "home": f"H{i}", "away": f"A{i}",
                    "date": "2026-12-16" if i == len(scores) - 1 else "2026-12-15", "goals": goals})
    return out


DAY = datetime.date(2026, 12, 17)
fx = rnd()
ev = SS.round_highlights([], fx, vids(3), det(), DAY)
ck("1 one event the day after the round's last match", len(ev) == 1 and ev[0]["kind"] == "round-highlights"
   and ev[0]["round"] == 11 and ev[0]["goals"] == 10 and ev[0]["videos"] == 3)
t = ev[0]["text"] if ev else ""
ck("2 it names the round and counts it", "🎬 ملخصات الجولة 11 من الدوري المصري في صفحة واحدة." in t
   and "4 مباريات و10 أهداف في الجولة." in t)
ck("3 the widest result, held by one match", "أكبر نتيجة: H0 4 - 0 A0." in t)
ck("4 it links /goals", ev and ev[0]["link"].endswith("/goals") and "شاهد ملخصات الجولة" in t)
ck("5 no top-scorer line when nobody is alone on top", "هداف الجولة" not in t)
ev2 = SS.round_highlights([], fx, vids(3), det(who={(0, 0): "وسام", (0, 1): "وسام", (0, 2): "وسام"}), DAY)
ck("6 the round's top scorer when one player holds it", ev2 and "هداف الجولة: وسام (H0) سجل 3 أهداف." in ev2[0]["text"])
ev3 = SS.round_highlights([], fx, vids(3), det(who={(0, 0): "Wessam", (0, 1): "Wessam"}), DAY)
ck("7 a Latin name: no scorer line, the post still stands", ev3 and "هداف الجولة" not in ev3[0]["text"])
ck("8 two matches share the widest gap: no line",
   "أكبر نتيجة" not in SS.round_highlights([], rnd([(3, 0), (0, 3), (1, 0), (1, 1)]), vids(3), None, DAY)[0]["text"])
ck("9 fewer than three videos: nothing", SS.round_highlights([], fx, vids(2), det(), DAY) == [])
ck("10 an unplayed match: the round is not over",
   SS.round_highlights([{"match_id": 101, "status": "UPCOMING", "home_score": None, "kickoff": "2026-12-15"}], fx, vids(3), det(), DAY) == [])
ck("11 another day: nothing", SS.round_highlights([], fx, vids(3), det(), datetime.date(2026, 12, 18)) == [])
ck("12 another league: nothing", SS.round_highlights([], [dict(fx[0], competition="Premier League")], vids(3), det(), DAY) == [])
rd = lambda *p: io.open(os.path.join(HERE, *p), encoding="utf-8").read()      # noqa: E731
fb = rd("fb_post.py")
ck("13 its own switch, off by default", 'ROUND_HL_KINDS = ("round-highlights",)' in fb and 'os.environ.get("FB_ROUND_HL", "")' in fb
   and fb.count("kind in ROUND_HL_KINDS and not") == 2
   and all(rd(".github", "workflows", w).count("FB_ROUND_HL: ${{ vars.FB_ROUND_HL }}") == 1 for w in ("fb-post.yml", "publish.yml")))
ck("14 the Worker counts its visits", '"round-highlights"' in re.search(r"export const VISIT_KINDS = \[(.*?)\];", rd("worker.js"), re.S).group(1))
ck("15 it is in the registry", "SS.KIND_ROUND_HL" in rd("story_events.py"))
print(f"\n{len(fails)} FAILED" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
