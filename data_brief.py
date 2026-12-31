#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Elgoon - facts packs for the articles ONLY WE can write (writer review,
2026-11-19: 37 of the last 40 pieces were news every site carried in the same
shape; the pieces built on our own numbers had fallen from half the output to
3 of 40).

Four packs, each COMPUTED from the data files - the writer chooses and
phrases, he never produces a number (the same rule as round_brief.py, and the
same guard: `allowed_numbers`, checked by `article_put.py --data-brief`):

  standing <club>   where the side stands: its row, the rows around it, the
                    gap to the top and to the side above, its next matches
                    -> «منتخب السودان في المركز الرابع بمجموعته: 3 نقاط من 4 مباريات»
  number <league>   what sets a side apart in its league: the best defence,
                    the best attack, the most wins, the only unbeaten side -
                    a fact is listed only when ONE side holds it alone
                    -> «طرابزون سبور يملك أقوى دفاع في الدوري التركي»
  h2h <pair>        the meetings we hold between two sides, game by game,
                    and their count. NOT an all-time record: only what is
                    saved (the pack says how far back it goes)
                    -> «الأهلي وبيراميدز: آخر المواجهات مباراة بمباراة»
  minutes <club>    when the side scores and concedes this season, in
                    quarter-hours, from the goal minutes of its league matches
                    -> «متى يسجل الزمالك أهدافه؟»

Usage (from this folder):
  python data_brief.py --list                       # what can be asked for, and what is already covered
  python data_brief.py standing sudan --out /tmp/brief.json
  python data_brief.py number turkey --out /tmp/brief.json
  python data_brief.py h2h al-ahly-pyramids --out /tmp/brief.json
  python data_brief.py minutes zamalek --out /tmp/brief.json
  python article_put.py --check --data-brief /tmp/brief.json /tmp/draft.json

