# -*- coding: utf-8 -*-
"""/player/<athlete id> - a page for each player of a curated club's squad
(2026-12-03, item 62 of the rival-sites review).

A BOUNDED set, on purpose: only the squads of the clubs that have a club
page (clubs.TEAM_PAGES - the 13 curated clubs until 2026-12-09, every club
page since), as the feed's squad lists them. Everything on the
page is computed from what the site holds:
  * who he is: the squad entry (number, position, age, nationality, photo);
  * his numbers with the club this season: the club's own matches whose
    details carry a line-up for the club's side. A start is his by the feed's
    ATHLETE ID in the eleven - never by a name alone; a substitute's
    appearance, a goal and a card are his by the exact name(s) the feed
    printed for that id (or his squad name when he never started);
  * his goals, each linked to its match;
  * (2026-12-07) his matches one by one - started or came on, the minute of
    the change, goals, cards, rating - each linked to its match page; the
    club's results in the matches he STARTED; his place in the squad by
    appearances and goals; his place in the feed's scorers / assists table
    (by athlete id, never by name); a few plain sentences that read those
    same numbers; the club's next match; the squad's players of his position.
The page says how many of the club's matches the numbers come from. No
minutes total, no «market value», no career history: we hold none.

Thin pages are kept out of search: a player with fewer than MIN_APPS
appearances in our data gets his page (the squad table links it) but it is
not indexed and not in the sitemap. MIN_APPS was 3 until 2026-12-07: Google
crawled the 3-appearance pages and left them out, so an indexed page now
carries at least five rows of his own matches."""
from site_lib.matchdata import _side_of, match_details_for
from site_lib.text import _lam
from site_lib.squad_stats import MIN_RATED, _our_side
from site_lib.squads import POSITION, load as _squads, team_id

MIN_APPS = 5
# The SITEMAP names fewer pages than are indexable (site review 2026-12-13,
# item 21): 2,048 of its 4,201 addresses were player pages, 1,152 of them
# «وسجّل دون أهداف». A page stays indexable and linked from the squad; the
# sitemap names it when the player is of a curated club, has scored, or has
# played SITEMAP_APPS matches - the same cut the match pages got 09-20.
SITEMAP_APPS = 10
# 2026-12-20 (the owner: «take the player pages out of the index»): an
# AdSense-style read of the live site found 1,632 of the sitemap's 3,796
# addresses were player pages - sentences filled from a template - against
# 834 articles. While this is False EVERY player page is noindex and out of
# the sitemap; the pages are still written and the squad tables still link
# them. True brings back the rules above (MIN_APPS, in_sitemap) as they were.
PLAYERS_INDEXED = False


def in_sitemap(tp, r):
    return bool(not tp.get("page_only") or r.get("goals") or (r.get("apps") or 0) >= SITEMAP_APPS)
