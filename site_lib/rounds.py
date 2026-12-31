# -*- coding: utf-8 -*-
"""A league round as its own page: /fixtures/<slug>/round-N.

WHY (SEO review 2026-11-26; user 2026-11-27: «اعمل صفحة لكل جولة في الدوري
المصري»): /fixtures/egypt holds every round in one URL behind a round
picker, while people ask for ONE round - «مواعيد مباريات الجولة 10 من الدوري
المصري», «نتائج الجولة 9». A round's page answers that in its title, its
first sentence and its rows.

Everything here is computed from the round's own matches (fixtures.json,
freshened from the day's pool by the caller); nothing is judged. Pure
functions; site_pages/rounds.py writes the pages.
"""
from site_lib.competitions import COMP_SLUG, COMP_TV
from site_lib.dates import fmt_day
from site_lib.names import ar_team_in, comp_label
from site_lib.stats import _cnt
from site_lib.tables import relisted, round_on_show

# the leagues that get a page a round. One line to add a league.
# 2026-12-03 (the rival-sites review, item 33): the big European leagues and
# the Turkish one too - yallakora and kooora give every round its own URL.
ROUND_COMPS = ("Egyptian Premier League", "Saudi Pro League", "Turkish Super Lig", "Premier League",
               "Primera Division", "Serie A", "Bundesliga", "Ligue 1",
               # 2026-12-25 (Search Console): round pages have the best click
               # rate on the site (8%), and «مباريات الدوري السوري الجولة
               # القادمة» sat at 8.6 with no page of its own to land on
               "Syrian Premier League", "Iraq Stars League", "Libyan Premier League",
               "Tunisian Ligue 1", "Moroccan Botola Pro", "Algerian Ligue 1",
               # 2026-12-31 (search audit, item 12): the continental
               # competitions whose rounds carry a number in the feed. A cup's
               # named stage («دور الـ 16») has no number and gets no page.
               "CAF Champions League", "CAF Confederation Cup", "AFC Champions League Elite",
               "UEFA Champions League", "UEFA Europa League")
TITLE_MAX = 62           # seo_title's own limit


def round_url(comp, n):
    return f"/fixtures/{COMP_SLUG[comp]}/round-{int(n)}.html"


def numbered(fx):
    """[(n, matches)] of the rounds that carry a whole number (a cup's stage
    has a label, not a number, and gets no page), in order. A postponed row
    the feed listed again on a new date (tables.relisted) is left out: the
    match is the round's once, on the date it will be played."""
    out = []
    ghost = relisted(fx)
    for r in (fx or {}).get("rounds") or []:
        n = r.get("round")
        ms = [m for m in r.get("matches") or [] if m.get("match_id") not in ghost]
        if isinstance(n, int) and not r.get("label") and ms:
            out.append((n, ms))
    return sorted(out, key=lambda x: x[0])