Each pack carries `data_source` (our own page + a key in `note`): the article
must list it in `sources`, and the key is how --list knows the pack was
already written about. The key changes when the numbers do (a match more), so
the same subject can be written again after the next round - never twice on
the same numbers. A pack that cannot be computed safely is NOT written: the
tool says why and exits 1.
"""
import argparse
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analysis as AN                      # noqa: E402
import results_archive as RA               # noqa: E402
import round_brief as RB                   # noqa: E402
from site_lib.clubs import TEAM_PAGES      # noqa: E402
from site_lib.competitions import COMP_SLUG              # noqa: E402
from site_lib.config import REF_TODAY, SITE_BASE, load   # noqa: E402
from site_lib.names import _team_match, ar_team, comp_label   # noqa: E402

# NEW kinds (writer review 2026-12-12: 6 of the last 9 data pieces were the
# same table for the same three clubs) wait for the owner to read their
# wording: they exist only while the repo variable DATA_KINDS_NEW is "on".
NEW_KINDS = ("scorers", "upcoming")
NEW_ON = (os.environ.get("DATA_KINDS_NEW", "") or "").strip().lower() == "on"
# `standing` is LAST: --list prints in this order and the writer takes the
# first open pack, so the table is the piece of the day only when nothing
# else is open
KINDS = ("number", "h2h", "minutes") + (NEW_KINDS if NEW_ON else ()) + ("standing",)
# one standing piece a league in this many days: الأهلي / الزمالك / بيراميدز
# are three readings of ONE table, and each played match reopened its club
STANDING_GAP_D = 6
# no standing piece while the round is being played: a table read between
# two matches of one round is out of date the same evening
ROUND_OPEN_D = 2
# the same subject of the same kind rests this many days. The key reopens with
# every match played, so without it «متى يسجل الأهلي» came back 11 days after
# itself (5 and 16 December 2026) with the next quarter-hour in the title: to
# a reader of the archive that is one article twice. `standing` has its league
# gap above and `h2h` waits for the fixture, so neither is in the list.
# 21 since 2026-12-31 (review item 30): with 14 the Ahly piece of 16 December
# came back on the 30th - exactly 14 days, one day past the rest - as the
# same quarter-hour with 7 for 6.
SUBJECT_GAP_D = 21
# the title of a number piece may end «قبل مواجهة {الخصم}» only while the
# side plays within this many days (review item 26)
NEXT_OPP_D = 7
GAP_KINDS = ("number", "minutes", "scorers", "upcoming")
UPCOMING_N = 5
UPCOMING_MIN = 3
SCORERS_N = 10
NEXT_N = 3
MIN_PLAYED = 5            # a table of two rounds says nothing about a side
MIN_MINUTES_MATCHES = 6
MIN_MEETINGS = 4
# the meetings of two sides are a story only when they are about to meet
# (user, 2026-12-08, on the Ahly-Zamalek and Ahly-Pyramids pieces: «خبر حلو بس
# مش فى وقته ... تنزل لما يكون فيه ماتش قريب بين الفرق دى»): a fixture of the
# pair in our data within this many days, today included
H2H_DAYS = 3
BANDS = ((1, 15), (16, 30), (31, 45), (46, 60), (61, 75), (76, 90))


class NoPack(Exception):
    """The pack cannot be computed safely; the message says why."""


def _club(slug):
    tp = next((t for t in TEAM_PAGES if t["slug"] == slug), None)
    if not tp:
        raise NoPack(f"no club page «{slug}» (see --list)")
    return tp


def _comp_of(slug):
    comp = next((c for c, s in COMP_SLUG.items() if s == slug), None)
    if not comp:
        raise NoPack(f"no league «{slug}» (see --list)")
    return comp


def _tables():
    """[(competition, group name or None, rows)] - every table we hold."""
    out = []
    for st in load("standings.json") or []:
        if st.get("zeroed"):
            continue
        if st.get("table"):
            out.append((st["competition"], None, st["table"]))
        for g in st.get("groups") or []:
            if g.get("table"):
                out.append((st["competition"], g.get("name"), g["table"]))
    return out


def _row(r):
    return {"pos": int(r.get("pos") or 0), "team": ar_team(r.get("team") or ""), "played": int(r.get("played") or 0),
            "won": int(r.get("won") or 0), "draw": int(r.get("draw") or 0), "lost": int(r.get("lost") or 0),
            "gf": int(r.get("gf") or 0), "ga": int(r.get("ga") or 0), "pts": int(r.get("pts") or 0)}


def _finish(brief, key, url):
    brief["as_of"] = REF_TODAY
    brief["data_source"] = {"name": RB.DATA_SOURCE_NAME, "url": url, "note": key}
    brief["allowed_numbers"] = sorted(RB.numbers_in(json.dumps(brief, ensure_ascii=False)), key=float)
    return brief


def _upcoming(tp, comp=None, n=NEXT_N):
    rows = []
    for f in load("fixtures.json") or []:
        if comp and f.get("competition") != comp:
            continue
        for rd in f.get("rounds") or []:
            for m in rd.get("matches") or []:
                if (m.get("status") or "").upper() == "UPCOMING" and (m.get("kickoff") or "") >= REF_TODAY \
                        and _team_match(tp, m):
                    rows.append(m)
    seen, out = set(), []
    for m in sorted(rows, key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or "")):
        if m.get("match_id") in seen:
            continue
        seen.add(m.get("match_id"))
        out.append({"home": ar_team(m["home"]), "away": ar_team(m["away"]), "kickoff": m.get("kickoff"),
                    "time": m.get("koff_time"), "competition_ar": comp_label(m.get("competition")),
                    "url": f"{SITE_BASE}/m/{m['match_id']}"})
    return out[:n]


def round_in_play(fixtures, comp, today, days=ROUND_OPEN_D):
    """(round, matches left) when a round of `comp` has matches played AND
    matches still to come within `days` (or live now), else None. A match
    put off for weeks does not hold the table back."""
    from datetime import date, timedelta
    lim = (date.fromisoformat(today[:10]) + timedelta(days=days)).isoformat()
    for f in fixtures or []:
        if f.get("competition") != comp:
            continue
        for rd in f.get("rounds") or []:
            ms = rd.get("matches") or []
            st = [(m.get("status") or "").upper() for m in ms]
            live = sum(s in ("LIVE", "IN_PLAY", "PAUSED", "HALFTIME") for s in st)
            soon = sum(s == "UPCOMING" and today[:10] <= (m.get("kickoff") or "")[:10] <= lim
                       for s, m in zip(st, ms))
            if live or (soon and "FINISHED" in st):
                return rd.get("round"), live + soon
    return None


def league_written(articles, comp, today, days=STANDING_GAP_D):
    """The id of a standing piece about a club of `comp` published in the
    last `days` days, or None."""
    from datetime import date
    league = {t["slug"]: t["league"] for t in TEAM_PAGES}
    for a in articles or []:
        try:
            age = (date.fromisoformat(today[:10]) - date.fromisoformat(str(a.get("pub_date") or "")[:10])).days
        except ValueError:
            continue
        if not 0 <= age < days:
            continue
        for s in a.get("sources") or []:
            note = (s.get("note") or "") if isinstance(s, dict) else ""
            if note.startswith("data:standing:") and league.get(note.split(":")[2]) == comp:
                return a.get("article_id") or a.get("id") or "?"
    return None


# ---------------------------------------------------------------- (أ) where the side stands
def standing(slug):
    tp = _club(slug)
    comp = tp["league"]
    rip = round_in_play(load("fixtures.json"), comp, REF_TODAY)
    if rip:
        raise NoPack(f"round {rip[0]} of {comp} is being played ({rip[1]} match(es) to come) - "
                     "the table is written when the round is over")
    aid = league_written(load("articles.json"), comp, REF_TODAY)
    if aid:
        raise NoPack(f"the {comp} table was written {STANDING_GAP_D} days ago or less (article {aid}) - "
                     "one standing piece a league, not one a club")
    hit = None
    for c, gname, rows in _tables():
        if c != comp:
            continue
        mine = [r for r in rows if _team_match(tp, {"home": r.get("team"), "away": "", "competition": c})]
        if len(mine) == 1:
            hit = (gname, sorted(rows, key=lambda r: int(r.get("pos") or 0)), mine[0])
            break
    if not hit:
        raise NoPack(f"{tp['name']} has no row in the {comp} table we hold")
    gname, rows, me = hit
    table = [_row(r) for r in rows]
    mine = _row(me)
    if mine["played"] < (3 if gname else MIN_PLAYED):
        raise NoPack(f"{tp['name']} has played {mine['played']} - too early for a standing piece")
    top = table[0]
    above = next((r for r in table if r["pos"] == mine["pos"] - 1), None)
    below = next((r for r in table if r["pos"] == mine["pos"] + 1), None)
    cslug = COMP_SLUG.get(comp, "")
    calc = os.path.exists(os.path.join(HERE, "dist", "calc", f"{cslug}.html"))
    brief = {
        "kind": "data-standing", "club": tp["name"], "club_slug": slug,
        "competition": comp, "competition_ar": comp_label(comp), "group": gname,
        "row": mine, "sides_in_table": len(table), "goal_difference": mine["gf"] - mine["ga"],
        "leader": top if top["team"] != mine["team"] else None,
        "points_behind_leader": top["pts"] - mine["pts"] if top["team"] != mine["team"] else 0,
        "above": above, "points_behind_above": (above["pts"] - mine["pts"]) if above else None,
        "below": below, "points_ahead_of_below": (mine["pts"] - below["pts"]) if below else None,
        "table": table if len(table) <= 6 else [r for r in table if abs(r["pos"] - mine["pos"]) <= 2 or r["pos"] == 1],
        "next_matches": _upcoming(tp, comp),
        "links": {"club": f"{SITE_BASE}/team/{slug}",
                  "table": f"{SITE_BASE}/{'fixtures' if gname else 'standings'}/{cslug}",
                  **({"calc": f"{SITE_BASE}/calc/{cslug}"} if calc else {})},
        "note": "الترتيب من جدول البطولة كما هو في بياناتنا اليوم. لا تكتب ما يحتاجه الفريق للتأهل أو اللقب إلا إن كان مذكورًا هنا.",
    }
    return _finish(brief, f"data:standing:{slug}:{mine['played']}", brief["links"]["table"])


# ---------------------------------------------------------------- (ب) what sets a side apart
def number(league_slug):
    comp = _comp_of(league_slug)
    rows = next((r for c, g, r in _tables() if c == comp and g is None), None)
    if not rows:
        raise NoPack(f"no league table for {comp}")
    table = [_row(r) for r in rows]
    if min(r["played"] for r in table) < MIN_PLAYED:
        raise NoPack(f"{comp}: a side has played fewer than {MIN_PLAYED} matches")

    def alone(key, best, label):
        """The fact only when ONE side holds it; the next two for contrast."""
        order = sorted(table, key=lambda r: (key(r) if best == "min" else -key(r), r["pos"]))
        if key(order[0]) == key(order[1]):
            return None
        return {"fact": label, "team": order[0]["team"], "value": key(order[0]), "played": order[0]["played"],
                "pos": order[0]["pos"],
                "next": [{"team": r["team"], "value": key(r), "played": r["played"]} for r in order[1:3]]}
    facts = [f for f in (
        alone(lambda r: r["ga"], "min", "أقوى دفاع (أقل أهداف في مرماه)"),
        alone(lambda r: r["gf"], "max", "أقوى هجوم (أكثر أهداف)"),
        alone(lambda r: r["won"], "max", "أكثر الفرق فوزًا"),
        alone(lambda r: r["draw"], "max", "أكثر الفرق تعادلًا"),
        alone(lambda r: r["ga"], "max", "أضعف دفاع (أكثر أهداف في مرماه)"),
        alone(lambda r: r["gf"], "min", "أضعف هجوم (أقل أهداف)"),
    ) if f]
    unbeaten = [r for r in table if r["lost"] == 0]
    winless = [r for r in table if r["won"] == 0]
    if len(unbeaten) == 1:
        facts.append({"fact": "الفريق الوحيد بلا هزيمة", "team": unbeaten[0]["team"], "value": 0,
                      "played": unbeaten[0]["played"], "pos": unbeaten[0]["pos"], "next": []})
    if len(winless) == 1:
        facts.append({"fact": "الفريق الوحيد بلا فوز", "team": winless[0]["team"], "value": 0,
                      "played": winless[0]["played"], "pos": winless[0]["pos"], "next": []})
    if not facts:
        raise NoPack(f"{comp}: no number held by one side alone today")
    brief = {
        "kind": "data-number", "competition": comp, "competition_ar": comp_label(comp),
        "sides": len(table), "max_played": max(r["played"] for r in table),
        "facts": facts,
        "rows": {f["team"]: next(r for r in table if r["team"] == f["team"]) for f in facts},
        "links": {"standings": f"{SITE_BASE}/standings/{league_slug}", "fixtures": f"{SITE_BASE}/fixtures/{league_slug}"},
        "note": "اختر حقيقة واحدة وابنِ عليها المقال. الأرقام من جدول الترتيب، وعدد المباريات يختلف بين الفرق: اذكره مع الرقم.",
    }
    return _finish(brief, f"data:number:{league_slug}:{brief['max_played']}", brief["links"]["standings"])


def near_fixture(next_matches, today, days=H2H_DAYS):
    """The pair's fixture when it is `days` away or nearer, else None."""
    from datetime import date
    for m in next_matches or []:
        try:
            gap = (date.fromisoformat((m.get("kickoff") or "")[:10]) - date.fromisoformat(today[:10])).days
        except ValueError:
            continue
        if 0 <= gap <= days:
            return m
    return None


