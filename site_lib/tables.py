"""League tables, fixtures and rounds panels, scorers lists, the clubs
panel, match rows and the match-details block.

Moved verbatim out of build_site.py (2026-09-26, tools/move_names.py):
source and comments exactly as they were there. Edit here; build_site
imports these back under the same names."""
from site_lib.method import how
from site_lib.clubs import TEAM_SPELLINGS, TICKER_TEAMS
from site_lib.crests import comp_icon, local_crest
from site_lib.dates import day_month, fmt_day
from site_lib.matchdata import _athlete_img, _min_key, _pitch_rows, _pshort, _rt_class, score_pill, tag_label
from site_lib.names import ar_team, comp_label, team_page_href
from site_lib.stats import form_dots
from site_lib.text import _pval, esc
from site_lib.ticker import _tk_date


def team_key(name):
    """A team as counted by team_results: one key for a club's spellings."""
    return TEAM_SPELLINGS.get(name, name)


def team_results(games):
    """team_key -> [(match, 'w'|'d'|'l')] in kick-off order, from finished matches."""
    out = {}
    for m in sorted(games or [], key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or "")):
        hs, as_ = m.get("home_score"), m.get("away_score")
        if hs is None or as_ is None:
            continue
        for team, mine, theirs in ((m.get("home"), hs, as_), (m.get("away"), as_, hs)):
            r = "w" if mine > theirs else "d" if mine == theirs else "l"
            out.setdefault(team_key(team), []).append((m, r))
    return out


# The team card (2026-11-13, user: «فى جداول الترتيب لما اضغط على نادى او
# منتخب يجيب بيانات عنه»). build() registers the season's fixtures, the
# scorer charts and the ids that have a match page ONCE (set_team_info), so
# every standings table - standings, match, club, fixtures pages - can tell
# each row's last result, next match, top scorer and club page without new
# arguments at its five call sites. Not registered (a test, a one-off call) =
# no card context; the card still shows the row's own numbers.
_TEAM_INFO = {"fx": {}, "sc": {}, "pages": set()}


def set_team_info(fx_by_comp, sc_by_comp, sc_ok, page_ids):
    _TEAM_INFO["fx"] = fx_by_comp or {}
    _TEAM_INFO["sc"] = {c: v for c, v in (sc_by_comp or {}).items() if (sc_ok or {}).get(c)}
    _TEAM_INFO["pages"] = {str(x) for x in (page_ids or ())}


def _page_url(m):
    mid = m.get("match_id")
    return f"/m/{mid}" if mid is not None and str(mid) in _TEAM_INFO["pages"] else ""


def _last_doc(m, key):
    """One finished match as the card's «آخر مباراة» line, seen from `key`'s
    side. `k` = its ISO day (the card tells it from the match it was opened on)."""
    hs, as_ = m["home_score"], m["away_score"]
    mine_g, their = (hs, as_) if team_key(m.get("home")) == key else (as_, hs)
    return {"h": ar_team(m.get("home")), "a": ar_team(m.get("away")), "s": f"{hs} - {as_}",
            "r": "w" if mine_g > their else "d" if mine_g == their else "l",
            "d": fmt_day(m.get("kickoff")) if m.get("kickoff") else "",
            "k": str(m.get("kickoff") or "")[:10], "u": _page_url(m)}


def team_card_data(comp, team, mine=None, today=None, two=False):
    """{ls, nx, sc, tp} for one table row (see _TEAM_INFO). ls/nx scores and
    names in Arabic as the page writes them; every field optional.
    `two`: also `l2`, the finished match before the last one - a card opened
    on a match that IS the team's last one shows the one before it."""
    import datetime as _dt
    from site_lib.clubs import TEAM_PAGES
    from site_lib.names import _team_match
    today = today or _dt.date.today().isoformat()
    key = team_key(team)
    out = {}
    pool = [m for r in ((_TEAM_INFO["fx"].get(comp) or {}).get("rounds") or [])
            for m in (r.get("matches") or [])]
    mine_fx = [m for m in pool if key in (team_key(m.get("home")), team_key(m.get("away")))]
    # last result: the finished matches the table's buttons use, else the fixtures
    done = ([m for m, _ in (mine or [])] or
            sorted((m for m in mine_fx if (m.get("status") or "").upper() == "FINISHED"
                    and m.get("home_score") is not None and m.get("away_score") is not None),
                   key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or "")))
    if done:
        out["ls"] = _last_doc(done[-1], key)
        if two and len(done) > 1:
            out["l2"] = _last_doc(done[-2], key)
    up = sorted((m for m in mine_fx if (m.get("status") or "").upper() in ("UPCOMING", "LIVE")
                 and (m.get("kickoff") or "") >= today),
                key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or ""))
    if up:
        m = up[0]
        out["nx"] = {"h": ar_team(m.get("home")), "a": ar_team(m.get("away")),
                     "d": fmt_day(m.get("kickoff")), "t": m.get("koff_time") or "", "u": _page_url(m)}
    for s in _TEAM_INFO["sc"].get(comp) or []:
        if ar_team(s.get("team")) == ar_team(team) and int(s.get("goals") or 0) > 0:
            g = int(s["goals"])
            out["sc"] = {"n": s.get("name"), "g": (f"{g} أهداف" if 3 <= g <= 10 else
                                                  "هدف واحد" if g == 1 else "هدفان" if g == 2 else f"{g} هدفًا")}
            break
    for tp in TEAM_PAGES:
        if tp.get("slug") and _team_match(tp, {"home": team, "away": "", "competition": comp}):
            out["tp"] = f"/team/{tp['slug']}"
            break
    # the stadium and the squad file (2026-12-03, site_lib/squads.py)
    from site_lib.squads import card_fields
    out.update(card_fields(comp, team))
    return out


def team_file_card(tid):
    """The card of a team opened from a MATCH ROW (2026-12-03, user: «ينفع نعمل
    هنا نقطة الضغط على الفريق»): a row is in a list of hundreds, so it carries
    only the team's number and the card's data rides in the team's own file
    (/sq/<id>.json, key `t`). The same fields as team_card_data, but the last
    result and the next match are the team's latest and nearest in ANY
    competition we hold - a row does not say which competition the reader
    thinks of. The scorer, the stadium and the club page come from the first
    competition the team is listed in (its table)."""
    import datetime as _dt
    from site_lib.squads import load as _sq_load
    today = _dt.date.today().isoformat()
    where = [(comp, name) for comp, names in _sq_load()["ix"].items()
             for name, i in names.items() if str(i) == str(tid)]
    if not where:
        return {}
    comp0, name0 = where[0]
    out = team_card_data(comp0, name0, today=today)
    out.pop("ls", None)
    out.pop("nx", None)
    out["cl"] = comp_label(comp0)
    done, up = [], []
    for comp, name in where:
        key = team_key(name)
        for r in (_TEAM_INFO["fx"].get(comp) or {}).get("rounds") or []:
            for m in r.get("matches") or []:
                if key not in (team_key(m.get("home")), team_key(m.get("away"))):
                    continue
                st = (m.get("status") or "").upper()
                if st == "FINISHED" and m.get("home_score") is not None and m.get("away_score") is not None:
                    done.append((m, key))
                elif st in ("UPCOMING", "LIVE") and (m.get("kickoff") or "") >= today:
                    up.append((m, key))
    when = lambda x: (x[0].get("kickoff") or "", x[0].get("koff_time") or "")      # noqa: E731
    if done:
        done.sort(key=when)
        out["ls"] = _last_doc(*done[-1])
        # the one before it (2026-12-07): the card of a match that is itself
        # the team's last one shows this instead
        prev = [x for x in done if when(x) < when(done[-1])]
        if prev:
            out["l2"] = _last_doc(*prev[-1])
    if up:
        m, _ = min(up, key=when)
        out["nx"] = {"h": ar_team(m.get("home")), "a": ar_team(m.get("away")),
                     "d": fmt_day(m.get("kickoff")), "t": m.get("koff_time") or "", "u": _page_url(m)}
    return out


def _row_team_id(m, side):
    """` data-ti="<id>"` for one side of a match row when the team has a file
    to open (site_lib/squads.py), else nothing - the side stays part of the
    row's own link."""
    from site_lib.squads import load as _sq_load, team_id
    tid = team_id(m.get("competition") or "", m.get(side))
    return f' data-ti="{int(tid)}"' if tid and str(tid) in _sq_load()["teams"] else ""


