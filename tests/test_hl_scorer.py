# -*- coding: utf-8 -*-
"""«الهداف أولًا» on the highlight post (2026-12-26, item 20 of the 12-25
review): story_events.hl_lead and its switch FB_HL_SCORER. Fixture data only."""
import datetime
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)
sys.stdout.reconfigure(encoding="utf-8")
import story_events as SE      # noqa: E402

fails = []


def ck(name, ok):
    print(("  ok   " if ok else "  FAIL ") + name)
    if not ok:
        fails.append(name)


def G(side, player, minute, own=False):
    return {"side": side, "player": player, "minute": str(minute), "own": own}


M = lambda hs, as_: {"home_score": hs, "away_score": as_}     # noqa: E731
H, A = "الأهلي", "بيراميدز"
ck("a hat-trick leads", SE.hl_lead(M(3, 1), [G("h", "وسام", 5), G("h", "وسام", 30), G("a", "ماييلي", 50), G("h", "وسام", 80)], H, A)
   == "⚽ سجل وسام ثلاثة أهداف (هاتريك) للأهلي.")
ck("four goals say the number", "4 أهداف" in SE.hl_lead(M(4, 0), [G("h", "وسام", i) for i in (1, 2, 3, 4)], H, A))
ck("two goals by one player", SE.hl_lead(M(2, 2), [G("a", "ماييلي", 5), G("h", "وسام", 30), G("a", "ماييلي", 50), G("h", "تريزيجيه", 80)], H, A)
   == "⚽ سجل ماييلي هدفين لبيراميدز.")
ck("two players with two each: not a brace line, the equaliser",
   SE.hl_lead(M(2, 2), [G("a", "ماييلي", 5), G("h", "وسام", 30), G("a", "ماييلي", 50), G("h", "وسام", 80)], H, A)
   == "⚽ أدرك وسام التعادل للأهلي في الدقيقة 80.")
ck("a one-goal win: the goal the loser never answered",
   SE.hl_lead(M(2, 1), [G("h", "وسام", 5), G("a", "ماييلي", 30), G("h", "تريزيجيه", 90)], H, A)
   == "⚽ سجل تريزيجيه هدف الفوز للأهلي في الدقيقة 90."
   and SE.hl_lead(M(0, 1), [G("a", "ماييلي", "45+2")], H, A) == "⚽ سجل ماييلي هدف الفوز لبيراميدز في الدقيقة 45+2.")
ck("a wider win: who opened it, never «هدف الفوز»",
   SE.hl_lead(M(3, 0), [G("h", "وسام", 8), G("h", "تريزيجيه", 40), G("h", "زيزو", 70)], H, A)
   == "⚽ افتتح وسام التسجيل للأهلي في الدقيقة 8.")
ck("an own goal is never a scorer's line", SE.hl_lead(M(1, 0), [G("h", "مدافع", 20, own=True)], H, A) is None)
ck("a goalless draw, a missing name, a Latin name: the old wording",
   SE.hl_lead(M(0, 0), [], H, A) is None and SE.hl_lead(M(1, 0), [G("h", "", 20)], H, A) is None
   and SE.hl_lead(M(1, 0), [G("h", "Ali", 20)], H, A) is None)
os.environ.pop("FB_HL_SCORER", None)
ck("the switch is off until the repo variable says on", not SE.hl_scorer_on())
os.environ["FB_HL_SCORER"] = "on"
ck("... and on with it", SE.hl_scorer_on())
os.environ.pop("FB_HL_SCORER", None)
import io      # noqa: E402
for wf in ("fb-post.yml", "publish.yml"):
    ck(f"{wf} hands the switch to the run", io.open(f".github/workflows/{wf}", encoding="utf-8").read().count("FB_HL_SCORER: ${{ vars.FB_HL_SCORER }}") == 1)
print(f"\n{len(fails)} FAILED" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
