#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The last meetings of the two sides of every COMING match (2026-11-26).

    python h2h_feed.py            # fetch what is missing, merge, write
    python h2h_feed.py --dry      # say what would be fetched, write nothing

The user, 2026-11-26, when the rewritten news was switched off: «نركز على
... احصائيات: آخر 10 مواجهات، آخر مواجهة، سلاسل». Our own archive holds this
season only, so the meetings of earlier years come from the 365scores
head-to-head feed of the coming game - the same feed h2h_history.py saves for
the fourteen pairs that have a page, here for ANY pair about to meet.

data/h2h_feed.json (in the data store, data_store.STORE_FILES):

    {"pairs": {"<raw name>|<raw name>" (sorted): {
        "fetched": "2026-11-26", "a": <raw name>, "b": <raw name>,
        "games": [{"id", "date", "comp", "hg", "ag", "home": "a"|"b", "status"}]}}}

`home` says which of the two was the home side THAT day - read from the
feed's competitor ids, never from a name (the feed's Arabic names are not
ours). A saved game is never dropped: the feed keeps a window of about 15.

Kind to the feed: a pair is asked once, then again only after REFRESH_D days
or once a meeting of its own has been played since; MAX_NEW pairs a run at
most. NEVER FAILS THE RUN: an unreachable feed leaves the file as it was -
site_lib/prefacts.py then says less, never something wrong.
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "data", "h2h_feed.json")
WHY = ("Played meetings of the two sides of coming matches, from the 365scores head-to-head "
       "feed (h2h_feed.py). Keyed by the two raw names sorted and joined by '|'; `home` = "
       "which of a/b was at home that day. Only grows.")

# 4 until 2026-12-25: a page born four days before kick-off has no time to be
# found and ranked (29 of 304 coming matches linked a head-to-head page)
AHEAD_D = 14           # matches kicking off within this many days
# THE BIG PAIRS are asked a month ahead (SEO review 2026-12-12): four days is
# not time enough for a search engine to find and rank a new page, and the
# derbies people search all year had none. Arabic names as ar_team() writes
# them; a pair the hand list (site_lib/h2h.PAIRS) holds needs no line here.
# The owner picks this list. A far pair the feed cannot find yet is tried
# once a day (`tried`), never every run.
BIG_AHEAD_D = 35
BIG_PAIRS = [frozenset(p) for p in (
    ("ريال مدريد", "أتلتيكو مدريد"), ("برشلونة", "أتلتيكو مدريد"),
    ("مانشستر سيتي", "ليفربول"), ("مانشستر يونايتد", "مانشستر سيتي"), ("أرسنال", "تشيلسي"),
    ("أرسنال", "توتنهام هوتسبر"), ("أرسنال", "مانشستر يونايتد"), ("تشيلسي", "مانشستر يونايتد"),
    ("تشيلسي", "توتنهام هوتسبر"), ("ليفربول", "إيفرتون"), ("مانشستر سيتي", "تشيلسي"),
    ("ميلان", "إنتر ميلان"), ("يوفنتوس", "إنتر ميلان"), ("يوفنتوس", "ميلان"),
    ("روما", "لاتسيو"), ("نابولي", "يوفنتوس"),
    ("بايرن ميونخ", "بوروسيا دورتموند"), ("باريس سان جيرمان", "أولمبيك مارسيليا"),
)]
REFRESH_D = 21         # a pair is asked again after this long
MAX_NEW = 40           # pairs asked in one run
# our ids ARE the feed's ids for every competition fetch_data.py reads from
# 365scores; these come from football-data, so the coming game is looked up
# in the feed's own fixture list (one call a competition)
FD_COMPS = {"Premier League": 7, "Primera Division": 11, "Serie A": 17, "Bundesliga": 25,
            "Ligue 1": 35, "UEFA Champions League": 572}