def hero_card_data(m):
    """The two team cards of a match page's top row (2026-12-03, user: the
    card opens from the match page too): team_card_data plus what a table row
    gives the card for free - the name, the crest, the competition."""
    from site_lib.competitions import LIVE_COMP_ID
    comp = m.get("competition") or ""
    out = []
    for side in ("home", "away"):
        d = team_card_data(comp, m.get(side), two=True)
        d["n"] = ar_team(m.get(side))
        if m.get(side + "_badge"):
            d["i"] = local_crest(m[side + "_badge"])
        d["cl"] = comp_label(comp)
        if LIVE_COMP_ID.get(comp):
            d["cid"] = LIVE_COMP_ID[comp]
        out.append(d)
    return out


_SHOT_CAM = ('<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M9 3 7.2 5H4a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-3.2L15 3H9zm3 5.5A4.5 4.5 0 1 1 12 17.5 4.5 4.5 0 0 1 12 8.5zm0 2a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z"/></svg>')


def shot_btn(kind, what, extra=""):
    """The «صورة» button of a table ("t") or a scorers / assists chart ("s"):
    snippets/shot_js.html draws the block it stands in as one image. Hidden by
    CSS until that script runs (.shot-on)."""
    return (f'<button type="button" class="comp-shot shot-sm" data-shot="{kind}"{extra} '
            f'title="صورة {esc(what)}" aria-label="صورة {esc(what)}">{_SHOT_CAM}<span>شارك كصورة</span></button>')


def standings_table(comp, rows, past=False, season_label="", zeroed=False, form_map=None,
                    embedded=False, games=None, pages=None, store_src=None, title=None):
    """League standings table (FotMob-style). Hidden until its league is picked.
    `zeroed` = the new season hasn't kicked off yet, so this is the new season's
    team list with everything at 0; it gets a "new season" badge.
    `past` = legacy flag (last season's final table) kept for old data files.

    `games` = the competition's finished matches (the season pool): then
    «لعب / ف / ت / خ» become buttons opening those matches (user, 2026-11-01:
    «عايز ارقام الخاصة ب لعب و فاز وتعادل وخسر تكون لينكات ولما نضغط عليها يجيب
    المباريات دى»; LT_GAMES_JS draws the list). Only for a team whose four
    numbers ALL equal what we hold - a «لعب 10» opening four matches would be
    worse than a plain number. `pages(m)` = the id of m's /m page or None
    (no link); the season pool and the pages can carry different ids for the
    same 365scores match, so the caller also matches by clubs + day.

    `store_src` (2026-11-07, the match pages: «عايز لما اضغط على الرقم فاز
    لفريق يجيب المباريات اللى فاز فيها»): the buttons and each row's ids as
    above, but the store of match rows is NOT inlined - an empty .lt-games
    with data-src points at the standings page that holds it, and
    LT_GAMES_JS fetches it on the first tap. Inlining it would copy the
    league's whole season into each of the ~1,450 match pages."""
    def cell(v):
        return "0" if v is None else esc(str(v))
    res = team_results(games) if games is not None else {}
    used = {}
    body = []
    for r in rows:
        crest = (f'<img src="{esc(local_crest(r.get("crest")))}" alt="" loading="lazy">'
                 if r.get("crest") else "")
        fm = form_dots((form_map or {}).get(r.get("team"), [])) if form_map is not None else ""
        fmtd = f'<td class="lt-form">{fm}</td>' if form_map is not None else ""
        mine = res.get(team_key(r.get("team"))) or []
        n = {k: sum(1 for _, x in mine if x == k) for k in "wdl"}
        live = bool(mine) and (len(mine), n["w"], n["d"], n["l"]) == tuple(
            r.get(k) or 0 for k in ("played", "won", "draw", "lost"))

        def num(key, k):
            v = cell(r.get(key))
            if not live or not (r.get(key) or 0):
                return f'<td>{v}</td>'
            return f'<td><button type="button" class="lt-n" data-k="{k}">{v}</button></td>'
        tr_attr = ""
        # the team card's context (team_card_data): one compact attribute
        _tc = team_card_data(comp, r.get("team"), mine) if not zeroed else {}
        if _tc:
            import json as _json
            tr_attr += f' data-tc="{esc(_json.dumps(_tc, ensure_ascii=False, separators=(",", ":")))}"'
        # the live table's double-count guard (snippets/live_table_js.html):
        # how many finished matches of this team our data holds
        if games is not None:
            tr_attr += f' data-pc="{len(mine)}"'
            # the source already counts a match our data has not finished (a
            # match in play): the row as it was before it (fetch_data.keep_pre)
            # - what the live table adds the live score to
            pre = r.get("pre")
            try:
                if (isinstance(pre, list) and len(pre) == 8 and int(pre[0]) == len(mine)
                        and int(r.get("played") or 0) == len(mine) + 1
                        and pre[0] == pre[1] + pre[2] + pre[3] and min(pre[:6]) >= 0):
                    tr_attr += ' data-lb="' + ",".join(str(int(x)) for x in pre) + '"'
            except (TypeError, ValueError):
                pass
        if live:
            for m, _ in mine:
                used[str(m["match_id"])] = m
            tr_attr += (f' data-tn="{esc(ar_team(r.get("team")))}" data-gm="'
                       + ",".join(f'{m["match_id"]}:{x}' for m, x in mine) + '"')
        body.append(
            f'<tr{tr_attr}><td class="lt-pos">{cell(r.get("pos"))}</td>'
            # the name opens the team card (snippets/team_card_js.html)
            # ... and where the club has a page, the name IS a link to it (SEO
            # review 2026-11-19: the page was reachable only through the card's
            # script, so no crawler saw /standings/turkey point at
            # /team/trabzonspor). The card's script still takes the tap
            # (preventDefault on .lt-tb); without it the link simply opens.
            + (f'<td class="lt-team"><a class="lt-tb" href="{esc(_tc["tp"])}.html">{crest}<bdi>{esc(ar_team(r.get("team")))}</bdi></a></td>'
               if _tc.get("tp") else
               f'<td class="lt-team"><button type="button" class="lt-tb">{crest}<bdi>{esc(ar_team(r.get("team")))}</bdi></button></td>')
            + 
            f'{fmtd}'
            f'{num("played", "p")}{num("won", "w")}'
            f'{num("draw", "d")}{num("lost", "l")}'
            f'<td class="lt-gf">{cell(r.get("gf"))}</td><td class="lt-ga">{cell(r.get("ga"))}</td>'
            f'<td>{cell(r.get("gd"))}</td><td class="lt-pts">{cell(r.get("pts"))}</td></tr>')
    # every match once; the buttons' rows list ids and the script clones these
    store = ""
    if used and store_src:
        store = f'<div class="lt-games" data-src="{esc(store_src)}" hidden></div>'
    elif used:
        items = []
        for mid, m in used.items():
            inner = f'<span class="lgm-d">{esc(fmt_day(m.get("kickoff")))}</span>{fixture_mini(m)}'
            page = m["match_id"] if pages is None else pages(m)
            if page:
                items.append(f'<a class="lgm" data-id="{mid}" href="/m/{page}">{inner}</a>')
            else:
                items.append(f'<div class="lgm" data-id="{mid}">{inner}</div>')
        store = f'<div class="lt-games" hidden>{"".join(items)}</div>'
    if zeroed:
        badge = (f'<span class="lt-past">الموسم الجديد'
                 f'{(" " + esc(season_label)) if season_label else ""} — لم ينطلق بعد</span>')
    elif past:
        badge = (f'<span class="lt-past">الموسم الماضي'
                 f'{(" " + esc(season_label)) if season_label else ""}</span>')
    else:
        badge = ""
    from site_lib.competitions import LIVE_COMP_ID
    return (f'<div class="ltable" data-comp="{esc(comp)}" data-cl="{esc(comp_label(comp))}" '
            f'data-cid="{LIVE_COMP_ID.get(comp, "")}"'
            # a pre-season or last-season table never goes live
            + (' data-z' if (zeroed or past) else "")
            + f'{"" if embedded else " hidden"}>'
            f'<div class="lt-head">{shot_btn("t", (title + " - " if title else "ترتيب ") + comp_label(comp))}'
            f'{comp_icon(comp)} {esc(title) if title else "جدول ترتيب " + esc(comp_label(comp))}{badge}</div>'
            f'<div class="lt-scroll"><table class="lt"><thead><tr>'
            f'<th class="lt-pos">#</th><th class="lt-team">الفريق</th>'
            + (f'<th class="lt-form" title="آخر 5 مباريات">آخر 5</th>' if form_map is not None else "") +
            f'<th title="لعب">لعب</th><th title="فاز">ف</th><th title="تعادل">ت</th>'
            f'<th title="خسر">خ</th><th class="lt-gf" title="له">له</th><th class="lt-ga" title="عليه">عليه</th>'
            f'<th title="الفارق">+/-</th><th class="lt-pts">نقاط</th></tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>{store}</div>')


