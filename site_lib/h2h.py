"""Head-to-head pages (/h2h/<slug>) - the data side (2026-11-13).

«مواجهات الأهلي والزمالك» is searched all year, not only on derby day, and
the site had no page for it. The page is COMPUTED, never written: every
number and sentence comes from the meetings list below.

Where the meetings come from, in this order:
  data/h2h_history.json   the 365scores head-to-head feed, saved by
                          h2h_history.py (in git; it only ever grows)
  our own match data      every finished meeting the build knows (m_all) that
                          the file does not hold yet - so a new derby joins
                          the page on the next publish, with no fetch
  data/h2h_notes.json     hand-checked facts the feed cannot know: a result
                          awarded by decision (its goals are not counted), a
                          draw settled on penalties

The page says how many meetings it holds and since when. It never claims an
all-time record: the feed starts in 2022.

Slugs are indexed URLs - never rename one. A new pair = one line in PAIRS
and one run of h2h_history.py.
"""
import datetime
import json
import os

from site_lib.arabic import _AR_MONTHS
from site_lib.config import DATA
from site_lib.names import ar_team, comp_label

# `game` = any 365scores game id between the two (the feed is asked by game).
PAIRS = [
    {"slug": "al-ahly-zamalek", "a": "الأهلي", "b": "الزمالك",
     "a_slug": "al-ahly", "b_slug": "zamalek",
     "league": "Egyptian Premier League", "game": 4804684},
    # 2026-11-13 (SEO review): the season's title match is 23 Nov; a club
    # without a /team page has slug None
    {"slug": "al-ahly-pyramids", "a": "الأهلي", "b": "بيراميدز",
     "a_slug": "al-ahly", "b_slug": "pyramids",
     "league": "Egyptian Premier League", "game": 4804736},
    {"slug": "zamalek-pyramids", "a": "الزمالك", "b": "بيراميدز",
     "a_slug": "zamalek", "b_slug": "pyramids",
     "league": "Egyptian Premier League", "game": 4804928},
    {"slug": "trabzonspor-fenerbahce", "a": "طرابزون سبور", "b": "فنربخشة",
     "a_slug": "trabzonspor", "b_slug": "fenerbahce",      # its page exists since 2026-11-19
     "league": "Turkish Super Lig", "game": 4763717},
    # 2026-11-19 (SEO review): «اخر مباريات الاهلي وبيراميدز» sits at 7-11 with
    # four pairs on the site. Ten more, each with a 365scores game id from
    # our own fixtures: the Turkish big four among themselves, the Saudi big
    # three, the Tunis and Algiers derbies. NOT added: بيراميدز × الهلال
    # السوداني and الزمالك × النادي الأفريقي (the feed holds no past meeting -
    # a pair with fewer than four gets no page); الاتحاد × الأهلي (Saudi) - on this
    # site the bare «الأهلي» is the Egyptian club, and a pair's two names are
    # its title.
    {"slug": "galatasaray-fenerbahce", "a": "جلطة سراي", "b": "فنربخشة",
     "a_slug": "galatasaray", "b_slug": "fenerbahce", "league": "Turkish Super Lig", "game": 4763765},
    {"slug": "besiktas-fenerbahce", "a": "بشكتاش", "b": "فنربخشة",
     "a_slug": "besiktas", "b_slug": "fenerbahce", "league": "Turkish Super Lig", "game": 4764286},
    {"slug": "galatasaray-besiktas", "a": "جلطة سراي", "b": "بشكتاش",
     "a_slug": "galatasaray", "b_slug": "besiktas", "league": "Turkish Super Lig", "game": 4763734},
    {"slug": "trabzonspor-galatasaray", "a": "طرابزون سبور", "b": "جلطة سراي",
     "a_slug": "trabzonspor", "b_slug": "galatasaray", "league": "Turkish Super Lig", "game": 4764299},
    {"slug": "trabzonspor-besiktas", "a": "طرابزون سبور", "b": "بشكتاش",
     "a_slug": "trabzonspor", "b_slug": "besiktas", "league": "Turkish Super Lig", "game": 4764316},
    {"slug": "al-hilal-al-nassr", "a": "الهلال", "b": "النصر",
     "a_slug": None, "b_slug": None, "league": "Saudi Pro League", "game": 4789387},
    {"slug": "al-hilal-al-ittihad", "a": "الهلال", "b": "الاتحاد",
     "a_slug": None, "b_slug": None, "league": "Saudi Pro League", "game": 4789468},
    {"slug": "al-nassr-al-ittihad", "a": "النصر", "b": "الاتحاد",
     "a_slug": None, "b_slug": None, "league": "Saudi Pro League", "game": 4788243},
    {"slug": "esperance-club-africain", "a": "الترجي", "b": "النادي الأفريقي",
     "a_slug": None, "b_slug": None, "league": "Tunisian Ligue 1", "game": 4798225},
    {"slug": "mc-alger-usm-alger", "a": "مولودية الجزائر", "b": "اتحاد العاصمة",
     "a_slug": None, "b_slug": None, "league": "Algerian Ligue 1", "game": 4803179},
    # 2026-11-26 (SEO review): /h2h/zamalek-pyramids sits at 7.4 and takes
    # clicks, and the curated European clubs had no pair at all. The Clasico
    # and the four pairs of the curated English clubs the feed's season holds
    # a game for (ids from the feed's own fixtures and results).
    {"slug": "real-madrid-barcelona", "a": "ريال مدريد", "b": "برشلونة",
     "a_slug": "real-madrid", "b_slug": "barcelona", "league": "Primera Division", "game": 4750514},
    {"slug": "liverpool-man-united", "a": "ليفربول", "b": "مانشستر يونايتد",
     "a_slug": "liverpool", "b_slug": "man-united", "league": "Premier League", "game": 4741995},
    {"slug": "arsenal-man-city", "a": "أرسنال", "b": "مانشستر سيتي",
     "a_slug": "arsenal", "b_slug": "man-city", "league": "Premier League", "game": 4741992},
    {"slug": "arsenal-liverpool", "a": "أرسنال", "b": "ليفربول",
     "a_slug": "arsenal", "b_slug": "liverpool", "league": "Premier League", "game": 4742014},
    {"slug": "liverpool-chelsea", "a": "ليفربول", "b": "تشيلسي",
     "a_slug": "liverpool", "b_slug": "chelsea", "league": "Premier League", "game": 4741968},
]

