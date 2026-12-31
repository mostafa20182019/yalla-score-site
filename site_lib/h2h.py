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

  data/h2h_full.json      a pair's hand-checked OLDER games (page_history,
                          2026-12-12) - the page only, the owner reads the
                          list before it goes in

The page says how many meetings it holds and since when. It never claims an
all-time record: the feed starts in 2022, a checked record at its first game.

Slugs are indexed URLs - never rename one. A new pair = one line in PAIRS
and one run of h2h_history.py.
"""
import datetime
import json
import os

from site_lib.arabic import _AR_MONTHS
from site_lib.config import DATA
from site_lib.names import ar_team, ar_team_in, comp_label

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


def has_page(pair, m_all):
    """The test site_pages/h2h.py writes a page by: four meetings on record
    (friendlies counted for the address, never in the tally)."""
    fr = []
    games = meetings(pair, page_history(pair), m_all, friendlies=fr)
    return bool(games) and len(games) + len(fr) >= MIN_MEETINGS


def drop_pageless(m_all):
    """Take out of AUTO the feed pairs that will get no page, BEFORE any page
    links one. Returns their slugs.

    WHY (2026-12-30): set_auto_pairs counts the feed's played games, the page
    counts meetings() - which leaves out another pair's game and a shoot-out
    saved as a score. /h2h/hoffenheim-sv-07-elversberg passed the first and
    failed the second: no page, and a link to it on the league's standings
    and fixtures pages and on a match page (a 404 from our own links). The
    hand-listed PAIRS are left alone."""
    gone = [p["slug"] for p in AUTO if not has_page(p, m_all)]
    AUTO[:] = [p for p in AUTO if p["slug"] not in gone]
    return gone


def _feed_games(entry):
    """A feed entry's games in the saved history's shape (home / away by name)."""
    ra, rb = entry.get("a") or "", entry.get("b") or ""
    return [{"id": g.get("id"), "date": g.get("date"), "comp": g.get("comp"),
             "home": ra if g.get("home") == "a" else rb, "away": rb if g.get("home") == "a" else ra,
             "hg": g.get("hg"), "ag": g.get("ag"), "status": g.get("status") or ""}
            for g in entry.get("games") or [] if g.get("home") in ("a", "b")]


def _comp_of_games(entry):
    """Our key of the LEAGUE most of a feed entry's games were played in, or None."""
    from site_lib.competitions import COMP_SLUG
    back = {comp_label(k): k for k in COMP_SLUG}
    seen = {}
    for g in entry.get("games") or []:
        k = back.get((g.get("comp") or "").split(" - ")[0].strip())
        if k:
            seen[k] = seen.get(k, 0) + 1
    return max(seen, key=seen.get) if seen else None


# OPEN PAIRS (2026-12-25): two clubs with no /team page (Iraq, Syria, Libya,
# Tunisia, Morocco, Algeria...) had no head-to-head page whatever the feed
# held - 156 pairs with four meetings. The feed names each club by its own id
# and a Latin name, so:
#   - the pair is THESE two clubs: h2h_feed.py keeps the two ids and refuses
#     another two clubs under the same names;
#   - the address is the two Latin names in alphabetical order, written into
#     the feed entry ONCE (`slug`) - a /team page born later never renames it;
#   - a name that answers to a club page of ours («الاتحاد», «الأهلي») is not
#     titled on its own: the pair is left out, as the hand list always did;
#   - a game of another country's league under the entry leaves the pair out.
import re as _re


def _one_page(pages, comp, raw):
    from site_lib.names import _team_match
    hit = [tp for tp in pages if _team_match(tp, {"competition": comp, "home": raw, "away": ""})]
    return hit[0] if len(hit) == 1 else None


def open_slug(entry, pages=None):
    """The address of a feed entry's page when it cannot come from two /team
    pages, or None. h2h_feed.py writes it into the entry once."""
    from site_lib.clubs import TEAM_PAGES
    pages = TEAM_PAGES if pages is None else pages
    comp, url = entry.get("comp"), entry.get("url") or {}
    if not comp or not entry.get("ids") or not url.get("a") or not url.get("b") or url["a"] == url["b"]:
        return None
    pa, pb = _one_page(pages, comp, entry.get("a") or ""), _one_page(pages, comp, entry.get("b") or "")
    if pa and pb and pa is not pb:
        return None                       # two pages: the page slugs are the address
    slug = "-".join(sorted([url["a"], url["b"]]))
    if not _re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or slug in {p["slug"] for p in PAIRS}:
        return None
    return slug


