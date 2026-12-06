# -*- coding: utf-8 -*-
"""One small file a match: its two line-ups, for the team card.

2026-12-06 (the owner): «لما بضغط على الفريق بيجيب بيانات عنه زى اسكواد
الفريق... انا عايز يظهر بيانات خاصة للفريق ده خاصة بالمباراة دي. هنشيل
المباراة القادمة ونشيل الاسكواد، نحط تشكيلة الفريق للماتش ده ونسيب لينك
الذهاب الى صفحة الفريق».

A match row carries nothing but the match's link, so the card asks for
/lu/<match id>.json when a team in a match is tapped. The file is written
for every match of ours whose line-up the feed has ANNOUNCED - a finished or
running match, and an upcoming one from about an hour before kick-off
(match_details.json, pre = True). The feed's «probable» eleven never reaches
match_details (fetch_data refuses it), so it never reaches a file either.

    {"h": {"f": "4-3-3", "xi": [[shirt, name, line, athlete, image version], ...]},
     "a": {...}}

`h` / `a` are OUR match's home and away (an entry the feed holds the other
way round is turned). line: 1 keeper, 2 defence, 3 midfield, 4 attack - the
feed's own word for the player's position (its `ln` is his ROW on the pitch,
up to five or six in a 4-2-3-1, and only orders the players inside a group). A side with fewer
than eleven names is left out; a match with no side has no file.
"""
import json
import os

from site_lib.matchdata import _gnorm
from site_lib.names import ar_team

LINES = (1, 2, 3, 4)
GROUPS = {"حارس مرمى": 1, "حارس المرمى": 1, "الدفاع": 2, "الوسط": 3, "الهجوم": 4}


def side_doc(lu):
    """{"f", "xi"} for one side of an entry's lineups, or None."""
    xi = (lu or {}).get("xi") or []
    rows = []
    deep = max([p.get("ln") for p in xi if isinstance(p.get("ln"), int)] or [0])
    for p in xi:
        name = " ".join(str(p.get("name") or "").split())
        ln = p.get("ln")
        if not name or not isinstance(ln, int) or not 1 <= ln <= 6:
            continue
        # the group he is listed under: the feed's own word for his position;
        # without one, his row on the pitch (first = keeper, last = attack)
        grp = GROUPS.get(" ".join(str(p.get("pos") or "").split()))             or (1 if ln == 1 else 4 if ln == deep else 2 if ln == 2 else 3)
        num = p.get("num")
        rows.append((ln, p.get("sd") if isinstance(p.get("sd"), (int, float)) else 0,
                     [num if isinstance(num, int) and 0 < num < 100 else None, name, grp,
                      p.get("aid") if isinstance(p.get("aid"), int) else 0,
                      p.get("iv") if isinstance(p.get("iv"), int) else 0]))
    # eleven players and exactly one keeper, or it is not a line-up we can
    # stand behind (a youth match came with eleven outfield players)
    if len(rows) != 11 or sum(1 for r in rows if r[2][2] == 1) != 1:
        return None
    rows.sort(key=lambda r: (r[2][2], r[0], r[1]))
    f = (lu or {}).get("formation")
    return {"f": f if isinstance(f, str) else "", "xi": [r[2] for r in rows]}


def entry_for(idx, m):
    """(entry, flipped) for a match of ours, whatever its status, or None."""
    h, a = _gnorm(ar_team(m.get("home"))), _gnorm(ar_team(m.get("away")))
    for key, flip in ((f"{h}|{a}", False), (f"{a}|{h}", True)):
        e = idx.get((key, m.get("kickoff")))
        if e is not None:
            return e, flip
    return None


def match_doc(idx, m):
    """The file's content for one match, or None when no side has a line-up."""
    got = entry_for(idx, m)
    if not got:
        return None
    e, flip = got
    lus = e.get("lineups") or {}
    h, a = side_doc(lus.get("a" if flip else "h")), side_doc(lus.get("h" if flip else "a"))
    if not h and not a:
        return None
    return {k: v for k, v in (("h", h), ("a", a)) if v}


def write_files(dist, matches, idx):
    """dist/lu/<match id>.json for every match with an announced line-up.
    Returns how many."""
    out = os.path.join(dist, "lu")
    os.makedirs(out, exist_ok=True)
    n, seen = 0, set()
    for m in matches or []:
        mid = str(m.get("match_id") or "")
        if not mid.isdigit() or mid in seen:
            continue
        doc = match_doc(idx or {}, m)
        if not doc:
            continue
        seen.add(mid)
        with open(os.path.join(out, mid + ".json"), "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        n += 1
    return n
