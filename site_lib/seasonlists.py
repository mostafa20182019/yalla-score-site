# -*- coding: utf-8 -*-
"""Two more blocks of a league's numbers page, /numbers/<slug> (2026-12-03,
items 49 and 50 of the rival-sites review).

  month_html     «أرقام <league> في <month>»: the last month that has ended -
                 its matches, goals, the clubs with most points in it, its
                 biggest win and (when the goal lists add up) its scorers.
  ages_html      «أصغر الهدافين» and «أكبر الهدافين» of the season, with the
                 age each player has NOW in the squad list.

Bounded by what can be wrong:
  * the month block counts only the league's finished matches of that month
    and needs MONTH_MIN of them; its scorers are printed only when EVERY one
    of those matches has a goal list that adds up to its score;
  * a scorer gets an age only by his EXACT name in his OWN club's squad, and
    only when one player there has that name. The squad list carries the age
    in whole years as it is today: the column says «عمره الآن», and nothing
    says how old he was when he scored;
  * players of the same age are level: a list never cuts inside an age - the
    whole age comes in, or (past twice the list's length) the whole age stays out;
  * the age lists need the goal lists of MIN_COVER of the season's matches."""
import datetime

from site_lib.matchdata import _side_of, match_details_for, score_pill
from site_lib.names import ar_team_in
from site_lib.text import esc