def _game(g, notes):
    return {"date": g["date"], "competition_ar": g["comp"], "home": g["home"], "away": g["away"],
            "home_goals": g["hg"], "away_goals": g["ag"], "note": (notes.get(g["date"]) or {}).get("note") or ""}


def full_angles(H, pair, games, notes, today):
    """What a FULL record says beyond its tally (2026-12-20): every figure the
    long article needs, computed here - the writer adds nothing up."""
    a, b = pair["a"], pair["b"]
    g_ = lambda g: _game(g, notes) if g else None          # noqa: E731
    out = {
        "by_competition": [{"competition_ar": c, "games": n, "wins": {a: wa, b: wb}, "draws": d}
                           for c, n, wa, d, wb in H.by_competition(games, pair)],
        "wins_on_the_pitch": H.played_wins(games, pair, notes),
        "last_win_on_the_pitch": {c: g_(H.last_played_win(games, c, notes)) for c in (a, b)},
        "biggest_win": g_(H.biggest_win(games, notes)),
        "most_goals_game": g_(H.most_goals(games, notes)),
        "goalless_draws": sum(1 for g in games if g["hg"] == g["ag"] == 0 and H.was_played(g, notes)),
    }
    if out["most_goals_game"]:
        out["most_goals_game"]["goals"] = out["most_goals_game"]["home_goals"] + out["most_goals_game"]["away_goals"]
    runs = {}
    for c in (a, b):
        other = b if c == a else a
        un = H.longest_run(games, lambda g, o=other: H.winner(g) != o)
        wn = H.longest_run(games, lambda g, c=c: H.winner(g) == c)
        before, after = H.run_edges(games, un)
        runs[c] = {"unbeaten": {"games": len(un), "from": un[0]["date"] if un else "", "to": un[-1]["date"] if un else "",
                                "wins": sum(1 for g in un if H.winner(g) == c),
                                "draws": sum(1 for g in un if H.winner(g) is None),
                                "game_before": g_(before), "game_that_ended_it": g_(after)},
                   "wins_in_a_row": {"games": len(wn), "from": wn[0]["date"] if wn else "", "to": wn[-1]["date"] if wn else ""}}
    out["longest_runs"] = runs
    so = H.shootouts(games, notes)
    out["shootouts"] = {"count": len(so), "won": {c: sum(1 for _, w in so if w == c) for c in (a, b)},
                        "games": [dict(_game(g, notes), won_the_kicks=w) for g, w in so]}
    last = games[:10]
    t = H.tally(last, pair, notes)
    out["last_ten"] = {"games": len(last), "wins": dict(t["wins"]), "draws": t["draws"]}
    lead, n = H.unbeaten_run(games, pair)
    if lead and n >= 2:
        row = games[:n]
        out["current_run"] = {"club": lead, "games_without_defeat": n,
                              "goals": {c: sum(g["hg"] if g["home"] == c else g["ag"] for g in row
                                               if H.was_played(g, notes)) for c in (a, b)}}
    this = H.season_of(today)
    prev = H.season_of(f"{int(today[:4]) - 1}{today[4:]}")
    seasons = {}
    for label, s in (("this_season", this), ("last_season", prev)):
        gs = [g for g in games if H.season_of(g["date"]) == s]
        ts = H.tally(gs, pair, notes)
        seasons[label] = {"season": s, "meetings": len(gs), "wins": dict(ts["wins"]), "draws": ts["draws"],
                          "games": [_game(g, notes) for g in gs]}
    out["seasons"] = seasons
    for comp, grp, rows in _tables():
        if grp is None:
            both = [_row(r) for r in rows if ar_team(r.get("team") or "") in (a, b)]
            if len(both) == 2:
                out["table_now"] = {"competition_ar": comp_label(comp), "rows": both}
                break
    return out