# ---- EVERY PAIR WE HOLD (SEO review 2026-12-03, item 15) ----------------
# Nineteen pairs by hand above; data/h2h_feed.json (h2h_feed.py, «only grows»)
# holds the meetings of every pair that has been about to play since 26
# November - eighty of them between two sides that both have a /team page and
# with four meetings or more, and none had a page. /h2h is the one kind of
# page that took clicks beyond the site's name.
#
# AUTO is filled once a build (set_auto_pairs) and joins PAIRS everywhere a
# pair is looked up or linked. What a pair needs:
#   - its competition, read from OUR fixtures (the two raw names meet there):
#     the feed's key is names only, and a name alone is not a club here;
#   - exactly ONE club page for each side inside that competition;
#   - neither Arabic name answering to two pages («الأهلي» is Cairo and
#     Jeddah - the hand list left those out for the same reason: a pair's two
#     names are its title);
#   - four played meetings on record.
# The slug is the two page slugs in alphabetical order - the same two clubs
# always give the same address. SLUGS ARE NEVER RENAMED.
AUTO = []
MIN_MEETINGS = 4


def all_pairs():
    return PAIRS + AUTO


def _feed_games(entry):
    """A feed entry's games in the saved history's shape (home / away by name)."""
    ra, rb = entry.get("a") or "", entry.get("b") or ""
    return [{"id": g.get("id"), "date": g.get("date"), "comp": g.get("comp"),
             "home": ra if g.get("home") == "a" else rb, "away": rb if g.get("home") == "a" else ra,
             "hg": g.get("hg"), "ag": g.get("ag"), "status": g.get("status") or ""}
            for g in entry.get("games") or [] if g.get("home") in ("a", "b")]