def _group_games(table, games):
    """The finished matches played between two teams of this group table;
    None (no buttons, no count) when the caller gave no matches."""
    if games is None:
        return None
    keys = {team_key(r.get("team")) for r in table}
    return [m for m in games
            if team_key(m.get("home")) in keys and team_key(m.get("away")) in keys]


def group_tables_panel(comp, groups, focus_tps=(), games=None, pages=None):
    """A group stage, one group at a time behind the rounds navigator
    (‹ المجموعة › - ROUNDS_JS drives it like the rounds; user 2026-11-13).
    Opens on the first group holding a club/team we follow (focus_tps: the
    TEAM_PAGES entries - منتخب مصر for the AFCON qualifiers), else group 1.

    `games` = the competition's finished matches (user 2026-11-15: «لما اضغط
    على فاز او تعادل او خسر يفتحلى بوب يب فيها الماتشات دى زى الدورى
    الانجليزى»). Each group's table gets only the matches between two of ITS
    teams - a preliminary round or a play-off against a team of another group
    is not a group match - and standings_table makes the numbers buttons only
    for a team whose four numbers all equal what we hold. `pages` as there."""
    from site_lib.names import _team_match
    groups = [g for g in groups or [] if g.get("table")]
    if not groups:
        return ""
    cur = groups[0]["num"]
    for g in groups:
        if any(_team_match(tp, {"home": r.get("team") or "", "away": "", "competition": comp})
               for tp in focus_tps for r in g["table"]):
            cur = g["num"]
            break
    parts = [f'<div class="lg-fix rounds-panel groups-panel" data-comp="{esc(comp)}" data-current="{cur}">',
             f'<div class="fx-head">{comp_icon(comp)} مجموعات {esc(comp_label(comp))}</div>',
             '<div class="rnav">'
             '<button type="button" class="rn-prev" aria-label="المجموعة السابقة">‹</button>'
             '<span class="rn-label"></span>'
             '<button type="button" class="rn-next" aria-label="المجموعة التالية">›</button></div>',
             '<div class="rounds">']
    for g in groups:
        parts.append(f'<div class="round" data-round="{g["num"]}" data-label="{esc(g["name"])}" hidden>'
                     + standings_table(comp, g["table"], embedded=True, title=g["name"],
                                       games=_group_games(g["table"], games), pages=pages)
                     + '</div>')
    parts.append('</div></div>')
    return "".join(parts)


def _near_today(ko):
    """A kick-off day close enough to the build that the page may still be
    on screen while it is played (pages rebuild every ~30 min; a day either
    side covers the UTC/Cairo gap and a page left open overnight)."""
    import datetime
    from site_lib.config import REF_TODAY
    try:
        d = (datetime.date.fromisoformat(ko[:10]) - datetime.date.fromisoformat(REF_TODAY)).days
    except ValueError:
        return False
    return -1 <= d <= 1


def fixture_mini(m, link=None):
    """Compact fixture row for the league side panel (FotMob-style).
    link (2026-11-13, SEO + site review): the row IS the link to the match
    page - used on /fixtures/<slug> only, where 0 of 2,951 rows linked
    anywhere and 284 indexable match pages had no inbound link at all."""
    st = (m.get("status") or "").upper()
    def cr(u):
        return f'<img src="{esc(local_crest(u))}" alt="" loading="lazy">' if u else '<span class="fx-ph">⚽</span>'
    if st in ("FINISHED", "LIVE"):
        # the score is its own grid column here, so it needs the pill too -
        # a bare "2-1" between the two columns puts the home goals on the
        # away side (same bug as the record, 2026-09-16)
        mid = score_pill(m.get("home_score"), m.get("away_score"), "fx-sc sc-in")
    else:
        # no hour yet (fetch_data leaves it empty until the league sets one): a dash, never a guessed time
        mid = (f'<span class="fx-time">{esc(m["koff_time"])}</span>' if m.get("koff_time")
               else '<span class="fx-time" title="لم تُحدَّد الساعة بعد">—</span>')
    # live in the rounds list (user 2026-11-15: «فيه مباريات فى الجولات بتكون
    # مباشر بس مبتظهرش انها مباشر»): a LIVE row says so when built, and a row
    # kicking off around today carries its names + day so LIVE_FX_JS can paint
    # it from /live.json (data-fh, NOT data-lv: this row has no mrow markup).
    cls, attrs = "fx", ""
    if st == "LIVE":
        cls += " fx-live"
        mid = f'<span class="fx-mid">{mid}<i class="fx-lv">مباشر</i></span>'
    ko = m.get("kickoff") or ""
    if st != "FINISHED" and ko and _near_today(ko):
        attrs = (f' data-fh="{esc(ar_team(m.get("home")))}" data-fa="{esc(ar_team(m.get("away")))}"'
                 f' data-fd="{esc(ko)}"')
    _open, _close = ((f'<a class="{cls}" href="{esc(link)}"{attrs}>', '</a>') if link
                     else (f'<div class="{cls}"{attrs}>', '</div>'))
    return (f'{_open}'
            f'<span class="fx-home"><bdi>{esc(ar_team(m.get("home")))}</bdi>{cr(m.get("home_badge"))}</span>'
            f'{mid}'
            f'<span class="fx-away">{cr(m.get("away_badge"))}<bdi>{esc(ar_team(m.get("away")))}</bdi></span>{_close}')


def open_round(fx):
    """The round the ‹ › navigator opens on: the feed's `current`, unless
    that round has not started while another round is on or starts first -
    then round_on_show()'s (user 2026-12-12, the Syrian league: `current` 2
    held ONE match moved to 22 December, so the page opened on «الجولة 2»
    while round 9 was being played). A finished `current` stays as it is."""
    rounds = (fx or {}).get("rounds") or []
    cur = (fx or {}).get("current") or (rounds[0]["round"] if rounds else 1)
    rd = next((r for r in rounds if r.get("round") == cur), None)
    rn, other = round_on_show(fx)
    if rn is None or rn == cur:
        return cur
    if rd is None:
        return rn
    ms = rd.get("matches") or []
    if any((m.get("status") or "").upper() in ("FINISHED", "LIVE") for m in ms):
        return cur
    first = lambda xs: min(((m.get("kickoff") or "9999") for m in xs), default="9999")   # noqa: E731
    return rn if first(other) < first(ms) else cur


def league_rounds_panel(comp, fx, embedded=False, only_current=False, more_url=None, pages=None):
    """FotMob-style rounds panel: a ‹ round › navigator + every round of the
    season, each round's matches grouped by day. JS shows one round at a time."""
    from collections import OrderedDict
    rounds = fx.get("rounds") or []
    current = open_round(fx)
    parts = [f'<div class="lg-fix rounds-panel" data-comp="{esc(comp)}" '
             f'data-current="{current}"{"" if embedded else " hidden"}>',
             f'<div class="fx-head">{comp_icon(comp)} {esc(comp_label(comp))}</div>',
             ('' if only_current else
              '<div class="rnav">'
              '<button type="button" class="rn-prev" aria-label="الجولة السابقة">‹</button>'
              '<span class="rn-label"></span>'
              '<button type="button" class="rn-next" aria-label="الجولة التالية">›</button></div>'),
             '<div class="rounds">']
    if only_current:
        # /matches ships ONE round, not the season: the hidden rest was 2,206
        # fixture rows and 4,955 crest tags on the site's second-busiest page
        rounds = [r for r in rounds if r.get("round") == current] or rounds[:1]
    _ghost = relisted(fx)
    for r in rounds:
        _hid = "" if only_current else " hidden"
        parts.append(f'<div class="round" data-round="{r["round"]}" '
                     f'data-label="{esc(r.get("label") or "الجولة " + str(r["round"]))}"{_hid}>')
        days = OrderedDict()
        for m in r.get("matches", []):
            if m.get("match_id") in _ghost:
                continue                  # listed again on its new date: shown once
            days.setdefault(m.get("kickoff") or "", []).append(m)
        for d in sorted(days.keys()):
            parts.append(f'<div class="fx-day">{esc(fmt_day(d))}</div>')
            for m in days[d]:
                # `pages` = the match ids that have a page (fixtures pages only)
                parts.append(fixture_mini(
                    m, link=(f'/m/{m["match_id"]}.html'
                             if pages is not None and m.get("match_id") in pages else None)))
        parts.append('</div>')
    parts.append('</div>')
    if more_url:
        parts.append(f'<p class="more-link"><a href="{esc(more_url)}">كل جولات '
                     f'{esc(comp_label(comp))} ←</a></p>')
    parts.append('</div>')
    return "".join(parts)


