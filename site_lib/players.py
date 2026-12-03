# -*- coding: utf-8 -*-
"""/player/<athlete id> - a page for each player of a curated club's squad
(2026-12-03, item 62 of the rival-sites review).

A BOUNDED set, on purpose: only the squads of the clubs the site covers in
full (clubs.CURATED_PAGES), as the feed's squad lists them. Everything on the
page is computed from what the site holds:
  * who he is: the squad entry (number, position, age, nationality, photo);
  * his numbers with the club this season: the club's own matches whose
    details carry a line-up for the club's side. A start is his by the feed's
    ATHLETE ID in the eleven - never by a name alone; a substitute's
    appearance, a goal and a card are his by the exact name(s) the feed
    printed for that id (or his squad name when he never started);
  * his goals, each linked to its match.
The page says how many of the club's matches the numbers come from. No
minutes, no assists, no «market value», no career history: we hold none.

Thin pages are kept out of search: a player with fewer than MIN_APPS
appearances in our data gets his page (the squad table links it) but it is
not indexed and not in the sitemap."""
from site_lib.matchdata import _side_of, match_details_for
from site_lib.squad_stats import MIN_RATED, _our_side
from site_lib.squads import POSITION, load as _squads, team_id

MIN_APPS = 3
_WRITTEN = {}            # athlete id -> the club slug whose page was written first


def squad(comp, team):
    """[{id, img, num, name, pos, age, nat}] of the club's squad, or []."""
    tid = team_id(comp, team)
    t = _squads()["teams"].get(str(tid)) if tid else None
    names = _squads().get("countries") or {}
    out = []
    for p in (t or {}).get("p") or []:
        if len(p) < 5 or not p[4] or not str(p[1] or "").strip():
            continue
        out.append({"id": int(p[4]), "img": p[5] if len(p) > 5 and p[5] else 0,
                    "num": p[0] if p[0] is not None else "", "name": " ".join(str(p[1]).split()),
                    "pos": POSITION.get(p[2], ""), "age": p[3] if p[3] else "",
                    "nat": (names.get(str(p[6])) if len(p) > 6 and p[6] else "") or ""})
    return out


def numbers(tp, club_matches, md_idx, players):
    """(matches used, {athlete id: {apps, starts, goals, yellow, red, rating,
    scored: [(match, minute)]}}) for the squad's players."""
    P = {p["id"]: {"apps": 0, "starts": 0, "goals": 0, "yellow": 0, "red": 0, "_rt": [], "scored": [],
                   "_names": {p["name"]}} for p in players}
    used, seen = 0, set()
    for m in club_matches or []:
        if (m.get("status") or "").upper() != "FINISHED" or m.get("match_id") in seen:
            continue
        side = _our_side(tp, m)
        got = match_details_for(md_idx, m) if (side and md_idx) else None
        if not got:
            continue
        e, flipped = got
        feed = ("a" if side == "h" else "h") if flipped else side
        xi = (((e.get("lineups") or {}).get(feed)) or {}).get("xi") or []
        if len(xi) < 11:
            continue
        seen.add(m.get("match_id"))
        used += 1
        sd = _side_of(flipped)
        played = {}                                   # the name printed in THIS match -> athlete id
        for x in xi:
            r = P.get(x.get("aid"))
            nm = " ".join(str(x.get("name") or "").split())
            if not r or not nm:
                continue
            r["apps"] += 1
            r["starts"] += 1
            r["_names"].add(nm)
            played[nm] = x.get("aid")
            if isinstance(x.get("rt"), (int, float)) and x["rt"] > 0:
                r["_rt"].append(float(x["rt"]))
        by_name = {}
        for aid, r in P.items():
            for nm in r["_names"]:
                by_name.setdefault(nm, set()).add(aid)
        only = lambda nm: next(iter(by_name[nm])) if len(by_name.get(nm) or ()) == 1 else None   # noqa: E731
        for s in e.get("subs") or []:
            nm = " ".join(str(s.get("in") or "").split())
            if sd(s.get("side")) != side or nm in played:
                continue
            aid = only(nm)
            if aid:
                P[aid]["apps"] += 1
                played[nm] = aid
        for g in e.get("goals") or []:
            nm = " ".join(str(g.get("player") or "").split())
            if sd(g.get("side")) != side or (g.get("tag") or "") == "عكسية" or nm not in played:
                continue
            P[played[nm]]["goals"] += 1
            P[played[nm]]["scored"].append((m, str(g.get("minute") or "")))
        for c in e.get("cards") or []:
            nm = " ".join(str(c.get("player") or "").split())
            if sd(c.get("side")) != side or nm not in played:
                continue
            P[played[nm]]["red" if (c.get("color") or "") == "r" else "yellow"] += 1
    for r in P.values():
        rt = r.pop("_rt")
        r.pop("_names")
        r["rating"] = f"{sum(rt) / len(rt):.1f}" if len(rt) >= MIN_RATED else ""
    return used, P