def set_auto_pairs(fx_by_comp, feed=None, pages=None):
    """Fill AUTO from the head-to-head feed. Returns how many pairs."""
    from site_lib.clubs import TEAM_PAGES
    from site_lib.names import _team_match
    pages = TEAM_PAGES if pages is None else pages
    feed = _load("h2h_feed.json") if feed is None else feed
    comp_of = {}
    for comp, fx in (fx_by_comp or {}).items():
        for r in (fx or {}).get("rounds") or []:
            for m in r.get("matches") or []:
                if m.get("home") and m.get("away"):
                    comp_of.setdefault(pair_key(m["home"], m["away"]), comp)

    def answers(name):                    # how many club pages a bare Arabic name means
        return sum(1 for tp in pages if tp["name"] == name or any(t == name for t, _ in tp["match_tokens"]))

    def page(comp, raw):
        hit = [tp for tp in pages if _team_match(tp, {"competition": comp, "home": raw, "away": ""})]
        return hit[0] if len(hit) == 1 else None
    have = {pair_key(p["a"], p["b"]) for p in PAIRS}
    slugs = {p["slug"] for p in PAIRS}
    out = []
    for key in sorted(feed):
        e = feed[key]
        ra, rb = e.get("a") or "", e.get("b") or ""
        comp = comp_of.get(pair_key(ra, rb))
        if not comp:
            continue
        played = [g for g in _feed_games(e) if g.get("hg") is not None and g.get("ag") is not None and g.get("date")]
        if len(played) < MIN_MEETINGS:
            continue
        pa, pb = page(comp, ra), page(comp, rb)
        if not pa or not pb or pa is pb:
            continue
        a, b = ar_team(ra), ar_team(rb)
        if answers(a) > 1 or answers(b) > 1 or pair_key(a, b) in have:
            continue
        (s1, n1), (s2, n2) = sorted(((pa["slug"], a), (pb["slug"], b)))
        slug = f"{s1}-{s2}"
        if slug in slugs or f"{s2}-{s1}" in slugs:
            continue
        slugs.add(slug)
        have.add(pair_key(a, b))
        out.append({"slug": slug, "a": n1, "b": n2, "a_slug": s1, "b_slug": s2,
                    "league": comp, "auto": True, "feed_key": key})
    AUTO[:] = out
    return len(out)


# how the feed says a game ended (h2h_history.py keeps its words)
_AWARDED = "فوز تقني"
_PENS = "ركلات الترجيح"


def pair_key(a, b):
    """The key both data files use: the two Arabic names, sorted."""
    return "|".join(sorted((a, b)))


def pairs_for_club(slug):
    """Every pair this club page belongs to."""
    return [p for p in all_pairs() if slug and slug in (p["a_slug"], p["b_slug"])]


def pair_for_club(slug):
    """The first pair this club page belongs to, or None."""
    return (pairs_for_club(slug) or [None])[0]


def pairs_for_league(comp):
    """The pairs whose home competition is `comp` (links on its hub pages)."""
    return [p for p in all_pairs() if p["league"] == comp]


def pair_of_match(home, away):
    """The pair these two sides make, or None."""
    for p in all_pairs():
        if is_pair(p, home, away):
            return p
    return None


def pair_in_text(text):
    """The first pair whose two names both appear in `text` (an article
    title), or None."""
    # the hand list only: an auto pair's two names in one title are not
    # enough to call it THE story of that pair (a round-up names many clubs)
    for p in PAIRS:
        if p["a"] in (text or "") and p["b"] in (text or ""):
            return p
    return None


# the derbies the home block always carries (GSC 2026-12-10: the most-shown
# /h2h pages, plus the derby of each curated league); slugs, in this order
HOME_BIG = ("al-ahly-zamalek", "zamalek-pyramids", "al-ahly-pyramids", "real-madrid-barcelona",
            "esperance-club-africain", "al-hilal-al-nassr")


def home_pairs(matches, today, k=8, days=7, soon_max=4):
    """The pairs the home page links (2026-12-10, GSC: /h2h held 3,900
    impressions at position 8.6 and the home page - our strongest page -
    linked none): up to `soon_max` pairs that meet in the next `days` days
    (the hand list first, then soonest), then HOME_BIG, up to `k`. Only a
    pair whose saved history already holds MIN_MEETINGS games - its page is
    written for sure (the build adds our own finished meetings on top)."""
    import datetime as _dt
    end = (_dt.date.fromisoformat(today) + _dt.timedelta(days=days)).isoformat()
    by_slug = {p["slug"]: p for p in all_pairs()}
    hand = {p["slug"] for p in PAIRS}
    out, seen = [], set()

    def ok(p):
        return p and p["slug"] not in seen and len(meetings(p, load_history(p), {})) >= MIN_MEETINGS
    soon = []
    for m in sorted(matches or [], key=lambda m: m.get("kickoff") or ""):
        d = (m.get("kickoff") or "")[:10]
        if (m.get("status") or "").upper() in ("FINISHED", "POSTPONED", "CANCELLED") or not (today <= d <= end):
            continue
        p = pair_of_match(m.get("home"), m.get("away"))
        if p and p not in soon:
            soon.append(p)
    soon.sort(key=lambda p: p["slug"] not in hand)       # stable: soonest stays first inside each group
    for p in soon:
        if len(out) < soon_max and ok(p):
            seen.add(p["slug"])
            out.append(p)
    for slug in HOME_BIG:
        p = by_slug.get(slug)
        if ok(p):
            seen.add(p["slug"])
            out.append(p)
    return out[:k]