def _foreign_game(entry, comp):
    """True when the entry holds a game of a league of ANOTHER country than
    `comp`'s (both known in venue.LEAGUE_CC)."""
    from site_lib.competitions import COMP_SLUG
    from site_lib.venue import LEAGUE_CC
    mine = LEAGUE_CC.get(comp)
    if not mine:
        return False
    back = {comp_label(k): k for k in COMP_SLUG}
    for g in entry.get("games") or []:
        cc = LEAGUE_CC.get(back.get((g.get("comp") or "").split(" - ")[0].strip()))
        if cc and not (cc & mine):
            return True
    return False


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
        # the competition: our fixtures, else what the feed run wrote down, else
        # the league most of the saved games were played in. Fixtures alone
        # dropped a page the day its last meeting of the season left them -
        # /h2h/al-ettifaq-al-hilal-saudi went 404 that way (2026-12-13), and an
        # indexed address must not disappear.
        comp = comp_of.get(pair_key(ra, rb)) or e.get("comp") or _comp_of_games(e)
        if not comp:
            continue
        played = [g for g in _feed_games(e) if g.get("hg") is not None and g.get("ag") is not None and g.get("date")]
        if len(played) < MIN_MEETINGS:
            continue
        pa, pb = page(comp, ra), page(comp, rb)
        if e.get("slug") or not pa or not pb or pa is pb:
            # an open pair (see OPEN PAIRS above): its address is the entry's own
            slug = e.get("slug")
            a, b = ar_team(ra), ar_team(rb)
            if (not slug or not e.get("ids") or a == b or answers(a) > 1 or answers(b) > 1
                    or (answers(a) and not pa) or (answers(b) and not pb)
                    or pair_key(a, b) in have or slug in slugs or _foreign_game(e, comp)):
                continue
            slugs.add(slug)
            have.add(pair_key(a, b))
            out.append({"slug": slug, "a": a, "b": b, "a_slug": pa["slug"] if pa else None,
                        "b_slug": pb["slug"] if pb else None, "league": comp, "auto": True,
                        "open": True, "feed_key": key})
            continue
        a, b = ar_team(ra), ar_team(rb)
        bare_a, bare_b, country = a, b, None
        if answers(a) > 1 or answers(b) > 1:
            # a name two clubs share («الأهلي» is Cairo and Jeddah): the pair
            # was refused outright until 2026-12-13, which left the most
            # searched club with two pages. It is let in when the country
            # is certain: the coming match's competition says it, EVERY
            # domestic game the feed holds under this key is that
            # country's (one of the other country = two clubs under one
            # key, refused), and only those games are counted.
            country = _country(comp)
            if not country or any(_marks(g.get("comp")) not in (country, None) for g in played):
                continue
            played = [g for g in played if _marks(g.get("comp")) == country]
            if len(played) < MIN_MEETINGS:
                continue
            a, b = ar_team_in(ra, comp), ar_team_in(rb, comp)
        if pair_key(a, b) in have:
            continue
        (s1, n1), (s2, n2) = sorted(((pa["slug"], a), (pb["slug"], b)))
        slug = f"{s1}-{s2}"
        if slug in slugs or f"{s2}-{s1}" in slugs:
            continue
        slugs.add(slug)
        have.add(pair_key(a, b))
        out.append({"slug": slug, "a": n1, "b": n2, "a_slug": s1, "b_slug": s2,
                    "league": comp, "auto": True, "feed_key": key}
                   | ({"country": country,
                       "alias": {k: v for k, v in ((bare_a, a), (bare_b, b)) if k != v}} if country else {}))
    AUTO[:] = out
    return len(out)


# ---- a name two clubs share ---------------------------------------------
# The country of a competition of ours, and of a game in the feed (its
# Arabic competition name). None = neither: a friendly, a continental cup.
_MARKS = {"eg": ("المصري", "مصر"), "sa": ("السعود", "الملك", "خادم الحرمين")}


def _country(comp):
    c = comp or ""
    return "eg" if c.startswith("Egypt") else "sa" if c.startswith("Saudi") else None


def _marks(feed_comp):
    hit = [k for k, words in _MARKS.items() if any(w in (feed_comp or "") for w in words)]
    return hit[0] if len(hit) == 1 else None


def _side(pair, raw):
    """A side's name as THIS pair writes it («الأهلي السعودي» in a Saudi pair)."""
    nm = ar_team(raw)
    return (pair.get("alias") or {}).get(nm, nm)


