"""/matches and the per-match pages (/m/<id>).

Moved verbatim out of build_site.py (2026-09-26, tools/move_names.py):
source and comments exactly as they were there. Edit here; build_site
imports these back under the same names."""
import datetime
import os
from site_lib.articles import ensure_match_image, match_article_block
from site_lib.tables import jump_chips, page_chips
from site_lib.clubs import TEAM_PAGES
from site_lib.competitions import COMP_ORDER, COMP_SLUG, match_tv
from site_lib import h2h as _H2H
from site_lib import prefacts as _PF
from site_lib import vote as _VT
from site_lib.config import DIST, REF_TODAY, SITE_BASE, SITE_NAME, load
from site_lib.crests import comp_icon, local_crest
from site_lib.dates import fmt_day, mecca_time
from site_lib.daylist import comp_hrefs, day_sections, inline_days, write_day_fragments
from site_lib.league_desc import matches_desc
from site_lib.matchdata import absence_block, match_details_for, match_goals, prematch_for, scorers_line
from site_lib.media import highlight_links, highlight_video
from site_lib.names import _team_match, ar_team, ar_team_in, comp_label
from site_lib.predictions import pred_block, pred_pop
from site_lib.reads import post_match_read, pre_match_read
from site_lib.render import Markup, render
from site_lib.shell import _LASTMOD, adsense_slot, foot, head, noindex, push_cta, thumb_url, write
from site_lib.snippets import FILTERS_HTML, LT_GAMES_JS, MATCHES_JS, ROUNDS_JS, ST_TABS_JS, VIDEO_JS
from site_lib.stats import _finished_by_comp
import json as _json_tc
from site_lib.pick import pick_page as _pick_page
from site_lib.tables import hero_card_data as _hero_card_data
from site_lib.tables import _SHOT_CAM
from site_lib import motion as _MOTION
from site_lib.tables import fixture_mini, league_rounds_panel, match_details_html, match_row, match_stats_html, motm_html, scorers_list, standings_table
from site_lib.text import esc, jsonld
from site_lib.urls import article_href, breadcrumb_ld, pick_match_article


# an upcoming match we hold no channel for (the description and the info table)
NO_TV = "لا توجد قناة ناقلة معلنة لدينا حتى الآن"

def matches_page(_plog, _preds, articles, fixtures, forms, fx_by_comp, ge_idx, league_stats_parts,
                 matches, st_by_comp, standings):
    """/matches - the per-day navigator. Markup: site_src/templates/matches.html
    (templated 2026-09-26). The loops below are the ones that used to append
    HTML, in the same order and under the same names - they now fill the
    structures the template renders - so every helper runs in the same
    sequence and the loop variables build() reads afterwards (a, comp, i, img,
    k, m, st) end exactly where they used to. comp_order is the real output."""
    from collections import OrderedDict
    daymap = OrderedDict()
    for m in matches:
        daymap.setdefault(m.get("kickoff") or "", []).append(m)
    sorted_days = sorted(k for k in daymap.keys() if k)
    # distinct competitions across the feed (for the leagues sidebar):
    # every league seen in the day view, plus any league that has a standings
    # table or a rounds panel even if it has no match in the current window
    # (e.g. a league added before its season starts).
    comp_order = []
    for m in matches:
        c = m.get("competition") or ""
        if c and c not in comp_order:
            comp_order.append(c)
    for s in standings:
        c = s.get("competition") or ""
        if c and s.get("table") and c not in comp_order:
            comp_order.append(c)
    for f in fixtures:
        c = f.get("competition") or ""
        if c and c not in comp_order:
            comp_order.append(c)
    comp_order.sort(key=lambda c: (COMP_ORDER.index(c) if c in COMP_ORDER
                                   else len(COMP_ORDER), c))
    pieces = []          # every dynamic piece, for pred_pop's "any prediction button?"
    # 2026-10-12 (user: «اعمل نفس الحاجة لصفحة المباريات»): the title is the
    # query («مواعيد ونتائج مباريات اليوم») and the description opens with
    # today's count, the headline fixture and the latest score.
    _mdesc = matches_desc(matches, REF_TODAY, TEAM_PAGES, comp_order)
    page_head = head(f"مواعيد ونتائج مباريات اليوم بتوقيت القاهرة | {SITE_NAME}",
                     _mdesc, SITE_BASE + "/", active="matches")
    # CollectionPage (SEO review 2026-11-12: /matches carried no schema)
    page_head += jsonld({"@context": "https://schema.org", "@type": "CollectionPage",
                         "name": "مواعيد ونتائج مباريات اليوم بتوقيت القاهرة",
                         "description": _mdesc, "url": SITE_BASE + "/",
                         "inLanguage": "ar",
                         "isPartOf": {"@type": "WebSite", "@id": SITE_BASE + "/#website",
                                      "name": SITE_NAME, "url": SITE_BASE + "/"}})
    leagues = []
    for c in comp_order:
        leagues.append({"comp": c, "icon": Markup(comp_icon(c)), "label": comp_label(c)})
    ad = adsense_slot()
    LEAGUE_TABS = [("table", "الترتيب"), ("scorers", "الهدافون"),
                   ("numbers", "الأرقام"), ("trend", "التطور"),
                   ("rounds", "الجولات")]
    # 2026-11-05: a league's view is a FRAGMENT at /matches/l/<slug> that the
    # page fetches on the first click (the 21 views inline were 472 KB of the
    # page); the template gets only the shell. The slug is COMP_SLUG's, like
    # the standings page; a competition without one is named by its index.
    os.makedirs(os.path.join(DIST, "matches", "l"), exist_ok=True)
    views = []
    for c in comp_order:
        st = st_by_comp.get(c)
        panes = league_stats_parts(c)
        if st and st.get("table"):
            panes["table"] = standings_table(
                c, st.get("table"), past=st.get("past"),
                season_label=st.get("season_label"), zeroed=st.get("zeroed"),
                form_map=forms.get(c, {}), embedded=True)
        if c in fx_by_comp:
            _fxs = COMP_SLUG.get(c)
            panes["rounds"] = league_rounds_panel(
                c, fx_by_comp[c], embedded=True, only_current=True,
                more_url=f"/fixtures/{_fxs}.html" if _fxs else None)
        live = [(k, lbl) for k, lbl in LEAGUE_TABS if panes.get(k)]
        if not live:
            continue
        tabs = []
        for i, (k, lbl) in enumerate(live):
            tabs.append((k, lbl))
        view_panes = []
        for i, (k, lbl) in enumerate(live):
            view_panes.append((k, Markup(panes[k])))
            pieces.append(panes[k])
        _vslug = COMP_SLUG.get(c) or f"c{len(views)}"
        write(f"matches/l/{_vslug}.html",
              render("_lview.html", v={"tabs": tabs, "panes": view_panes}))
        views.append({"comp": c, "src": f"/matches/l/{_vslug}"})
    # the days (shared with the home page since 2026-10-26: site_lib/daylist)
    days, _rows = day_sections(matches, ge_idx, comp_hrefs(
        {c for c, st in st_by_comp.items() if (st or {}).get("table")}, set(fx_by_comp)))
    pieces.extend(_rows)
    # every day as a fragment, today +-INLINE_SPAN also inline (2026-11-05)
    write_day_fragments(days)
    near_days, all_days = inline_days(days, REF_TODAY)
    # left rail: per-league fixtures BY DAY for leagues without round data
    comp_fix = {}
    for d in sorted_days:
        for m in daymap[d]:
            comp_fix.setdefault(m.get("competition") or "", {}).setdefault(d, []).append(m)
    rail = []
    for c in comp_order:
        if c not in fx_by_comp and comp_fix.get(c):
            entry = {"comp": c, "icon": Markup(comp_icon(c)), "label": comp_label(c), "days": []}
            for d in sorted(comp_fix[c].keys()):
                fday = {"heading": fmt_day(d), "minis": []}
                for m in comp_fix[c][d]:
                    mini = fixture_mini(m)
                    fday["minis"].append(Markup(mini))
                    pieces.append(mini)
                entry["days"].append(fday)
            rail.append(entry)
    feat, news = None, []
    if articles:
        fa = articles[0]
        feat = {"href": Markup(article_href(fa)), "has_img": bool(fa.get("image_url")),
                "img": thumb_url(fa["image_url"], photo=True) if fa.get("image_url") else "",
                "img_full": fa.get("image_url") or "",      # the big slot: srcset thumb + original (2026-10-18)
                "title": fa.get("title")}
        for a in articles[1:4]:
            img = thumb_url(a.get("image_url"))
            th = (f'<span class="mn-th"><img src="{esc(img)}" alt="" loading="lazy" decoding="async"></span>'
                  if img else '<span class="mn-th noimg">⚽</span>')
            news.append({"href": Markup(article_href(a)), "th": Markup(th),
                         "title": a.get("title"), "date": a.get("pub_date") or ""})
    popup = pred_pop(pieces)
    write("matches.html", render(
        "matches.html", page_head=Markup(page_head), leagues=leagues, ad=Markup(ad),
        views=views, filters=Markup(FILTERS_HTML), today=REF_TODAY, days=near_days,
        all_days=all_days, rail=rail,
        feat=feat, news=news, matches_js=Markup(MATCHES_JS), rounds_js=Markup(ROUNDS_JS),
        popup=Markup(popup), page_foot=Markup(foot())))
    return comp_order