def link_label(pair):
    return f"تاريخ مواجهات {pair['a']} و{pair['b']}"


_FILES = {}


def _load(name):
    """A pairs file, read once a build (eighty auto pairs ask for the feed)."""
    if name not in _FILES:
        try:
            with open(os.path.join(DATA, name), encoding="utf-8") as f:
                _FILES[name] = json.load(f).get("pairs") or {}
        except (OSError, ValueError):
            _FILES[name] = {}
    return _FILES[name]


def load_history(pair):
    """[{id, date, comp, home, away, hg, ag}] saved from the feed, or []."""
    if pair.get("feed_key"):              # an auto pair: its games are in the coming-matches feed
        return _feed_games(_load("h2h_feed.json").get(pair["feed_key"]) or {})
    return list((_load("h2h_history.json").get(pair_key(pair["a"], pair["b"])) or {}).get("games") or [])


def load_notes(pair):
    """{date: {note, played, winner}} for this pair, or {}."""
    return (_load("h2h_notes.json").get(pair_key(pair["a"], pair["b"])) or {}).get("games") or {}


def notes_for(pair, history):
    """{date: {note, played, winner}}: what the FEED says about each saved
    game (an awarded result, a shoot-out and its winner), with the
    hand-checked file on top - a hand note always wins."""
    out = {}
    for g in history or []:
        st, d = g.get("status") or "", (g.get("date") or "")[:10]
        if _AWARDED in st:
            out[d] = {"note": "قرار إداري", "played": False}
        elif _PENS in st and g.get("win") in (1, 2):
            w = ar_team(g.get("home") if g["win"] == 1 else g.get("away"))
            out[d] = {"note": f"{w} بالترجيح", "winner": w}
    out.update(load_notes(pair))
    return out


def is_pair(pair, home, away):
    return {ar_team(home), ar_team(away)} == {pair["a"], pair["b"]}


def meetings(pair, history, m_all):
    """Every played meeting, newest first: the saved feed plus our own
    finished matches the file does not hold (matched by id, then by date).
    Each game: {id, date, comp, home, away, hg, ag, ours} - `ours` is the
    match id when the site has a page for it."""
    out, ids, dates = [], set(), set()
    ours = {}
    for m in (m_all or {}).values():
        if is_pair(pair, m.get("home"), m.get("away")) and m.get("match_id"):
            ours[str(m["match_id"])] = m
    for g in history:
        if g.get("hg") is None or g.get("ag") is None or not g.get("date"):
            continue
        if not is_pair(pair, g.get("home"), g.get("away")):
            continue                      # never another pair's game
        if _PENS in (g.get("status") or "") and int(g["hg"]) != int(g["ag"]):
            # a shoot-out follows a LEVEL score: an uneven one here is the
            # shoot-out's own count saved as the result (الزمالك 5-4 بيراميدز,
            # 2025-11-06), so the real score is unknown - the game is left out
            # rather than shown wrong
            continue
        gid = str(g.get("id") or "")
        out.append({"id": gid, "date": g["date"][:10], "comp": g.get("comp") or "",
                    "home": ar_team(g.get("home")), "away": ar_team(g.get("away")),
                    "hg": int(g["hg"]), "ag": int(g["ag"]),
                    "ours": gid if gid in ours else None})
        ids.add(gid)
        dates.add(g["date"][:10])
    for mid, m in ours.items():
        if (m.get("status") or "").upper() != "FINISHED":
            continue
        if m.get("home_score") is None or m.get("away_score") is None:
            continue
        d = (m.get("kickoff") or "")[:10]
        if mid in ids or d in dates or not d:
            continue
        out.append({"id": mid, "date": d, "comp": comp_label(m.get("competition")),
                    "home": ar_team(m.get("home")), "away": ar_team(m.get("away")),
                    "hg": int(m["home_score"]), "ag": int(m["away_score"]), "ours": mid})
    out.sort(key=lambda g: g["date"], reverse=True)
    return out


