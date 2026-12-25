# -*- coding: utf-8 -*-
"""«مركز الفريق بعد كل مباراة» - a club's place in its league's table after
each league match it played, as a small line (2026-12-03, item 54 of the
rival-sites review).

Computed from the season's results and nothing else: after the club's k-th
league match, the table is every league result up to the end of that day.

Bounded by what can be wrong:
  * a «round» is not used - postponed matches make «after round 7» mean two
    things. The step is the club's own match, the table is that day's;
  * clubs level on points are ordered by goal difference then goals scored,
    and clubs level on all three SHARE the higher place. The block says so;
  * the line is drawn only when the count closes on the league's own table:
    the club's matches, points and goals equal its row there, and the place
    the results give today is the place the table gives (or the club shares
    it). One number off and there is no line;
  * under MIN_GAMES matches a line says nothing."""
from site_lib.text import _lam, esc

MIN_GAMES = 5


def _fin(games):
    out, seen = [], set()
    for m in games or []:
        if (m.get("status") or "").upper() != "FINISHED" or not m.get("kickoff"):
            continue
        try:
            hs, as_ = int(m.get("home_score")), int(m.get("away_score"))
        except (TypeError, ValueError):
            continue
        k = m.get("match_id") or (m.get("home"), m.get("away"), m.get("kickoff"))
        if k in seen:
            continue
        seen.add(k)
        out.append((str(m["kickoff"])[:10], m.get("home"), m.get("away"), hs, as_))
    return sorted(out)


def steps(games, team):
    """[{"k", "date", "pos", "of", "pts", "share"}] - one per league match of `team`."""
    fin = _fin(games)
    teams = {m.get("home") for m in games or []} | {m.get("away") for m in games or []}
    teams.discard(None)
    if team not in teams:
        return []
    rows = {t: [0, 0, 0, 0] for t in teams}          # pts, gf, ga, played
    out, i, k = [], 0, 0
    days = [d for d, h, a, _, _ in fin if team in (h, a)]
    for day in days:
        while i < len(fin) and fin[i][0] <= day:
            _, h, a, hs, as_ = fin[i]
            for t, f, g in ((h, hs, as_), (a, as_, hs)):
                r = rows[t]
                r[0] += 3 if f > g else 1 if f == g else 0
                r[1] += f
                r[2] += g
                r[3] += 1
            i += 1
        key = lambda t: (rows[t][0], rows[t][1] - rows[t][2], rows[t][1])       # noqa: E731
        mine = key(team)
        k += 1
        out.append({"k": k, "date": day, "pos": 1 + sum(1 for t in teams if key(t) > mine), "of": len(teams),
                    "pts": rows[team][0], "gf": rows[team][1], "ga": rows[team][2], "played": rows[team][3],
                    "share": sum(1 for t in teams if key(t) == mine)})
    return out


def today(games, team):
    """The club's step over EVERY result held - other clubs play after its last match."""
    fin = _fin(games)
    teams = {m.get("home") for m in games or []} | {m.get("away") for m in games or []}
    teams.discard(None)
    if team not in teams:
        return None
    rows = {t: [0, 0, 0, 0] for t in teams}
    for _, h, a, hs, as_ in fin:
        for t, f, g in ((h, hs, as_), (a, as_, hs)):
            r = rows[t]
            r[0] += 3 if f > g else 1 if f == g else 0
            r[1] += f
            r[2] += g
            r[3] += 1
    key = lambda t: (rows[t][0], rows[t][1] - rows[t][2], rows[t][1])           # noqa: E731
    mine = key(team)
    return {"pos": 1 + sum(1 for t in teams if key(t) > mine), "share": sum(1 for t in teams if key(t) == mine),
            "pts": rows[team][0], "gf": rows[team][1], "ga": rows[team][2], "played": rows[team][3]}


def closes(now, srow):
    """Does the count agree with the league table's own row for the club?
    `now` is today(): the table changes after the club's last match too."""
    if not now or not srow:
        return False
    last = now
    try:
        if (int(srow.get("played")), int(srow.get("pts")), int(srow.get("gf")), int(srow.get("ga"))) != \
                (last["played"], last["pts"], last["gf"], last["ga"]):
            return False
        pos = int(srow.get("pos"))
    except (TypeError, ValueError):
        return False
    return last["pos"] <= pos < last["pos"] + last["share"]


def line_html(st, name, league_ar, srow, now=None):
    if len(st) < MIN_GAMES or not closes(now, srow):
        return ""
    n, of = len(st), st[0]["of"]
    w, h, px, py = 320.0, 120.0, 16.0, 14.0
    # the first match on the RIGHT: the page reads right to left
    x = lambda k: round(w - px - (k - 1) * (w - 2 * px) / max(n - 1, 1), 1)      # noqa: E731
    y = lambda p: round(py + (p - 1) * (h - 2 * py) / max(of - 1, 1), 1)         # noqa: E731
    pts = " ".join(f"{x(s['k'])},{y(s['pos'])}" for s in st)
    best = min(s["pos"] for s in st)
    worst = max(s["pos"] for s in st)
    best_k = [s["k"] for s in st if s["pos"] == best]
    dots = "".join(f'<circle cx="{x(s["k"])}" cy="{y(s["pos"])}" r="{4 if s is st[-1] else 2.5}"/>' for s in st)
    now = int(srow.get("pos"))
    svg = (f'<svg class="pl-svg" viewBox="0 0 {int(w)} {int(h)}" role="img" '
           f'aria-label="{esc(f"مركز {name} بعد كل مباراة من {n} مباريات")}">'
           f'<line class="pl-g" x1="{px}" y1="{y(1)}" x2="{w - px}" y2="{y(1)}"/>'
           f'<line class="pl-g" x1="{px}" y1="{y(of)}" x2="{w - px}" y2="{y(of)}"/>'
           f'<polyline class="pl-l" points="{pts}"/>{dots}</svg>')
    again = f' (بعد مباراته رقم {best_k[0]})' if len(best_k) == 1 and best != now else ""
    return (f'<section class="minfo pl" id="club-posline"><h2>مركز {esc(name)} في {esc(league_ar)} بعد كل مباراة</h2>'
            f'<div class="pl-box"><span class="pl-top">الأول</span>{svg}<span class="pl-bot">{of}</span></div>'
            f'<ul class="ps-nums"><li><b>{now}</b><span>المركز الآن بعد {n} مباراة</span></li>'
            f'<li><b>{best}</b><span>أفضل مركز{again}</span></li>'
            f'<li><b>{worst}</b><span>أدنى مركز</span></li></ul>'
            f'<p class="hintline">الخط من اليمين: المباراة الأولى، إلى اليسار: آخر مباراة. المركز محسوب من نتائج {esc(league_ar)} '
            f'حتى نهاية يوم كل مباراة {esc(_lam(name))}، وقد يتغير بعدها بنتائج غيره. المتساوون في النقاط يُرتَّبون هنا بفارق الأهداف ثم الأهداف المسجلة، '
            f'ومن تساووا فيها كلها يشتركون في المركز الأعلى.</p></section>')