# ---------------------------------------------------------------- (ج) the meetings we hold
def h2h(pair_slug):
    from site_lib import h2h as H
    pair = next((p for p in H.PAIRS if p["slug"] == pair_slug), None)
    if not pair:
        raise NoPack(f"no pair «{pair_slug}» (see --list)")
    # the games the PAGE counts (2026-12-13): the hand-checked full record
    # when the pair has one. Articles 1354 and 1356 said «15 مواجهة» from the
    # feed while /h2h said 81 and 25.
    history = H.page_history(pair)
    full = H.load_full(pair)
    notes = H.notes_for(pair, history)
    pool = {}
    for m in (load("matches.json") or []) + RA.season_rows(RA.load()):
        if m.get("match_id") and str(m["match_id"]) not in pool:
            pool[str(m["match_id"])] = dict(m, status=m.get("status") or "FINISHED")
    games = H.meetings(pair, history, pool)
    if len(games) < MIN_MEETINGS:
        raise NoPack(f"{pair_slug}: {len(games)} meeting(s) on record, {MIN_MEETINGS} needed")
    if pair.get("a_slug"):
        nxt = [m for m in _upcoming(_club(pair["a_slug"]), n=20) if {m["home"], m["away"]} == {pair["a"], pair["b"]}][:1]
    else:
        # a pair of clubs with no /team page (الهلال والنصر): the fixtures are
        # read by the pair itself. 2026-12-26: its full record was wired and
        # the article could never fire - the next match was looked up only
        # through a club page.
        nxt = sorted(({"home": ar_team(m["home"]), "away": ar_team(m["away"]), "kickoff": m.get("kickoff"),
                       "time": m.get("koff_time"), "competition_ar": comp_label(f.get("competition")),
                       "url": f"{SITE_BASE}/m/{m['match_id']}"}
                      for f in load("fixtures.json") or [] for rd in f.get("rounds") or [] for m in rd.get("matches") or []
                      if (m.get("status") or "").upper() == "UPCOMING" and (m.get("kickoff") or "") >= REF_TODAY
                      and H.is_pair(pair, m.get("home"), m.get("away"), f.get("competition"))),
                     key=lambda m: m.get("kickoff") or "")[:1]
    if not near_fixture(nxt, REF_TODAY):
        raise NoPack(f"{pair_slug}: no match between the two in the next {H2H_DAYS} days - "
                     "their meetings are written when they are about to meet")
    t = H.tally(games, pair, notes)
    a, b = pair["a"], pair["b"]
    brief = {
        "kind": "data-h2h", "pair": pair_slug, "a": a, "b": b,
        "full_record": bool(full.get("games")), "since_note": full.get("since_note") or "",
        "link_text": f"تاريخ مواجهات {a} و{b}",
        "meetings_on_record": len(games), "first_on_record": games[-1]["date"], "last_on_record": games[0]["date"],
        "wins": {a: t["wins"][a], b: t["wins"][b]}, "draws": t["draws"],
        "goals": {a: t["goals"][a], b: t["goals"][b]}, "awarded_results": t["awarded"],
        "games": [_game(g, notes) for g in games[:10]],
        "next_matches": nxt,
        "links": {"h2h": f"{SITE_BASE}/h2h/{pair_slug}"},
        "note": (("هذا سجل راجعناه مباراة بمباراة منذ first_on_record: اكتب «N مباراة منذ <السنة>»، ولا تكتب «عبر التاريخ» "
                  "ولا «في تاريخ المواجهات» - المباريات الأقدم ليست فيه. "
                  if full.get("games") else
                  "هذه آخر المباريات التي نحفظها، وليست السجل التاريخي الكامل: اكتب «في آخر N مواجهة» أو "
                  "«منذ <التاريخ>»، ولا تكتب «في تاريخ المواجهات». ")
                 + "لا تكتب «محفوظة لدى الجون» في العنوان ولا في الملخص. العدد في العنوان هو meetings_on_record "
                 "كما هو - هو نفسه الذي تعرضه صفحة المواجهات. اربط الصفحة (links.h2h) في المتن بالنص link_text. "
                 "نتيجة بقرار إداري تُحسب نتيجةً ولا تُحسب أهدافها. ركلات الترجيح تُحسب تعادلًا."),
    }
    if full.get("games"):
        # the long article (2026-12-20, the owner: «نعتمد على مصادر برة ونجيب
        # المواجهات كلها بين الفريقين ... أكتر من زاوية فى نفس المقال»)
        brief["angles"] = full_angles(H, pair, games, notes, REF_TODAY)
        brief["outside_sources"] = [dict(s) for s in full.get("public_sources") or []]
        brief["note"] += (" هذا سجل كامل: اكتب مقالًا طويلًا من `angles` - بطولة ببطولة (جدول)، أطول سلسلة بلا خسارة "
                          "وما قبلها وما أنهاها، أكبر فوز وأكثر المباريات أهدافًا، ركلات الترجيح، آخر 10 (جدول)، "
                          "الموسم الماضي والحالي، وترتيب الفريقين الآن. كل زاوية فقرة بعنوان، والرقم كما هو في "
                          "الحزمة. اذكر الانتصارات على أرض الملعب (wins_on_the_pitch) بجانب الحصيلة حين توجد نتائج "
                          "بقرار إداري. ضع كل `outside_sources` في sources كما هي (الاسم والرابط) مع data_source - "
                          "السجل جُمع منها، ولا تنسب إليها رقمًا ليس في الحزمة.")
    return _finish(brief, f"data:h2h:{pair_slug}:{len(games)}", brief["links"]["h2h"])