# no table to stand on, or nobody asks: not fetched (site_lib/prefacts.NEWS_SKIP)
from site_lib.prefacts import NEWS_SKIP as _NEWS_SKIP   # noqa: E402 - the page's own list
# ... less the three Arab leagues search asks about (2026-12-25: Iraq 0 of 25
# coming matches with a head-to-head page, Syria 0 of 15, Libya 0 of 28). The
# feed names each club by id, so a pair is these two clubs whatever they share
# a name with. The second divisions and the Sudanese league stay out.
ASKED_ANYWAY = {"Iraq Stars League", "Syrian Premier League", "Libyan Premier League"}
SKIP_COMPS = set(_NEWS_SKIP) - ASKED_ANYWAY


def pair_key(a, b):
    return "|".join(sorted([a or "", b or ""]))


def load(path=OUT):
    try:
        with open(path, encoding="utf-8") as f:
            return (json.load(f) or {}).get("pairs") or {}
    except (OSError, ValueError):
        return {}


def parse_feed(j):
    """(home id, away id, [game]) of a games/h2h answer; game = {id, date,
    comp, hg, ag, home_id, status}. Played games only."""
    g = (j or {}).get("game") or {}
    hid = (g.get("homeCompetitor") or {}).get("id")
    aid = (g.get("awayCompetitor") or {}).get("id")
    out = []
    for x in g.get("h2hGames") or []:
        sc = x.get("scores") or []
        if len(sc) < 2 or sc[0] is None or sc[1] is None or sc[0] < 0 or sc[1] < 0:
            continue
        xh, xa = (x.get("homeCompetitor") or {}).get("id"), (x.get("awayCompetitor") or {}).get("id")
        if {xh, xa} != {hid, aid} or hid is None or aid is None:
            continue                                   # not a meeting of these two
        out.append({"id": x.get("id"), "date": (x.get("startTime") or "")[:10],
                    "comp": x.get("competitionDisplayName") or "",
                    "hg": int(sc[0]), "ag": int(sc[1]), "home_id": xh,
                    "status": x.get("statusText") or ""})
    return hid, aid, out


def clubs_of(j):
    """{'home': {id, url}, 'away': {id, url}} of a games/h2h answer: the feed's
    own id of each club and its Latin name (nameForURL) - what makes a pair
    THESE two clubs and gives a page its address when a club has no /team page."""
    g = (j or {}).get("game") or {}
    return {k: {"id": (g.get(k + "Competitor") or {}).get("id"),
                "url": ((g.get(k + "Competitor") or {}).get("nameForURL") or "").strip().lower()}
            for k in ("home", "away")}


def near_fixtures(fixtures, today, ahead=AHEAD_D):
    """The season's coming matches inside `ahead` days (fixtures.json): the
    day window of matches.json can end before the fourteenth day."""
    lim = (today + datetime.timedelta(days=ahead)).isoformat()
    out = []
    for lg in fixtures or []:
        for r in (lg or {}).get("rounds") or []:
            for m in r.get("matches") or []:
                d = str(m.get("kickoff") or "")[:10]
                if m.get("status") == "UPCOMING" and today.isoformat() <= d <= lim and m.get("match_id"):
                    out.append(dict(m, competition=m.get("competition") or (lg or {}).get("competition")))
    return out


def to_sides(games, hid, a_is_home):
    """feed games -> stored games: `home` = 'a' / 'b'. `a_is_home` says
    whether side a is the coming game's home side (whose id is `hid`)."""
    out = []
    for g in games:
        coming_home_was_home = g["home_id"] == hid
        side = "a" if coming_home_was_home == a_is_home else "b"
        out.append({k: g[k] for k in ("id", "date", "comp", "hg", "ag", "status")} | {"home": side})
    return out


def merge(old, new):
    """old + the games it does not hold (by id, then by date), newest first."""
    ids = {str(g.get("id")) for g in old}
    dates = {g.get("date") for g in old}
    add = [g for g in new if g.get("date") and str(g.get("id")) not in ids and g["date"] not in dates]
    return sorted(list(old) + add, key=lambda g: g.get("date") or "", reverse=True), len(add)


