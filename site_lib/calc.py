# -*- coding: utf-8 -*-
"""«حاسبة الترتيب» (2026-11-19, step 2 of the user's «محتوى يخلى المستخدم
يرجعلك تانى»): /calc/<slug> - the reader picks the result of each coming
match and the league table re-sorts in front of them.

What a search engine's own results box does not answer: «لو الأهلي كسب
والزمالك اتعادل، الترتيب يبقى إيه؟». Everything is arithmetic on data the
site already holds - the saved table and the season's fixtures - and the
arithmetic happens in the reader's browser (snippets/calc_js.html). Nothing
is predicted and nothing is generated.

calc_data() is the one place that decides whether a league gets the page and
what the script receives; the standings page asks the same function before it
links here, so a link can never point at a page the build did not write.
"""
from site_lib.crests import local_crest
from site_lib.dates import day_month
from site_lib.names import ar_team

MIN_TEAMS = 4
# a page for two postponed matches is a stub (the Moroccan feed, 2026-11-19)
MIN_MATCHES = 5
# a match the reader can still decide: not played, and not being played now
# (a live match is the live layer's business - its score is not ours to guess)
_CLOSED = ("FINISHED", "LIVE", "IN_PLAY", "PAUSED", "CANCELLED")


def kickoff_epoch(day, hhmm):
    """Seconds since 1970 of a Cairo day + «HH:MM», None when either is
    missing or unreadable (a match with no hour is closed by the build)."""
    import datetime
    from zoneinfo import ZoneInfo
    try:
        d = datetime.datetime.strptime(f"{str(day)[:10]} {str(hhmm)[:5]}", "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None
    return int(d.replace(tzinfo=ZoneInfo("Africa/Cairo")).timestamp())


def calc_data(st, fx):
    """{"teams": [...], "rounds": [...]} for one league, or None.

    st = the league's standings entry ({"table": [...]}), fx = its fixtures
    entry ({"rounds": [{"round": n, "matches": [...]}]}). A league gets the
    page only with a real table and at least one match still to play between
    two teams OF that table (a cup round, a play-off against another division
    or a renamed club would move points to a row that does not exist)."""
    table = (st or {}).get("table") or []
    if len(table) < MIN_TEAMS or not (fx or {}).get("rounds"):
        return None
    idx = {r.get("team"): i for i, r in enumerate(table)}
    teams = [{"n": ar_team(r.get("team") or ""),
              "c": local_crest(r["crest"]) if r.get("crest") else "",
              "p": int(r.get("played") or 0), "w": int(r.get("won") or 0),
              "d": int(r.get("draw") or 0), "l": int(r.get("lost") or 0),
              "gf": int(r.get("gf") or 0), "ga": int(r.get("ga") or 0),
              "pts": int(r.get("pts") or 0)} for r in table]
    # a postponed match the feed has since re-listed under a NEW id (the Saudi
    # round 13, 2026-11-25: nine «مؤجلة» rows beside the same nine fixtures on
    # their new dates - the round showed 18 matches and every pick could be
    # counted twice): the old row is dropped when the same home-away pair has
    # another, non-postponed row in the season
    listed = {(m.get("home"), m.get("away")) for rd in fx["rounds"] for m in rd.get("matches") or []
              if (m.get("status") or "").upper() != "POSTPONED"}
    rounds = []
    for rd in fx["rounds"]:
        if rd.get("label") or not isinstance(rd.get("round"), int):
            continue                      # a named stage is a cup round, not a league round
        ms = []
        for m in rd.get("matches") or []:
            if (m.get("status") or "").upper() in _CLOSED or m.get("home_score") is not None:
                continue
            if (m.get("status") or "").upper() == "POSTPONED" and (m.get("home"), m.get("away")) in listed:
                continue
            h, a = idx.get(m.get("home")), idx.get(m.get("away"))
            if h is None or a is None or h == a:
                continue
            postponed = (m.get("status") or "").upper() == "POSTPONED"
            when = "مؤجلة" if postponed else (
                day_month(m.get("kickoff"), weekday=True) + (f" · {m['koff_time']}" if m.get("koff_time") else "")
                if m.get("kickoff") else "")
            row = [str(m.get("match_id") or f'{rd["round"]}-{h}-{a}'), h, a, when]
            # the kick-off as a clock the PAGE can read (2026-12-05, the owner:
            # «أول ما المباراة تبدأ تتحذف من الحاسبة»): a match left the list
            # only at the first build after the feed called it live, so a pick
            # could still be changed while it was being played
            ko = None if postponed else kickoff_epoch(m.get("kickoff"), m.get("koff_time"))
            if ko:
                row.append(ko)
            ms.append(row)
        if ms:
            rounds.append({"r": rd["round"], "m": ms})
    if sum(len(r["m"]) for r in rounds) < MIN_MATCHES:
        return None
    rounds.sort(key=lambda x: x["r"])
    return {"teams": teams, "rounds": rounds}


def calc_focus(data, ti):
    """«ماذا لو فاز فريقك؟» (2026-11-25): the nearest open match of the team
    at row ti of the table - (match key, "h" | "a", the opponent's name) - or
    None. The door on a club's next match opens the page on this one match
    (#m=<key>.<side>), so the reader meets a question, not a tool."""
    if not data or ti is None:
        return None
    for rd in data["rounds"]:
        for m in rd["m"]:
            if ti in (m[1], m[2]) and m[3] != "مؤجلة":
                side = "h" if m[1] == ti else "a"
                return m[0], side, data["teams"][m[2] if side == "h" else m[1]]["n"]
    return None


DONE_DAYS = 10


def calc_done(fx, today, days=DONE_DAYS):
    """«نتيجة توقعاتك» (2026-11-25): the league matches that ENDED in the last
    `days` days - [key, round, home, away, home crest, away crest, home goals,
    away goals] with the key calc_data() gave the match while it was open - so
    the page can mark the reader's own picks right or wrong when he comes
    back. Nothing here is a prediction of ours: a final score and his pick."""
    from datetime import date, timedelta
    try:
        since = (date.fromisoformat(str(today)[:10]) - timedelta(days=days)).isoformat()
    except ValueError:
        return []
    out = []
    for rd in (fx or {}).get("rounds") or []:
        if rd.get("label") or not isinstance(rd.get("round"), int):
            continue
        for m in rd.get("matches") or []:
            if ((m.get("status") or "").upper() != "FINISHED" or m.get("home_score") is None
                    or m.get("away_score") is None or not m.get("match_id")
                    or not since <= (m.get("kickoff") or "") <= str(today)[:10]):
                continue
            out.append([str(m["match_id"]), rd["round"], ar_team(m.get("home") or ""), ar_team(m.get("away") or ""),
                        local_crest(m["home_badge"]) if m.get("home_badge") else "",
                        local_crest(m["away_badge"]) if m.get("away_badge") else "",
                        int(m["home_score"]), int(m["away_score"])])
    return out


NEAR_BACK, NEAR_AHEAD = 2, 1


def calc_near(fx, today, done=()):
    """The league matches of these days that have no final score in THIS build
    (2026-12-30, the owner: «ماتش بيخلص ومبيظهرش غير بعد اكتر من نص ساعة»):
    [key, round, home, away, home crest, away crest]. «نتيجة توقعاتك» waited
    for the build that carries the final score - the source's own delay plus
    ours. With this list the page asks the live feed itself (/live.json) for
    the score of a match the reader picked, by the two names. Nothing here is
    a result: the names of matches whose result is still to come."""
    from datetime import date, timedelta
    try:
        d0 = date.fromisoformat(str(today)[:10])
    except ValueError:
        return []
    lo, hi = (d0 - timedelta(days=NEAR_BACK)).isoformat(), (d0 + timedelta(days=NEAR_AHEAD)).isoformat()
    have = {x[0] for x in done or ()}
    out = []
    for rd in (fx or {}).get("rounds") or []:
        if rd.get("label") or not isinstance(rd.get("round"), int):
            continue
        for m in rd.get("matches") or []:
            if (not m.get("match_id") or str(m["match_id"]) in have
                    or (m.get("status") or "").upper() in ("POSTPONED", "CANCELLED")
                    or not lo <= (m.get("kickoff") or "") <= hi):
                continue
            out.append([str(m["match_id"]), rd["round"], ar_team(m.get("home") or ""), ar_team(m.get("away") or ""),
                        local_crest(m["home_badge"]) if m.get("home_badge") else "",
                        local_crest(m["away_badge"]) if m.get("away_badge") else ""])
    return out


def calc_counts(data):
    return len(data["rounds"]), sum(len(r["m"]) for r in data["rounds"])