def winner(g):
    """The club that won this game on the official score, or None for a draw."""
    if g["hg"] > g["ag"]:
        return g["home"]
    if g["ag"] > g["hg"]:
        return g["away"]
    return None


def was_played(g, notes):
    return (notes.get(g["date"]) or {}).get("played", True)


def tally(games, pair, notes):
    """{wins: {a, b}, draws, goals: {a, b}, awarded} - the goals of a result
    awarded by decision are not counted; the result itself is."""
    a, b = pair["a"], pair["b"]
    wins, goals, draws, awarded = {a: 0, b: 0}, {a: 0, b: 0}, 0, 0
    for g in games:
        w = winner(g)
        if w:
            wins[w] += 1
        else:
            draws += 1
        if was_played(g, notes):
            goals[g["home"]] += g["hg"]
            goals[g["away"]] += g["ag"]
        else:
            awarded += 1
    return {"wins": wins, "draws": draws, "goals": goals, "awarded": awarded}


def comp_base(name):
    """«الدوري المصري - المرحلة النهائية» -> «الدوري المصري»: the competition
    without its stage, so one table row holds one competition."""
    return (name or "").split(" - ")[0].strip() or "أخرى"


def by_competition(games, pair):
    """[(competition, games, wins a, draws, wins b)] most meetings first."""
    a, b = pair["a"], pair["b"]
    rows = {}
    for g in games:
        r = rows.setdefault(comp_base(g["comp"]), [0, 0, 0, 0])
        r[0] += 1
        w = winner(g)
        r[1 if w == a else (3 if w == b else 2)] += 1
    return sorted(((c, *r) for c, r in rows.items()), key=lambda x: (-x[1], x[0]))


def biggest_win(games, notes):
    """The played game with the widest margin (the newest one on a tie)."""
    best = None
    for g in games:                                  # newest first
        if not was_played(g, notes) or winner(g) is None:
            continue
        if best is None or abs(g["hg"] - g["ag"]) > abs(best["hg"] - best["ag"]):
            best = g
    return best


def last_win(games, club):
    for g in games:
        if winner(g) == club:
            return g
    return None


def unbeaten_run(games, pair):
    """(club, n): the club that has not lost any of the newest n meetings,
    when the newest decided game was its win. (None, 0) otherwise."""
    lead = next((winner(g) for g in games if winner(g)), None)
    if not lead:
        return None, 0
    n = 0
    for g in games:
        if winner(g) not in (lead, None):
            break
        n += 1
    return lead, n


def next_meeting(pair, m_all, today, fx_by_comp=None):
    """Our next scheduled match between the two, or None: from the matches
    that have a page (m_all) and from the season's fixtures, so a meeting weeks
    away still shows."""
    pool = dict(m_all or {})
    for fx in (fx_by_comp or {}).values():
        for r in (fx or {}).get("rounds") or []:
            for m in r.get("matches") or []:
                pool.setdefault(m.get("match_id"), m)
    up = [m for m in pool.values()
          if is_pair(pair, m.get("home"), m.get("away"))
          and (m.get("status") or "").upper() in ("UPCOMING", "LIVE")
          and (m.get("kickoff") or "") >= today]
    return min(up, key=lambda m: m.get("kickoff") or "") if up else None


def ar_date(iso):
    """«11 أكتوبر 2026»"""
    try:
        d = datetime.date.fromisoformat((iso or "")[:10])
    except ValueError:
        return iso or ""
    return f"{d.day} {_AR_MONTHS[d.month]} {d.year}"


def ar_month_year(iso):
    """«يوليو 2022»"""
    try:
        d = datetime.date.fromisoformat((iso or "")[:10])
    except ValueError:
        return iso or ""
    return f"{_AR_MONTHS[d.month]} {d.year}"


def score_line(g):
    """«الزمالك 0 - 2 الأهلي» - the score with SPACES, so the numbers stay on
    their own sides in a right-to-left sentence."""
    return f"{g['home']} {g['hg']} - {g['ag']} {g['away']}"