# ---------------------------------------------------------------- (د) when the side scores
def _band(mn):
    try:
        n = int(str(mn).split("+")[0].strip())
    except (TypeError, ValueError):
        return None
    for lo, hi in BANDS:
        if lo <= n <= hi:
            return f"{lo}-{hi}"
    return f"{BANDS[-1][0]}-{BANDS[-1][1]}" if n > 90 else None


def minutes(slug):
    from site_lib.matchdata import _side_of, match_details_for, match_details_index, merge_details
    tp = _club(slug)
    comp = tp["league"]
    by_comp = AN.season_matches(load("fixtures.json"), RA.season_rows(RA.load()) + load("matches_archive.json"))
    idx = match_details_index(merge_details(load("match_details.json"), load("details_archive.json")))
    games = [m for m in by_comp.get(comp) or [] if _team_match(tp, m)]
    bands_f = {f"{lo}-{hi}": 0 for lo, hi in BANDS}
    bands_a = dict(bands_f)
    used = gf = ga = 0
    for m in games:
        m = dict(m, status="FINISHED")
        got = match_details_for(idx, m)
        hs, as_ = int(m.get("home_score") or 0), int(m.get("away_score") or 0)
        if not got:
            continue
        e, flipped = got
        goals = e.get("goals") or []
        if len(goals) != hs + as_:
            continue                       # a goal missing: the match would understate a quarter-hour
        mine = "h" if _team_match(tp, {"home": m.get("home"), "away": "", "competition": comp}) else "a"
        sd = _side_of(flipped)
        bands = [(sd(g.get("side")), _band(g.get("minute"))) for g in goals]
        if any(b is None for _, b in bands):
            continue
        used += 1
        for side, b in bands:
            if side == mine:
                bands_f[b] += 1; gf += 1
            else:
                bands_a[b] += 1; ga += 1
    if used < MIN_MINUTES_MATCHES or used < 0.8 * len(games):
        raise NoPack(f"{tp['name']}: goal minutes for {used} of {len(games)} league matches - not enough")

    def peak(b):
        top = max(b.values())
        ks = [k for k, v in b.items() if v == top]
        return ks[0] if top and len(ks) == 1 else None
    brief = {
        "kind": "data-minutes", "club": tp["name"], "club_slug": slug,
        "competition": comp, "competition_ar": comp_label(comp),
        "matches_counted": used, "matches_played": len(games),
        "goals_for": gf, "goals_against": ga,
        "scored_by_quarter_hour": bands_f, "conceded_by_quarter_hour": bands_a,
        "scored_first_half": sum(bands_f[f"{lo}-{hi}"] for lo, hi in BANDS[:3]),
        "scored_second_half": sum(bands_f[f"{lo}-{hi}"] for lo, hi in BANDS[3:]),
        "conceded_first_half": sum(bands_a[f"{lo}-{hi}"] for lo, hi in BANDS[:3]),
        "conceded_second_half": sum(bands_a[f"{lo}-{hi}"] for lo, hi in BANDS[3:]),
        "most_scoring_quarter_hour": peak(bands_f), "most_conceding_quarter_hour": peak(bands_a),
        "links": {"club": f"{SITE_BASE}/team/{slug}", "numbers": f"{SITE_BASE}/numbers/{COMP_SLUG.get(comp, '')}"},
        "note": ("الوقت بدل الضائع يُحسب مع ربع الساعة الذي قبله (45+2 في 31-45، و90+3 في 76-90). "
                 "الهدف العكسي يُحسب للفريق الذي استفاد منه. اذكر عدد المباريات المحسوبة."),
    }
    return _finish(brief, f"data:minutes:{slug}:{used}", brief["links"]["club"])


