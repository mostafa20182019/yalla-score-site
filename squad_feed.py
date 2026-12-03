#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Every team's squad and stadium, for the team card (user, 2026-12-03: «انا
عايز لما اضغط على فريق يجبلى الاسكواد بتاعه وملعبه والمباراة القادمة ليه
واخر مباراة لعبها»).

    python squad_feed.py            # ask for what is missing or old, write data/squads.json
    python squad_feed.py --dry      # say what would be asked, write nothing
    python squad_feed.py --max 500  # a first fill by hand

THE SOURCE: 365scores - the feed every score on the site comes from.
  * the squad: `squads/?competitors=<ids>` (ten clubs a call): each player's
    name in Arabic, shirt number, line (goalkeeper / defence / midfield /
    attack) and age. A person with no line (the coach's row) is left out.
  * the stadium: the feed has no «home ground» field. A game's own page
    names its venue, so a CLUB's stadium is the venue of its latest HOME
    match in its own league (else its next one). A national team has none:
    a tournament's ground is not its home, and nothing is written for it.

WHO IS ASKED: every team of every standings table we hold and the two sides
of every match in the day window - what a card can be opened on. A team is
found by its name inside its own competition (the feed's names; the
football-data leagues through the site's Arabic spelling, which is the
feed's), never across competitions: «الأهلي» of the Saudi league is the
Saudi club's id.

KIND TO THE FEED: a team is asked again after REFRESH_D days, MAX_NEW teams a
run, table teams first. NEVER FAILS THE RUN: without it a card simply has no
squad and no stadium - never a wrong one.
"""
import argparse
import datetime
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "data", "squads.json")
WHY = ("Squads and stadiums from the 365scores feed (squad_feed.py). `ix` = competition -> our team "
       "name -> the feed's competitor id; `teams` = id -> name, players [number, name, line 1-4, age, "
       "athlete id, image version, nationality id], venue; `countries` = nationality id -> name. "
       "Read by site_lib/squads.py for the team card.")
# the shape of a team's entry. 2 (2026-12-03, user: «عايز جنب كل لاعب صورته
# وجنسيته») = a player also carries his athlete id, image version and
# nationality id. An entry of an older shape is asked again, whatever its age.
FORMAT = 2
REFRESH_D = 7             # a squad is asked again after a week
IX_RETRY_H = 24           # a name the feed did not have is looked for again after a day
MAX_NEW = 40              # teams a run (about two calls each)
BATCH = 10                # clubs in one squads/ call
PAUSE = 0.6
Q = "langId=27&timezoneName=Africa/Cairo"
# national-team competitions: their sides have no home ground to name
NT_COMPS = ("Africa Cup of Nations Qualification", "UEFA Nations League", "FIFA U-17 World Cup")
LINES = {1: "حراس المرمى", 2: "الدفاع", 3: "الوسط", 4: "الهجوم"}


def norm(s):
    """Names compared the way the live layer compares them."""
    s = str(s or "")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي")):
        s = s.replace(a, b)
    for ch in ".'’":
        s = s.replace(ch, "")
    return "".join(s.split())


def load(path=OUT):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f) or {}
    except (OSError, ValueError):
        d = {}
    return {"ix": d.get("ix") or {}, "ix_at": d.get("ix_at") or {}, "teams": d.get("teams") or {},
            "countries": d.get("countries") or {}}


def wanted(standings, matches, today):
    """[(competition, team)] a card can be opened on - table teams first,
    then the sides of the day window's matches; each pair once."""
    out, seen = [], set()

    def add(comp, team):
        if comp and team and (comp, team) not in seen:
            seen.add((comp, team))
            out.append((comp, team))
    for s in standings or []:
        for r in s.get("table") or []:
            add(s.get("competition"), r.get("team"))
        for g in s.get("groups") or []:
            for r in g.get("table") or []:
                add(s.get("competition"), r.get("team"))
    for m in sorted(matches or [], key=lambda m: abs(_days(m.get("kickoff"), today))):
        add(m.get("competition"), m.get("home"))
        add(m.get("competition"), m.get("away"))
    return out


def _days(d, today):
    try:
        return (datetime.date.fromisoformat(str(d)[:10]) - today).days
    except ValueError:
        return 9999


def feed_names(comp_id, fetch):
    """{normalised feed name: competitor id} of one competition: its table's
    rows and the sides of its coming and latest games."""
    out = {}

    def take(c):
        if (c or {}).get("id") and c.get("name"):
            out.setdefault(norm(c["name"]), int(c["id"]))
    for path in (f"standings/?competitions={comp_id}&{Q}&live=false",
                 f"games/fixtures/?competitions={comp_id}&{Q}&showOdds=false",
                 f"games/results/?competitions={comp_id}&{Q}&showOdds=false"):
        try:
            time.sleep(PAUSE)
            j = fetch(path) or {}
        except Exception as e:                      # noqa: BLE001
            print(f"  ! squad_feed {path.split('?')[0]} {comp_id}: {e}")
            continue
        for st in j.get("standings") or []:
            for r in st.get("rows") or []:
                take(r.get("competitor"))
        for g in j.get("games") or []:
            take(g.get("homeCompetitor"))
            take(g.get("awayCompetitor"))
    return out


def players(squad):
    """[[number or None, name, line, age or None, athlete id or None, image
    version or None, nationality id or None]] goalkeepers first, each line by
    shirt number. No line = not a player (the coach): left out. The last three
    are what the card draws a player's photo and flag from."""
    rows = []
    for a in (squad or {}).get("athletes") or []:
        line = (a.get("position") or {}).get("id")
        name = str(a.get("name") or "").strip()
        if line not in LINES or not name:
            continue
        num = a.get("jerseyNum")
        num = int(num) if isinstance(num, (int, float)) and 0 < num < 100 else None
        age = a.get("age")
        age = int(age) if isinstance(age, (int, float)) and 14 <= age <= 50 else None
        ident = lambda v: int(v) if isinstance(v, (int, float)) and v > 0 else None      # noqa: E731
        rows.append([num, name, int(line), age, ident(a.get("id")), ident(a.get("imageVersion")),
                     ident(a.get("nationalityId"))])
    rows.sort(key=lambda r: (r[2], r[0] if r[0] is not None else 999, r[1]))
    return rows


def home_game(games, cid, main_comp):
    """The id of the club's latest home match in the list - in its own league
    when the list has one."""
    home = [g for g in games or [] if (g.get("homeCompetitor") or {}).get("id") == cid and g.get("id")]
    own = [g for g in home if main_comp and g.get("competitionId") == main_comp]
    return (own or home or [{}])[0].get("id")


def venue_of(cid, main_comp, fetch):
    """{"n": name, "c": capacity or None} of the club's ground, or None."""
    for path in ("games/results", "games/fixtures"):
        try:
            time.sleep(PAUSE)
            gid = home_game((fetch(f"{path}/?competitors={cid}&{Q}&showOdds=false") or {}).get("games"), cid, main_comp)
            if not gid:
                continue
            time.sleep(PAUSE)
            v = ((fetch(f"game/?gameId={gid}&{Q}") or {}).get("game") or {}).get("venue") or {}
        except Exception as e:                      # noqa: BLE001
            print(f"  ! squad_feed venue of {cid}: {e}")
            return None
        name = str(v.get("name") or "").strip()
        if name:
            cap = v.get("capacity")
            return {"n": name, "c": int(cap) if isinstance(cap, (int, float)) and cap >= 500 else None}
    return None


def run(pairs, held, now, fetch, comp_ids, ar_team, max_new=MAX_NEW, log=print):
    """Resolve the wanted names, ask for what is missing or old. Returns
    (held, changed)."""
    stamp = now.isoformat(timespec="seconds")
    retry = (now - datetime.timedelta(hours=IX_RETRY_H)).isoformat(timespec="seconds")
    old = (now - datetime.timedelta(days=REFRESH_D)).isoformat(timespec="seconds")
    ix, ix_at, teams = held["ix"], held["ix_at"], held["teams"]
    countries = held.setdefault("countries", {})
    changed = False
    # 1. names -> ids, one competition at a time, only where a name is unknown
    need = {}
    for comp, team in pairs:
        if team not in (ix.get(comp) or {}):
            need.setdefault(comp, []).append(team)
    for comp, names in need.items():
        cid = comp_ids.get(comp)
        if not cid or (ix_at.get(comp) or "") >= retry:
            continue
        got = feed_names(cid, fetch)
        ix_at[comp] = stamp
        changed = True
        for team in names:
            hit = got.get(norm(ar_team(team))) or got.get(norm(team))
            if hit:
                ix.setdefault(comp, {})[team] = hit
    # 2. the teams to ask, in the wanted order
    ask, nt = [], set()
    for comp, team in pairs:
        tid = (ix.get(comp) or {}).get(team)
        if not tid:
            continue
        if comp in NT_COMPS:
            nt.add(tid)
        cur = teams.get(str(tid))
        if tid not in ask and not (cur and (cur.get("at") or "") >= old and cur.get("f") == FORMAT):
            ask.append(tid)
    ask = ask[:max_new]
    for i in range(0, len(ask), BATCH):
        part = ask[i:i + BATCH]
        try:
            time.sleep(PAUSE)
            j = fetch(f"squads/?competitors={','.join(map(str, part))}&{Q}") or {}
        except Exception as e:                      # noqa: BLE001
            log(f"  ! squad_feed squads {part}: {e}")
            continue
        comps = {c.get("id"): c for c in j.get("competitors") or []}
        for c in j.get("countries") or []:
            # a real country only: the feed also lists «دولي» for a competition's home
            if c.get("id") and c.get("name") and not c.get("isNotReal"):
                countries[str(c["id"])] = str(c["name"]).strip()
        by = {s.get("competitorId"): s for s in j.get("squads") or []}
        for tid in part:
            c = comps.get(tid) or {}
            prev = teams.get(str(tid)) or {}
            ps = players(by.get(tid))
            ven = None if tid in nt else (venue_of(tid, c.get("mainCompetitionId"), fetch) or prev.get("v"))
            teams[str(tid)] = {"n": c.get("name") or prev.get("n") or "",
                               "p": ps or prev.get("p") or [], "v": ven, "at": stamp, "f": FORMAT}
            changed = True
    return held, changed


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--max", type=int, default=MAX_NEW)
    a = ap.parse_args()
    try:
        import data_store as DS
        import match_brief as MB
        from site_lib.clubs import AR_TEAM
        from site_lib.competitions import LIVE_COMP_ID

        def items(name):
            try:
                with open(os.path.join(HERE, "data", name), encoding="utf-8") as f:
                    return DS._items(json.load(f))
            except (OSError, ValueError):
                return []
        now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2))).replace(tzinfo=None)
        pairs = wanted(items("standings.json"), items("matches.json"), now.date())
        held = load()
        ar = lambda t: AR_TEAM.get(t, t)            # noqa: E731
        if a.dry:
            known = sum(1 for c, t in pairs if t in (held["ix"].get(c) or {}))
            print(f"  squad_feed: {len(pairs)} team(s) wanted, {known} with an id, {len(held['teams'])} on record")
            return 0
        held, changed = run(pairs, held, now, MB._s365, LIVE_COMP_ID, ar, a.max)
        if changed:
            with open(OUT, "w", encoding="utf-8", newline="\n") as f:
                json.dump({"_why": WHY, **held}, f, ensure_ascii=False, separators=(",", ":"))
                f.write("\n")
        with_p = sum(1 for t in held["teams"].values() if t.get("p"))
        with_v = sum(1 for t in held["teams"].values() if t.get("v"))
        print(f"  squad_feed: {len(pairs)} wanted, {len(held['teams'])} on record "
              f"({with_p} with a squad, {with_v} with a stadium)")
    except Exception as e:                              # noqa: BLE001 - never fails the publish run
        print(f"squad_feed: skipped ({e!r})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
