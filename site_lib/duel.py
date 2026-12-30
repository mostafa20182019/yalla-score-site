# -*- coding: utf-8 -*-
"""«تحدّى صاحبك» (user, 2026-12-20: «يتوقع مباريات اليوم ويبعت لصاحبه رابط،
وصاحبه يتوقع على نفس الرابط، وبعد الصافرة الاتنين يشوفوا مين كسب. التوقعات
بتتشال جوه الرابط نفسه»).

Nothing reaches a server: the picks ride in the link's fragment and each
reader's own answer stays in his browser (his rule of 2026-12-08: picks stay
per browser). What the build gives the page is ONE small file a day,
/challenge/<day>.json - that day's matches with their kick-off and, once
played, their score - so a link opened days later still finds its matches
and the result. Every match of the day is in the file (a pick's match must
never go missing because the day's order changed); the first TOP of them, by
the same order the day strip uses, are the ones the page offers.

The score is the playing-time score, as everywhere on the site: a match
settled on penalties is a draw. A postponed match counts for nobody."""
import datetime

from site_lib.calc import kickoff_epoch
from site_lib.competitions import COMP_ORDER
from site_lib.crests import local_crest
from site_lib.names import _is_ticker_team, ar_team, comp_label

TOP = 12            # matches the page offers for a day (8 until 2026-12-30, the owner: «خلّي الحد الأقصى 12»; the link's own cap is MAXP=12)
# The competitions a challenge is made of (the owner, 2026-12-30: «عايز يكون
# فيه مباريات اليوم لبطولات انا هحددها فقط» - his eleven, his list). A match
# of any other competition stays in the day's file, so a link made before
# this still finds its matches, but is never offered.
DUEL_COMPS = ("Premier League", "Primera Division", "Bundesliga", "Serie A", "Ligue 1",
              "Egyptian Premier League", "Saudi Pro League", "Turkish Super Lig",
              "UEFA Champions League", "CAF Champions League", "CAF Confederation Cup",
              # + three more, the same day: «ضيف كأس مصر وكأس ملك السعودية ودورى ابطال اسيا»
              "Egypt Cup", "Saudi King Cup", "AFC Champions League Elite")
BACK = 5            # days behind today that keep their file (the data's own window)
AHEAD = 1           # tomorrow's file: the page falls to it when today has nothing left to call
MIN_OPEN = 2        # a challenge needs at least this many matches still to start
_LIVE = ("LIVE", "IN_PLAY", "PAUSED")
_OFF = ("POSTPONED", "CANCELLED", "SUSPENDED")


def _rank(m):
    """Our clubs first, then the competitions' order, then the kick-off.
    Never the status: a link's list must not reorder while a match is played."""
    comp = m.get("competition") or ""
    order = COMP_ORDER.index(comp) if comp in COMP_ORDER else len(COMP_ORDER)
    return (0 if _is_ticker_team(m) else 1, order, m.get("koff_time") or "99:99", ar_team(m.get("home") or ""))


def _state(m):
    st = (m.get("status") or "").upper()
    if st in _OFF:
        return "p"
    if st == "FINISHED" and m.get("home_score") is not None and m.get("away_score") is not None:
        return "f"
    if st in _LIVE:
        return "l"
    return "u"


def day_rows(matches, day):
    """That day's matches as the page reads them, in the offer's order."""
    todays = [m for m in (matches or []) if (m.get("kickoff") or "")[:10] == day
              and m.get("match_id") and m.get("home") and m.get("away")]
    rows, top = [], 0
    for m in sorted(todays, key=_rank):
        st = _state(m)
        ko = kickoff_epoch(m.get("kickoff"), m.get("koff_time")) or 0
        r = {"id": str(m["match_id"]), "h": ar_team(m["home"]), "a": ar_team(m["away"]),
             "hc": local_crest(m["home_badge"]) if m.get("home_badge") else "",
             "ac": local_crest(m["away_badge"]) if m.get("away_badge") else "",
             "k": ko, "t": m.get("koff_time") or "", "c": comp_label(m.get("competition") or ""), "s": st}
        if st == "f":
            r["hs"], r["as"] = int(m["home_score"]), int(m["away_score"])
        # offered: one of his competitions, it has an hour (a match with none
        # cannot be closed at kick-off) and is not off
        if st != "p" and ko and top < TOP and m.get("competition") in DUEL_COMPS:
            r["top"] = 1
            top += 1
        rows.append(r)
    return rows


def day_doc(matches, day, label=""):
    return {"d": day, "label": label, "m": day_rows(matches, day)}


def days(today):
    """The days that get a file: BACK behind today .. AHEAD after it."""
    t = datetime.date.fromisoformat(str(today)[:10])
    return [(t + datetime.timedelta(days=i)).isoformat() for i in range(-BACK, AHEAD + 1)]


def outcome(hs, aws):
    return "h" if hs > aws else ("a" if aws > hs else "d")


def score(rows, picks_a, picks_b):
    """(a's points, b's points, matches decided, matches that count) over the
    challenge's matches = the ones A called. The page computes the same in the
    browser; this is the rule in one place, and what the tests hold."""
    by = {r["id"]: r for r in rows}
    pa = pb = done = total = 0
    for mid, va in picks_a.items():
        r = by.get(mid)
        if not r or r["s"] == "p":
            continue
        total += 1
        if r["s"] != "f":
            continue
        done += 1
        res = outcome(r["hs"], r["as"])
        pa += 1 if va == res else 0
        pb += 1 if picks_b.get(mid) == res else 0
    return pa, pb, done, total