# a friendly is listed, never counted (the owner's rule for the full records,
# 2026-12-12; «كم مرة فاز» counted two summer friendlies in the Clasico)
# «كأس موسم الرياض» is a friendly cup too (2026-12-26: it stood in the
# Al Hilal v Al Nassr count; both full lists keep it out of the official games)
_FRIENDLY = ("الودية", "موسم الرياض")


def is_friendly(g):
    return any(f in (g.get("comp") or "") for f in _FRIENDLY)


def others(pair, side, live=None):
    """[(the other club, slug)] - the other head-to-head pages of one side of
    this pair (`side` = 'a' / 'b'), those in `live` when it is given."""
    slug, name = pair.get(side + "_slug"), pair[side]
    out = []
    for p in all_pairs():
        if p["slug"] == pair["slug"] or (live is not None and p["slug"] not in live):
            continue
        if slug:
            hit = "a" if p.get("a_slug") == slug else "b" if p.get("b_slug") == slug else None
        else:
            hit = None if p["league"] != pair["league"] else "a" if p["a"] == name else "b" if p["b"] == name else None
        if hit:
            out.append((p["b" if hit == "a" else "a"], p["slug"]))
    return out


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


def pair_of_match(home, away, comp=None):
    """The pair these two sides make, or None. `comp` (our competition key)
    tells a shared name's two clubs apart."""
    for p in all_pairs():
        if is_pair(p, home, away, comp):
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
        games = _feed_games(_load("h2h_feed.json").get(pair["feed_key"]) or {})
        if pair.get("country"):          # a shared name: that country's games only
            games = [g for g in games if _marks(g.get("comp")) == pair["country"]]
        return games
    return list((_load("h2h_history.json").get(pair_key(pair["a"], pair["b"])) or {}).get("games") or [])


def load_full(pair):
    """The hand-checked full record of a pair (data/h2h_full.json, keyed by
    the page slug), or {}."""
    return _load("h2h_full.json").get(pair["slug"]) or {}


def page_history(pair):
    """The games the PAGE counts (2026-12-12, GSC: searchers ask «عبر التاريخ»,
    «من 2018», and the feed starts in 2022): the saved feed, with the pair's
    hand-checked full record under it when there is one.

    A game both hold (same date) keeps the feed's id / status / stage and
    takes the checked SCORE and sides - the feed once saved a shoot-out's
    count as the result (2025-11-06). A game only the record holds joins with
    no id. The feed's newer games stay as they are. Only the page reads this:
    cards and reels keep load_history (their length is the feed's window)."""
    history = load_history(pair)
    full = load_full(pair).get("games") or []
    if not full:
        return history
    by_date = {(g.get("date") or "")[:10]: g for g in history}
    out, used = [], set()
    for f in full:
        d = (f.get("date") or "")[:10]
        g = dict(by_date.get(d) or {"id": None, "date": d, "comp": f.get("comp") or "", "status": ""})
        g.update({"home": f["home"], "away": f["away"], "hg": f["hg"], "ag": f["ag"]})
        if f.get("era"):
            g["era"] = f["era"]
        out.append(g)
        used.add(d)
    out += [g for g in history if (g.get("date") or "")[:10] not in used]
    # the feed's name of a competition, as the record names it (`comp_alias`,
    # 2026-12-26: «كأس الملك سلمان للاندية الابطال» stood apart from the
    # record's «البطولة العربية للأندية» in the by-competition table)
    alias = load_full(pair).get("comp_alias") or {}
    if alias:
        for g in out:
            base, sep, stage = " ".join((g.get("comp") or "").split()).partition(" - ")
            if base in alias:
                g["comp"] = alias[base] + sep + stage
    return out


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
            w = _side(pair, g.get("home") if g["win"] == 1 else g.get("away"))
            out[d] = {"note": f"{w} بالترجيح", "winner": w}
        elif g.get("era"):
            # the full record: the name the club played under then
            out[d] = {"note": f"باسم {g['era']}"}
    out.update(load_notes(pair))
    return out


def is_pair(pair, home, away, comp=None):
    """Are these two sides this pair? With `comp` (a match of ours) a shared
    name is read in that competition - a Saudi «الأهلي» is never the Cairo
    pair's. Without it (a game of the pair's own saved feed) the pair's own
    reading of the name stands."""
    if comp:
        # another country's league is never this pair's (2026-12-25: the Saudi
        # «الهلال والنصر» page gave «آخر مباراة ... في الدوري الليبي» - two
        # Libyan clubs of the same names). Continental and unlisted
        # competitions are not judged here.
        from site_lib.venue import LEAGUE_CC
        _pc, _mc = LEAGUE_CC.get(pair.get("league")), LEAGUE_CC.get(comp)
        if _pc and _mc and not (_pc & _mc):
            return False
        return {ar_team_in(home, comp), ar_team_in(away, comp)} == {pair["a"], pair["b"]}
    return {_side(pair, home), _side(pair, away)} == {pair["a"], pair["b"]}


