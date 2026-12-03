# -*- coding: utf-8 -*-
"""Two blocks of a match page, both COMPUTED from the match details the site
already holds (2026-12-03, items 36 and 37 of the rival-sites review).

  xi_diff_html      «تغييرات التشكيل»: who came into a side's starting eleven
                    and who went out of it, against the side's match before in
                    the SAME competition. Never a reason (injury, suspension,
                    rest): the feed does not say why, so the page does not.
  scorers_html      «هدافو الفريقين»: each side's top scorers in this
                    competition this season, before the match.

Both are bounded by what can be wrong:
  * a side is keyed by (competition, name) - «الأهلي» of Egypt and of Saudi
    Arabia never meet in one key, and a line-up is compared only with the
    same club's line-up in the same competition;
  * a comparison needs two full elevens that share MIN_SHARED players - a
    wrong pairing shows nothing instead of «11 تغييرًا»;
  * a side's scorers are printed only when EVERY finished match of the side
    in the competition has details whose goals add up to its score, AND the
    official table agrees that these are all its matches (the same number
    played, the same goals scored). Our own pool can be short - the Turkish
    league held 7 of Galatasaray's 13 matches on 2026-12-03 - and a list
    from half a season would be a wrong list. A competition without a table
    (a cup, a group stage) shows nothing.
"""
from site_lib.matchdata import _side_of, match_details_for
from site_lib.names import ar_team_in
from site_lib.text import esc

MIN_SHARED = 5           # two elevens of one club share at least this many starters
TOP_SCORERS = 3
OWN_GOAL = "عكسية"


def _key(comp, raw):
    return (comp or "", (ar_team_in(raw, comp) or "").strip())


def _xi(e, flipped, side):
    feed = ("a" if side == "h" else "h") if flipped else side
    out = []
    for p in ((((e.get("lineups") or {}).get(feed)) or {}).get("xi") or []):
        name = (p.get("name") or "").strip()
        if name:
            out.append((str(p.get("aid") or name), name))
    return out


def build(fin_all, md_idx):
    """One pass over the season's finished matches. Returns
    {"xi": {(comp, team): [(kickoff, opponent, [(id, name) * 11]) ...]},
     "sc": {(comp, team): {player: goals}},      # only sides whose every match adds up
     "n":  {(comp, team): finished matches}}."""
    xi, sc, n, gf, broken = {}, {}, {}, {}, set()
    for m in fin_all or []:
        comp = m.get("competition")
        kh, ka = _key(comp, m.get("home")), _key(comp, m.get("away"))
        try:
            hs, as_ = int(m.get("home_score")), int(m.get("away_score"))
        except (TypeError, ValueError):
            continue
        n[kh] = n.get(kh, 0) + 1
        n[ka] = n.get(ka, 0) + 1
        gf[kh] = gf.get(kh, 0) + hs
        gf[ka] = gf.get(ka, 0) + as_
        got = match_details_for(md_idx, m) if md_idx else None
        if not got:
            broken.update((kh, ka))
            continue
        e, flipped = got
        sd = _side_of(flipped)
        goals = [(sd(g.get("side")), (g.get("player") or "").strip(), g.get("tag") or "") for g in (e.get("goals") or [])]
        # a goal counts for the side it was scored FOR; an own goal has no scorer of that side
        if sum(1 for s, _, _ in goals if s == "h") != hs or sum(1 for s, _, _ in goals if s == "a") != as_ \
                or any(not p for _, p, _ in goals):
            broken.update((kh, ka))
        else:
            for s, p, tag in goals:
                if tag != OWN_GOAL:
                    d = sc.setdefault(kh if s == "h" else ka, {})
                    d[p] = d.get(p, 0) + 1
        for side, k, opp in (("h", kh, ka), ("a", ka, kh)):
            eleven = _xi(e, flipped, side)
            if len(eleven) == 11:
                xi.setdefault(k, []).append((str(m.get("kickoff") or "")[:10], opp[1], eleven))
    for k in broken:
        sc.pop(k, None)
    for rows in xi.values():
        rows.sort(key=lambda r: r[0])
    return {"xi": xi, "sc": sc, "n": n, "gf": gf, "whole": {k for k in n if k not in broken}}


def _changes(n):
    return ("تغيير واحد" if n == 1 else "تغييران" if n == 2 else f"{n} تغييرات" if n <= 10 else f"{n} تغييرًا")