def is_big(m):
    from site_lib.names import ar_team
    return frozenset((ar_team(m.get("home")), ar_team(m.get("away")))) in BIG_PAIRS


def far_matches(fixtures, today, ahead=BIG_AHEAD_D):
    """The season's coming matches of the big pairs inside `ahead` days
    (fixtures.json: the day window of matches.json ends long before)."""
    lim = (today + datetime.timedelta(days=ahead)).isoformat()
    out = []
    for lg in fixtures or []:
        for r in (lg or {}).get("rounds") or []:
            for m in r.get("matches") or []:
                d = str(m.get("kickoff") or "")[:10]
                if m.get("status") == "UPCOMING" and today.isoformat() <= d <= lim and is_big(m):
                    out.append(m)
    return out


def wanted(matches, pairs, today, ahead=AHEAD_D, refresh=REFRESH_D, far=()):
    """The coming matches whose pair must be asked, soonest first. `far` =
    the big pairs' matches beyond the window (far_matches): asked too, once
    a day while the feed has no answer for them."""
    lim = (today + datetime.timedelta(days=ahead)).isoformat()
    near = {m.get("match_id") for m in matches}
    matches = list(matches) + [dict(m, _far=True) for m in far if m.get("match_id") not in near]
    old = (today - datetime.timedelta(days=refresh)).isoformat()
    out, seen = [], set()
    for m in sorted(matches, key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or "")):
        d = str(m.get("kickoff") or "")[:10]
        if m.get("status") != "UPCOMING" or not (today.isoformat() <= d <= lim or m.get("_far")):
            continue
        if m.get("competition") in SKIP_COMPS or not m.get("home") or not m.get("away"):
            continue
        key = pair_key(m["home"], m["away"])
        if key in seen:
            continue
        cur = pairs.get(key)
        # a pair asked before the clubs' ids were kept (2026-12-25) is asked once more
        if cur and (cur.get("fetched") or "") >= old and cur.get("ids"):
            continue
        if cur and cur.get("clash") == today.isoformat():
            continue
        if m.get("_far") and cur and cur.get("tried") == today.isoformat():
            continue
        seen.add(key)
        out.append(m)
    return out


def feed_ids(matches, fetch):
    """{our match_id: feed game id} for the football-data competitions, by
    the two names on the same day in the feed's fixture list."""
    import build_site as b
    import match_brief as MB
    out = {}
    for comp in sorted({m.get("competition") for m in matches} & set(FD_COMPS)):
        try:
            games = fetch(f"games/fixtures/?appTypeId=5&langId=27&timezoneName=Africa/Cairo"
                          f"&competitions={FD_COMPS[comp]}&showOdds=false").get("games") or []
        except Exception as e:                          # noqa: BLE001
            print(f"  ! {comp}: fixture list unreachable ({e})")
            continue
        idx = {}
        for g in games:
            names = frozenset((MB._norm((g.get("homeCompetitor") or {}).get("name") or ""),
                               MB._norm((g.get("awayCompetitor") or {}).get("name") or "")))
            idx[(names, (g.get("startTime") or "")[:10])] = g.get("id")
        for m in matches:
            if m.get("competition") != comp:
                continue
            names = frozenset((MB._norm(b.ar_team(m.get("home"))), MB._norm(b.ar_team(m.get("away")))))
            gid = idx.get((names, str(m.get("kickoff") or "")[:10]))
            if gid:
                out[m["match_id"]] = gid
    return out