OTHER_MAX = 120          # rows of «مباريات أخرى» on a league's fixtures page


def other_matches_panel(comp, fx, pages):
    """The competition's match PAGES that its rounds panel does not list, as
    the same compact rows, oldest first (the newest OTHER_MAX of them) - '' when the rounds hold them all.

    Why (2026-11-27): the feed's fixtures for a tournament keep a moving
    window (the Under-17 World Cup page listed 32 matches), so a match that
    left it - and left the home page's days - had a page in the sitemap that
    nothing linked: 39 such pages, 32 of them that World Cup's group games.
    `pages` = every built match page by id (m_all)."""
    if not pages:
        return ""
    listed = {m.get("match_id") for r in (fx or {}).get("rounds") or [] for m in r.get("matches") or []}
    rest = sorted((m for i, m in pages.items() if m.get("competition") == comp and i not in listed and m.get("kickoff")),
                  key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or ""), reverse=True)[:OTHER_MAX][::-1]
    if not rest:
        return ""
    parts = [f'<section class="lg-fix fx-other"><h2 class="fx-all-h">مباريات أخرى في {esc(comp_label(comp))}</h2>']
    day = None
    for m in rest:
        if m["kickoff"] != day:
            day = m["kickoff"]
            parts.append(f'<div class="fx-day">{esc(fmt_day(day))}</div>')
        parts.append(fixture_mini(m, link=f'/m/{m["match_id"]}.html'))
    parts.append('</section>')
    return "".join(parts)


def relisted(fx):
    """The ids of the postponed rows the feed has since listed again under a
    NEW id (the Saudi round 13, November 2026: nine «مؤجلة» rows beside the
    same nine fixtures on their new dates - the round showed 18 matches). A
    home-away pair meets once a season, so a postponed row is such a ghost
    when the same pair has another row that is not postponed. The calculator
    (site_lib/calc.py) has dropped them by the same rule since 2026-11-25."""
    rows = [m for r in (fx or {}).get("rounds") or [] for m in r.get("matches") or []]
    again = {(m.get("home"), m.get("away")) for m in rows if (m.get("status") or "").upper() != "POSTPONED"}
    return {m.get("match_id") for m in rows
            if (m.get("status") or "").upper() == "POSTPONED" and (m.get("home"), m.get("away")) in again}


def round_on_show(fx):
    """(round number, its matches) for the «الجولة» block of /standings: the
    round with a live match, else the round of the nearest upcoming one, else
    the feed's `current`. Not `current` alone: on 2026-10-31 it still said
    Spain 8 (all played but one match postponed to December) while round 11
    was on, and Saudi 10 while 12 was on. POSTPONED rows never pick a round."""
    rounds = (fx or {}).get("rounds") or []
    pool = [m for r in rounds for m in r.get("matches", [])]
    live = [m for m in pool if (m.get("status") or "").upper() == "LIVE"]
    up = sorted((m for m in pool if (m.get("status") or "").upper() == "UPCOMING"),
                key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or ""))
    rn = (live or up or [{}])[0].get("round", (fx or {}).get("current"))
    rd = next((r for r in rounds if r.get("round") == rn), None)
    return (rn, rd.get("matches") or []) if rd else (None, [])


def _scorer_face(sc):
    """Player photo when the feed has one, else the club crest, else a ball."""
    u = sc.get("photo") or sc.get("crest") or ""
    if not u:
        return '<span class="ph">⚽</span>'
    cls = "sc-face" if sc.get("photo") else ""
    return f'<img class="{cls}" src="{esc(local_crest(u))}" alt="" loading="lazy">'


def clubs_panel(st_by_comp, sc_ok, sc_by_comp, forms, matches, fixtures):
    """The curated clubs (TICKER_TEAMS) at a glance: position, points, last 5,
    and the club's own top scorer — or its next match while the season hasn't
    given it any of those yet. Skips a club we can't find in any table.
    The next-match pool is matches ∪ the fixtures rounds: matches.json is
    capped at 90 rows, and a club whose opener falls past the cap (Chelsea's
    24/08 game did) would otherwise show no fixture at all."""
    pool = list(matches)
    for fx in fixtures:
        for rd in fx.get("rounds", []):
            pool.extend(rd.get("matches", []))
    upcoming = sorted((m for m in pool
                       if (m.get("status") or "").upper() == "UPCOMING"),
                      key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or ""))
    cards = []
    from site_lib.names import _in_scope, _tok_hit
    for token, only_comp in TICKER_TEAMS:
        found = None
        for comp, st in st_by_comp.items():
            # scope may be a tuple since 2026-09-02 (_in_scope knows); an Arabic
            # token must equal the row's name - «الأهلي طرابلس» shares a table
            # with «الأهلي» in the Confederation Cup (2026-10-17)
            if not _in_scope(only_comp, comp):
                continue
            for r in st["table"]:
                if _tok_hit(token, {"home": r.get("team") or "", "away": ""}):
                    found = (comp, r)
                    break
            if found:
                break
        if not found:
            continue
        comp, row = found
        name = ar_team(row.get("team"))
        max_played = max((x.get("played") or 0) for x in st_by_comp[comp]["table"])
        crest = (f'<img src="{esc(local_crest(row.get("crest")))}" alt="" loading="lazy">'
                 if row.get("crest") else '<span class="ph">⚽</span>')
        res = (forms.get(comp) or {}).get(row.get("team")) or []
        if row.get("played"):
            rank = (f'<span class="cl-pos">#{esc(str(row.get("pos")))}</span>'
                    f'<span class="cl-pts">{row.get("pts")} نقطة</span>')
        elif max_played:
            rank = '<span class="cl-soon">لم يلعب بعد</span>'
        else:
            rank = '<span class="cl-soon">الموسم لم ينطلق</span>'
        form = f'<span class="cl-form">{form_dots(res)}</span>' if res else ""
        top = ""
        if sc_ok.get(comp):
            best = next((x for x in sc_by_comp.get(comp, []) if x.get("team") == name), None)
            if best:
                top = (f'<span class="cl-sc">هدافه: <b>{esc(best.get("name"))}</b>'
                       f' · {_pval(best)}</span>')
        if not top and not row.get("played"):
            # nothing played yet -> the next fixture is the useful line
            nxt = next((m for m in upcoming
                        if (not only_comp or (m.get("competition") or "") == only_comp)
                        and (token in (m.get("home") or "")
                             or token in (m.get("away") or ""))), None)
            if nxt:
                rival = (nxt.get("away") if token in (nxt.get("home") or "")
                         else nxt.get("home"))
                when = _tk_date(nxt.get("kickoff"))
                top = (f'<span class="cl-sc">القادمة: <b><bdi>{esc(ar_team(rival))}</bdi></b>'
                       f' · {esc(when)}'
                       + (f' {esc(nxt.get("koff_time"))}' if nxt.get("koff_time") else "")
                       + '</span>')
        cards.append(f'<a class="cl-card" href="/">'
                     f'<span class="cl-top">{crest}<span class="cl-n"><bdi>{esc(name)}</bdi></span></span>'
                     f'<span class="cl-lg">{esc(comp_label(comp))}</span>'
                     f'<span class="cl-row">{rank}{form}</span>{top}</a>')
    if not cards:
        return ""
    return ('<section class="stats-sec"><h2 class="lt-head">⭐ أبرز الأندية</h2>'
            f'<div class="cl-grid">{"".join(cards)}</div></section>')


# the moment this build started: the live charts (snippets/live_scorers_js.html)
# add only goals scored after it - the chart in the page is older than this
import time as _time
BUILD_MS = int(_time.time() * 1000)


