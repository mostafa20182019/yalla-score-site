# -*- coding: utf-8 -*-
"""Last season's pages - /season/<slug>-<years> (2026-12-03, item 51 of the
rival-sites review: «ترتيب الدوري الإنجليزي الموسم الماضي» has no page of
ours, and data/season_prev holds every result of the big five's last season).

The file is RESULTS only (date, home, away, score), so everything here is
computed from them, and the page says so:
  * the table is the results added up. It knows nothing of a points deduction
    by a league's committee, so the page never says «البطل» - it says who
    finished top of the table of results, and states the limit in a line;
  * clubs level on points are split by the league's own order of criteria
    (ORDER): head-to-head first in Spain and Italy, goal difference first
    elsewhere. A pair still level after every criterion this file can
    compute is listed in `level` and the page says the two are level;
  * a season that is not whole (a match missing, a club short of a match, a
    name with no Arabic spelling) gets NO page."""
import glob
import json
import os

from site_lib.config import DATA

PREV_DIR = os.path.join(DATA, "season_prev")
# the clubs that left the division: no current-season spelling to lean on
ARABIC = {
    "VfL Wolfsburg": "فولفسبورج", "FC St. Pauli 1910": "سانت باولي", "1. FC Heidenheim 1846": "هايدنهايم",
    "FC Nantes": "نانت", "FC Metz": "ميتز",
    "Girona FC": "جيرونا", "RCD Mallorca": "ريال مايوركا", "Real Oviedo": "ريال أوفييدو",
    "Burnley FC": "بيرنلي", "Wolverhampton Wanderers FC": "وولفرهامبتون", "West Ham United FC": "وست هام يونايتد",
    "Hellas Verona FC": "هيلاس فيرونا", "AC Pisa 1909": "بيزا", "US Cremonese": "كريمونيزي",
}
# head-to-head before goal difference
H2H_FIRST = ("Primera Division", "Serie A")
READY = {}               # {competition: {"url", "years"}} - filled once by build_site


def years(season):
    return f"{season}/{season + 1}"


def url_of(slug, season):
    return f"/season/{slug}-{season}-{str(season + 1)[2:]}.html"


def name_of(raw, comp, ar_team_in):
    nm = ARABIC.get(raw) or ar_team_in(raw, comp)
    return None if (not nm or nm == raw) else nm


def _row():
    return {"p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "pts": 0}


def _add(rows, m):
    h, a, hs, as_ = m["home"], m["away"], m["home_score"], m["away_score"]
    for t, f, g in ((h, hs, as_), (a, as_, hs)):
        r = rows.setdefault(t, _row())
        r["p"] += 1
        r["gf"] += f
        r["ga"] += g
        r["w" if f > g else "d" if f == g else "l"] += 1
        r["pts"] += 3 if f > g else 1 if f == g else 0


def _mini(teams, matches):
    rows = {t: _row() for t in teams}
    for m in matches:
        if m["home"] in rows and m["away"] in rows:
            _add(rows, m)
    return rows


def table(matches, comp):
    """([row], [[team, team ...]]) - the table of the results, and the groups
    still level after every criterion."""
    rows = {}
    for m in matches:
        _add(rows, m)
    overall = lambda t: (rows[t]["gf"] - rows[t]["ga"], rows[t]["gf"])       # noqa: E731
    by_pts = {}
    for t, r in rows.items():
        by_pts.setdefault(r["pts"], []).append(t)
    order, level = [], []
    for pts in sorted(by_pts, reverse=True):
        grp = by_pts[pts]
        if len(grp) > 1 and comp in H2H_FIRST:
            mini = _mini(grp, matches)
            key = lambda t: (mini[t]["pts"], mini[t]["gf"] - mini[t]["ga"]) + overall(t)   # noqa: E731
        else:
            key = overall
        grp = sorted(grp, key=lambda t: key(t), reverse=True)
        i = 0
        while i < len(grp):
            same = [t for t in grp[i:] if key(t) == key(grp[i])]
            if len(same) > 1:
                level.append(same)
            i += len(same)
        order += grp
    out = []
    for i, t in enumerate(order):
        r = rows[t]
        out.append(dict(r, team=t, pos=i + 1, gd=r["gf"] - r["ga"]))
    return out, level


def numbers(matches):
    """The season in numbers, from the results alone."""
    n = len(matches)
    goals = sum(m["home_score"] + m["away_score"] for m in matches)
    hw = sum(1 for m in matches if m["home_score"] > m["away_score"])
    dr = sum(1 for m in matches if m["home_score"] == m["away_score"])
    margin = max(abs(m["home_score"] - m["away_score"]) for m in matches)
    most = max(m["home_score"] + m["away_score"] for m in matches)
    return {"n": n, "goals": goals, "avg": round(goals / n, 2) if n else 0, "home": hw, "draw": dr, "away": n - hw - dr,
            "biggest": [m for m in matches if abs(m["home_score"] - m["away_score"]) == margin],
            "most": [m for m in matches if m["home_score"] + m["away_score"] == most],
            "nil": sum(1 for m in matches if m["home_score"] == m["away_score"] == 0)}


def whole(doc):
    """The season's matches when the file is a whole double round-robin, else None."""
    ms = [m for m in doc.get("matches") or []
          if isinstance(m.get("home_score"), int) and isinstance(m.get("away_score"), int) and m.get("home") and m.get("away")]
    teams = {m["home"] for m in ms} | {m["away"] for m in ms}
    k = len(teams)
    if k < 10 or len(ms) != k * (k - 1) or len({(m["home"], m["away"]) for m in ms}) != len(ms):
        return None
    return ms


def load_all(prev_dir=None):
    """[{competition, season, matches}] for every whole season on disk."""
    out = []
    for f in sorted(glob.glob(os.path.join(prev_dir or PREV_DIR, "*.json"))):
        try:
            with open(f, encoding="utf-8") as fh:
                doc = json.load(fh)
        except Exception:  # noqa: BLE001 - an unreadable file is a missing season
            continue
        ms = whole(doc) if isinstance(doc, dict) else None
        if ms and doc.get("competition") and isinstance(doc.get("season"), int):
            out.append({"competition": doc["competition"], "season": doc["season"], "matches": ms})
    return out


def set_ready(comp_slug, ar_team_in, prev_dir=None):
    """Fill READY with the seasons that will get a page; returns the list for the page builder."""
    READY.clear()
    out = []
    for s in load_all(prev_dir):
        comp, slug = s["competition"], comp_slug.get(s["competition"])
        teams = {m["home"] for m in s["matches"]} | {m["away"] for m in s["matches"]}
        names = {t: name_of(t, comp, ar_team_in) for t in teams}
        if not slug or not all(names.values()) or len(set(names.values())) != len(names):
            continue
        s.update(slug=slug, names=names, url=url_of(slug, s["season"]), years=years(s["season"]))
        READY[comp] = {"url": s["url"], "years": s["years"]}
        out.append(s)
    return out