MATES = 12              # players of the same position linked at the foot of the page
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
    scored: [(match, minute)], log: [one dict per match he played - m, start,
    on, off (minutes of the change, "" when none / unknown), goals, yellow,
    red, rt]}}) for the squad's players."""
    P = {p["id"]: {"apps": 0, "starts": 0, "goals": 0, "yellow": 0, "red": 0, "_rt": [], "scored": [], "log": [],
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
        row = {}                                      # athlete id -> his line of THIS match

        def _row(aid, start, on=""):
            row[aid] = {"m": m, "start": start, "on": on, "off": "", "goals": 0, "yellow": 0, "red": 0, "rt": None}
            P[aid]["log"].append(row[aid])
        for x in xi:
            r = P.get(x.get("aid"))
            nm = " ".join(str(x.get("name") or "").split())
            if not r or not nm:
                continue
            r["apps"] += 1
            r["starts"] += 1
            r["_names"].add(nm)
            played[nm] = x.get("aid")
            _row(x.get("aid"), True)
            if isinstance(x.get("rt"), (int, float)) and x["rt"] > 0:
                r["_rt"].append(float(x["rt"]))
                row[x.get("aid")]["rt"] = float(x["rt"])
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
                _row(aid, False, str(s.get("minute") or ""))
        for s in e.get("subs") or []:                 # who went off, and when
            nm = " ".join(str(s.get("out") or "").split())
            if sd(s.get("side")) == side and nm in played and not row[played[nm]]["off"]:
                row[played[nm]]["off"] = str(s.get("minute") or "")
        for g in e.get("goals") or []:
            nm = " ".join(str(g.get("player") or "").split())
            if sd(g.get("side")) != side or (g.get("tag") or "") == "عكسية" or nm not in played:
                continue
            P[played[nm]]["goals"] += 1
            P[played[nm]]["scored"].append((m, str(g.get("minute") or "")))
            row[played[nm]]["goals"] += 1
        for c in e.get("cards") or []:
            nm = " ".join(str(c.get("player") or "").split())
            if sd(c.get("side")) != side or nm not in played:
                continue
            _k = "red" if (c.get("color") or "") == "r" else "yellow"
            P[played[nm]][_k] += 1
            row[played[nm]][_k] += 1
    for r in P.values():
        rt = r.pop("_rt")
        r.pop("_names")
        r["rating"] = f"{sum(rt) / len(rt):.1f}" if len(rt) >= MIN_RATED else ""
    return used, P


def _result(m, side):
    """('w' / 'd' / 'l', our goals, their goals) of a finished match, or None."""
    hs, as_ = m.get("home_score"), m.get("away_score")
    if not isinstance(hs, int) or not isinstance(as_, int):
        return None
    gf, ga = (hs, as_) if side == "h" else (as_, hs)
    return ("w" if gf > ga else "l" if gf < ga else "d"), gf, ga


def started_record(tp, log):
    """{n, w, d, l, gf, ga} of the club in the matches he STARTED (those with a
    stored score)."""
    out = {"n": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0}
    for x in log:
        res = _result(x["m"], _our_side(tp, x["m"])) if x["start"] else None
        if not res:
            continue
        out["n"] += 1
        out[res[0]] += 1
        out["gf"] += res[1]
        out["ga"] += res[2]
    return out


def place(nums, aid, key):
    """His place in the squad by nums[..][key]: 1 + how many have MORE. 0 when
    his own number is 0 (a place among those who never scored says nothing)."""
    mine = nums[aid][key]
    return 0 if not mine else 1 + sum(1 for r in nums.values() if r[key] > mine)


_TABLES = {}


def league_place(aid):
    """[{kind: 'scorers' / 'assists', comp, value, place}] - where the feed's
    own tables list him. Matched by the ATHLETE ID in the row's photo address,
    never by a name."""
    import re
    from site_lib.config import load
    if not _TABLES:
        for kind in ("scorers", "assists"):
            _TABLES[kind] = load(kind + ".json") or []
    out = []
    for kind, comps in _TABLES.items():
        for c in comps:
            rows = c.get(kind) or []
            for r in rows:
                got = re.search(r"/Athletes/(\d+)", str(r.get("photo") or ""))
                if got and int(got.group(1)) == aid and r.get("value"):
                    out.append({"kind": kind, "comp": c.get("competition"), "value": int(r["value"]),
                                "place": 1 + sum(1 for o in rows if (o.get("value") or 0) > r["value"])})
                    break
    return out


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
    from site_lib.matchdata import score_pill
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
    goals_t = lambda n: _cnt(n, "هدفًا واحدًا", "هدفين", "أهداف", "هدفًا")            # noqa: E731
    link = lambda m: Markup(match_url(m)) if (m_all is None or m.get("match_id") in m_all) else ""   # noqa: E731
    vs = lambda m: ar_team_in(m.get("away") if _our_side(tp, m) == "h" else m.get("home"), m.get("competition"))  # noqa: E731
    coming = sorted((m for m in club_matches or []
                     if (m.get("status") or "").upper() not in ("FINISHED", "CANCELLED", "POSTPONED")
                     and str(m.get("kickoff") or "")[:10] >= REF_TODAY and _our_side(tp, m)),
                    key=lambda m: (str(m.get("kickoff")), str(m.get("koff_time") or "")))
    nxt = None
    if coming:
        nxt = {"opp": vs(coming[0]), "day": fmt_day(str(coming[0].get("kickoff"))[:10]),
               "time": str(coming[0].get("koff_time") or ""), "comp": comp_label(coming[0].get("competition")),
               "url": link(coming[0])}
    out, indexed, listed = {}, 0, 0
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
        # ---- 2026-12-07: his matches one by one, newest first
        log = []
        for x in sorted(r["log"], key=lambda x: str(x["m"].get("kickoff")), reverse=True):
            m = x["m"]
            res = _result(m, _our_side(tp, m))
            log.append({"day": fmt_day(str(m.get("kickoff"))[:10]), "comp": comp_label(m.get("competition")),
                        "home": ar_team_in(m.get("home"), m.get("competition")),
                        "away": ar_team_in(m.get("away"), m.get("competition")),
                        "score": Markup(score_pill(m.get("home_score"), m.get("away_score"), "sc-in")),
                        "res": res[0] if res else "", "url": link(m), "opp": vs(m),
                        "start": x["start"], "on": x["on"], "off": x["off"], "goals": x["goals"],
                        "yellow": x["yellow"], "red": x["red"], "rt": f"{x['rt']:.1f}" if x["rt"] else ""})
        rec = started_record(tp, r["log"])
        p_apps, p_goals = place(nums, p["id"], "apps"), place(nums, p["id"], "goals")
        tables = [dict(t, comp=comp_label(t["comp"])) for t in league_place(p["id"])]
        # ---- the same numbers, read out: one fact per sentence, verb first
        say = []
        if has_nums:
            subs_n = r["apps"] - r["starts"]
            say.append(f"شارك {p['name']} في {games(r['apps'])} من أصل {used} {_lam(tp['name'])} لدينا تشكيلها هذا الموسم.")
            if r["starts"] and subs_n:
                say.append(f"بدأ {games(r['starts'])} أساسيًا، ودخل بديلًا في {games(subs_n)}.")
            elif r["starts"]:
                say.append("بدأ كل مشاركاته أساسيًا.")
            else:
                say.append("دخل بديلًا في كل مشاركاته.")
            if r["goals"]:
                say.append(f"سجّل {goals_t(r['goals'])}"
                           + (f"، وهو هداف {tp['name']} في هذه المباريات." if p_goals == 1 else "."))
            if rec["n"] >= 3:
                # a zero is not read out: «وتعادل في 0» says nothing
                _wdl = [t for v, t in ((rec["w"], _cnt(rec["w"], "فوز واحد", "فوزان", "انتصارات", "فوزًا")),
                                       (rec["d"], _cnt(rec["d"], "تعادل واحد", "تعادلان", "تعادلات", "تعادلًا")),
                                       (rec["l"], _cnt(rec["l"], "خسارة واحدة", "خسارتان", "خسائر", "خسارة"))) if v]
                say.append(f"بدأ {rec['n']} مباراة لها نتيجة عندنا، وحصيلة {tp['name']} فيها: {'، '.join(_wdl)}.")
            if log:
                say.append(f"آخر ظهور له كان أمام {log[0]['opp']} يوم {log[0]['day']}.")
        mates = [{"name": q["name"], "url": Markup(f"/player/{q['id']}.html")}
                 for q in ps if q["id"] != p["id"] and p["pos"] and q["pos"] == p["pos"]][:MATES]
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
            goals=goals, log=log, rec=rec if rec["n"] >= 3 else None, p_apps=p_apps, p_goals=p_goals,
            squad_n=len(ps), tables=tables, say=say, nxt=nxt, mates=mates, page_foot=Markup(foot()))
        if PLAYERS_INDEXED and has_nums and r["apps"] >= MIN_APPS:
            if in_sitemap(tp, r):
                urls.append(url)
                _LASTMOD[url] = REF_TODAY
                listed += 1
            indexed += 1
        else:
            html = noindex(html)
        write(f"player/{p['id']}.html", html)
        if name_n[p["name"]] == 1:
            out[p["name"]] = url
    print(f"  + /player: {tp['name']} - {len(out)} page(s), {indexed} indexed, {listed} in the sitemap, numbers from {used} match(es)")
    return out
