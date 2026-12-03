# -*- coding: utf-8 -*-
"""«تشكيلة الجولة» on a league's round page (2026-12-03, item 48 of the
rival-sites review).

The eleven are the highest-RATED starters of the round, a line at a time
(1 goalkeeper, 4 defenders, 3 midfielders, 3 forwards). The rating is the
feed's (365scores) and the page says so; it is nobody's official team of the
week, and the heading says «الأعلى تقييمًا», never «الأفضل».

Shown only when the round can carry it:
  * every match of the round is finished and has its details;
  * every match has two elevens with at least MIN_RATED of the 22 rated -
    measured 2026-12-03: Egypt 40/40, Turkey 70/70, Saudi Arabia 54/58, and
    none in the leagues the feed does not rate (no block there);
  * a starter is placed by the line the feed gives him; a starter without a
    line cannot be picked;
  * a tie on the rating at the edge of a line is settled by the match result
    of the player's side (win, draw, loss), then by his goals in the match,
    then by name - and the block says so."""
from site_lib.matchdata import _side_of, match_details_for
from site_lib.names import ar_team_in
from site_lib.text import esc

MIN_RATED = 20
LINES = (("الهجوم", 3, "الهجوم"), ("الوسط", 3, "الوسط"), ("الدفاع", 4, "الدفاع"), ("حارس مرمى", 1, "حراسة المرمى"))


def players(ms, md_idx, comp):
    """Every rated starter of the round, or None when the round is not whole."""
    out = []
    for m in ms or []:
        if (m.get("status") or "").upper() != "FINISHED":
            return None
        got = match_details_for(md_idx, m) if md_idx else None
        if not got:
            return None
        e, flipped = got
        try:
            hs, as_ = int(m.get("home_score")), int(m.get("away_score"))
        except (TypeError, ValueError):
            return None
        sd = _side_of(flipped)
        goals = {}
        for g in e.get("goals") or []:
            if (g.get("tag") or "") != "عكسية":
                k = (sd(g.get("side")), (g.get("player") or "").strip())
                goals[k] = goals.get(k, 0) + 1
        rated = 0
        rows = []
        for side, raw, opp, gf, ga in (("h", m.get("home"), m.get("away"), hs, as_), ("a", m.get("away"), m.get("home"), as_, hs)):
            feed = ("a" if side == "h" else "h") if flipped else side
            xi = (((e.get("lineups") or {}).get(feed)) or {}).get("xi") or []
            if len(xi) != 11:
                return None
            for p in xi:
                name, rt = (p.get("name") or "").strip(), p.get("rt")
                if isinstance(rt, (int, float)) and rt > 0:
                    rated += 1
                    if name and p.get("pos"):
                        rows.append({"name": name, "pos": p["pos"], "rt": float(rt), "team": ar_team_in(raw, comp),
                                     "opp": ar_team_in(opp, comp), "res": 2 if gf > ga else 1 if gf == ga else 0,
                                     "goals": goals.get((side, name), 0)})
        if rated < MIN_RATED:
            return None
        out += rows
    return out or None


def best(ms, md_idx, comp):
    """[(line label, [player])] - the eleven, attack first - or None."""
    pool = players(ms, md_idx, comp)
    if not pool:
        return None
    out = []
    for pos, n, label in LINES:
        line = sorted((p for p in pool if p["pos"] == pos), key=lambda p: (-p["rt"], -p["res"], -p["goals"], p["name"]))
        if len(line) < n:
            return None
        out.append((label, line[:n]))
    return out


def html(ms, md_idx, comp, n, label):
    team = best(ms, md_idx, comp)
    if not team:
        return ""
    rows = []
    for line, ps in team:
        rows.append('<div class="rt-line" aria-label="' + esc(line) + '">' + "".join(
            f'<div class="rt-p"><b class="rt-r">{p["rt"]:.1f}</b><span class="rt-n"><bdi>{esc(p["name"])}</bdi></span>'
            f'<small>{esc(p["team"])}</small></div>' for p in ps) + '</div>')
    return (f'<section class="minfo rt" id="rd-team"><h2>تشكيلة الجولة {n} من {esc(label)}: الأعلى تقييمًا</h2>'
            f'<div class="rt-pitch">{"".join(rows)}</div>'
            '<p class="hintline">الأعلى تقييمًا بين الأساسيين في كل خط (حارس، 4 مدافعين، 3 لاعبي وسط، 3 مهاجمين). '
            'التقييم من 365scores، وعند التساوي يُقدَّم لاعب الفريق صاحب النتيجة الأفضل ثم الأكثر تسجيلًا.</p></section>')