MONTH_MIN = 8
MONTH_TABLE_PTS = 6      # «الأكثر نقاطًا في الشهر» needs a club that won twice
MAX_LEVEL = 3            # «أكبر فوز»: more matches than this on the same margin and the line is dropped
MIN_COVER = 0.8
TOP = 5
OWN_GOAL = "عكسية"
_MONTHS = ["", "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
           "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def last_month(today):
    """'YYYY-MM' of the month before `today` (a date or 'YYYY-MM-DD')."""
    d = today if isinstance(today, datetime.date) else datetime.date.fromisoformat(str(today)[:10])
    first = d.replace(day=1) - datetime.timedelta(days=1)
    return first.strftime("%Y-%m")


def _finished(games):
    out, seen = [], set()
    for m in games or []:
        if (m.get("status") or "").upper() == "FINISHED" and m.get("home_score") is not None \
                and m.get("match_id") not in seen:
            seen.add(m.get("match_id"))
            out.append(m)
    return out


def _goals(m, md_idx):
    """[(side, player)] of the match without own goals, or None when the list does not add up."""
    got = match_details_for(md_idx, m) if md_idx else None
    if not got:
        return None
    e, flipped = got
    sd = _side_of(flipped)
    gs = [(sd(g.get("side")), (g.get("player") or "").strip(), g.get("tag") or "") for g in e.get("goals") or []]
    try:
        hs, as_ = int(m.get("home_score")), int(m.get("away_score"))
    except (TypeError, ValueError):
        return None
    if sum(1 for g in gs if g[0] == "h") != hs or sum(1 for g in gs if g[0] == "a") != as_ or any(not g[1] for g in gs):
        return None
    return [(s, p) for s, p, tag in gs if tag != OWN_GOAL]


def month_numbers(games, md_idx, ym, comp):
    """The league's numbers of the month `ym`, or None under MONTH_MIN matches."""
    ms = [m for m in _finished(games) if str(m.get("kickoff") or "")[:7] == ym]
    if len(ms) < MONTH_MIN:
        return None
    rows, scorers, whole = {}, {}, True
    goals = 0
    for m in ms:
        hs, as_ = int(m["home_score"]), int(m["away_score"])
        goals += hs + as_
        h, a = ar_team_in(m.get("home"), comp), ar_team_in(m.get("away"), comp)
        for t, f, g in ((h, hs, as_), (a, as_, hs)):
            r = rows.setdefault(t, {"p": 0, "pts": 0, "gf": 0, "ga": 0})
            r["p"] += 1
            r["gf"] += f
            r["ga"] += g
            r["pts"] += 3 if f > g else 1 if f == g else 0
        gs = _goals(m, md_idx)
        if gs is None:
            whole = False
        else:
            for s, p in gs:
                k = (p, h if s == "h" else a)
                scorers[k] = scorers.get(k, 0) + 1
    margin = max(abs(int(m["home_score"]) - int(m["away_score"])) for m in ms)
    table = sorted(rows.items(), key=lambda kv: (-kv[1]["pts"], -(kv[1]["gf"] - kv[1]["ga"]), -kv[1]["gf"], kv[0]))
    # the clubs level with the fifth on points all come in (never a cut inside a tie), up to twice TOP
    edge = table[min(TOP, len(table)) - 1][1]["pts"]
    keep = [t for t in table if t[1]["pts"] >= edge]
    if len(keep) > 2 * TOP:
        keep = [t for t in table if t[1]["pts"] > edge]
    if not keep or keep[0][1]["pts"] < MONTH_TABLE_PTS:
        keep = []
    sc = None
    if whole and scorers:
        srt = sorted(scorers.items(), key=lambda kv: (-kv[1], kv[0][0]))
        e2 = srt[min(TOP, len(srt)) - 1][1]
        sc = [s for s in srt if s[1] >= e2]
        if len(sc) > 2 * TOP:
            sc = [s for s in srt if s[1] > e2]
        sc = [(p, t, n) for (p, t), n in sc]
    return {"ym": ym, "month": _MONTHS[int(ym[5:7])], "n": len(ms), "goals": goals, "avg": round(goals / len(ms), 2),
            "teams": [(t, r["p"], r["pts"], r["gf"], r["ga"]) for t, r in keep],
            "biggest": (lambda b: b if len(b) <= MAX_LEVEL else [])(
                [(ar_team_in(m.get("home"), comp), int(m["home_score"]), int(m["away_score"]), ar_team_in(m.get("away"), comp))
                 for m in ms if margin and abs(int(m["home_score"]) - int(m["away_score"])) == margin]),
            "scorers": sc}


def month_html(nb, label):
    if not nb:
        return ""
    mo = nb["month"]
    out = [f'<section class="minfo" id="nb-month"><h2>أرقام {esc(label)} في {mo}</h2>'
           f'<ul class="ps-nums"><li><b>{nb["n"]}</b><span>المباريات المنتهية في {mo}</span></li>'
           f'<li><b>{nb["goals"]}</b><span>الأهداف</span></li><li><b>{nb["avg"]}</b><span>معدل الأهداف في المباراة</span></li></ul>']
    if nb["teams"]:
        out.append(
            f'<h3 class="tv-comp">الأكثر نقاطًا في {mo}</h3><table class="nb-t"><thead><tr><th>#</th><th class="nb-n">الفريق</th>'
            '<th>لعب</th><th>له</th><th>عليه</th><th>النقاط</th></tr></thead><tbody>'
            + "".join(f'<tr><td>{i + 1}</td><td class="nb-n"><bdi>{esc(t)}</bdi></td><td>{p}</td><td>{gf}</td><td>{ga}</td>'
                      f'<td class="nb-v">{pts}</td></tr>' for i, (t, p, pts, gf, ga) in enumerate(nb["teams"]))
            + '</tbody></table>')
    if nb["scorers"]:
        out.append(f'<h3 class="tv-comp">هدافو {mo}</h3><table class="nb-t"><thead><tr><th class="nb-n">اللاعب</th>'
                   '<th class="nb-n">الفريق</th><th>أهداف</th></tr></thead><tbody>'
                   + "".join(f'<tr><td class="nb-n"><bdi>{esc(p)}</bdi></td><td class="nb-n"><bdi>{esc(t)}</bdi></td>'
                             f'<td class="nb-v">{n}</td></tr>' for p, t, n in nb["scorers"])
                   + '</tbody></table>')
    if nb["biggest"]:
        out.append(f'<h3 class="tv-comp">أكبر فوز في {mo}</h3>'
                   + "".join(f'<p class="ps-g"><bdi>{esc(h)}</bdi> {score_pill(hs, as_, "sc-in")} <bdi>{esc(a)}</bdi></p>'
                             for h, hs, as_, a in nb["biggest"]))
    out.append(f'<p class="hintline">من نتائج مباريات {esc(label)} التي انتهت في {mo} فقط. الأهداف العكسية لا تُحسب لأي لاعب.</p></section>')
    return "".join(out)


def _cut(rows, key, top=TOP):
    """The first `top` rows by `key`, the whole level of the last one included."""
    rows = sorted(rows, key=key)
    if len(rows) <= top:
        return rows
    edge = key(rows[top - 1])[0]
    keep = [r for r in rows if key(r)[0] <= edge]
    if len(keep) > 2 * top:
        keep = [r for r in rows if key(r)[0] < edge]
    return keep


def age_lists(games, md_idx, comp, squad_of):
    """{"young": [row], "old": [row], "n", "of", "known", "scorers"} or None.
    squad_of(comp, raw_team) -> [[num, name, line, age, ...]] or None."""
    fin = _finished(games)
    if not fin or not md_idx:
        return None
    goals, used = {}, 0
    for m in fin:
        gs = _goals(m, md_idx)
        if gs is None:
            continue
        used += 1
        for s, p in gs:
            raw = m.get("home") if s == "h" else m.get("away")
            k = (p, raw)
            goals[k] = goals.get(k, 0) + 1
    if used < MIN_COVER * len(fin) or not goals:
        return None
    rows = []
    for (p, raw), n in goals.items():
        same = [x for x in (squad_of(comp, raw) or []) if len(x) > 3 and (x[1] or "").strip() == p]
        if len(same) == 1 and isinstance(same[0][3], int) and same[0][3] > 0:
            rows.append({"player": p, "team": ar_team_in(raw, comp), "goals": n, "age": same[0][3]})
    if len(rows) < 2 * TOP:
        return None
    young = _cut(rows, lambda r: (r["age"], -r["goals"], r["player"]))
    old = _cut(rows, lambda r: (-r["age"], -r["goals"], r["player"]))
    if not young or not old or young[-1]["age"] >= old[-1]["age"]:
        return None
    return {"young": young, "old": old, "n": used, "of": len(fin), "known": len(rows), "scorers": len(goals)}


def _age_table(rows):
    return ('<table class="nb-t"><thead><tr><th class="nb-n">اللاعب</th><th class="nb-n">الفريق</th><th>عمره الآن</th>'
            '<th>أهدافه</th></tr></thead><tbody>'
            + "".join(f'<tr><td class="nb-n"><bdi>{esc(r["player"])}</bdi></td><td class="nb-n"><bdi>{esc(r["team"])}</bdi></td>'
                      f'<td class="nb-v">{r["age"]}</td><td>{r["goals"]}</td></tr>' for r in rows)
            + '</tbody></table>')


def ages_html(al, label):
    if not al:
        return ""
    return (f'<section class="minfo" id="nb-ages"><h2>أصغر وأكبر الهدافين في {esc(label)} هذا الموسم</h2>'
            f'<h3 class="tv-comp">أصغر الهدافين</h3>{_age_table(al["young"])}'
            f'<h3 class="tv-comp">أكبر الهدافين</h3>{_age_table(al["old"])}'
            f'<p class="hintline">العمر هو عمر اللاعب اليوم كما في قائمة فريقه، بالسنوات الكاملة، وليس عمره يوم سجّل. '
            f'اللاعبون من العمر نفسه متساوون. الأعمار معروفة لـ{al["known"]} من {al["scorers"]} لاعبًا سجّلوا '
            f'في {al["n"]} مباراة محسوبة.</p></section>')