def scorers_list(sc, unit="أهداف", comp=None):
    """Chart table: rank, player (+club), value — plus a matches column only
    when the feed actually carries appearances (365scores does not).
    comp (2026-11-14): the competition, so the chart can follow its live
    matches (data-cid / data-k / data-at, each row data-n / data-t)."""
    has_m = any((x.get("played") or 0) for x in sc)
    m_hd = '<th scope="col">مباريات</th>' if has_m else ""
    from site_lib.competitions import LIVE_COMP_ID
    _k = {"أهداف": "g", "صناعة": "a"}.get(unit)
    _live = (f' data-cid="{LIVE_COMP_ID[comp]}" data-k="{_k}" data-at="{BUILD_MS}"'
             if comp in LIVE_COMP_ID and _k else "")
    # the «صورة» button (2026-11-25): only where the league is known - the
    # image is headed by its name
    _shot = ""
    if comp and _k:
        from site_lib.names import comp_label as _cl
        _shot = shot_btn("s", ("هدافي " if _k == "g" else "صناع أهداف ") + _cl(comp),
                         f' data-u="{_k}" data-cl="{esc(_cl(comp))}"')
    # a real <table> (2026-12-30): a ranking in div/span rows is a list no
    # search engine can read as one, on the page type that wins the clicks
    # («ترتيب هدافي …»). Same class names, same grid - the rows are still laid
    # out by .sc-hd/.sc-row, and the live and picture scripts read the classes.
    rows = [f'<table class="sc-list{"" if has_m else " sc-nom"}"{_live}>'
            f'<thead><tr class="sc-hd"><th scope="col"><span class="sr-only">الترتيب</span></th>'
            f'<th scope="col">اللاعب{_shot}</th>'
            f'{m_hd}<th scope="col">{esc(unit)}</th></tr></thead><tbody>']
    for i, x in enumerate(sc, 1):
        _th = team_page_href(comp, x.get("team")) if comp and x.get("team") else ""
        _tn = f'<bdi>{esc(x.get("team"))}</bdi>'
        club = (f'<span class="sc-club">{f"""<a href="{_th}">{_tn}</a>""" if _th else _tn}</span>'
                if x.get("team") else "")
        m_cell = f'<td class="sc-m">{x.get("played")}</td>' if has_m else ""
        rows.append(f'<tr class="sc-row" data-n="{esc(x.get("name") or "")}" data-t="{esc(x.get("team") or "")}">'
                    f'<td class="sc-n">{i}</td>'
                    f'<td class="sc-p">{_scorer_face(x)}'
                    f'<span class="sc-nm"><bdi>{esc(x.get("name"))}</bdi>{club}</span></td>'
                    f'{m_cell}<td class="sc-g">{_pval(x)}</td></tr>')
    rows.append('</tbody></table>')
    return "".join(rows)


MSTAT_ROWS = (("الأهداف المتوقعة (xG)", "xg", "{:.2f}"), ("xG على المرمى", "xgot", "{:.2f}"),
              ("التسديدات", "shots", "{}"), ("تسديدات على المرمى", "sot", "{}"),
              ("فرص خطيرة", "big", "{}"), ("الاستحواذ", "poss", "{}%"))


def match_stats_html(row, h_ar, a_ar):
    """«أرقام المباراة» on a finished match page (2026-10-07): xG, shots and
    possession from data/match_stats.json, home on the right like the score.
    Nothing when the match has no stats row with xG.

    Bars since 2026-11-06 (user: «اليوزر مبيحبش القراءة بيحب يشوف المعلومات
    من الصور»): each stat is the two values with a label between them and,
    under it, two half-tracks that fill from the centre outward by each
    side's share - the side ahead in our dark blue, the other in grey, like
    FotMob's match stats."""
    if not row or row.get("status") != "ok":
        return ""
    h, a = row.get("h") or {}, row.get("a") or {}
    bars = []
    for label, key, fmt in MSTAT_ROWS:
        if h.get(key) is None or a.get(key) is None:
            continue
        hv, av = h[key], a[key]
        tot = (hv or 0) + (av or 0)
        hp = round(100 * hv / tot) if tot else 0
        ap = (100 - hp) if tot else 0
        lead = "h" if hv > av else ("a" if av > hv else "")
        on = lambda s: " on" if lead == s else ""
        bars.append(
            f'<div class="sb"><div class="sb-l"><b class="sb-v{on("h")}">{fmt.format(hv)}</b>'
            f'<span>{esc(label)}</span><b class="sb-v{on("a")}">{fmt.format(av)}</b></div>'
            f'<div class="sb-t" aria-hidden="true"><span class="sb-h"><i class="{on("h").strip()}" style="width:{hp}%"></i></span>'
            f'<span class="sb-a"><i class="{on("a").strip()}" style="width:{ap}%"></i></span></div></div>')
    if not bars:
        return ""
    return (f'<section class="minfo mstats"><h2>أرقام مباراة {esc(h_ar)} و{esc(a_ar)}</h2>'
            f'<div class="sbars"><div class="sb-teams"><bdi>{esc(h_ar)}</bdi><bdi>{esc(a_ar)}</bdi></div>'
            + "".join(bars) + '</div>'
            '<p class="hintline">المصدر: 365scores · ' + how("xg") + '</p></section>')


BOOT_SVG = ('<svg class="boot" viewBox="0 0 16 16" aria-hidden="true"><path fill="#0f172a" d="M2.2 3.2h3.6l1 3.1'
            ' 4.8 1.9c1.4.5 2.2 1.4 2.2 2.6v.7H2.2z"/><path fill="#0f172a" d="M3 12.3h1.6v1.6H3zm4.2'
            ' 0h1.6v1.6H7.2zm4.2 0H13v1.6h-1.6z"/></svg>')
# the same boot on the scorer lines, in the line's own (light) colour
BOOT_MG = BOOT_SVG.replace('fill="#0f172a"', 'fill="currentColor"').replace(' class="boot"', '')


def _lead_int(v):
    """'19/21 (90%)' -> 19, '4' -> 4, "86'" -> 86; None when not a number."""
    import re as _re
    m = _re.match(r"\s*(\d+)", str(v or ""))
    return int(m.group(1)) if m else None


def motm_html(e, flipped, h_ar, a_ar, home_badge=None, away_badge=None):
    """The top-rated starter, as a card right under the score (2026-11-06,
    the visual replacement of the reading's «الأفضل في اللقاء» line). It says
    «الأعلى تقييمًا في المباراة», not «رجل المباراة»: the rating is
    365scores', and an official man-of-the-match award can go to someone
    else - never a possibly-wrong label. Up to three facts: his goals, his
    assists, then his first non-zero stats. Nothing when fewer than 18
    starters carry a rating (a partial feed must not crown anybody). A tap
    opens his pitch card when he has one (snippets/pitch_js.html, data-pn)."""
    lus = e.get("lineups") or {}
    eh, ea = ("a", "h") if flipped else ("h", "a")
    best, rated = None, 0
    for feed_side, team, badge in ((eh, h_ar, home_badge), (ea, a_ar, away_badge)):
        for p in ((lus.get(feed_side) or {}).get("xi") or []):
            try:
                r = float(p.get("rt"))
            except (TypeError, ValueError):
                continue
            rated += 1
            if best is None or r > best[0]:
                best = (r, p, team, badge)
    if best is None or rated < 18:
        return ""
    r, p, team, badge = best
    name = p.get("name") or ""
    goals = sum(1 for g in e.get("goals") or [] if g.get("player") == name and g.get("tag") != "عكسية")
    asts = sum(1 for g in e.get("goals") or [] if g.get("assist") == name)
    facts = []
    if goals:
        facts.append(("⚽", "هدف" if goals == 1 else ("هدفان" if goals == 2 else f"{goals} أهداف")))
    if asts:
        facts.append((BOOT_SVG, "صناعة هدف" if asts == 1 else ("صناعة هدفين" if asts == 2 else f"صناعة {asts} أهداف")))
    st = p.get("st") or {}
    for key, label in (("23", "تصديات"), ("46", "صناعة فرص"), ("3", "تسديدات"), ("19", "دقة التمرير"),
                       ("39", "تدخلات ناجحة"), ("86", "استعادة الكرة"), ("41", "اعتراضات")):
        if len(facts) >= 3:
            break
        v = st.get(key)
        if v is None or not _lead_int(v):
            continue
        if key == "19":
            import re as _re
            pc = _re.search(r"\((\d+)%\)", v)
            if not pc:
                continue
            facts.append(("", f"{label}: {pc.group(1)}%"))
        else:
            facts.append(("", f"{label}: {_lead_int(v)}"))
    rc = _rt_class(r) or ""
    img = _athlete_img(p)
    src = local_crest(img) if img else None
    ph = (f'<img src="{esc(src)}" alt="" loading="lazy" onerror="this.remove()">' if src else "")
    crest = local_crest(badge) if badge else None
    cr = f'<img src="{esc(crest)}" alt="" loading="lazy">' if crest else ""
    chips = "".join(f'<span>{ic}{" " if ic else ""}{esc(t)}</span>' for ic, t in facts[:3])
    tap = (f' role="button" tabindex="0" aria-label="الأعلى تقييمًا في المباراة: {esc(name)} - تفاصيل اللاعب"'
           if st else "")
    return (f'<section class="motm" data-pn="{esc(name)}"{tap}>'
            f'<span class="motm-ph">{ph}<span class="pp-rt {rc}">{r:.1f}</span></span>'
            f'<span class="motm-b"><span class="motm-k">الأعلى تقييمًا في المباراة</span>'
            f'<b class="motm-n"><bdi>{esc(name)}</bdi></b>'
            f'<span class="motm-t">{cr}<bdi>{esc(team)}</bdi></span>'
            + (f'<span class="motm-f">{chips}</span>' if chips else "")
            + '</span></section>')


