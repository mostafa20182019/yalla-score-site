# -*- coding: utf-8 -*-
"""/search.json - what the home page's search box looks in (2026-12-03, item
43 of the rival-sites review: the box only filtered the day's rows, so a club
that does not play today «was not on the site»).

One flat list, [[kind, name, url, extra]]:
  0  a club with a page            -> its page
  1  a competition                 -> its table, or its fixtures when it has no table
  2  a pair with a meetings page   -> /h2h/<slug>
  3  a player                      -> his club's page (extra = the club)

Bounded by what exists: a club, a pair and a competition are listed only when
their page was WRITTEN in this build (the file is on disk), and a player only
when his club has a page - the hit must land somewhere that names him. The
squads are the feed's (data/squads.json); national-team squads are left out
(a player would show twice, under a club and a country, the second with no
page to land on)."""
import os

from site_lib.config import DIST

KIND_CLUB, KIND_COMP, KIND_PAIR, KIND_PLAYER = 0, 1, 2, 3


def _there(rel):
    return os.path.exists(os.path.join(DIST, rel.lstrip("/")))


def clubs(team_pages):
    return [[KIND_CLUB, tp["name"], f"/team/{tp['slug']}", ""]
            for tp in team_pages if tp.get("name") and _there(f"team/{tp['slug']}.html")]


def comps(comp_slug, label_of):
    out, seen = [], set()
    for comp, slug in comp_slug.items():
        url = next((u for u in (f"/standings/{slug}.html", f"/fixtures/{slug}.html") if _there(u)), None)
        label = label_of(comp)
        if url and label and label not in seen:
            seen.add(label)
            out.append([KIND_COMP, label, url[:-5], ""])
    return out


def pairs(all_pairs):
    return [[KIND_PAIR, f"{p['a']} و{p['b']}", f"/h2h/{p['slug']}", ""]
            for p in all_pairs if p.get("slug") and _there(f"h2h/{p['slug']}.html")]


def players(squads, team_pages, team_match, nt_comps=()):
    """Every player of a club that has a page, once (a club in two
    competitions has one squad id)."""
    teams = (squads or {}).get("teams") or {}
    club_of = {}
    for comp, names in ((squads or {}).get("ix") or {}).items():
        if comp in nt_comps:
            continue
        for raw, tid in (names or {}).items():
            if str(tid) in club_of:
                continue
            tp = next((t for t in team_pages if team_match(t, {"home": raw, "away": "", "competition": comp})), None)
            if tp and _there(f"team/{tp['slug']}.html"):
                club_of[str(tid)] = tp
    out, seen = [], set()
    for tid, tp in club_of.items():
        for p in (teams.get(tid) or {}).get("p") or []:
            name = (p[1] if len(p) > 1 else "") or ""
            name = name.strip()
            if name and (name, tp["slug"]) not in seen:
                seen.add((name, tp["slug"]))
                out.append([KIND_PLAYER, name, f"/team/{tp['slug']}", tp["name"]])
    return out