# ---------------------------------------------------------------- (هـ) the league's scorers
def scorers(league_slug):
    comp = _comp_of(league_slug)
    rows = next((s.get("scorers") for s in load("scorers.json") or [] if s.get("competition") == comp), None) or []
    rows = [r for r in rows if r.get("name") and int(r.get("goals") or 0) > 0]
    if len(rows) < 5 or int(rows[0].get("goals") or 0) < 3:
        raise NoPack(f"{league_slug}: the scorers list is too short or too early")
    cur = next((f.get("current") for f in load("fixtures.json") or [] if f.get("competition") == comp), None)
    top = [{"rank": i + 1, "name": r["name"], "team": ar_team(r.get("team") or ""), "goals": int(r["goals"])}
           for i, r in enumerate(rows[:SCORERS_N])]
    lead = [r for r in top if r["goals"] == top[0]["goals"]]
    brief = {
        "kind": "data-scorers", "competition": comp, "competition_ar": comp_label(comp), "round": cur,
        "scorers": top, "leaders": lead, "leader_alone": len(lead) == 1,
        "gap_to_second": (top[0]["goals"] - top[1]["goals"]) if len(lead) == 1 else 0,
        "links": {"scorers": f"{SITE_BASE}/scorers/{league_slug}", "table": f"{SITE_BASE}/standings/{league_slug}"},
        "note": ("الأهداف من قائمة الهدافين في بياناتنا اليوم. لا تكتب عدد المباريات التي لعبها اللاعب ولا معدله: "
                 "ليس في الملخص. لاعبان بالعدد نفسه يتقاسمان المركز - لا تقدّم أحدهما على الآخر."),
    }
    return _finish(brief, f"data:scorers:{league_slug}:r{cur}:{top[0]['goals']}", brief["links"]["scorers"])


