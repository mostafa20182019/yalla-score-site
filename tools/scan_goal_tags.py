"""One-off scan (2026-12-09): the goals stored before the tag fix all carry an
empty tag - fetch_data read the goal's kind from the wrong field. This re-reads
every stored match that has goals (365scores game id) and writes
goal_tags.json: {"date|player|minute": "ج" | "عكسية"} for the penalties and
own goals only. goal_tags.py fills the stored goals from it on each Publish run.

    python tools/scan_goal_tags.py
"""
import json, os, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import fetch_data as F  # noqa: E402
from goal_tags import key_of, stored_items  # noqa: E402

OUT = os.path.join(ROOT, "goal_tags.json")


def main():
    games = {}
    for name in ("details_archive.json", "match_details.json", "goal_events.json"):
        for e in stored_items(os.path.join(ROOT, "data", name)):
            if e.get("goals") and e.get("match_id"):
                games[e["match_id"]] = e
    try:
        tags = json.load(open(OUT, encoding="utf-8"))
    except FileNotFoundError:
        tags = {}
    done = set(tags.pop("_scanned", []))
    todo = [g for g in games if str(g) not in done]
    print(f"{len(games)} matches with goals, {len(todo)} to read", flush=True)
    for i, gid in enumerate(todo, 1):
        e = games[gid]
        try:
            req = urllib.request.Request(
                f"https://webws.365scores.com/web/game/?appTypeId=5&langId=27&gameId={gid}",
                headers={"User-Agent": "Mozilla/5.0"})
            game = json.load(urllib.request.urlopen(req, timeout=30)).get("game") or {}
        except Exception as ex:  # noqa: BLE001
            print(f"  ! {gid}: {ex}", flush=True)
            continue
        goals, _ = F._goal_rows(game, None)
        for g in goals:
            if g.get("tag"):
                tags[key_of(e.get("date"), g.get("player"), g.get("minute"))] = g["tag"]
        done.add(str(gid))
        if i % 50 == 0 or i == len(todo):
            json.dump(dict(sorted(tags.items()), _scanned=sorted(done)),
                      open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print(f"  {i}/{len(todo)} read, {len(tags)} tagged goals", flush=True)
        time.sleep(0.3)


if __name__ == "__main__":
    main()