def match_details_html(e, flipped, h_ar, a_ar):
    """'أحداث المباراة' timeline (goals+cards+subs) + 'التشكيلة' section."""
    def side(s):
        return ("a" if s == "h" else "h") if flipped else s
    parts = []
    evs = []
    for g in (e.get("goals") or []):
        txt = f'<bdi>{esc(g["player"])}</bdi>' + (
            f' <span class="ev-tag">({esc(tag_label(g["tag"]))})</span>' if g.get("tag") else "")
        evs.append((_min_key(g.get("minute")), side(g.get("side")),
                    g.get("minute"), "⚽", txt, True))
    for c in (e.get("cards") or []):
        ic = f'<span class="cardic {"r" if c.get("color") == "r" else "y"}"></span>'
        evs.append((_min_key(c.get("minute")), side(c.get("side")),
                    c.get("minute"), ic, f'<bdi>{esc(c["player"])}</bdi>', False))
    for s in (e.get("subs") or []):
        txt = (f'<span class="sub-in">▲ <bdi>{esc(s["in"])}</bdi></span> '
               f'<span class="sub-out">▼ <bdi>{esc(s["out"])}</bdi></span>')
        evs.append((_min_key(s.get("minute")), side(s.get("side")),
                    s.get("minute"), "🔁", txt, False))
    # newest first (user, 2026-11-06: «الدقايق تبدأ من تحت» - the last minute at
    # the top, kick-off at the bottom, like a live feed). reverse=True keeps
    # same-minute events in their insertion order (goal, then card, then sub).
    evs.sort(key=lambda x: x[0], reverse=True)
    if evs:
        parts.append('<section class="minfo"><h2>أحداث المباراة</h2><div class="mtl">')
        # data-m (the minute) on every row and data-g on a goal row: while the
        # match is LIVE this list is up to a build old (15 min and more) but
        # the score above it is painted every 30 s - the user saw 3-1 over a
        # list with two of the three goals (2026-11-13). LIVE_JS paintTimeline
        # swaps the goal rows for the live feed's and keeps the order by data-m.
        for _, sd, mn, ic, txt, is_goal in evs:
            cell = f'{ic} {txt}'
            mn_t = f'<span dir="ltr">{esc(mn)}′</span>' if mn else ""
            _at = f' data-m="{esc(mn or "")}"' + (' data-g="1"' if is_goal else "")
            parts.append(f'<div class="tl-r"{_at}><div class="tl-h">{cell if sd == "h" else ""}</div>'
                         f'<div class="tl-m">{mn_t}</div>'
                         f'<div class="tl-a">{cell if sd != "h" else ""}</div></div>')
        parts.append('</div></section>')
    lus = e.get("lineups") or {}
    eh, ea = ("a", "h") if flipped else ("h", "a")
    lh, la = lus.get(eh), lus.get(ea)
    ph, pa = _pitch_rows(lh, True), _pitch_rows(la, False)
    if ph and pa:
        # sofascore-style pitch: home XI in the top half, away mirrored below
        def badges(side_key):
            cards = {}
            for c in e.get("cards") or []:
                if side(c.get("side")) == side_key:
                    cur = cards.get(c.get("player"))
                    cards[c.get("player")] = ("r" if c.get("color") == "r"
                                              or cur == "r" else "y")
            off = {s.get("out") for s in e.get("subs") or []
                   if side(s.get("side")) == side_key}
            return cards, off
        # «تشكيلات/ترتيبات فنربخشة – ليفربول» ranked 4 with no click (GSC
        # 2026-11-12): the heading names the match, like the stats one does
        parts.append(f'<section class="minfo"><h2>تشكيل {esc(h_ar)} و{esc(a_ar)}</h2>')
        fh = f' <span class="lu-f" dir="ltr">{esc(lh["formation"])}</span>' if lh.get("formation") else ""
        fa = f' <span class="lu-f" dir="ltr">{esc(la["formation"])}</span>' if la.get("formation") else ""
        # labels live INSIDE the pitch corners so the same markup reads
        # correctly in both orientations (vertical mobile / horizontal desktop)
        parts.append('<div class="pitch" dir="ltr">'
                     '<div class="pt-half"></div><div class="pt-circle"></div>'
                     '<div class="pt-box pt-box-t"></div><div class="pt-box pt-box-b"></div>'
                     f'<span class="pt-lab pt-lab-h"><bdi>{esc(h_ar)}</bdi>{fh}</span>'
                     f'<span class="pt-lab pt-lab-a"><bdi>{esc(a_ar)}</bdi>{fa}</span>')
        # who scored / who assisted, by name (user, 2026-11-06: «جنب اللعيب
        # اللى سجل هدف كورة وجنب اللاعب اللى عمل اسيست حذاء»). Names come from
        # the same 365scores members as the XI, so they match exactly. An own
        # goal is marked on the player who put it in, in red.
        scored, owngoals, assisted = {}, {}, {}
        for g in e.get("goals") or []:
            who = g.get("player")
            if who:
                bucket = owngoals if g.get("tag") == "عكسية" else scored
                bucket[who] = bucket.get(who, 0) + 1
            if g.get("assist"):
                assisted[g["assist"]] = assisted.get(g["assist"], 0) + 1

        # our own boot (the 👟 emoji was a pale grey sneaker on the white disc on
        # Windows and a different shoe on every phone): a dark football boot
        # with three studs, the same on every screen
        boot = BOOT_SVG     # one boot for the site (class boot: the night theme lightens it)

        # the player card (2026-11-06, «لما اضغط على لاعب ... زى 365
        # scores»): every starter the feed gave stats for is a button; the
        # card data rides one JSON block and snippets/pitch_js.html opens it
        CARD_ROWS = (("30", "الدقائق"), ("27", "الأهداف"), ("26", "صناعة الأهداف"),
                     ("76", "الأهداف المتوقعة (xG)"), ("shots", "التسديدات (على المرمى)"),
                     ("46", "صناعة الفرص"), ("19", "التمريرات الصحيحة"), ("45", "لمس الكرة"),
                     ("54", "المراوغات الناجحة"), ("39", "التدخلات الناجحة"), ("41", "الاعتراضات"),
                     ("86", "استعادة الكرة"), ("55", "الالتحامات الأرضية"),
                     ("56", "الالتحامات الهوائية"), ("23", "التصديات"), ("35", "أهداف استقبلها"))
        cards_data = []

        def player_events(name):
            out = []
            for g in e.get("goals") or []:
                if g.get("player") == name:
                    out.append(("og" if g.get("tag") == "عكسية" else "g", g.get("minute") or ""))
                if g.get("assist") == name:
                    out.append(("a", g.get("minute") or ""))
            for c in e.get("cards") or []:
                if c.get("player") == name:
                    out.append(("r" if c.get("color") == "r" else "y", c.get("minute") or ""))
            for s in e.get("subs") or []:
                if s.get("out") == name:
                    out.append(("off", s.get("minute") or ""))
            return sorted(out, key=lambda x: _min_key(x[1]))

        def card_rows(st):
            rows = []
            for key, label in CARD_ROWS:
                if key == "shots":
                    if "3" in st:
                        rows.append((label, st["3"] + (f' ({st["4"]})' if "4" in st else "")))
                elif key in st:
                    rows.append((label, st[key].replace("'", "′")))
            return rows

        def ev_badges(name):
            out = ""
            for n, cls, ic, lbl in ((scored.get(name), "", "⚽", "هدف"),
                                    (owngoals.get(name), " og", "⚽", "هدف عكسي"),
                                    (assisted.get(name), " as", boot, "صناعة هدف")):
                if n:
                    cnt = f'<b>{n}</b>' if n > 1 else ""
                    out += (f'<span class="pp-ev{cls}" title="{lbl}" aria-label="{lbl}">'
                            f'{ic}{cnt}</span>')
            return f'<span class="pp-evs">{out}</span>' if out else ""

        for chips, side_key in ((ph, "h"), (pa, "a")):
            cards, off = badges(side_key)
            for x, y, p in chips:
                img = _athlete_img(p)
                src = local_crest(img) if img else None
                num = esc(str(p.get("num"))) if p.get("num") is not None else ""
                ava = (f'<img src="{esc(src)}" alt="" loading="lazy" '
                       'onerror="this.style.display=\'none\';'
                       "this.nextElementSibling.style.display='flex'\">"
                       f'<span class="pp-fb">{num}</span>'
                       if src else f'<span class="pp-fb" style="display:flex">{num}</span>')
                bd = ""
                c = cards.get(p.get("name"))
                if c:
                    bd += f'<span class="pp-card {c}"></span>'
                if p.get("name") in off:
                    bd += '<span class="pp-sub">⇄</span>'
                bd += ev_badges(p.get("name"))
                # a rating badge on this pitch means "how he played in THIS
                # match" — on a pre-match XI the feed's number is a carried-over
                # average, and printing it next to an unplayed match reads as a
                # match rating for a match nobody has played (no possibly-wrong
                # numbers, user rule 2026-08-31)
                rc = None if e.get("pre") else _rt_class(p.get("rt"))
                rt = (f'<span class="pp-rt {rc}">{float(p["rt"]):.1f}</span>'
                      if rc else "")
                cap = '<span class="pp-cap">C</span>' if p.get("cap") else ""
                # a long name loses its shirt number on a phone (CSS .pp-no-l)
                # so the whole name fits its slot - never «…», never two
                # lines under the next row's chip (2026-12-04)
                shortn = _pshort(p.get("name")) or ""
                no_cls = "pp-no pp-no-l" if len(shortn) >= 9 else "pp-no"
                nm = (f'<span class="{no_cls}">{num} </span>' if num else "") + esc(shortn)
                tap = ""
                if p.get("st") and not e.get("pre"):
                    tap = (f' data-i="{len(cards_data)}" role="button" tabindex="0" '
                           f'aria-label="تفاصيل {esc(p.get("name"))}"')
                    cards_data.append({
                        "n": p.get("name"), "num": p.get("num"), "pos": p.get("pos"),
                        "team": h_ar if side_key == "h" else a_ar, "img": src or "",
                        "rt": f'{float(p["rt"]):.1f}' if rc else "", "rc": rc or "",
                        "ev": player_events(p.get("name")), "st": card_rows(p["st"])})
                parts.append(
                    # data-n: LIVE_JS paintPitch finds the chip by name to
                    # repaint its rating and badges during the match
                    f'<div class="pp" data-n="{esc(p.get("name") or "")}" style="--xv:{x:.1f}%;--yv:{y:.1f}%"{tap}>'
                    f'<span class="pp-ava">{ava}{rt}{bd}{cap}</span>'
                    f'<span class="pp-nm"><bdi>{nm}</bdi></span></div>')
        parts.append('</div>')
        # «صورة التشكيل» (2026-12-03): the pitch above as an image to share,
        # drawn in the browser from these same chips (shot_js drawXI)
        parts.append('<p class="xi-shot"><button type="button" class="share-btn shot-m" data-shot="x" hidden>صورة التشكيل</button></p>')
        from site_lib.snippets import PITCH_JS
        if cards_data:
            import json as _json
            blob = _json.dumps(cards_data, ensure_ascii=False).replace("</", "<\\/")
            parts.append('<p class="pc-hint">اضغط على أي لاعب لعرض أرقامه في المباراة.</p>'
                         f'<script type="application/json" id="ppData">{blob}</script>{PITCH_JS}')
        else:
            # a pre-match XI has no cards yet; the script still rides along so
            # the live numbers (LIVE_JS, 2026-11-13) can open one once the
            # match is on
            parts.append(PITCH_JS)
        parts.append('</section>')
        return "".join(parts)
    if lh or la:
        parts.append(f'<section class="minfo"><h2>تشكيل {esc(h_ar)} و{esc(a_ar)}</h2><div class="lu">')
        for team_name, lu in ((h_ar, lh), (a_ar, la)):
            parts.append('<div class="lu-t">')
            if lu:
                fm = (f' <span class="lu-f" dir="ltr">{esc(lu["formation"])}</span>'
                      if lu.get("formation") else "")
                parts.append(f'<h3><bdi>{esc(team_name)}</bdi>{fm}</h3><ol class="lu-l">')
                for p in lu.get("xi") or []:
                    num = (f'<span class="lu-n">{p["num"]}</span>'
                           if p.get("num") is not None else '<span class="lu-n">·</span>')
                    pos = (f'<span class="lu-p">{esc(p["pos"])}</span>'
                           if p.get("pos") else "")
                    parts.append(f'<li>{num} <bdi>{esc(p["name"])}</bdi>{pos}</li>')
                parts.append('</ol>')
            else:
                parts.append(f'<h3><bdi>{esc(team_name)}</bdi></h3>'
                             '<div class="lu-none">التشكيلة غير متاحة</div>')
            parts.append('</div>')
        parts.append('</div></section>')
    return "".join(parts)