# ---------------------------------------------------------------- (و) the side's coming matches
def upcoming(slug):
    tp = _club(slug)
    rows = _upcoming(tp, n=UPCOMING_N)
    if len(rows) < UPCOMING_MIN:
        raise NoPack(f"{tp['name']}: {len(rows)} coming match(es) in our data, {UPCOMING_MIN} needed")
    for r in rows:
        if not r.get("time"):
            r["time"] = None                 # the hour is not set yet: say so, never 00:00
    brief = {
        "kind": "data-upcoming", "club": tp["name"], "club_slug": slug,
        "matches": rows, "matches_listed": len(rows),
        "links": {"club": f"{SITE_BASE}/team/{slug}"},
        "note": ("المواعيد بتوقيت القاهرة كما هي في بياناتنا اليوم وقد تتغير. مباراة بلا ساعة (time فارغ) "
                 "تُكتب «لم تُحدَّد الساعة بعد». اربط كل مباراة بصفحتها (url). لا تكتب القناة: ليست في الملخص."),
    }
    return _finish(brief, f"data:upcoming:{slug}:{REF_TODAY[:7]}", brief["links"]["club"])


BUILD = {"standing": standing, "number": number, "h2h": h2h, "minutes": minutes,
         "scorers": scorers, "upcoming": upcoming}


def subject_written(articles, kind, subject, today, days=SUBJECT_GAP_D):
    """(article id, its age in days) of the newest `kind` piece about
    `subject` published in the last `days` days, or None."""
    from datetime import date
    best = None
    for a in articles or []:
        try:
            age = (date.fromisoformat(today[:10]) - date.fromisoformat(str(a.get("pub_date") or "")[:10])).days
        except ValueError:
            continue
        if not 0 <= age < days:
            continue
        for s in a.get("sources") or []:
            parts = ((s.get("note") or "") if isinstance(s, dict) else "").split(":")
            if parts[:3] == ["data", kind, subject] and (best is None or age < best[1]):
                best = (a.get("article_id") or a.get("id") or "?", age)
    return best


def last_piece(articles, kind, subject, today):
    """{article_id, title, days_ago} of the newest `kind` piece about
    `subject`, however old - what the next one must not say again."""
    from datetime import date
    best = None
    for a in articles or []:
        try:
            age = (date.fromisoformat(today[:10]) - date.fromisoformat(str(a.get("pub_date") or "")[:10])).days
        except ValueError:
            continue
        if age < 0:
            continue
        for s in a.get("sources") or []:
            parts = ((s.get("note") or "") if isinstance(s, dict) else "").split(":")
            if parts[:3] == ["data", kind, subject] and (best is None or age < best["days_ago"]):
                best = {"article_id": a.get("article_id") or a.get("id"), "title": a.get("title") or "", "days_ago": age}
    return best


def _soon(m, today, days):
    from datetime import date
    try:
        d = (date.fromisoformat(str(m.get("kickoff") or "")[:10]) - date.fromisoformat(today[:10])).days
    except ValueError:
        return False
    return 0 <= d <= days and (m.get("status") or "").upper() == "UPCOMING"