def xi_diff(idx, m, e, flipped):
    """[{team, opp, date, n, came, left}] for the sides that can be compared."""
    out = []
    comp, day = m.get("competition"), str(m.get("kickoff") or "")[:10]
    for side, raw in (("h", m.get("home")), ("a", m.get("away"))):
        now = _xi(e, flipped, side)
        if len(now) != 11:
            continue
        k = _key(comp, raw)
        prev = [r for r in (idx.get("xi") or {}).get(k, []) if r[0] < day]
        if not prev:
            continue
        p_day, p_opp, before = prev[-1]
        ids_now, ids_before = {i for i, _ in now}, {i for i, _ in before}
        if len(ids_now & ids_before) < MIN_SHARED:
            continue
        out.append({"team": k[1], "opp": p_opp, "date": p_day, "n": len(ids_now - ids_before),
                    "came": [nm for i, nm in now if i not in ids_before],
                    "left": [nm for i, nm in before if i not in ids_now]})
    return out


def xi_diff_html(idx, m, e, flipped, day_txt=lambda d: d):
    rows = xi_diff(idx, m, e, flipped)
    if not rows:
        return ""
    parts = []
    for r in rows:
        when = f"أمام {esc(r['opp'])} ({esc(day_txt(r['date']))})"
        if not r["n"]:
            parts.append(f'<p class="xd-line"><b>{esc(r["team"])}</b>: التشكيل الأساسي نفسه الذي بدأ به مباراته السابقة في البطولة {when}.</p>')
            continue
        parts.append(f'<p class="xd-line"><b>{esc(r["team"])}</b>: {_changes(r["n"])} عن تشكيل مباراته السابقة في البطولة {when}.</p>'
                     '<ul class="xd-list">'
                     f'<li><span class="xd-in">دخل</span> {"، ".join(esc(x) for x in r["came"])}</li>'
                     f'<li><span class="xd-out">خرج</span> {"، ".join(esc(x) for x in r["left"])}</li>'
                     '</ul>')
    return ('<section class="minfo xi-diff" id="mp-xidiff"><h2>تغييرات التشكيل الأساسي</h2>' + "".join(parts)
            + '<p class="hintline">مقارنة بين التشكيلين الأساسيين فقط، من بيانات المباراتين.</p></section>')


def _goals(n):
    return ("هدف واحد" if n == 1 else "هدفان" if n == 2 else f"{n} أهداف" if n <= 10 else f"{n} هدفًا")


def _table_agrees(idx, k, table):
    for r in table or []:
        if _key(k[0], r.get("team")) == k:
            return r.get("played") == idx["n"].get(k) and r.get("gf") == idx["gf"].get(k)
    return False


def top_scorers(idx, comp, raw, table=None, top=TOP_SCORERS):
    """[(player, goals)] of the side, or None when its numbers are not whole
    or the official `table` (standings rows) does not agree with them.
    Players level on the last place shown are all shown (never a cut inside a tie),
    up to twice `top`; a longer tie drops that whole level."""
    k = _key(comp, raw)
    if k not in idx.get("whole", ()) or not idx["n"].get(k) or not _table_agrees(idx, k, table):
        return None
    rows = sorted((idx.get("sc") or {}).get(k, {}).items(), key=lambda t: (-t[1], t[0]))
    if len(rows) > top:
        edge = rows[top - 1][1]
        keep = [r for r in rows if r[1] >= edge]
        rows = keep if len(keep) <= 2 * top else [r for r in rows if r[1] > edge]
    return rows


def scorers_html(idx, m, comp_label, table=None):
    comp = m.get("competition")
    sides = []
    for raw in (m.get("home"), m.get("away")):
        rows = top_scorers(idx, comp, raw, table)
        if rows is None:
            return ""
        sides.append((_key(comp, raw)[1], rows, idx["n"][_key(comp, raw)]))
    if not any(rows for _, rows, _ in sides):
        return ""
    cols = []
    for team, rows, played in sides:
        body = ("".join(f'<li><bdi>{esc(p)}</bdi><b>{g}</b></li>' for p, g in rows)
                if rows else '<li class="sd-none">لم يسجل أي لاعب بعد</li>')
        cols.append(f'<div class="sd-col"><h3>{esc(team)}</h3><ol class="sd-list">{body}</ol>'
                    f'<p class="sd-n">من {played} {"مباراة" if played > 10 or played == 1 else "مباريات" if played > 2 else "مباراتين"}</p></div>')
    return (f'<section class="minfo sd-sc" id="mp-scorers"><h2>هدافو الفريقين في {esc(comp_label)} هذا الموسم</h2>'
            f'<div class="sd-cols">{"".join(cols)}</div>'
            '<p class="hintline">الأهداف العكسية لا تُحسب لأي لاعب.</p></section>')
