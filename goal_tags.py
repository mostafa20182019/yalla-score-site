"""Fill the empty goal tags of the stored matches from goal_tags.json.

Until 2026-12-09 fetch_data read a goal's kind from the wrong field, so every
stored goal had tag "" - no «ض.ج», no «هدف عكسي» (the owner asked for both).
New goals carry the tag now; the stored ones get it here, from the map
tools/scan_goal_tags.py wrote once. Only an EMPTY tag is filled, so running it
every Publish run changes nothing after the first. Never fails the run.

    python goal_tags.py        # publish.yml, after results_archive.py
"""
import json, os, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(ROOT, "goal_tags.json")
FILES = ("results_archive.json", "details_archive.json", "match_details.json", "goal_events.json")


def key_of(date, player, minute):
    return f'{(date or "").strip()}|{(player or "").strip()}|{str(minute or "").strip()}'


def stored_items(path):
    """The match entries of a data file, whatever its wrapping: {results:[...]}
    or {results:[{items:[...]}]} / {<name>:[{items:[...]}]}."""
    try:
        doc = json.load(open(path, encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return []
    r = doc.get("results") if isinstance(doc, dict) and "results" in doc else (
        next(iter(doc.values()), []) if isinstance(doc, dict) else doc)
    if isinstance(r, list) and r and isinstance(r[0], dict) and "items" in r[0]:
        return r[0]["items"]
    return r if isinstance(r, list) else []


def fill(entries, tags):
    """Set the tag of every untagged goal the map knows. Returns how many."""
    n = 0
    for e in entries:
        date = e.get("date") or e.get("kickoff")
        for g in e.get("goals") or []:
            if g.get("tag"):
                continue
            t = tags.get(key_of(date, g.get("player"), g.get("minute")))
            if t:
                g["tag"] = t
                n += 1
    return n


def main():
    try:
        tags = json.load(open(MAP, encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        print("goal tags: no map - nothing to fill")
        return
    tags.pop("_scanned", None)
    for name in FILES:
        path = os.path.join(ROOT, "data", name)
        try:
            raw = open(path, encoding="utf-8").read()
            doc = json.loads(raw)
        except (FileNotFoundError, ValueError):
            continue
        # fill the SAME objects we write back (stored_items reads its own copy)
        r = doc.get("results") if "results" in doc else next(iter(doc.values()), [])
        items = r[0]["items"] if r and isinstance(r[0], dict) and "items" in r[0] else r
        n = fill(items, tags)
        if n:
            with open(path, "w", encoding="utf-8") as f:
                # the file's own layout: results_archive.py writes one key a line
                json.dump(doc, f, ensure_ascii=False, indent=0 if raw.startswith("{\n") else None)
            print(f"goal tags: {n} goal(s) tagged in {name}")


if __name__ == "__main__":
    try:
        main()
    except Exception as ex:  # noqa: BLE001 - a missing tag is never worth a red run
        print(f"goal tags: skipped ({ex})")
    sys.exit(0)