def meetings(pair, history, m_all, friendlies=None):
    """Every played meeting, newest first: the saved feed plus our own
    finished matches the file does not hold (matched by id, then by date).
    Each game: {id, date, comp, home, away, hg, ag, ours} - `ours` is the
    match id when the site has a page for it."""
    out, ids, dates = [], set(), set()
    ours = {}
    for m in (m_all or {}).values():
        if is_pair(pair, m.get("home"), m.get("away"), m.get("competition")) and m.get("match_id"):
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
        row = {"id": gid, "date": g["date"][:10], "comp": g.get("comp") or "",
               "home": _side(pair, g.get("home")), "away": _side(pair, g.get("away")),
               "hg": int(g["hg"]), "ag": int(g["ag"]),
               "ours": gid if gid in ours else None}
        ids.add(gid)
        dates.add(g["date"][:10])
        if is_friendly(g):                # listed apart, never in the count
            if friendlies is not None:
                friendlies.append(row)
            continue
        out.append(row)
    for mid, m in ours.items():
        if (m.get("status") or "").upper() != "FINISHED":
            continue
        if m.get("home_score") is None or m.get("away_score") is None:
            continue
        d = (m.get("kickoff") or "")[:10]
        if mid in ids or d in dates or not d:
            continue
        out.append({"id": mid, "date": d, "comp": comp_label(m.get("competition")),
                    "home": ar_team_in(m.get("home"), m.get("competition")),
                    "away": ar_team_in(m.get("away"), m.get("competition")),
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


# ---- the angles of a FULL record (2026-12-20, the data article built on
# data/h2h_full.json; the owner read the Ahly-Zamalek sample and said «ابنِ
# عليه»). All pure: games newest first, as meetings() returns them.
def longest_run(games, ok):
    """The longest row of consecutive games `ok` holds for, oldest first
    (the OLDER row on a tie), or []."""
    best, cur = [], []
    for g in reversed(games):
        cur = cur + [g] if ok(g) else []
        if len(cur) > len(best):
            best = cur
    return best


def run_edges(games, run):
    """(the game before the run, the game after it) - either may be None."""
    if not run:
        return None, None
    old = list(reversed(games))
    i, j = old.index(run[0]), old.index(run[-1])
    return (old[i - 1] if i else None), (old[j + 1] if j + 1 < len(old) else None)


def played_wins(games, pair, notes):
    """{a, b}: the wins on the pitch, a result awarded by decision left out."""
    out = {pair["a"]: 0, pair["b"]: 0}
    for g in games:
        if winner(g) and was_played(g, notes):
            out[winner(g)] += 1
    return out


def last_played_win(games, club, notes):
    return next((g for g in games if winner(g) == club and was_played(g, notes)), None)


def shootouts(games, notes):
    """[(game, the side that won the kicks)] newest first."""
    return [(g, notes[g["date"]]["winner"]) for g in games if (notes.get(g["date"]) or {}).get("winner")]


def most_goals(games, notes):
    """The played game with the most goals (the newest one on a tie)."""
    best = None
    for g in games:
        if was_played(g, notes) and (best is None or g["hg"] + g["ag"] > best["hg"] + best["ag"]):
            best = g
    return best


def season_of(iso):
    """«2025-2026» for a date: a season runs July to June."""
    y, m = int(iso[:4]), int(iso[5:7])
    y = y if m >= 7 else y - 1
    return f"{y}-{y + 1}"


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
          if is_pair(pair, m.get("home"), m.get("away"), m.get("competition"))
          and (m.get("status") or "").upper() in ("UPCOMING", "LIVE")
          and (m.get("kickoff") or "") >= today]
    return min(up, key=lambda m: m.get("kickoff") or "") if up else None


TITLE_FIT = 70          # the numbers title aims under it (2026-12-30; at 65, 128 titles lost their match count)
TITLE_MAX = 80          # a longer title is cut by Google: the plain one is used instead
SOON_DAYS = 7           # user 2026-12-25: «عنوان الموعد لما تكون فيه مباراة خلال 7 أيام»


def wins_word(k):
    """«فوز واحد», «فوزان», «3 انتصارات», «12 فوزًا»."""
    return "فوز واحد" if k == 1 else "فوزان" if k == 2 else f"{k} انتصارات" if 3 <= k <= 10 else f"{k} فوزًا"


def _to(name):
    """«للزمالك», «لبيراميدز»: the ل joined to the name as it is written."""
    return "لل" + name[2:] if name.startswith("ال") else "ل" + name


def days_to(nxt, today):
    """Days from today to the next meeting's kick-off, or None."""
    import datetime
    try:
        return (datetime.date.fromisoformat(str(nxt.get("kickoff"))[:10]) - datetime.date.fromisoformat(str(today)[:10])).days
    except (AttributeError, ValueError):
        return None


def seo_title(a, b, n, wa, wb, is_full, soon=False, tv=False):
    """The page's <title> without the site name (user 2026-12-25, after the
    GSC read of that day: 12,267 impressions on these pages, 41 clicks).

    soon = the two meet within SOON_DAYS: the searches then are about THAT
    match («إحصاءات / مباريات X – Y», the tabs of Google's match panel), so
    the title opens with it - the date, the channel only when we show one.
    Otherwise the real numbers, not a promise of them. «تاريخ» only for a
    full record (is_full); the feed's window is «آخر N مباراة». A title
    longer than TITLE_MAX falls back to the plain one."""
    games = f"{n} مباراة" if n > 10 else "مباراتين" if n == 2 else "مباراة واحدة" if n == 1 else f"{n} مباريات"
    if soon:
        t = (f"{a} و{b}: موعد المباراة" + (" والقناة" if tv else "")
             + (f" وتاريخ المواجهات ({games})" if is_full else f" ونتائج آخر {games}"))
        return t if len(t) <= TITLE_MAX else f"{a} و{b}: موعد المباراة ونتائج المواجهات"
    if not wa and not wb:
        tally = "لا فوز لأي فريق"
    elif not wa:
        tally = f"لا فوز {_to(a)} و{wins_word(wb)} {_to(b)}"
    elif not wb:
        tally = f"{wins_word(wa)} {_to(a)} ولا فوز {_to(b)}"
    else:
        # the short form (user, 2026-12-30: «مواجهات X وY: 42 فوزًا مقابل 14 في
        # 81 مباراة»): the median title was 69 characters and 320 of 425 ran
        # past 65, where Google cuts. The first number is the first club's -
        # the order of the names says whose it is, so the names are not
        # repeated. A side with NO win is still named (the branches above).
        _b = "فوز واحد" if wb == 1 else "فوزين" if wb == 2 else str(wb)
        tally = f"{wins_word(wa)} مقابل {_b}"
    span = f"في {'' if is_full else 'آخر '}{games}"
    head = f"مواجهات {a} و{b}: "
    t = f"{head}{tally} {span}"
    # a side with no win is named, so that title may run to TITLE_MAX; the
    # rest fit TITLE_FIT. Too long (two long club names): the same title with
    # less in it, never a longer one - the old fallback «تاريخ مواجهات … كم مرة
    # فاز كل فريق وآخر مباراة» was 87 characters on the pages that needed it.
    one_sided = bool(wa) != bool(wb)
    if len(t) <= (TITLE_MAX if one_sided else TITLE_FIT):
        return t
    if one_sided:
        w, k = (a, wa) if wa else (b, wb)
        alts = [f"{head}{wins_word(k)} {_to(w)} {span}", f"{head}{wins_word(k)} {_to(w)}"]
    else:
        alts = [f"{head}{tally}"]
    alts.append(f"{head}كل النتائج")
    return next((x for x in alts if len(x) <= TITLE_FIT), alts[-1])


def seo_desc(a, b, n, wa, wb, draws, last_txt, lead, next_line=""):
    """The description: the coming match first when there is one within
    SOON_DAYS (next_line), then the last result and the tally in numbers;
    otherwise as it was - the last result, then the lead."""
    if not next_line:
        # ends with what only this page holds (2026-12-31, item 13) - when the
        # whole sentence fits the 155 characters a result shows; a longer one
        # was cut before its end, so it stays as it was
        full = f"آخر مباراة بين {a} و{b}: {last_txt} {lead} كل النتائج بالتاريخ والبطولة."
        return full if len(full) <= 155 else f"آخر مباراة بين {a} و{b}: {last_txt} {lead}"
    games = f"{n} مباراة" if n > 10 else f"{n} مباريات"
    return (f"{next_line} آخر مباراة: {last_txt} في {games} فاز {a} {wa} و{b} {wb}"
            + (f" وتعادلا {draws}." if draws else " بلا تعادل."))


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