def claim(aid, slug):
    """True when this club is the one that writes the player's page (a player
    listed in two squads gets ONE page, the first club's)."""
    return _WRITTEN.setdefault(aid, slug) == slug


def reset():
    _WRITTEN.clear()


def write_pages(tp, league_ar, season, team, club_matches, md_idx, m_all, urls):
    """Write the pages of one curated club's squad. Returns {squad name: url}
    for the players whose name is theirs alone in the squad (the squad table
    links them), and prints one line."""
    from site_lib.config import REF_TODAY, SITE_BASE, SITE_NAME
    from site_lib.dates import fmt_day
    from site_lib.names import ar_team_in, comp_label
    from site_lib.render import Markup, render
    from site_lib.shell import _LASTMOD, foot, head, noindex, write
    from site_lib.stats import _cnt
    from site_lib.urls import breadcrumb_ld, match_url
    ps = squad(tp["league"], team)
    if len(ps) < 11:
        return {}
    used, nums = numbers(tp, club_matches, md_idx, ps)
    import os
    from site_lib.config import DIST
    os.makedirs(os.path.join(DIST, "player"), exist_ok=True)
    name_n = {}
    for p in ps:
        name_n[p["name"]] = name_n.get(p["name"], 0) + 1
    games = lambda n: _cnt(n, "مباراة واحدة", "مباراتين", "مباريات", "مباراة")     # noqa: E731
    out, indexed = {}, 0
    for p in ps:
        if not claim(p["id"], tp["slug"]):
            continue
        r = nums[p["id"]]
        url = f"/player/{p['id']}.html"
        goals = []
        for m, minute in sorted(r["scored"], key=lambda x: str(x[0].get("kickoff")), reverse=True):
            ours_home = _our_side(tp, m) == "h"
            opp = ar_team_in(m.get("away") if ours_home else m.get("home"), m.get("competition"))
            goals.append({"day": fmt_day(str(m.get("kickoff"))[:10]), "opp": opp, "minute": minute,
                          "comp": comp_label(m.get("competition")),
                          "url": Markup(match_url(m)) if (m_all is None or m.get("match_id") in m_all) else ""})
        has_nums = used > 0 and r["apps"] > 0
        title = f"{p['name']}: أرقامه مع {tp['name']} {season}" if has_nums else f"{p['name']} — لاعب {tp['name']}"
        bits = [b for b in (p["pos"], f"{p['age']} سنة" if p["age"] else "", p["nat"]) if b]
        desc = (f"{p['name']}، لاعب {tp['name']}" + (f" ({'، '.join(bits)})" if bits else "")
                + (f": شارك في {games(r['apps'])} وسجّل {_cnt(r['goals'], 'هدفًا واحدًا', 'هدفين', 'أهداف', 'هدفًا')} "
                   f"في مباريات {tp['name']} التي يتابعها الموقع هذا الموسم." if has_nums else "."))
        html = render(
            "player.html",
            page_head=Markup(head(f"{title} | {SITE_NAME}", desc, SITE_BASE + url, active="matches")),
            crumbs_ld=Markup(breadcrumb_ld([("الرئيسية", SITE_BASE + "/"), (tp["name"], f"{SITE_BASE}/team/{tp['slug']}.html"),
                                            (p["name"], SITE_BASE + url)])),
            p=p, photo=Markup(f"/pi/a/{p['img']}/{p['id']}"), club=tp["name"], club_url=Markup(f"/team/{tp['slug']}.html"),
            league=league_ar, season=season, has_nums=has_nums, r=r, used_txt=games(used), apps_txt=games(r["apps"]),
            goals=goals, page_foot=Markup(foot()))
        if has_nums and r["apps"] >= MIN_APPS:
            urls.append(url)
            _LASTMOD[url] = REF_TODAY
            indexed += 1
        else:
            html = noindex(html)
        write(f"player/{p['id']}.html", html)
        if name_n[p["name"]] == 1:
            out[p["name"]] = url
    print(f"  + /player: {tp['name']} - {len(out)} page(s), {indexed} indexed, numbers from {used} match(es)")
    return out