# the days whose matches get their own preview image (og_card.match): the ones
# people share now. Each image costs build time, on a build that runs twice an hour.
OG_DAYS_BACK, OG_DAYS_AHEAD = 7, 7


# the competitions whose readers keep the Mecca clock: its time leads the snippet
MECCA_FIRST = ("Saudi Pro League", "Saudi King Cup", "AFC Champions League Elite")


def match_pages(_bycomp, _cal, _lparams, _match_arts, _plog, _preds, _squad, _tstats, articles,
                fixtures, forms, ge_idx, matches, md_idx, st_by_comp, urls, mstats=None,
                charts=None):
    """/m/<id> - one landing page per match (archive + current window): the
    long-tail queries a single /matches can never rank for («نتيجة مباراة X»،
    «موعد مباراة Y والقناة الناقلة»). Old pages persist through
    matches_archive.json so an indexed URL does not 404 once the match leaves
    the day window; pages get the live layer for free (match_row emits data-lv,
    LIVE_JS ships in foot()).

    Markup: site_src/templates/match.html (templated 2026-09-26). Everything
    else - the titles, the kick-off sentence, the readings, the noindex rule,
    the sitemap choice - is computed here in the same order and under the same
    names as before, so the helpers run in the same sequence and the values
    build() reads afterwards (m_all, and the loop's last _h, _html, _slug, a,
    comp, desc, img, m, st, title, v, when) end exactly where they used to."""
    os.makedirs(os.path.join(DIST, "m"), exist_ok=True)
    # الهدافون · صناعة الأهداف beside the table (2026-11-06): the same lists the
    # standings page shows, rendered once per competition. charts =
    # (sc_by_comp, sc_ok, as_by_comp, as_ok) from build(); absent = table only.
    sc_by_comp, sc_ok, as_by_comp, as_ok = charts or ({}, {}, {}, {})
    _chart_html = {}
    _table_html = {}

    def comp_charts(comp):
        if comp not in _chart_html:
            sc = sc_by_comp.get(comp) if sc_ok.get(comp) else None
            asst = as_by_comp.get(comp) if as_ok.get(comp) else None
            _chart_html[comp] = (scorers_list(sc, "أهداف", comp) if sc else "",
                                 scorers_list(asst, "صناعة", comp) if asst else "")
        return _chart_html[comp]
    # finished matches per competition (season pool + fixtures) - table_after()
    # uses it to prove the official table is describing THIS match and not a
    # later round
    _fin_by_comp = _finished_by_comp(fixtures, _bycomp)
    # h2h and rest days cross competitions (a club plays the league on Saturday
    # and the CAF Champions League on Tuesday), so keep a flat chronological list
    _fin_all = sorted((x for ms in _fin_by_comp.values() for x in ms),
                      key=lambda x: (x.get("kickoff") or "", x.get("koff_time") or ""))
    # each side's line-ups and scorers in its competition, one pass (site_lib/sides.py)
    from site_lib import sides as _SD
    _sides = _SD.build(_fin_all, md_idx)
    m_all = {m["match_id"]: m
             for m in load("matches_archive.json") if m.get("match_id")}
    for m in matches:
        if m.get("match_id"):
            m_all[m["match_id"]] = m      # day-window copy is always fresher
    # the days that get a /day page (site_pages/days.py reads the same feed)
    from site_lib import tvguide as _TVG
    _tv_pages = set(_TVG.channel_days(m_all.values(), _TVG.cairo_today()))
    _day_pages = {str(x.get("kickoff") or "")[:10] for x in matches or [] if x.get("kickoff")}
    # ±7 days, not ±30: see the sitemap note at the match-page append below
    sm_cut = (datetime.date.today() - datetime.timedelta(days=7)).isoformat()
    # the rounds that have a page of their own (site_lib/rounds.py): a match
    # of such a round links it from its breadcrumb
    from site_lib import rounds as _RD
    _round_pages = {(f.get("competition"), n) for f in fixtures or []
                    if f.get("competition") in _RD.ROUND_COMPS for n, _ in _RD.numbered(f)}
    from site_lib import cupstages as _CS
    _stage_pages = {(f.get("competition"), k) for f in fixtures or []
                    for k, _ in _CS.stages(f.get("competition"), f)}
    # ... and 7 days AHEAD too (SEO review 2026-11-18): every fixture of the
    # season was advertised, and two fixtures of one league months away share
    # 74-78% of their text (table, scorers, news) - Google answered with
    # «Crawled - not indexed». A far fixture stays built, linked and indexable;
    # it enters the sitemap when its week comes.
    sm_end = (datetime.date.today() + datetime.timedelta(days=7)).isoformat()
    # the days on which a match page really changes: line-ups, the score, the
    # reading after it
    lm_from = (datetime.date.today() - datetime.timedelta(days=2)).isoformat()
    lm_to = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
    from site_lib import cal as _CAL
    from site_lib.shell import write_text as _write_text
    _cal_to = (datetime.date.fromisoformat(REF_TODAY) + datetime.timedelta(days=_CAL.MATCH_ICS_DAYS)).isoformat()
    import og_card as _OGC
    _og_from = (datetime.date.fromisoformat(REF_TODAY) - datetime.timedelta(days=OG_DAYS_BACK)).isoformat()
    _og_to = (datetime.date.fromisoformat(REF_TODAY) + datetime.timedelta(days=OG_DAYS_AHEAD)).isoformat()
    n_og = 0
    n_mp = 0
    n_mp_idx = 0
    n_mp_sm = 0
    from urllib.parse import quote as _quote
    from site_lib.today_strip import today_strip as _ts
    _today_strip = _ts(matches)          # the same strip on every match page: built once
    # ONE MATCH, TWO NUMBERS (SEO review 2026-12-03): the feed re-issued the
    # ids of eight matches of August / September 2026, so the archive holds
    # each twice and the site built two indexable pages with one title
    # (/m/4804584 and /m/4822351: سيراميكا كليوباترا × القناة, 23 August).
    # Both pages stay - either may be linked or indexed - but the second
    # points its canonical at the first and stays out of the sitemap. The
    # first = the one a fixtures round or an article names, else the lower id.
    _twins = {}
    for _mid, _m in m_all.items():
        _twins.setdefault((_m.get("competition"), _m.get("home"), _m.get("away"), _m.get("kickoff")), []).append(_mid)
    _named = {str(x) for x in _match_arts}
    canon_of = {}
    for _ids in _twins.values():
        if len(_ids) > 1:
            _first = sorted(_ids, key=lambda i: (0 if str(i) in _named else 1, str(i)))[0]
            for _i in _ids:
                if _i != _first:
                    canon_of[_i] = _first
    for mid, m in sorted(m_all.items(), key=lambda kv: kv[1].get("kickoff") or ""):
        if not (m.get("home") and m.get("away") and m.get("kickoff")):
            continue
        # qualified names for the page text: Saudi «الأهلي» -> «الأهلي السعودي»
        h_ar = ar_team_in(m.get("home"), m.get("competition"))
        a_ar = ar_team_in(m.get("away"), m.get("competition"))
        comp = comp_label(m.get("competition") or "")
        st = (m.get("status") or "").upper()
        day_txt = fmt_day(m["kickoff"])
        hs, as_ = m.get("home_score"), m.get("away_score")
        when = day_txt + (f" الساعة {m['koff_time']} بتوقيت القاهرة"
                          if m.get("koff_time") else "")
        # a Saudi or Asian match: the snippet opens with the Mecca clock, Cairo
        # second (2026-12-30 - Saudi Arabia is the second country by
        # impressions with the lowest click rate, and all 21 such upcoming
        # pages gave Cairo time only)
        _sa_t = mecca_time(m.get("kickoff"), m.get("koff_time")) if m.get("competition") in MECCA_FIRST else ""
        if _sa_t and _sa_t != m.get("koff_time"):
            when = day_txt + f" الساعة {_sa_t} بتوقيت مكة المكرمة ({m['koff_time']} بتوقيت القاهرة)"
        elif _sa_t:
            when = day_txt + f" الساعة {_sa_t} بتوقيت مكة المكرمة والقاهرة"
        # a cup tie decided on penalties (2026-11-10): the title and the
        # description name the shoot-out - «0-0» alone reads as a draw
        _hp, _ap = m.get("home_pens"), m.get("away_pens")
        _pens = (f" ({_hp}-{_ap} بركلات الترجيح)" if st == "FINISHED" and _hp is not None and _ap is not None else "")
        _pen_win = (f" وتأهل {h_ar if _hp > _ap else a_ar} بركلات الترجيح {max(_hp, _ap)}-{min(_hp, _ap)}"
                    if _pens else "")
        # a highlight video from the rights holder (highlights.py) - the title
        # then answers «أهداف مباراة X وY» / «ملخص مباراة X وY», what readers
        # type the day after (user, 2026-11-04: «Yes, change it»)
        _hl = highlight_links().get(str(m.get("match_id")))
        # the scorers BY NAME in the snippet (SEO review 2026-12-03): the names
        # and minutes the page holds, instead of «مسجلو الأهداف ... هنا.»
        _who = scorers_line(match_goals(ge_idx, m)) if st == "FINISHED" else ""
        if st == "FINISHED" and hs is not None and _hl:
            # a goalless match has a summary, not goals (2026-12-30: «أهداف
            # وملخص مباراة إيفرتون ومانشستر سيتي 0-0», and a description that
            # promised its scorers)
            _gl = not (int(hs or 0) + int(as_ or 0))
            _vid = "ملخص" if _gl else "أهداف وملخص"
            title = f"{_vid} مباراة {h_ar} و{a_ar} {hs}-{as_}{_pens} — {comp} | {SITE_NAME}"
            _chn = f" من {_hl[1]}" if _hl[1] else ""
            desc = (f"شاهد {_vid} مباراة {h_ar} و{a_ar} {hs}-{as_} بالفيديو{_chn}. "
                    + (_who if _who else f"انتهت المباراة في {comp} يوم {day_txt}"
                       + (" بلا أهداف. ترتيب البطولة هنا." if _gl else ". مسجلو الأهداف وترتيب البطولة هنا.")))
        elif st == "FINISHED" and hs is not None:
            title = f"نتيجة مباراة {h_ar} و{a_ar} {hs}-{as_}{_pens} — {comp} | {SITE_NAME}"
            desc = (f"انتهت مباراة {h_ar} و{a_ar} بنتيجة {hs}-{as_}{_pen_win} يوم {day_txt} في {comp}. "
                    + (_who if _who else "مسجلو الأهداف وترتيب البطولة هنا."))
        elif st == "LIVE":
            title = f"مباراة {h_ar} و{a_ar} مباشر الآن — {comp} | {SITE_NAME}"
            desc = (f"تابع الآن مباشرة مباراة {h_ar} و{a_ar} في {comp} — "
                    "النتيجة لحظة بلحظة ومسجلو الأهداف.")
        elif st == "POSTPONED":
            title = f"تأجيل مباراة {h_ar} و{a_ar} — {comp} | {SITE_NAME}"
            desc = f"تأجلت مباراة {h_ar} و{a_ar} في {comp} التي كانت مقررة يوم {day_txt}."
        else:
            # «اليوم» on the match's own day (2026-12-30): the day's searches
            # say it - «القناة الناقلة لمباراة المنصورة اليوم» - and the page is
            # rebuilt every 15 minutes, so the word is never a day old
            _tod = " اليوم" if m["kickoff"][:10] == REF_TODAY else ""
            title = (f"موعد مباراة {h_ar} و{a_ar}{_tod} والقنوات الناقلة — "
                     f"{comp} | {SITE_NAME}")
            # the channel in the snippet (SEO review 2026-11-13: 0 of 220
            # upcoming pages named it there, though the page shows it)
            _ch = m.get("channel") or match_tv(m)
            desc = (f"موعد مباراة {h_ar} و{a_ar} في {comp}: {when}."
                    + (f" القناة الناقلة: {_ch}." if _ch else f" {NO_TV}.")
                    + " النتيجة المباشرة ومسجلو الأهداف هنا.")
        # the match's own article (layer 3, 2026-09-16) is picked here, before
        # the head: its picture (the matchup card, drawn now if the writer's
        # run left none) is the page's og:image. Without it the 95px crest
        # fell through to the site banner on every Facebook link preview
        # (2026-10-18, the Brentford x Liverpool report).
        # a title Google cuts loses its end: over 65 characters the competition
        # goes (the clubs and the score are the query), the brand goes in head()
        _brand = f" | {SITE_NAME}"
        if title.endswith(f" — {comp}{_brand}") and len(title) - len(_brand) > 65:
            title = title[:-len(f" — {comp}{_brand}")] + _brand
        # the H1 and the last crumb: the title without the competition AND
        # without the brand («… | الجون» stayed in the H1 of every match whose
        # long title lost its competition above - SEO review 2026-12-12)
        _h1 = title.split(" — ")[0].removesuffix(_brand)
        _art = pick_match_article(_match_arts.get(str(mid)) or [], st)
        img = ensure_match_image(m, _art, st) if _art else None
        # a FINISHED match whose only piece is its preview kept the pre-match
        # card as the link image: kick-off time and «×» under a «ملخص المباراة»
        # post read as a match still to come (2026-12-12, الاتحاد × الأهلي).
        # The result image below (og_card.match) takes its place.
        if img and st == "FINISHED" and "/matchup-" in img and img.endswith("-preview.jpg"):
            img = None
        # THE MATCH'S OWN PREVIEW IMAGE (og_card.match, 2026-12-03): the 95px
        # crest below is too small for a link preview, so every match link
        # without an article showed the site's banner. Drawn for the matches
        # people share now - the days around today (_og_from.._og_to); an older
        # or later page keeps what it had. The state is in the file name, so
        # the preview is fetched again when the score replaces the time.
        if not img and _og_from <= m["kickoff"] <= _og_to and st in ("UPCOMING", "FINISHED", "LIVE", "POSTPONED"):
            _fin = st == "FINISHED" and hs is not None and as_ is not None
            _pn = (_hp, _ap) if _fin and _hp is not None and _ap is not None else None
            _state = ((f"{hs}-{as_}" + (f"-p{_hp}-{_ap}" if _pn else "")) if _fin
                      else "off" if st == "POSTPONED"
                      else "pre-" + str(m.get("koff_time") or "").replace(":", "") + "-" + m["kickoff"][5:].replace("-", ""))
            _ogn = _OGC.match_name(mid, _state)
            if _OGC.match(h_ar, a_ar, comp, day_txt, m.get("home_badge"), m.get("away_badge"),
                          os.path.join(DIST, "og", "m", _ogn),
                          score=(hs, as_) if _fin else None,
                          time=m.get("koff_time") if st in ("UPCOMING", "LIVE") else None,
                          pens=_pn, note="مؤجلة" if st == "POSTPONED" else ""):
                img = f"{SITE_BASE}/og/m/{_ogn}"
                n_og += 1
        if not img and m.get("home_badge"):
            _lc = local_crest(m["home_badge"])
            img = _lc if _lc.startswith("http") else SITE_BASE + _lc
        murl = f"/m/{mid}.html"
        _goals = match_goals(ge_idx, m)
        # og:type=article when the page carries its story (SEO audit 2026-11-06)
        # a twin's canonical (and og:url) is the first page of the pair
        _canon = f"/m/{canon_of[mid]}.html" if mid in canon_of else murl
        page_head = head(title, desc, SITE_BASE + _canon, image=img, active="matches",
                         og_type="article" if _art else "website")
        # the day too (site review 2026-11-20): an upcoming match showed
        # «22:00» with no day - the date sat two cards lower
        # on the match page itself «الأهداف» goes down to the player when the
        # video plays here (2026-12-10), else to YouTube
        hero_row = match_row(m, show_time=True, show_comp=True, goals=_goals,
                             highlight=(("#mp-video", _hl[1]) if _hl and len(_hl) > 2 and _hl[2] else _hl),
                             show_assist=True, show_date=True)
        # the two sides open their team card (2026-12-03): the squad, the
        # stadium, the next and the last match - tables.hero_card_data
        _hero_tc = [_json_tc.dumps(d, ensure_ascii=False, separators=(",", ":")) for d in _hero_card_data(m)]
        # THE VIDEO PLAYS HERE (SEO review 2026-11-20: 122 «أهداف وملخص» pages
        # sent the reader to YouTube - the intent is "watch"). A thumbnail
        # until it is tapped (no player weight before that), and only for a
        # video its rights holder lets other sites play (media.highlight_video);
        # the rest keep the «الأهداف» link in the row above. VideoObject data
        # only with the video's REAL upload date - never the day we found it.
        _video = ""
        _hv = highlight_video(m.get("match_id")) if (st == "FINISHED" and hs is not None) else None
        if _hv:
            from site_lib.widgets import video_facade
            _vt = f"أهداف وملخص مباراة {h_ar} و{a_ar} {hs}-{as_}"
            _video = (f'<section class="minfo mp-video" id="mp-video"><h2>{esc(_vt)} بالفيديو</h2>'
                      + video_facade({"video_id": _hv["vid"], "title": _vt})
                      + f'<p class="hintline">الفيديو من قناة {esc(_hv.get("channel") or "")} الرسمية على يوتيوب.</p></section>')
            if _hv.get("published"):
                _video += jsonld({"@context": "https://schema.org", "@type": "VideoObject", "name": _vt,
                                  "description": f"{_vt} في {comp} - من قناة {_hv.get('channel') or ''} الرسمية.",
                                  "thumbnailUrl": [f"https://i.ytimg.com/vi/{_hv['vid']}/hqdefault.jpg"],
                                  "uploadDate": _hv["published"],
                                  "embedUrl": f"https://www.youtube.com/embed/{_hv['vid']}",
                                  "contentUrl": f"https://www.youtube.com/watch?v={_hv['vid']}"})
        kickoff_info = st not in ("FINISHED", "POSTPONED")
        _tw = _rd = ""
        if kickoff_info:
            _tw = f"يوم {day_txt}"
            if m.get("koff_time"):
                _sa = ""
                try:
                    from zoneinfo import ZoneInfo
                    _dt = datetime.datetime.fromisoformat(
                        f"{m['kickoff']}T{m['koff_time']}:00"
                    ).replace(tzinfo=ZoneInfo("Africa/Cairo"))
                    _sa = _dt.astimezone(ZoneInfo("Asia/Riyadh")).strftime("%H:%M")
                except Exception:
                    pass
                if _sa == m["koff_time"]:
                    _tw += (f" في تمام الساعة {m['koff_time']} بتوقيت القاهرة "
                            "ومكة المكرمة")
                elif _sa:
                    _tw += (f" في تمام الساعة {m['koff_time']} بتوقيت القاهرة "
                            f"({_sa} بتوقيت مكة المكرمة)")
                else:
                    _tw += f" في تمام الساعة {m['koff_time']} بتوقيت القاهرة"
            _rd = (f"الجولة {m['round']} من " if m.get("round")
                   else f"{m['stage']} من " if m.get("stage") else "")   # a cup's stage (2026-11-03)
        # the story sits above the computed reading, which is what backs it
        # with numbers (_art picked above, with its image settled)
        article_block = (match_article_block(_art, m.get("competition") or "",
                                             page_title=_h1, status=st)
                         if _art else "")
        # «قراءة قبل المباراة» (layer 1): how the two clubs arrive. No longer
        # SHOWN (user, 2026-10-31 - match.html); still computed because its
        # weight keeps the upcoming page indexed (user: keep them indexed, new
        # pre-match information is coming) and its FAQ still renders.
        _pre_weight = 0
        pre_read = ""
        if st == "UPCOMING":
            _pre, _pre_faq, _pre_weight = pre_match_read(
                m, h_ar, a_ar, comp,
                st_by_comp.get(m.get("competition")),
                forms.get(m.get("competition")) or {},
                _fin_by_comp.get(m.get("competition")) or [], _fin_all,
                _preds.get(str(mid)))
            if _pre:
                pre_read = _pre
        # «أرقام قبل المباراة» (2026-11-26): the runs of the two sides and
        # their last meetings - the «new pre-match information» the reading
        # above made room for. Computed (site_lib/prefacts.py).
        # «أرقام بعد المباراة» the same day: what the result changed.
        _pf = (_PF.section_html(m) if st == "UPCOMING"
               else _PF.after_section_html(m) if st == "FINISHED" else "")
        if _pf:
            _pre_weight += len(_PF.for_match(m).get("lines") or [])
        # «آخر المواجهات» as rows (2026-12-03): the pair's last meetings before
        # this match, each linked to its page; the pair's /h2h page under them
        _h2p = _H2H.pair_of_match(m.get("home"), m.get("away"), m.get("competition"))
        _meet = _PF.meet_block_html(m, m_all, (f'/h2h/{_h2p["slug"]}.html', _H2H.link_label(_h2p)) if _h2p else None)
        _det = match_details_for(md_idx, m)
        # «قراءة المباراة» - the summary goes ABOVE the evidence
        _faq_html = _pre_faq if st == "UPCOMING" and _pre_weight else ""
        post_read = ""
        if st == "FINISHED" and _det and hs is not None and as_ is not None:
            _read, _faq_html = post_match_read(
                m, _det[0], _det[1], h_ar, a_ar, hs, as_, comp,
                st_by_comp.get(m.get("competition")),
                forms.get(m.get("competition")) or {},
                _fin_by_comp.get(m.get("competition")) or [])
            if _read:
                post_read = _read
        details = ""
        if _det:
            details = match_details_html(_det[0], _det[1], h_ar, a_ar)
        else:
            # announced XI before kick-off: the pitch, then who is missing
            _pre = prematch_for(md_idx, m)
            if _pre:
                details = match_details_html(_pre[0], _pre[1], h_ar, a_ar)
        # «تغييرات التشكيل الأساسي» (site_lib/sides.py, 2026-12-03): who came
        # in and who went out against the side's match before in this
        # competition - under the line-ups, for an announced XI and a played one
        _lu = _det or (prematch_for(md_idx, m) if st == "UPCOMING" else None)
        if _lu and details:
            details += _SD.xi_diff_html(_sides, m, _lu[0], _lu[1], fmt_day)
        if st == "FINISHED":
            # «أرقام المباراة»: xG + shots (match_stats.py), above the lineups
            # then «N أرقام من المباراة» (site_lib/five.py, 2026-12-03): the same
            # numbers and the match's own events as lines, with their image
            from site_lib import five as _FV
            # and above them the goals and cards on a line of minutes
            # (site_lib/ribbon.py, 2026-12-03)
            from site_lib import ribbon as _RB
            details = (_RB.ribbon_html(m, _det[0] if _det else None, _det[1] if _det else False, h_ar, a_ar)
                       + match_stats_html((mstats or {}).get(str(mid)), h_ar, a_ar)
                       + _FV.five_html(m, (mstats or {}).get(str(mid)), _det[0] if _det else None,
                                       _det[1] if _det else False, h_ar, a_ar,
                                       _PF._shot_attrs(m, "أرقام من المباراة", True), _PF.SHOT_BTN)
                       + details)
        # «هدافو الفريقين» before the match (sides.scorers_html): only when
        # both sides' goals add up in every match of theirs we hold
        side_scorers = (_SD.scorers_html(_sides, m, comp, (st_by_comp.get(m.get("competition")) or {}).get("table"))
                        if st == "UPCOMING" else "")
        absence = absence_block(_squad, m.get("competition"), m, h_ar, a_ar)
        # the feed's own list of the players out of a coming match (item 65,
        # 2026-12-03) - above the block computed from the announced eleven
        from site_lib import missing as _MS
        absence = _MS.missing_html(m, h_ar, a_ar) + absence
        # jump chips (site review 2026-11-19): on a finished page the report
        # is ~4700px tall and stands before the timeline and the line-ups.
        # The order stays as approved; one row of #anchor links under the score.
        # 2026-12-03: every page gets the row (the meetings, the table and
        # today's matches are sections too), and it stays under the header -
        # built further down, once the table is known (page_chips)
        # «توقع الجون»: model probabilities for an upcoming match; for a
        # finished one, what the model said before kick-off vs the result
        _pb = pred_block(m, _preds.get(str(mid)) if st == "UPCOMING" else None,
                         _plog.get(str(mid)), _tstats.get(m.get("competition"), {}),
                         params=_lparams.get(m.get("competition")), cal=_cal)
        info = [("البطولة", comp)]
        if m.get("round"):
            info.append(("الجولة", str(m["round"])))
        elif m.get("stage"):
            info.append(("الدور", m["stage"]))     # كأس مصر (2026-11-03)
        # the date opens its day's page when the day has one (2026-12-30: a
        # /day page was linked from its two neighbours only)
        info.append(("التاريخ", Markup(f'<a href="/day/{m["kickoff"][:10]}.html">{esc(day_txt)}</a>')
                     if m["kickoff"][:10] in _day_pages else day_txt))
        if m.get("koff_time"):
            info.append(("موعد الانطلاق", f"{m['koff_time']} بتوقيت القاهرة"))
        if m.get("channel"):
            _cl = _TVG.channel_link(str(m["channel"]), _tv_pages)
            info.append(("القناة الناقلة", Markup(_cl) if _cl else str(m["channel"])))
        elif st != "FINISHED" and match_tv(m):
            # growth plan 2026-10-08: «موعد المباراة والقنوات الناقلة» is the
            # title's promise; the verified per-competition map keeps it when
            # the feed names no channel (every European league, in practice)
            _cl = _TVG.channel_link(match_tv(m), _tv_pages)
            info.append(("القنوات الناقلة", Markup(_cl) if _cl else match_tv(m)))
        elif st not in ("FINISHED", "POSTPONED", "LIVE"):
            # the title says «والقنوات الناقلة»: a page that holds no channel
            # says so in words instead of saying nothing (2026-12-25 - the
            # second division: «القناة الناقلة لمباراة المنصورة اليوم» at
            # position 2.9 with no click, the answer was nowhere on the page)
            info.append(("القنوات الناقلة", NO_TV))
        # the match's own ground, as the feed's page of the game names it
        # (site_lib/venue.py, 2026-12-03)
        from site_lib import venue as _VN
        _ven = _VN.for_match(m)
        if _ven:
            info.append(("الملعب", _ven["n"]))
        state_txt = {"FINISHED": "انتهت", "LIVE": "جارية الآن",
                     "UPCOMING": "لم تبدأ بعد", "POSTPONED": "مؤجلة"}.get(st)
        if state_txt:
            info.append(("الحالة", state_txt))
        info_rows = []
        for k, v in info:
            # the live layer overwrites the state text while the match can still
            # move (UPCOMING -> LIVE -> FINISHED); a finished page stays static
            info_rows.append((k, v if isinstance(v, Markup) else str(v), k == "الحالة" and st in ("UPCOMING", "LIVE")))
        _clubs = [tp for tp in TEAM_PAGES if _team_match(tp, m)]
        # a follow button for EACH club with a page, the home side first (user,
        # 2027-01-01: النصر - الهلال offered الهلال alone, the first in
        # TEAM_PAGES). `short` is the name the row above writes; with two
        # buttons it replaces «تابع …» so both fit a phone's row.
        _fol = sorted(_clubs, key=lambda tp: not _team_match(tp, dict(m, away="")))[:2]
        stc = st_by_comp.get(m.get("competition"))
        table = table_heading = ""
        if stc and stc.get("table"):
            _slug = COMP_SLUG.get(m.get("competition"))
            # the league's name alone (user, 2026-11-07: «خليها الدورى الانجليزى»):
            # the section holds الترتيب · الهدافون · صناعة الأهداف since the tabs
            _h = (f'<a href="/standings/{_slug}.html">{esc(comp)} ←</a>'
                  if _slug else esc(comp))
            table_heading = _h
            # the same table for every match of a competition: built once.
            # «لعب / ف / ت / خ» open the team's matches here too (2026-11-07);
            # the match rows come from /standings/<slug> on the first tap
            _ck = m.get("competition")
            if _ck not in _table_html:
                _table_html[_ck] = standings_table(
                    _ck, stc["table"], past=stc.get("past"),
                    season_label=stc.get("season_label"), zeroed=stc.get("zeroed"),
                    form_map=forms.get(_ck, {}), embedded=True,
                    games=((_bycomp or {}).get(_ck) or []) if _slug else None,
                    store_src=f"/standings/{_slug}" if _slug else None)
            table = _table_html[_ck]
        _sc_h, _as_h = comp_charts(m.get("competition")) if table else ("", "")
        # the two sides' own stories first (site review 2026-11-19: الأهلي ×
        # بيراميدز opened its news with a story about Barcelona); the general
        # list only when neither side has a club page or a story
        news, news_title = [], "آخر الأخبار"

        def _news_row(a):
            # the /news row, picture + title (site review 2026-11-20: the
            # match page listed its stories as bare bullets)
            from site_lib.shell import thumb_url as _thumb
            _ni = _thumb(a.get("image_url"))
            return {"href": Markup(article_href(a)), "title": a["title"],
                    "th": Markup(f'<span class="al-th"><img src="{esc(_ni)}" alt="" loading="lazy" decoding="async"></span>'
                                 if _ni else '<span class="al-th noimg">⚽</span>')}
        _tps = [tp for tp in TEAM_PAGES if _team_match(tp, m)]
        if articles and _tps:
            from site_lib.names import _team_news
            for a in articles:
                if any(_team_news(tp, a) for tp in _tps):
                    news.append(_news_row(a))
                    if len(news) == 4:
                        break
            if news:
                news_title = "أخبار " + " و".join(tp["name"] for tp in _tps[:2])
        if articles and not news:
            for a in articles[:4]:
                news.append(_news_row(a))
        # the two sides in the table: their rows marked, and - before the match
        # is over - a two-line card with where each stands and its last five
        form_card = ""
        if table and stc and stc.get("table") and not stc.get("zeroed"):
            from site_lib.tables import form_dots
            _fm = forms.get(m.get("competition"), {}) or {}
            _rows = {r.get("team"): r for r in stc["table"]}
            _two = [(_rows.get(m.get(k)), m.get(k)) for k in ("home", "away")]
            for _r, _nm in _two:
                if _r:
                    _b = f'<bdi>{esc(ar_team(_nm))}</bdi>'
                    table = table.replace(_b, f'<bdi class="lt-me">{esc(ar_team(_nm))}</bdi>', 1)
            if st != "FINISHED" and all(r for r, _ in _two):
                def _fline(r, nm):
                    _c = (f'<img src="{esc(local_crest(r["crest"]))}" alt="" width="26" height="26" loading="lazy">'
                          if r.get("crest") else "")
                    _p = int(r.get("pts") or 0)
                    return ('<div class="fc-r">' + _c + f'<b><bdi>{esc(ar_team(nm))}</bdi></b>'
                            f'<span class="fc-p">المركز {esc(str(r.get("pos")))} · {_p} {"نقاط" if 3 <= _p <= 10 else "نقطة"}</span>'
                            f'<span class="fc-f">{form_dots(_fm.get(nm, []))}</span></div>')
                form_card = ('<section class="minfo form-card"><h2>الفريقان قبل المباراة</h2>'
                             + "".join(_fline(r, nm) for r, nm in _two)
                             + '<p class="fc-k">آخر 5 مباريات لكل فريق: أخضر فوز، رمادي تعادل، أحمر خسارة. الأحدث على اليسار.</p></section>')
        # the competition crumb links its hub (SEO audit 2026-11-06: it pointed
        # at the page itself on ~1,190 indexed match pages - the standings and
        # fixtures pages had no link from them); the last crumb is the page
        _cslug = COMP_SLUG.get(m.get("competition"))
        comp_href = ""
        if _cslug:
            from site_lib.competitions import GROUP_PAGES as _GP
            comp_href = (f"/standings/{_cslug}.html"
                         if ((stc and stc.get("table")) or m.get("competition") in _GP)
                         else f"/fixtures/{_cslug}.html")
        # the match's ROUND, when the round has its own page (2026-11-27: the
        # round pages were linked from the league's fixtures page only)
        round_href = round_label = ""
        if (m.get("competition"), m.get("round")) in _round_pages:
            round_href, round_label = _RD.round_url(m["competition"], m["round"]), f"الجولة {m['round']}"
        elif (m.get("competition"), _CS._key(m.get("stage"))) in _stage_pages:
            round_label = _CS._key(m["stage"])
            round_href = _CS.stage_url(m["competition"], round_label)
        crumbs_ld = breadcrumb_ld([("الرئيسية", SITE_BASE + "/")]
                                  + ([(comp, SITE_BASE + comp_href)] if comp_href else [])
                                  + ([(round_label, SITE_BASE + round_href)] if round_href else [])
                                  + [(_h1, SITE_BASE + murl)])
        # «أضف للتقويم» (site_lib/cal.py, 2026-12-03): a coming match with a
        # kick-off time, in the reader's own calendar with this page's link.
        # The one-match file is written for the coming days only.
        cal_menu = ""
        if _CAL.MATCH_BUTTON and st == "UPCOMING" and m.get("koff_time") and REF_TODAY <= m["kickoff"] <= _cal_to:
            _ch = str(m.get("channel") or match_tv(m) or "")
            _ics = _CAL.calendar(_CAL.title(m), [_CAL.event(m, _ch)])
            if _ics:
                _write_text(f"m/{mid}.ics", _ics)
                cal_menu = _CAL.menu_html("أضف للتقويم", _CAL.google_event(m, _ch), f"/m/{mid}.ics")
        _today_up = st == "FINISHED" and bool(details)
        article_block, details, jump = page_chips(article_block, details, (
            ("mp-today", "مباريات اليوم") if _today_strip and _today_up else None,
            ("mp-meet", "المواجهات") if _meet else None,
            ("mp-scorers", "الهدافون") if side_scorers else None,
            ("mp-table", "الترتيب") if table else None,
            ("mp-today", "مباريات اليوم") if _today_strip and not _today_up else None))
        _html = render(
            "match.html", page_head=Markup(page_head), comp=comp, comp_href=Markup(comp_href),
            round_href=Markup(round_href), round_label=round_label,
            h_ar=h_ar, a_ar=a_ar,
            h1=_h1,
            hero_row=Markup(hero_row), hero_tc=_hero_tc,
            hero_tint=_MOTION.hero_tint(ar_team(m.get("home")), ar_team(m.get("away")), m.get("competition")), kickoff_info=kickoff_info,
            shot_label="صورة النتيجة" if st == "FINISHED" else "صورة المباراة",
            shot_cam=Markup(_SHOT_CAM),
            pick_door=Markup(_pick_page(m.get("competition") or "", [m])) if st == "UPCOMING" else "", round_txt=Markup(_rd),
            when_txt=Markup(_tw), channel=str(m["channel"]) if m.get("channel") else "",
            comp_tv=match_tv(m),
            jump=Markup(jump), cal_menu=Markup(cal_menu), side_scorers=Markup(side_scorers),
            article_block=Markup(article_block), pre_read=Markup(pre_read),
            post_read=Markup(post_read), details=Markup(details), absence=Markup(absence),
            prediction=Markup(_pb or ""), info=info_rows, show_info=st != "FINISHED",
            # the top-rated starter under the score (2026-11-06), finished only
            motm=Markup(motm_html(_det[0], _det[1], h_ar, a_ar, m.get("home_badge"), m.get("away_badge"))
                        if st == "FINISHED" and _det else ""),
            clubs=[{"slug": Markup(tp["slug"]), "name": tp["name"]} for tp in _clubs],
            # the pair's head-to-head page, from every match between the two
            # ... named under the meetings' rows when the page shows them
            h2h=({"href": Markup(f'/h2h/{_h2p["slug"]}.html'), "label": _H2H.link_label(_h2p)}
                 if _h2p and not _meet else None),
            meet=Markup(_meet),
            has_table=bool(stc and stc.get("table")), table_heading=Markup(table_heading),
            table=Markup(table), faq=Markup(_faq_html or ""), news=news, news_title=news_title,
            # follow + share + today's matches (site review 2026-11-20: the page
            # behind every match post was a dead end)
            video=Markup(_video), video_js=Markup(VIDEO_JS if _video else ""),
            follows=[{"slug": Markup(tp["slug"]), "name": tp["name"],
                      "short": (h_ar if _team_match(tp, dict(m, away="")) else a_ar) if len(_fol) > 1 else ""}
                     for tp in _fol],
            # «من يفوز؟»: the readers' vote, before kick-off (item 57, 2026-12-03)
            vote=Markup(_VT.vote_html(m, mid, h_ar, a_ar)),
            # the club's own notifications line (item 64, 2026-12-03)
            push_cta=Markup(push_cta({"slug": _fol[0]["slug"], "name": _fol[0]["name"],
                                      "live": not _fol[0].get("page_only")}, chip=True,
                                     other=_fol[1] if len(_fol) > 1 else None) if _fol else ""),
            share_href=Markup("https://wa.me/?text=" + _quote(f"{title.split(' — ')[0]} {SITE_BASE}/m/{mid}")),
            share_url=Markup(f"{SITE_BASE}/m/{mid}"), today_strip=Markup(_today_strip),
            today_up=_today_up,
            form_card=Markup(form_card), prefacts=Markup(_pf),
            label=comp, has_sc=bool(_sc_h), scorers=Markup(_sc_h),
            has_asst=bool(_as_h), assists=Markup(_as_h), tabs_js=Markup(ST_TABS_JS),
            games_js=Markup(LT_GAMES_JS if 'class="lt-n"' in table else ""),
            # SportsEvent is back (2026-12-03) - only with the match's real ground
            # AND the ground's line on the page (show_info), never for a duplicate
            crumbs_ld=Markup(crumbs_ld + (_VN.event_ld(m, _ven, h_ar, a_ar, comp, desc, SITE_BASE + murl[:-5],
                                                       image=img,
                                                       comp_url=(SITE_BASE + comp_href[:-5]) if comp_href else None)
                                          if st != "FINISHED" and mid not in canon_of else "")),
            page_foot=Markup(foot()))
        # lastmod must be TRUE or absent (SEO review 2026-11-18: 317 match
        # pages said «today» every day, and Google drops a lastmod it catches
        # lying - the articles' real dates lose their weight with it).
        # Within two days of kick-off the page really changes -> today. An old
        # finished match settled on its kick-off day. A fixture further away
        # changes only in its shared blocks: the date of its article if it
        # carries one, otherwise no lastmod at all.
        if lm_from <= m["kickoff"] <= lm_to:
            _LASTMOD[murl] = REF_TODAY
        elif m["kickoff"] < lm_from:
            _LASTMOD[murl] = m["kickoff"]
        else:
            _am = (_art or {}).get("updated_ts") or (_art or {}).get("pub_ts") or (_art or {}).get("pub_date")
            if _am:
                _LASTMOD[murl] = _am
            else:
                _LASTMOD.pop(murl, None)
        # AdSense "low value content" rejection (2026-09-04): a match page with
        # no real content yet stays reachable but is NOINDEXed and out of the
        # sitemap; it becomes indexable once the content arrives. Since
        # 2026-09-14 a fixture whose pre-match reading found at least four
        # substantive facts counts as content (a guide, not a stub). Since
        # 2026-10-22 (the 4th rejection named "thin content" and the sitemap
        # carried 386 match pages) a score or a lineup sheet alone no longer
        # counts: a finished match is content only with its reading (story,
        # ratings or the table after), i.e. what no scoreboard site repeats.
        # ONE answer from the day before to the day after (SEO review
        # 2026-11-26): the weight was counted for an UPCOMING match only, so
        # a page Google had indexed turned noindex at kick-off and stayed so
        # until its reading arrived - the hours «نتيجة مباراة X وY» is
        # searched. A match in play, or one that ended in the last day and
        # still waits for its reading, is weighed the way it was before
        # kick-off (weighed only: nothing of that reading is shown).
        _day_ago = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        if (st == "LIVE" or (st == "FINISHED" and not post_read)) and str(m.get("kickoff") or "")[:10] >= _day_ago:
            try:
                _pre_weight = pre_match_read(
                    m, h_ar, a_ar, comp, st_by_comp.get(m.get("competition")),
                    forms.get(m.get("competition")) or {},
                    _fin_by_comp.get(m.get("competition")) or [], _fin_all,
                    _preds.get(str(mid)))[2]
            except Exception:       # a reading that cannot be built is no reason to lose the page
                _pre_weight = 0
        # a fixture whose day has passed and the feed still calls «لم تبدأ»
        # (11 such pages sat in the sitemap, one from August): a page that
        # says a played match has not started is not content
        _stale = st == "UPCOMING" and str(m.get("kickoff") or "")[:10] < _day_ago
        # ... and a page that PLAYS the match's video is content of its own
        # (2026-12-10, user: the video pages in the sitemaps, so they get indexed)
        _rich = ((bool(_art) or (st == "FINISHED" and bool(post_read)) or _pre_weight >= 4) and not (_stale and not _art)) or bool(_hv)
        if not _rich:
            _html = noindex(_html)
        write(f"m/{mid}.html", _html)
        n_mp += 1
        if _rich:
            n_mp_idx += 1
            # WHAT WE ADVERTISE vs what we publish (2026-09-20): every rich match
            # page stays indexable and linked; the sitemap carries only the last
            # 7 days + everything to come, any curated-club match, and any page
            # carrying an original article (that URL replaced an article URL).
            # a LEAGUE page's club (2026-11-20) does not keep its matches in
            # the sitemap for the season: that would put every Egyptian and
            # Saudi league match there - the thin pages the cap is for
            if mid in canon_of:
                pass                      # a twin: its first page speaks for it
            elif sm_cut <= m["kickoff"] <= sm_end or _art or _hv or any(not tp.get("league_page") for tp in _clubs):
                urls.append(murl)
                n_mp_sm += 1
                if _hv:
                    from site_lib.media import VIDEO_PAGES
                    VIDEO_PAGES.append({"loc": murl, "vid": _hv["vid"], "title": _vt,
                                        "desc": f"{_vt} في {comp} - من قناة {_hv.get('channel') or ''} الرسمية على يوتيوب.",
                                        "published": _hv.get("published") or ""})
    print(f"  + match pages: {n_mp} ({n_mp_idx} indexable, {n_mp_sm} in the sitemap, {n_og} with their own preview image)")
    return m_all
