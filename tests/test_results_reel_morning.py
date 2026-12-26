# -*- coding: utf-8 -*-
"""The results reel goes out in the MORNING (2026-12-26, item 22 of the 12-25
review): the night run posts the card only; the Worker asks for the reel at
07:46 Cairo (again at 08:16) and day_reel.py posts YESTERDAY's results."""
import datetime
import io
import os
import subprocess
import sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)
sys.stdout.reconfigure(encoding="utf-8")
import day_reel as D      # noqa: E402

fails = []


def ck(name, ok):
    print(("  ok   " if ok else "  FAIL ") + name)
    if not ok:
        fails.append(name)


C = ZoneInfo("Africa/Cairo")
ck("1 at 07:46 Cairo the reel's day is yesterday", D.yesterday_cairo(datetime.datetime(2026, 12, 27, 7, 46, tzinfo=C)) == "2026-12-26")
ck("2 ... on the first of a month too", D.yesterday_cairo(datetime.datetime(2027, 1, 1, 8, 16, tzinfo=C)) == "2026-12-31")
src = io.open("day_reel.py", encoding="utf-8").read()
ck("3 --yesterday never overrides a given date or the fixtures reel", "if args.yesterday and not args.date and not fx:" in src)
wf = io.open(os.path.join(".github", "workflows", "fb-post.yml"), encoding="utf-8").read()
morning = wf.split('elif [ "$DAYCARD" = "results-reel" ]; then')[1].split("elif [")[0]
night = wf.split('elif [ -n "$DAYCARD" ]; then')[1].split("elif [ -n")[0]
ck("4 the morning run posts the reel and nothing else", "python day_reel.py --yesterday --publish" in morning
   and "fb_post.py" not in morning and "ffmpeg" in morning)
ck("5 the night run posts the card and the events, no reel", "python fb_post.py --daycard" in night
   and "python fb_post.py --events" in night and "day_reel.py --" not in night)
ck("6 the named branch sits before the catch-all one",
   wf.index('elif [ "$DAYCARD" = "results-reel" ]; then') < wf.index('elif [ -n "$DAYCARD" ]; then'))
js = """
const w = await import(new URL('./worker.js', 'file:///' + process.cwd().replace(/\\\\/g, '/') + '/').href);
const d = (s) => new Date(s);
const out = [
  w.resultsReelDue(d('2026-12-27T05:46:00Z')),   // winter: 07:46 Cairo
  w.resultsReelDue(d('2026-12-27T06:16:00Z')),   // 08:16
  w.resultsReelDue(d('2026-12-27T06:46:00Z')),   // 08:46: no
  w.resultsReelDue(d('2026-07-10T04:46:00Z')),   // summer: 07:46 Cairo
  w.resultsReelDue(d('2026-07-10T05:46:00Z')),   // summer 08:46: no
  w.resultsReelDue(d('2026-12-26T22:46:00Z')),   // the night card's minute: no
];
console.log(JSON.stringify(out));
"""
r = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, cwd=HERE)
ck("7 the Worker asks at 07:46 and 08:16 on the CAIRO clock, summer and winter",
   r.stdout.strip() == "[true,true,false,true,false,false]")
if r.stdout.strip() != "[true,true,false,true,false,false]":
    print(r.stdout, r.stderr[-400:])
wk = io.open("worker.js", encoding="utf-8").read()
ck("8 it dispatches results-reel on the quarter-hour cron, and the night still asks for the card",
   'event.cron === "1,16,31,46 * * * *" && resultsReelDue(when)' in wk
   and '{ daycard: "results-reel" }' in wk and '{ daycard: "results" }' in wk)
import reel_slots as RS      # noqa: E402
ck("9 07:46 leaves the slots' three hours before 11:00", RS.GAP_H == 3 and "day:" in RS.FAMILY)
print(f"\n{len(fails)} FAILED" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