def match_row(m, show_time=False, show_comp=True, goals=None, link=None,
              show_date=False, highlight=None, card_link=True, show_assist=False):
    """show_date (2026-10-08, user: «حط هنا برضه تواريخ المباريات» on the club
    page): the match's day on the competition line - for lists that are NOT
    grouped under a day heading (club pages, the standings page's next matches).
    highlight = (youtube url, channel) of the match's goals video
    (media.highlight_links): a «الأهداف» button in the row's spare column,
    opening the video on YouTube (user, 2026-11-02).
    card_link=False (2026-11-05): no «بطاقة المباراة» link - the day lists
    (.mlist) hid it with CSS and the stretched link already covers the row,
    so it was one hidden duplicate link per match on every page."""
    st = (m.get("status") or "").upper()
    badge = {"LIVE": ("مباشر", "live"), "FINISHED": ("انتهت", "fin"),
             "UPCOMING": ("قادمة", "up"), "POSTPONED": ("", "pp")}.get(st, ("", "up"))
    if st == "POSTPONED":
        mid = '<span class="ko ko-pp">مؤجلة</span>'
    elif st == "LIVE":
        # static live scores are up to 15 min stale = wrong data (user rule
        # 2026-08-31): dashes until LIVE_JS paints the real score
        mid = '<b class="score">- - -</b>'
    elif st == "FINISHED":
        mid = f'<b class="score">{m.get("home_score") if m.get("home_score") is not None else ""} - {m.get("away_score") if m.get("away_score") is not None else ""}</b>'
        # a shoot-out under the score, same «home - away» order (2026-11-10:
        # «عايز ضربات الجزاء تظهر وتظهر لها نتيجة»)
        if m.get("home_pens") is not None and m.get("away_pens") is not None:
            mid += (f'<span class="mpen" title="ركلات الترجيح">ترجيح '
                    f'<b>{m["home_pens"]} - {m["away_pens"]}</b></span>')
    else:
        when = (m.get("koff_time") if show_time and m.get("koff_time") else m.get("kickoff"))
        # no kick-off time yet: the day in words, never the raw «2027-01-17»
        # (2026-12-25, seen on /team/barcelona and /h2h/real-madrid-barcelona)
        if when and len(str(when)) == 10 and str(when)[4] == "-":
            when = day_month(str(when))
        mid = f'<span class="ko">{esc(when)}</span>'
    def crest(u):
        return f'<img src="{esc(local_crest(u))}" alt="" width="34" height="34" loading="lazy">' if u else '<span class="ph">⚽</span>'
    comp = ""
    meta = []
    if show_comp:
        meta.append(esc(comp_label(m.get("competition"))))
        if m.get("channel"):
            meta.append(esc(m.get("channel")))
    if show_date and m.get("kickoff"):
        meta.append(esc(fmt_day(m.get("kickoff"))))
    if meta:
        comp = f'<div class="mcomp">{" · ".join(meta)}</div>'
    # only LIVE / FINISHED get a status pill (upcoming shows its time instead)
    pill = (f'<span class="pill pill-{badge[1]}">{esc(badge[0])}</span>'
            if st in ("LIVE", "FINISHED") else "")
    gblock = ""
    if goals:
        def side_list(sd):
            its = []
            # A player with two goals or more is ONE line, his minutes side by
            # side (user, 2026-11-30: «يتكتب اسمه مرة واحدة وجنبه الدقايق»):
            # «⚽ جيمس ماديسون 35′، 70′». data-g = how many goals the line
            # stands for (LIVE_JS staleGoals counts goals, not lines). On the
            # match's own page a player whose goal names its assister keeps a
            # line per goal - the assister belongs under THAT goal.
            mine = [g for g in goals if g.get("side") == sd]
            by = {}
            for g in mine:
                by.setdefault(g.get("player"), []).append(g)
            done = set()
            for g in mine:
                grp = by[g.get("player")]
                if len(grp) < 2 or not g.get("player") or (show_assist and any(x.get("assist") for x in grp)):
                    continue
                if g.get("player") in done:
                    continue
                done.add(g.get("player"))
                mins = "، ".join(
                    '<span class="mg-g">'
                    + (f'<i class="mg-m">{esc(x["minute"])}′</i>' if x.get("minute") else "")
                    + (f' <small>({esc(tag_label(x["tag"]))})</small>' if x.get("tag") else "") + '</span>'
                    for x in grp if x.get("minute") or x.get("tag"))
                g["_line"] = f'<span class="mg" data-g="{len(grp)}">⚽ <bdi>{esc(g.get("player"))}</bdi> {mins}</span>'
            for g in mine:
                if g.get("player") in done:
                    if g.get("_line"):
                        its.append(g.pop("_line"))
                    continue
                mn = (f' <i class="mg-m">{esc(g["minute"])}′</i>'
                      if g.get("minute") else "")
                tg = f' <small>({esc(tag_label(g["tag"]))})</small>' if g.get("tag") else ""
                # the assister on his own line under the scorer (user, 2026-11-06:
                # «تحت اللاعب اللى مسجل الهدف اللاعب صاحب الاسيست»); LIVE_JS
                # paintGoals writes the same markup from /live.json's `a`
                # the boot instead of «صناعة:» (user, 2026-11-07); the word
                # stays for screen readers
                # ... and only on the match's own page (show_assist, user,
                # 2026-11-07: «يظهر بس لما اضغط على المباراة ... ميظهرش فى
                # صفحة المباريات») - the lists keep one line per goal
                ast = (f'<span class="mg-as">{BOOT_MG}<span class="sr-only">صناعة: </span>'
                       f'<bdi>{esc(g["assist"])}</bdi></span>'
                       if show_assist and g.get("assist") else "")
                its.append(f'<span class="mg">⚽ <bdi>{esc(g.get("player"))}</bdi>{mn}{tg}{ast}</span>')
            return "".join(its)
        gblock = (f'<div class="mgoals"><div class="mg-side">{side_list("h")}</div>'
                  f'<div class="mg-gap"></div>'
                  f'<div class="mg-side">{side_list("a")}</div></div>')
    # «بطاقة المباراة ←» rides its own full-width row under the teams (user,
    # 2026-10-24: «بدل ما فيه لينك اسمه توقع يلا سكور يكون لينك بطاقة
    # المباراة») - the same label the day cards and the article strip wear,
    # pointing at the one page that holds everything about the match,
    # the prediction included. It replaced the «توقع الجون» popup
    # button (pred_btn / done_btn, kept in widgets.py), so a row no longer
    # carries any prediction data.
    pbtn = (f'<div class="mgo-row"><a class="mgo" href="{esc(link)}">بطاقة المباراة ←</a></div>'
            if link and card_link else "")
    stretch = (f'<a class="mstretch" href="{esc(link)}" '
               f'aria-label="تفاصيل مباراة {esc(ar_team(m.get("home")))} و{esc(ar_team(m.get("away")))}"></a>'
               if link else "")
    hl = ""
    if highlight and st == "FINISHED":
        # «الملخص», not «الأهداف» (user 2026-12-10)
        # 2026-12-10 (user): a video that plays on our page opens the match
        # page at its player; beIN (and any video YouTube will not let us
        # play) opens YouTube in a new tab, as before
        _href = highlight[0]
        if len(highlight) > 2 and highlight[2] and link:
            _href = f"{link}#mp-video"
        if _href.startswith("http"):
            hl = (f'<a class="mhl" href="{esc(_href)}" target="_blank" rel="noopener" '
                  f'title="ملخص المباراة على {esc(highlight[1])}" aria-label="ملخص المباراة على يوتيوب">'
                  f'<span class="mhl-i" aria-hidden="true">▶</span><span class="mhl-t">الملخص</span></a>')
        else:
            hl = (f'<a class="mhl" href="{esc(_href)}" title="ملخص المباراة بالفيديو" '
                  f'aria-label="شاهد ملخص المباراة بالفيديو">'
                  f'<span class="mhl-i" aria-hidden="true">▶</span><span class="mhl-t">الملخص</span></a>')
    # data-d = the kick-off day (Cairo): LIVE_JS paints a row only from the feed
    # game of the SAME day (2026-11-06: the Capital Cup's Abu Qir 0-2 Ceramica of
    # 11-03 was painted «انتهت 2-0» over their Egypt Cup tie of 11-07)
    return f"""<div class="mrow mrow-{badge[1]}" data-lv data-h="{esc(ar_team(m.get('home')))}" data-a="{esc(ar_team(m.get('away')))}" data-d="{esc(m.get('kickoff') or '')}">
  {stretch}{pill}{hl}
  <div class="team th"{_row_team_id(m, 'home')}>{crest(m.get('home_badge'))}<span><bdi>{esc(ar_team(m.get('home')))}</bdi></span></div>
  <div class="mid">{mid}</div>
  <div class="team ta"{_row_team_id(m, 'away')}>{crest(m.get('away_badge'))}<span><bdi>{esc(ar_team(m.get('away')))}</bdi></span></div>
  {comp}
  {pbtn}
  {gblock}
</div>"""


