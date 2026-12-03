# -*- coding: utf-8 -*-
"""«اختبار اليوم» - five questions a day, every one COMPUTED from the data
the site already shows (2026-12-03, item 58 of the rival-sites review).

No question is written by hand and none is about anything we do not hold:
  leader   who tops a league now - asked only when the leader is ALONE on
           points (two clubs level = the answer would hang on a tie-break);
  scorer   a league's top scorer now - only when one player alone leads the
           chart the site shows (sc_ok);
  points   how many points a club has now;
  winner   who won a match of the last WINNER_DAYS days (or a draw).
The answers are true at build time; the questions say «الآن» / «حتى الآن»,
and the page is rebuilt with every data refresh. The same day draws the same
questions (the date seeds the choice), so two readers compare the same test.
A day with fewer than MIN_Q questions that can be asked has no test."""
import datetime
import random

from site_lib.names import ar_team, comp_label
from site_lib.stats import _cnt

N_Q = 5
MIN_Q = 3
MIN_PLAYED = 5           # a table younger than this is not asked about
WINNER_DAYS = 7
# the leagues a reader of the site knows: the test stays inside them
LEAGUES = ("Egyptian Premier League", "Premier League", "Primera Division", "Serie A", "Bundesliga",
           "Ligue 1", "Saudi Pro League")


def _table(st):
    t = (st or {}).get("table") or []
    if (st or {}).get("zeroed") or (st or {}).get("past") or (st or {}).get("groups") or len(t) < 8:
        return None
    return t if min(int(r.get("played") or 0) for r in t[:4]) >= MIN_PLAYED else None


def _pts(n):
    return _cnt(n, "نقطة واحدة", "نقطتين", "نقاط", "نقطة")


def q_leader(comp, st):
    t = _table(st)
    if not t or int(t[0].get("pts") or 0) <= int(t[1].get("pts") or 0):
        return None
    names = [ar_team(r.get("team")) for r in t[:4]]
    if len(set(names)) < 4:
        return None
    return {"kind": "leader", "q": f"من يتصدّر {comp_label(comp)} الآن؟", "opts": names, "a": names[0],
            "why": f"{names[0]} في الصدارة بـ{_pts(t[0].get('pts'))} من {_cnt(t[0].get('played'), 'مباراة واحدة', 'مباراتين', 'مباريات', 'مباراة')}."}


def q_scorer(comp, scorers, ok):
    sc = [s for s in (scorers or []) if s.get("name") and isinstance(s.get("value"), (int, float))]
    if not ok or len(sc) < 4 or sc[0]["value"] <= sc[1]["value"]:
        return None
    names = [" ".join(str(s["name"]).split()) for s in sc[:4]]
    if len(set(names)) < 4:
        return None
    return {"kind": "scorer", "q": f"من هدّاف {comp_label(comp)} حتى الآن؟", "opts": names, "a": names[0],
            "why": f"{names[0]} ({ar_team(sc[0].get('team'))}) سجّل {_cnt(sc[0]['value'], 'هدفًا واحدًا', 'هدفين', 'أهداف', 'هدفًا')}."}


def q_points(comp, st, rng):
    t = _table(st)
    if not t:
        return None
    r = t[rng.randrange(min(6, len(t)))]
    pts, name = int(r.get("pts") or 0), ar_team(r.get("team"))
    wrong = [v for v in (pts + 2, pts - 2, pts + 3, pts - 3, pts + 1, pts - 1) if v >= 0]
    rng.shuffle(wrong)
    opts = [str(pts)] + [str(v) for v in wrong[:3]]
    if len(set(opts)) < 4:
        return None
    return {"kind": "points", "q": f"كم نقطة جمع {name} في {comp_label(comp)} حتى الآن؟", "opts": opts, "a": str(pts),
            "why": f"{name} جمع {_pts(pts)} من {_cnt(r.get('played'), 'مباراة واحدة', 'مباراتين', 'مباريات', 'مباراة')}."}


def q_winner(m, day_label, url=None):
    hs, as_ = m.get("home_score"), m.get("away_score")
    if not isinstance(hs, int) or not isinstance(as_, int):
        return None
    h, a = ar_team(m.get("home")), ar_team(m.get("away"))
    if not h or not a or h == a:
        return None
    ans = h if hs > as_ else a if as_ > hs else "تعادل"
    return {"kind": "winner", "q": f"من فاز في مباراة {h} و{a} في {comp_label(m.get('competition'))} ({day_label})؟",
            "opts": [h, a, "تعادل"], "a": ans, "fixed": True,
            "why": "انتهت المباراة بالتعادل." if ans == "تعادل" else f"انتهت المباراة بفوز {ans}.", "url": url}


def build(date, st_by_comp, sc_by_comp, sc_ok, matches, fmt_day=str, url_of=None):
    """The day's questions: [{q, opts, a (index), why, url?}], or [] when
    fewer than MIN_Q can be asked. `date` = datetime.date (the seed)."""
    rng = random.Random(date.toordinal())
    pool = {"leader": [], "scorer": [], "points": [], "winner": []}
    for comp in LEAGUES:
        st = (st_by_comp or {}).get(comp)
        for kind, q in (("leader", q_leader(comp, st)),
                        ("scorer", q_scorer(comp, (sc_by_comp or {}).get(comp), (sc_ok or {}).get(comp))),
                        ("points", q_points(comp, st, rng))):
            if q:
                pool[kind].append(q)
    lo = (date - datetime.timedelta(days=WINNER_DAYS)).isoformat()
    seen = set()
    for m in sorted(matches or [], key=lambda m: (str(m.get("kickoff")), str(m.get("match_id")))):
        if (m.get("status") or "").upper() != "FINISHED" or m.get("competition") not in LEAGUES:
            continue
        d = str(m.get("kickoff") or "")[:10]
        if not (lo <= d < date.isoformat()) or m.get("match_id") in seen:
            continue
        seen.add(m.get("match_id"))
        q = q_winner(m, fmt_day(d), url_of(m) if url_of else None)
        if q:
            pool["winner"].append(q)
    for v in pool.values():
        rng.shuffle(v)
    out = []
    # one of each kind first, then whatever is left, never two questions with one text
    order = ["leader", "scorer", "winner", "points", "winner", "leader", "scorer", "points", "winner"]
    for kind in order:
        if len(out) >= N_Q:
            break
        while pool[kind]:
            q = pool[kind].pop()
            if all(q["q"] != x["q"] for x in out):
                out.append(q)
                break
    if len(out) < MIN_Q:
        return []
    for q in out:
        opts = list(q["opts"])
        if not q.pop("fixed", False):
            rng.shuffle(opts)
        q["opts"], q["a"] = opts, opts.index(q["a"])
    return out
