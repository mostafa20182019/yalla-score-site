# -*- coding: utf-8 -*-
"""The rows of /abroad (site_pages/abroad.py says what the page is and what it
never claims). Pure functions: the page builder hands them the pools."""
from site_lib.clubs import TEAM_PAGES
from site_lib.dates import day_month
from site_lib.names import _team_match, comp_label
from site_lib.text import _lam


def _goals(n):
    return ("هدفًا واحدًا" if n == 1 else "هدفين" if n == 2 else f"{n} أهداف" if n <= 10 else f"{n} هدفًا")


def _matches(n):
    return ("مباراة واحدة" if n == 1 else "مباراتين" if n == 2 else f"{n} مباريات" if n <= 10 else f"{n} مباراة")


def _club_url(raw, comp):
    for tp in TEAM_PAGES:
        if _team_match(tp, {"home": raw, "away": "", "competition": comp}):
            return f"/team/{tp['slug']}.html"
    return ""


def player_rows(players, pool, upcoming, pages, side_names):
    """One dict a listed player. pool = finished matches (with goals),
    upcoming = matches to come, pages = ids that have a /m page,
    side_names(m) -> (home, away) as the site names them."""
    has = {str(i) for i in pages or ()}
    out = []
    for p in players:
        name, team = p["name"].strip(), p["team"].strip()
        res, goals, raw, comp = [], 0, "", ""
        for m in pool:
            h, a = side_names(m)
            side = "h" if h == team else "a" if a == team else None
            if not side:
                continue
            res.append((m, side, a if side == "h" else h))
            raw, comp = (m.get("home") if side == "h" else m.get("away")) or "", m.get("competition") or ""
            goals += sum(1 for g in (m.get("goals") or [])
                         if g.get("side") == side and (g.get("player") or "").strip() == name)
        res.sort(key=lambda t: (str(t[0].get("kickoff") or ""), t[0].get("koff_time") or ""))
        nxt = sorted(((m, a if h == team else h) for m in upcoming for h, a in [side_names(m)] if team in (h, a)),
                     key=lambda t: (str(t[0].get("kickoff") or ""), t[0].get("koff_time") or ""))
        row = {"name": name, "team": team, "team_url": _club_url(raw, comp) if raw else "",
               "played": len(res), "goals": goals, "last": None, "next": None}
        if res:
            m, side, opp = res[-1]
            hs, as_ = int(m["home_score"]), int(m["away_score"])
            gf, ga = (hs, as_) if side == "h" else (as_, hs)
            how = (f"فاز {team} {gf}-{ga} على {opp}" if gf > ga else f"تعادل {team} {gf}-{ga} مع {opp}" if gf == ga
                   else f"خسر {team} {gf}-{ga} أمام {opp}")
            row["last"] = {"txt": how, "date": day_month(str(m.get("kickoff"))[:10]),
                           "url": f"/m/{m['match_id']}.html" if str(m.get("match_id")) in has else ""}
            row["line"] = (f"سجل {_goals(goals)} في {_matches(len(res))} {_lam(team)} يتابعها الموقع هذا الموسم." if goals
                           else f"لم يسجل في {_matches(len(res))} {_lam(team)} يتابعها الموقع هذا الموسم.")
        else:
            row["line"] = f"لا مباريات {_lam(team)} في بيانات الموقع حتى الآن."
        if nxt:
            m, opp = nxt[0]
            row["next"] = {"txt": f"أمام {opp}", "date": day_month(str(m.get("kickoff"))[:10], weekday=True),
                           "time": m.get("koff_time") or "", "comp": comp_label(m.get("competition") or ""),
                           "url": f"/m/{m['match_id']}.html" if str(m.get("match_id")) in has else ""}
        out.append(row)
    return out
