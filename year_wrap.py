#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Save every official match a club played in one calendar year - the data
behind «حصاد <year>» (/wrap/<year>/<slug>, site_lib/yearwrap.py).

    python year_wrap.py              # fetch every club of CLUBS, write
    python year_wrap.py --dry        # print the counts, write nothing
    python year_wrap.py --year 2026

User, 2026-12-20: «ابدأ بحصاد 2026 لفريقك» - a card of the club's year that a
supporter shares. Our own archive starts in August 2026 and the league files of
data/season_prev hold the big five only, so the year is read from the source
that has it whole: the 365scores results list of ONE competitor, paged back to
1 January. Every competition the club played, friendlies left out.

data/year_wrap.json is in git. A run REPLACES a club's year (the list is the
feed's own, whole, so there is nothing to merge), and refuses to write a club
whose paging stopped before January - a half year is worse than none.
Run it by hand: once now, once after 31 December.
"""
import argparse
import datetime
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "data", "year_wrap.json")
WHY = ("Every official match a club played in one calendar year, from the 365scores results list of "
       "that competitor (year_wrap.py, by hand). Feeds /wrap/<year>/<slug>. Friendlies are left out. "
       "The score is the playing-time one; `home_won` / `away_won` are the feed's own mark of who won the "
       "match or the tie (a shoot-out winner is read from them); `status` is its wording of how it ended.")

# slug (site_lib.clubs.TEAM_PAGES) -> the feed's competitor id. Matched by id:
# «الأهلي» and «الهلال» are several clubs by name.
CLUBS = {
    "al-ahly": 8200, "zamalek": 8201, "pyramids": 22143,
    "real-madrid": 131, "barcelona": 132,
    "man-united": 105, "man-city": 110, "arsenal": 104, "liverpool": 108, "chelsea": 106,
    "trabzonspor": 950,                                # الهلال السوداني out 2027-01-01 (user)
    "al-hilal-saudi": 5457, "al-nassr": 7549,          # curated since 2026-12-28
}
# friendlies, and the summer invitation cups the feed lists as competitions
FRIENDLY = ("ودية", "الودية", "وديات", "خوان غامبر", "كأس الامارات", "كأس أودي")
MAX_PAGES = 20


def _row(x):
    h, a = x.get("homeCompetitor") or {}, x.get("awayCompetitor") or {}
    return {"id": x.get("id"), "date": (x.get("startTime") or "")[:10],
            "comp": x.get("competitionDisplayName") or "", "comp_id": x.get("competitionId"),
            "round": x.get("roundNum"), "stage": x.get("stageName") or "",
            "home": h.get("name") or "", "away": a.get("name") or "",
            "home_id": h.get("id"), "away_id": a.get("id"),
            "hg": h.get("score"), "ag": a.get("score"),
            "status": x.get("statusText") or "",
            # who won the match or the tie, as the feed marks it: the score is
            # the playing-time one, so a shoot-out winner is read from here
            "home_won": bool(h.get("isWinner")), "away_won": bool(a.get("isWinner")),
            "group": x.get("statusGroup")}


def club_year(cid, year, fetch=None):
    """(rows of `year` oldest first, reached_january). Raises offline."""
    if fetch is None:
        import match_brief as MB
        fetch = MB._s365
    first = f"{year}-01-01"
    path = f"games/results/?appTypeId=5&langId=27&timezoneName=Africa/Cairo&competitors={int(cid)}&showOdds=false"
    seen, rows, reached = set(), [], False
    for _ in range(MAX_PAGES):
        j = fetch(path)
        games = j.get("games") or []
        for x in games:
            if x.get("id") in seen:
                continue
            seen.add(x.get("id"))
            rows.append(_row(x))
        if any(r["date"] and r["date"] < first for r in rows):
            reached = True
            break
        prev = (j.get("paging") or {}).get("previousPage") or ""
        if not games or not prev:
            reached = True                 # the feed's list ends here: it is whole
            break
        path = prev.split("/web/", 1)[-1]
        time.sleep(1.2)
    return sorted((r for r in rows if r["date"][:4] == str(year)), key=lambda r: (r["date"], r["id"] or 0)), reached


def official(rows):
    """Finished, scored, not a friendly."""
    out = []
    for r in rows:
        if r.get("group") != 4 or any(w in r["comp"] for w in FRIENDLY):
            continue
        try:
            r = dict(r, hg=int(r["hg"]), ag=int(r["ag"]))
        except (TypeError, ValueError):
            continue
        if r["hg"] < 0 or r["ag"] < 0:
            continue
        out.append({k: v for k, v in r.items() if k != "group"})
    return out


def game_goals(gid, fetch=None):
    """{"ok": bool, "g": [{side, player, minute, tag}]} of one match - the
    site's own parser (fetch_data._goal_rows), which refuses a match whose
    goal events do not add up to its score. Raises offline."""
    import fetch_data as F
    if fetch is None:
        import match_brief as MB
        fetch = MB._s365
    x = fetch(f"game/?appTypeId=5&langId=27&timezoneName=Africa/Cairo&gameId={int(gid)}").get("game") or {}
    goals, health = F._goal_rows(x, (x.get("homeCompetitor") or {}).get("id"))
    return {"ok": health == "ok",
            "g": [{k: g.get(k) for k in ("side", "player", "minute", "tag")} for g in goals]}


def fill_goals(cur, old_goals, limit=0):
    """Scorers of every saved match that has none yet. A match is asked once:
    its answer (even «not ok») is kept."""
    goals = dict(old_goals or {})
    need = []
    for v in cur.values():
        for g in v["games"]:
            if str(g["id"]) not in goals and str(g["id"]) not in need:
                need.append(str(g["id"]))
    if limit:
        need = need[:limit]
    for i, gid in enumerate(need):
        try:
            goals[gid] = game_goals(gid)
        except Exception as e:                       # noqa: BLE001 - offline: ask again next run
            print(f"goals {gid}: {type(e).__name__} {e}")
        if i % 50 == 49:
            print(f"  goals {i + 1}/{len(need)}", flush=True)
        time.sleep(0.8)
    return goals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--goals", action="store_true", help="also fetch the scorers of every saved match")
    ap.add_argument("--keep", action="store_true", help="do not refetch the match lists (with --goals)")
    ap.add_argument("--year", type=int, default=datetime.date.today().year)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    old = {}
    if os.path.exists(OUT):
        old = json.load(open(OUT, encoding="utf-8"))
    years = dict(old.get("years") or {})
    cur = dict(years.get(str(a.year)) or {})
    bad = []
    for slug, cid in CLUBS.items():
        if a.keep or (a.only and slug not in a.only.split(",")):
            continue
        try:
            rows, reached = club_year(cid, a.year)
        except Exception as e:                       # noqa: BLE001 - offline: keep what is saved
            bad.append(f"{slug}: {type(e).__name__} {e}")
            continue
        games = official(rows)
        if not reached:
            bad.append(f"{slug}: the list stopped before 1 January ({len(games)} games, first {games[0]['date'] if games else '-'})")
            continue
        comps = {}
        for g in games:
            comps[g["comp"]] = comps.get(g["comp"], 0) + 1
        print(f"{slug:16} {len(games):3} games  {games[0]['date']} -> {games[-1]['date']}  "
              + " · ".join(f"{k} {v}" for k, v in sorted(comps.items(), key=lambda kv: -kv[1])))
        cur[slug] = {"id": cid, "fetched": datetime.date.today().isoformat(), "games": games}
    for b in bad:
        print("NOT SAVED  " + b)
    if a.dry:
        return 0
    years[str(a.year)] = cur
    allg = dict(old.get("goals") or {})
    if a.goals:
        allg = fill_goals(cur, allg)
        print("matches with scorers:", sum(1 for v in allg.values() if v["ok"]), "of", len(allg))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"_why": WHY, "years": years, "goals": allg}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("wrote", OUT)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