def with_archive(fx, rows):
    """`fx` with the rounds the feed no longer lists, rebuilt from the
    season's results (2026-12-30).

    WHY: the 365 feed hands a league a WINDOW of rounds (the Egyptian league
    on 30 December: 11 to 19), so /fixtures/egypt/round-1 to round-10 answered
    404 - pages that had been built, indexed and linked while their round was
    inside the window. A played round is content for good (indexable()), so
    it is rebuilt from the results archive, which keeps every result.

    `rows` = the competition's finished matches of the season
    (analysis.season_matches: one row a fixture, each with its round). A round
    is taken only when it is COMPLETE - as many matches as the feed's own
    rounds hold - so a half-archived round never gets a page that says «انتهت
    الجولة» over five of its nine matches. A complete round of the feed is
    never touched, and `fx` itself is not changed: the fixtures page and the
    calculator keep reading it."""
    if not fx or not rows:
        return fx
    have = {r.get("round") for r in fx.get("rounds") or []}
    sizes = [len(ms) for _, ms in numbered(fx)]
    if not sizes:
        return fx
    full = max(set(sizes), key=sizes.count)
    by = {}
    for m in rows:
        n = m.get("round")
        if isinstance(n, int) and not isinstance(n, bool) and n not in have and _st(m) == "FINISHED" \
                and m.get("home_score") is not None:
            by.setdefault(n, []).append(m)
    # the opening round the archive holds WITHOUT a number (the Saudi league,
    # 13-15 August 2026: nine results with round null, so /round-1 stayed a
    # 404). It is round 1 only when nothing else can be: no round 1 anywhere,
    # exactly one round's worth of matches, every club once, all played
    # before the first numbered round began.
    loose = [m for m in rows if not isinstance(m.get("round"), int) and m.get("home_score") is not None
             and m.get("away_score") is not None and m.get("kickoff")]
    numbered_days = [str(m.get("kickoff"))[:10] for m in rows if isinstance(m.get("round"), int) and m.get("kickoff")]
    if 1 not in have and 1 not in by and len(loose) == full and numbered_days \
            and len({t for m in loose for t in (m.get("home"), m.get("away"))}) == 2 * full \
            and max(str(m["kickoff"])[:10] for m in loose) < min(numbered_days):
        by[1] = [dict(m, round=1, status="FINISHED") for m in loose]
    extra = [{"round": n, "matches": ms} for n, ms in sorted(by.items()) if len(ms) == full]
    # a round the feed holds only PART of (the Saudi round 9 on 30 December:
    # the three matches replayed in December, without the six played in
    # November) is completed the same way - and only when that makes it whole
    part = {}
    for m in rows:
        n = m.get("round")
        if isinstance(n, int) and not isinstance(n, bool) and n in have and _st(m) == "FINISHED" \
                and m.get("home_score") is not None:
            part.setdefault(n, []).append(m)
    rounds, mended = [], False
    for r in fx.get("rounds") or []:
        ms = r.get("matches") or []
        n = r.get("round")
        if isinstance(n, int) and not r.get("label") and 0 < len(ms) < full and n in part:
            got = {(m.get("home"), m.get("away")) for m in ms} | {str(m.get("match_id")) for m in ms}
            more = [m for m in part[n] if (m.get("home"), m.get("away")) not in got and str(m.get("match_id")) not in got]
            if len(ms) + len(more) == full:
                r, mended = dict(r, matches=list(ms) + more), True
        rounds.append(r)
    return dict(fx, rounds=rounds + extra) if (extra or mended) else fx


def before_lines(comp, ms, table, m_all):
    """«قبل الجولة» - one entry a match still to play: where the two clubs
    stand, their last meeting, the link to all their meetings (2026-12-30:
    a round to come was a list of kick-off times, the thinnest indexable page
    the site had). Every part is left out when the data does not hold it;
    a match with no part gets no entry. Returns
    [{"home","away","pos","last","h2h_url","h2h_txt"}]."""
    from site_lib import h2h as H
    pos = {}
    for r in table or []:
        if r.get("team") and r.get("pos") and (r.get("played") or 0) > 0:
            pos[ar_team_in(r["team"], comp)] = r      # the European tables name clubs in English
    out = []
    for m in ms:
        if _st(m) in ("FINISHED", "LIVE", "POSTPONED", "CANCELLED", "CANCELED") or m.get("home_score") is not None:
            continue
        h, a = ar_team_in(m.get("home"), comp), ar_team_in(m.get("away"), comp)
        if not h or not a:
            continue
        e = {"home": h, "away": a, "pos": "", "last": "", "h2h_url": "", "h2h_txt": ""}
        ph, pa = pos.get(h), pos.get(a)
        if ph and pa:
            def _pts(r):
                k = int(r.get("pts") or 0)
                return "بلا نقاط" if k == 0 else "برصيد " + _cnt(k, "نقطة واحدة", "نقطتين", "نقاط", "نقطة")
            e["pos"] = f"{h} في المركز {ph['pos']} {_pts(ph)}، و{a} في المركز {pa['pos']} {_pts(pa)}."
        pair = H.pair_of_match(m.get("home"), m.get("away"), comp)
        g = None
        if pair:
            games = H.meetings(pair, H.load_history(pair), m_all)
            g = games[0] if games else None
            if H.has_page(pair, m_all):
                e["h2h_url"], e["h2h_txt"] = f"/h2h/{pair['slug']}.html", f"كل مواجهات {h} و{a}"
        else:
            # no pair on record: the two clubs' last match in THIS competition
            # that our own pages hold (the same competition, so never a namesake)
            same = [x for x in (m_all or {}).values()
                    if x.get("competition") == comp and _st(x) == "FINISHED" and x.get("home_score") is not None
                    and {x.get("home"), x.get("away")} == {m.get("home"), m.get("away")}]
            if same:
                x = max(same, key=lambda x: x.get("kickoff") or "")
                g = {"home": ar_team_in(x.get("home"), comp), "away": ar_team_in(x.get("away"), comp),
                     "hg": int(x["home_score"]), "ag": int(x["away_score"]), "date": str(x.get("kickoff"))[:10]}
        if g:
            e["last"] = f"آخر لقاء: {H.score_line(g)} ({H.ar_date(g['date'])})."
        if e["pos"] or e["last"] or e["h2h_url"]:
            out.append(e)
    return out


