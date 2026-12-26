# -*- coding: utf-8 -*-
"""«أضف المباريات إلى تقويمك» on the month's fixtures post (2026-12-26, item
21 of the 12-25 review): behind FB_MONTH_CAL, links the team page's button."""
import datetime
import io
import os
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


def M(i, day, time="20:00"):
    return {"match_id": i, "home": "الأهلي", "away": "غزل المحلة", "competition": "Egyptian Premier League",
            "status": "UPCOMING", "kickoff": f"2027-01-{day:02d}", "koff_time": time}


ms = [M(1, 5), M(2, 12)]
DAY = datetime.date(2027, 1, 1)
os.environ.pop("FB_MONTH_CAL", None)
off = SS.fixtures_month_event("al-ahly", ms, [], DAY)
ck("1 switch off: the post is the one he approved", off and off["link"].endswith("/team/al-ahly")
   and "تقويم" not in off["text"] and not SS.month_cal_on())
os.environ["FB_MONTH_CAL"] = "on"
on = SS.fixtures_month_event("al-ahly", ms, [], DAY)
ck("2 switch on: the calendar lines and the button's link", on and on["link"].endswith("/team/al-ahly#cal")
   and "📲 أضف مباريات الأهلي إلى تقويم هاتفك بضغطة واحدة." in on["text"]
   and "إذا تغيّر موعد مباراة يتعدّل في تقويمك تلقائيًا." in on["text"]
   and "أضف المباريات إلى تقويمك: " in on["text"])
ck("3 the fixtures list is untouched", on["rows"] == off["rows"] and on["lines"][:len(off["lines"])] == off["lines"])
none = SS.fixtures_month_event("al-ahly", [M(1, 5, ""), M(2, 12, "")], [], DAY)
ck("4 no kick-off time on any row = no calendar file, so no promise", none and "تقويم" not in none["text"]
   and none["link"].endswith("/team/al-ahly"))
os.environ.pop("FB_MONTH_CAL", None)
import link_tag as LT      # noqa: E402
ck("5 the visit mark keeps the #cal fragment", LT.tag_url("https://elgoon.com/team/al-ahly#cal", "club-fixtures-month")
   == "https://elgoon.com/team/al-ahly?f=club-fixtures-month#cal")
rd = lambda *p: io.open(os.path.join(HERE, *p), encoding="utf-8").read()      # noqa: E731
ck("6 the team page's button answers to #cal", 'id="cal"' in rd("site_pages", "clubs.py"))
ck("7 both workflows hand the switch to the run",
   all(rd(".github", "workflows", w).count("FB_MONTH_CAL: ${{ vars.FB_MONTH_CAL }}") == 1 for w in ("fb-post.yml", "publish.yml")))
print(f"\n{len(fails)} FAILED" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
