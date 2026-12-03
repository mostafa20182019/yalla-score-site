# -*- coding: utf-8 -*-
"""/search.json (site_lib/search.py) - written LAST among the pages it points
at, because every entry is checked against the files on disk."""
import json

from site_lib import search as S
from site_lib.shell import show_names, write_text


def search_index():
    """Write /search.json; returns the number of entries."""
    from site_lib import h2h, squads
    from site_lib.clubs import TEAM_PAGES
    from site_lib.competitions import COMP_SLUG
    from site_lib.config import DATA
    from site_lib.names import _team_match, comp_label
    import os
    try:
        with open(os.path.join(DATA, "squads.json"), encoding="utf-8") as f:
            sq = json.load(f)
    except Exception:  # noqa: BLE001 - no squads: the index has no players, the rest stands
        sq = {}
    rows = (S.clubs(TEAM_PAGES) + S.comps(COMP_SLUG, comp_label) + S.pairs(h2h.all_pairs())
            + S.players(sq, TEAM_PAGES, _team_match, squads.NT_COMPS))
    # the names as the pages show them (shell.show_names: the reader types what he reads)
    write_text("search.json", show_names(json.dumps(rows, ensure_ascii=False, separators=(",", ":"))))
    n = [sum(1 for r in rows if r[0] == k) for k in range(4)]
    print(f"  + /search.json: {n[0]} club(s), {n[1]} competition(s), {n[2]} pair(s), {n[3]} player(s)")
    return len(rows)
