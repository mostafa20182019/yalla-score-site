# -*- coding: utf-8 -*-
"""A team's squad and stadium for the team card (2026-12-03, user: «لما اضغط
على فريق يجبلى الاسكواد بتاعه وملعبه والمباراة القادمة ليه واخر مباراة
لعبها»).

data/squads.json is written by squad_feed.py from the 365scores feed and kept
in the data store. Here it is only READ:

  * `card_fields(comp, team)` - what a card's data carries: `st` the stadium's
    name (a club's; a national team has none) and `q` the number of the
    team's squad file. A team is looked up by its name INSIDE its competition,
    exactly as the feed script stored it - never by name alone.
  * `write_files(dist)` - one small /sq/<id>.json per team that has a squad:
    the card fetches it when it opens, so thirty players are not repeated in
    every row of every table.

A stadium's CAPACITY is in the file and is NOT shown: the feed says 1,000 for
Anfield. No file, no team, no squad = the card is what it was.
"""
import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(HERE, "data", "squads.json")
MIN_PLAYERS = 11          # fewer names than a line-up is not a squad
_DATA = None


def load(path=None, force=False):
    global _DATA
    if _DATA is None or force or path:
        try:
            with open(path or PATH, encoding="utf-8") as f:
                d = json.load(f) or {}
        except (OSError, ValueError):
            d = {}
        _DATA = {"ix": d.get("ix") or {}, "teams": d.get("teams") or {}, "countries": d.get("countries") or {}}
    return _DATA


def team_id(comp, team):
    return (load()["ix"].get(comp) or {}).get(team)


def card_fields(comp, team):
    """{"st": stadium, "q": squad file id} - each only when we hold it."""
    tid = team_id(comp, team)
    t = load()["teams"].get(str(tid)) if tid else None
    if not t:
        return {}
    out = {}
    name = ((t.get("v") or {}).get("n") or "").strip()
    if name:
        out["st"] = name
    if len(t.get("p") or []) >= MIN_PLAYERS:
        out["q"] = int(tid)
    return out


# the line a player is listed in, as a word for a table cell
POSITION = {1: "حارس مرمى", 2: "مدافع", 3: "لاعب وسط", 4: "مهاجم"}
# a national team's file is the feed's pool of names, not a call-up: no roster
# section is written for these competitions' sides
NT_COMPS = ("Africa Cup of Nations Qualification", "UEFA Nations League", "FIFA U-17 World Cup")


def roster(comp, team):
    """The squad as the CLUB PAGE writes it in words (SEO review 2026-12-03:
    «قائمة لاعبي X», «ارقام لاعبي X», «اعمار لاعبي X», «جنسيات لاعبي X» are
    all typed, and the squad lived only in a popup fetched by script - a
    search engine saw none of it).

    {"rows": [{num, name, pos, age, nat}], "n", "nations": [(name, count)],
     "youngest", "oldest": (name, age) or None, "ten": name or None} or None
    (no squad, fewer than MIN_PLAYERS names, a national team). Nothing is
    judged or filled in: an empty number or age stays empty, «youngest» is
    said only when one player alone is the youngest."""
    if comp in NT_COMPS:
        return None
    tid = team_id(comp, team)
    t = load()["teams"].get(str(tid)) if tid else None
    ps = (t or {}).get("p") or []
    if len(ps) < MIN_PLAYERS:
        return None
    names = load().get("countries") or {}
    rows, count = [], {}
    for p in ps:
        nat = names.get(str(p[6])) if len(p) > 6 and p[6] else ""
        rows.append({"num": p[0] if p[0] is not None else "", "name": p[1], "pos": POSITION.get(p[2], ""),
                     "age": p[3] if p[3] else "", "nat": nat or ""})
        if nat:
            count[nat] = count.get(nat, 0) + 1
    aged = [(r["age"], r["name"]) for r in rows if r["age"]]

    def only(pick):
        if not aged:
            return None
        v = pick(a for a, _ in aged)
        who = [n for a, n in aged if a == v]
        return (who[0], v) if len(who) == 1 else None
    tens = [r["name"] for r in rows if r["num"] == 10]
    return {"rows": rows, "n": len(rows),
            "nations": sorted(count.items(), key=lambda kv: (-kv[1], kv[0])),
            "youngest": only(min), "oldest": only(max), "ten": tens[0] if len(tens) == 1 else None}


def squad_doc(t, countries=None):
    """The card's file for one team: its name, its players [number, name,
    line 1-4, age, athlete id, image version, nationality id] and `c`, the
    names of the nationalities its players carry (2026-12-03: a player's
    photo and flag in the card)."""
    ps = t.get("p") or []
    countries = countries or {}
    used = {str(p[6]) for p in ps if len(p) > 6 and p[6]}
    out = {"n": t.get("n") or "", "p": ps}
    names = {k: countries[k] for k in sorted(used) if countries.get(k)}
    if names:
        out["c"] = names
    return out


def write_files(dist, card=None):
    """dist/sq/<id>.json for every team we hold. Returns how many.

    `card(tid)` (tables.team_file_card) = the team's card data, written as `t`:
    a match row carries only the team's number, and the card it opens reads
    everything from this file. Without `card` (a test, an old caller) only the
    teams with a squad get a file, as before. A team with fewer than
    MIN_PLAYERS names keeps its file - the card then shows no squad."""
    out = os.path.join(dist, "sq")
    os.makedirs(out, exist_ok=True)
    n = 0
    for tid, t in load()["teams"].items():
        if not str(tid).isdigit():
            continue
        has_squad = len(t.get("p") or []) >= MIN_PLAYERS
        if not has_squad and card is None:
            continue
        doc = squad_doc(t if has_squad else dict(t, p=[]), load().get("countries"))
        if card is not None:
            doc["t"] = card(tid) or {}
        with open(os.path.join(out, f"{tid}.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        n += 1
    return n