_SCORED = None


def scored():
    """match id (as text) -> the goals list of a played match, read once from
    the results archive. NOT from `bycomp`: for a round still in the feed's
    window that list holds the feed's row, which carries no scorers."""
    global _SCORED
    if _SCORED is None:
        import results_archive as RA
        _SCORED = {str(k): v["goals"] for k, v in (RA.load() or {}).items()
                   if isinstance(v, dict) and v.get("goals")}
    return _SCORED


def hub_links(comp, fx, rows):
    """[(url, label)] to the league's round pages from its other pages
    (2026-12-31: a round page had a median of two links pointing at it - the
    match pages and the rounds beside it - on the page type readers click
    most): the last round played to the end, and the round on show when it is
    another one. Asked the way round_pages() builds them (with_archive), so a
    link never names a page that is not written."""
    if comp not in ROUND_COMPS or comp not in COMP_SLUG:
        return []
    fx = with_archive(fx, rows)
    rs = numbered(fx)
    if not rs:
        return []
    ns = [n for n, _ in rs]
    out = []
    done = [n for n, ms in rs if state(ms) == "done"]
    if done:
        out.append((round_url(comp, max(done)), f"نتائج الجولة {max(done)}"))
    cur = round_on_show(fx)[0]
    if cur in ns and (not done or cur != max(done)):
        out.append((round_url(comp, cur), f"مباريات الجولة {cur}"))
    return out


def last_day(ms):
    """The day of the round's last match, 'YYYY-MM-DD' ('' when no row has a date)."""
    return max((str(m.get("kickoff") or "")[:10] for m in ms), default="")


def _st(m):
    return (m.get("status") or "").upper()


def _counts(ms):
    """Postponed matches are still the round's, but they do not hold it open."""
    live = [m for m in ms if _st(m) not in ("POSTPONED", "CANCELLED", "CANCELED")]
    done = [m for m in live if _st(m) == "FINISHED" and m.get("home_score") is not None]
    return live, done


def state(ms):
    """'coming' (nothing played) / 'on' (some played, some to play) /
    'done' (every match that is not postponed is played)."""
    live, done = _counts(ms)
    if not done:
        return "coming"
    return "done" if len(done) == len(live) else "on"


def is_latest(fx, n):
    """True when no LATER round has a match played or in play - only then is
    the table of today «the table after round n»."""
    for k, ms in numbered(fx):
        if k > n and any(_st(m) in ("FINISHED", "LIVE") for m in ms):
            return False
    return True


def window(fx):
    """The rounds worth advertising (the sitemap): the one on show, the one
    before it and the one after it."""
    ns = [k for k, _ in numbered(fx)]
    cur = round_on_show(fx)[0]
    if cur not in ns:
        cur = (fx or {}).get("current") if (fx or {}).get("current") in ns else (ns[-1] if ns else None)
    return [k for k in (cur - 1, cur, cur + 1) if k in ns] if cur is not None else []


# a round to come is content only this near its first match. The window alone
# was not enough: over a winter break the round «on show» is weeks away
# (21 December 2026: rounds 15 and 16 of the Bundesliga, 8 January on, sat in
# the sitemap at 190 words each)
COMING_INDEX_D = 10


def indexable(fx, n, ms, today=None):
    """A played round is content for good; a round to come is content only
    inside the window AND within COMING_INDEX_D days of its first match (a
    date weeks away is a thin page)."""
    if state(ms) != "coming":
        return True
    if n not in window(fx):
        return False
    from datetime import date, timedelta
    from site_lib.config import REF_TODAY
    first = min((str(m.get("kickoff") or "")[:10] for m in ms if m.get("kickoff")), default="")
    try:
        lim = (date.fromisoformat((today or REF_TODAY)[:10]) + timedelta(days=COMING_INDEX_D)).isoformat()
    except ValueError:
        return False
    return bool(first) and first <= lim