def next_opponent(tp=None, name=None, comp=None, today=None, days=NEXT_OPP_D):
    """{opponent, kickoff, competition_ar, url} of the side's first match in
    the next `days` days, or None. A curated club (`tp`) is matched the way
    its page matches it, in every competition; a bare Arabic `name` only
    inside `comp`, where the name is one club's."""
    today = today or REF_TODAY
    best = None
    for f in load("fixtures.json") or []:
        if not tp and f.get("competition") != comp:
            continue
        for rd in f.get("rounds") or []:
            for m in rd.get("matches") or []:
                if not _soon(m, today, days):
                    continue
                if tp:
                    if not _team_match(tp, m):
                        continue
                    home = _team_match(tp, {"home": m.get("home"), "away": "", "competition": m.get("competition")})
                else:
                    sides = (ar_team(m.get("home") or ""), ar_team(m.get("away") or ""))
                    if name not in sides:
                        continue
                    home = sides[0] == name
                key = (m.get("kickoff") or "", m.get("koff_time") or "")
                if best is None or key < best[0]:
                    best = (key, {"opponent": ar_team((m.get("away") if home else m.get("home")) or ""),
                                  "kickoff": m.get("kickoff"), "competition_ar": comp_label(m.get("competition")),
                                  "url": f"{SITE_BASE}/m/{m['match_id']}"})
    return best[1] if best else None


def build(kind, subject):
    """The pack, or NoPack - BUILD's function behind the subject's rest."""
    arts = load("articles.json") if kind in GAP_KINDS else None
    if kind in GAP_KINDS:
        hit = subject_written(arts, kind, subject, REF_TODAY)
        if hit:
            raise NoPack(f"«{kind} {subject}» was written {hit[1]} day(s) ago (article {hit[0]}) - "
                         f"the same subject rests {SUBJECT_GAP_D} days")
    brief = BUILD[kind](subject)
    # added AFTER the pack is closed, so neither widens its allowed numbers
    # (2026-12-31, review items 26 and 30)
    if kind in GAP_KINDS and isinstance(brief, dict):
        prev = last_piece(arts, kind, subject, REF_TODAY)
        if prev:
            brief["previous_piece"] = prev
            brief["previous_note"] = ("كُتب هذا الموضوع من قبل بالعنوان المذكور. اختر زاوية أخرى من نفس الحزمة: "
                                      "رقم آخر يتصدر العنوان، لا الرقم نفسه بعد أن زاد.")
    if isinstance(brief, dict) and kind in ("minutes", "standing", "upcoming"):
        try:
            opp = next_opponent(tp=_club(subject))
        except Exception:
            opp = None
        if opp:
            brief["next_opponent"] = opp
    elif isinstance(brief, dict) and kind == "number":
        for f in brief.get("facts") or []:
            opp = next_opponent(name=f.get("team"), comp=brief.get("competition"))
            if opp:
                f["next_opponent"] = opp
    return brief


def covered_keys(articles):
    return {s["note"] for a in articles or [] for s in a.get("sources") or []
            if isinstance(s, dict) and (s.get("note") or "").startswith("data:")}


def catalogue():
    """[(kind, subject, key or None, why not)] - everything that can be asked for today."""
    from site_lib import h2h as H
    out = []
    leagues = sorted({COMP_SLUG[c] for c, g, _ in _tables() if g is None and c in COMP_SLUG})
    subjects_of = {"standing": [t["slug"] for t in TEAM_PAGES], "number": leagues,
                   "h2h": [p["slug"] for p in H.PAIRS], "minutes": [t["slug"] for t in TEAM_PAGES],
                   "scorers": leagues, "upcoming": [t["slug"] for t in TEAM_PAGES]}
    for kind in KINDS:
        subjects = subjects_of[kind]
        for s in subjects:
            try:
                out.append((kind, s, build(kind, s)["data_source"]["note"], ""))
            except NoPack as e:
                out.append((kind, s, None, str(e)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", nargs="?", choices=KINDS)
    ap.add_argument("subject", nargs="?")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--out")
    args = ap.parse_args()
    if args.list:
        done = covered_keys(load("articles.json"))
        for kind, s, key, why in catalogue():
            state = ("covered" if key in done else "open") if key else f"no pack: {why}"
            print(f"{kind:9} {s:22} {state}")
        return 0
    if not args.kind or not args.subject:
        ap.error("a kind and a subject, or --list")
    try:
        brief = build(args.kind, args.subject)
    except NoPack as e:
        print(f"no pack: {e}")
        return 1
    text = json.dumps(brief, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
        print(f"wrote {args.out}: {brief['kind']} / {brief['data_source']['note']}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