JUMP_TARGETS = (('<section class="minfo marticle">', "mp-report", "التقرير"),
                ('<section class="minfo mstats">', "mp-stats", "الأرقام"),
                ('<section class="minfo"><h2>أحداث المباراة</h2>', "mp-events", "الأحداث"),
                ('<section class="minfo"><h2>تشكيل ', "mp-xi", "التشكيل"))


def page_chips(article_block, details, extra=()):
    """The match page's chip row since 2026-12-03 (item 30 of the rival-sites
    review: FotMob and Flashscore keep the sections one tap away the whole
    way down). Every section that exists gets its id and a chip - the
    report's four (JUMP_TARGETS) and `extra` [(id, label)] for the blocks the
    page builder ids itself (the meetings, the table, today's matches). The
    row stays under the header while the page scrolls (.mp-stick), with the
    score in one line once the top row has left the screen: that line is
    COPIED from the top row by the browser (snippets/mp_stick_js.html), never
    written here - the live layer paints the top row and nothing else.
    Fewer than two sections = no row. Returns (article_block, details, html)."""
    found = []
    for mark, sid, label in JUMP_TARGETS:
        tagged = mark.replace("<section ", f'<section id="{sid}" ', 1)
        if mark in article_block:
            article_block = article_block.replace(mark, tagged, 1)
        elif mark in details:
            details = details.replace(mark, tagged, 1)
        else:
            continue
        found.append((sid, label))
    found += [x for x in extra if x]
    if len(found) < 2:
        return article_block, details, ""
    nav = ('<div class="mp-stick"><div class="mp-bar" hidden></div>'
           '<nav class="mp-jump" aria-label="أقسام الصفحة">'
           + "".join(f'<a href="#{sid}">{label}</a>' for sid, label in found) + '</nav></div>')
    return article_block, details, nav


def jump_chips(article_block, details):
    """(article_block, details, nav): each section that exists gets an id and
    a chip. No nav for fewer than two sections, or without the report - the
    chips exist because the report is long."""
    found = []
    for mark, sid, label in JUMP_TARGETS:
        tagged = mark.replace("<section ", f'<section id="{sid}" ', 1)
        if mark in article_block:
            article_block = article_block.replace(mark, tagged, 1)
        elif mark in details:
            details = details.replace(mark, tagged, 1)
        else:
            continue
        found.append((sid, label))
    if len(found) < 2 or found[0][0] != "mp-report":
        return article_block, details, ""
    nav = ('<nav class="mp-jump" aria-label="أقسام الصفحة">'
           + "".join(f'<a href="#{sid}">{label}</a>' for sid, label in found) + '</nav>')
    return article_block, details, nav