def title(comp, n, ms, latest):
    label, st = comp_label(comp), state(ms)
    if st == "coming":
        opts = (f"مواعيد مباريات الجولة {n} من {label} والقنوات الناقلة", f"مواعيد مباريات الجولة {n} من {label}")
    elif st == "on":
        opts = (f"نتائج الجولة {n} من {label} والمباريات المتبقية", f"نتائج الجولة {n} من {label}")
    elif latest:
        opts = (f"نتائج الجولة {n} من {label} وترتيب الدوري بعدها", f"نتائج الجولة {n} من {label}")
    else:
        opts = (f"نتائج الجولة {n} من {label}: كل المباريات والأهداف", f"نتائج الجولة {n} من {label}")
    return next((t for t in opts if len(t) <= TITLE_MAX), opts[-1])


def _span(ms):
    ds = sorted(m["kickoff"][:10] for m in ms if m.get("kickoff"))
    return (ds[0], ds[-1]) if ds else (None, None)


def intro(comp, n, ms):
    """One or two computed sentences: when the round is played, how much of
    it is done, how many goals."""
    label = comp_label(comp)
    live, done = _counts(ms)
    d1, d2 = _span(live or ms)
    n_txt = _cnt(len(live), "مباراة واحدة", "مباراتان", "مباريات", "مباراة")
    when = (f"يوم {fmt_day(d1)}" if d1 == d2 else f"من {fmt_day(d1)} إلى {fmt_day(d2)}") if d1 else ""
    st = state(ms)
    goals = sum(int(m["home_score"]) + int(m["away_score"]) for m in done)
    g_txt = _cnt(goals, "هدف واحد", "هدفان", "أهداف", "هدفًا")
    if st == "coming":
        out = f"تقام الجولة {n} من {label} {when}: {n_txt}."
    elif st == "on":
        left = len(live) - len(done)
        out = (f"لُعبت {_cnt(len(done), 'مباراة واحدة', 'مباراتان', 'مباريات', 'مباراة')} من الجولة {n} من {label} "
               f"وبقيت {_cnt(left, 'مباراة واحدة', 'مباراتان', 'مباريات', 'مباراة')}. "
               f"سُجل {g_txt} حتى الآن." if goals else
               f"لُعبت {_cnt(len(done), 'مباراة واحدة', 'مباراتان', 'مباريات', 'مباراة')} من الجولة {n} من {label} "
               f"وبقيت {_cnt(left, 'مباراة واحدة', 'مباراتان', 'مباريات', 'مباراة')}.")
    else:
        out = (f"انتهت الجولة {n} من {label} ({when}): {n_txt}. " + (f"سُجل فيها {g_txt}." if goals else "لم يُسجل فيها أي هدف."))
    post = len(ms) - len(live)
    if post:
        out += " " + _cnt(post, "مباراة واحدة مؤجلة", "مباراتان مؤجلتان", "مباريات مؤجلة", "مباراة مؤجلة") + " من الجولة."
    return out


def faq(comp, n, ms):
    """[(q, a)] - the dates of what is still to play, the results of what is
    played, the broadcaster. From the rows the page shows."""
    label = comp_label(comp)
    live, done = _counts(ms)
    todo = sorted((m for m in live if m not in done and m.get("kickoff")),
                  key=lambda m: (m["kickoff"], m.get("koff_time") or ""))
    out = []
    if todo:
        d1, d2 = todo[0]["kickoff"][:10], todo[-1]["kickoff"][:10]
        q = f"متى مباريات الجولة {n} من {label}؟" if not done else f"متى المباريات المتبقية من الجولة {n} من {label}؟"
        out.append((q, f"تقام يوم {fmt_day(d1)}." if d1 == d2 else f"تبدأ يوم {fmt_day(d1)}. تنتهي يوم {fmt_day(d2)}."))
    if done:
        res = " ".join(f"{ar_team_in(m.get('home'), comp)} {m['home_score']} - {m['away_score']} {ar_team_in(m.get('away'), comp)}."
                       for m in sorted(done, key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or "")))
        out.append((f"ما نتائج الجولة {n} من {label}؟", res))
    if todo and COMP_TV.get(comp):
        out.append((f"ما القناة الناقلة لمباريات الجولة {n} من {label}؟", f"{COMP_TV[comp]} في المنطقة العربية."))
    return out


def description(comp, n, ms):
    return intro(comp, n, ms)
