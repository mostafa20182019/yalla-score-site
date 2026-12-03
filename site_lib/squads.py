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