def run(matches, pairs, today, fetch, max_new=MAX_NEW, log=print, far=(), slug_of=None):
    """Ask the feed for the pairs that need it. Returns (pairs, changed)."""
    # max_new counts the ASKS: a match the feed's fixture list does not hold
    # yet (fourteen days out) costs no call and must not take a place
    want = wanted(matches, pairs, today, far=far)
    asked = 0
    ids = feed_ids([m for m in want if m.get("competition") in FD_COMPS], fetch) if want else {}
    changed = False
    for m in want:
        gid = ids.get(m["match_id"]) if m.get("competition") in FD_COMPS else m.get("match_id")
        key = pair_key(m["home"], m["away"])
        if not gid:
            log(f"  - {key}: no feed game id")
            if m.get("_far"):                         # not asked again today
                names = sorted([m["home"], m["away"]])
                pairs[key] = dict(pairs.get(key) or {"a": names[0], "b": names[1], "games": []}, tried=today.isoformat())
                changed = True
            continue
        if asked >= max_new:
            break
        asked += 1
        try:
            _j = fetch(f"games/h2h/?appTypeId=5&langId=27&gameId={int(gid)}")
            hid, _aid, games = parse_feed(_j)
            _cl = clubs_of(_j)
        except Exception as e:                          # noqa: BLE001
            log(f"  ! {key}: feed unreachable ({e})")
            continue
        cur = pairs.get(key) or {"a": sorted([m["home"], m["away"]])[0], "b": sorted([m["home"], m["away"]])[1]}
        _ah = cur["a"] == m["home"]
        ids = {"a": hid if _ah else _aid, "b": _aid if _ah else hid}
        if cur.get("ids") and None not in ids.values() and set(cur["ids"].values()) != set(ids.values()):
            # the same two NAMES, two other clubs (النصر والهلال: Riyadh and
            # Benghazi): their games never join this pair's
            log(f"  ! {key}: other clubs under the same names ({sorted(ids.values())} vs {sorted(cur['ids'].values())}) - left alone")
            pairs[key] = dict(cur, clash=today.isoformat())
            changed = True
            continue
        got = to_sides(games, hid, a_is_home=_ah)
        merged, n = merge(cur.get("games") or [], got)
        # `comp`: the pair's competition, kept so its page outlives the fixture (site_lib/h2h.set_auto_pairs)
        pairs[key] = {"fetched": today.isoformat(), "a": cur["a"], "b": cur["b"], "games": merged,
                      "comp": m.get("competition") or cur.get("comp")}
        if None not in ids.values():
            pairs[key]["ids"] = ids
        url = {"a": _cl["home" if _ah else "away"]["url"], "b": _cl["away" if _ah else "home"]["url"]}
        if all(url.values()):
            pairs[key]["url"] = url
        # the page's address, written ONCE (slugs are never renamed): only for a
        # pair that has no address of its own from two /team pages
        slug = cur.get("slug") or (slug_of(pairs[key]) if slug_of else None)
        if slug:
            pairs[key]["slug"] = slug
        changed = True
        log(f"  {key}: feed {len(got)}, added {n}, held {len(merged)}")
    return pairs, changed


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--max", type=int, default=MAX_NEW)
    a = ap.parse_args()
    try:
        import match_brief as MB
        from site_lib.loaders import load as load_data
        matches = load_data("matches.json")
        pairs = load()
        today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2))).date()
        _fx = load_data("fixtures.json")
        _have = {m.get("match_id") for m in matches}
        _all = list(matches) + [m for m in near_fixtures(_fx, today) if m["match_id"] not in _have]
        from site_lib import h2h as _H
        if a.dry:
            for m in wanted(_all, pairs, today, far=far_matches(_fx, today))[:a.max]:
                print(f"  would ask: {m.get('kickoff')} {m.get('competition')} {pair_key(m['home'], m['away'])}")
            return 0
        pairs, changed = run(_all, pairs, today, MB._s365, a.max, far=far_matches(_fx, today), slug_of=_H.open_slug)
        if changed:
            with open(OUT, "w", encoding="utf-8", newline="\n") as f:
                json.dump({"_why": WHY, "pairs": pairs}, f, ensure_ascii=False, indent=1)
                f.write("\n")
            print(f"  wrote data/h2h_feed.json ({len(pairs)} pairs)")
        else:
            print("  nothing to ask")
    except Exception as e:                              # noqa: BLE001 - never fails the publish run
        print(f"h2h_feed: skipped ({e!r})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
