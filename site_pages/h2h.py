"""The head-to-head pages (/h2h/<slug>) - «مواجهات الأهلي والزمالك» (2026-11-13).

One function, called once by build(); the data rules live in site_lib/h2h.py.
Every sentence here is computed from the meetings list - one fact per
sentence (the plain-wording rule), never generated. Slugs are indexed URLs."""
import os

from site_lib import h2h as H
from site_lib.clubs import TEAM_PAGES
from site_lib.competitions import COMP_SLUG, match_tv
from site_lib.config import DIST, REF_TODAY, SITE_BASE, SITE_NAME
from site_lib.crests import local_crest
from site_lib.dates import art_reltime, day_month
from site_lib.matchdata import score_pill
from urllib.parse import quote as _quote

from site_lib.names import _team_news, ar_team, ar_team_in, comp_label
from site_lib.render import Markup, render
from site_lib.shell import _LASTMOD, foot, head, thumb_url, write
from site_lib.stats import _cnt
from site_lib.tables import match_row
from site_lib.text import esc, jsonld
from site_lib.urls import article_href, breadcrumb_ld, match_url


def h2h_pages(articles, m_all, urls, fx_by_comp=None, st_by_comp=None, mstats=None):
    """/h2h/<slug> for every pair in site_lib.h2h.PAIRS that has at least
    four meetings on record. Markup: h2h.html. Returns how many were written."""
    os.makedirs(os.path.join(DIST, "h2h"), exist_ok=True)

    def games_n(n, two="مباراتين"):
        return _cnt(n, "مباراة واحدة", two, "مباريات", "مباراة")

    def crest_of(club, league):
        for m in sorted(m_all.values(), key=lambda m: m.get("kickoff") or "", reverse=True):
            if m.get("competition") != league:
                continue
            for side in ("home", "away"):
                if ar_team_in(m.get(side), league) == club and m.get(side + "_badge"):
                    return m[side + "_badge"]          # the feed url; local_crest() at use
        return ""

    written = 0
    # every pair's games first: a page links the OTHER pages of its two clubs,
    # and only the ones that are written (2026-12-13). A friendly is listed
    # apart and not counted; a page that stood on four games WITH its
    # friendlies keeps its address (an indexed URL never disappears).
    ready = {}
    for pair in H.all_pairs():
        history = H.page_history(pair)
        fr = []
        games = H.meetings(pair, history, m_all, friendlies=fr)
        if not games or len(games) + len(fr) < 4:
            print(f"  ! h2h {pair['slug']}: only {len(games)} meeting(s) on record - no page")
            continue
        ready[pair["slug"]] = (history, games, fr)
    for pair in H.all_pairs():
        a, b, slug = pair["a"], pair["b"], pair["slug"]
        if slug not in ready:
            continue
        history, games, friendlies = ready[slug]
        full = H.load_full(pair)       # the hand-checked older games, when the pair has them
        notes = H.notes_for(pair, history)
        n = len(games)
        t = H.tally(games, pair, notes)
        last, oldest = games[0], games[-1]
        nxt = H.next_meeting(pair, m_all, REF_TODAY, fx_by_comp)
        url = f"/h2h/{slug}.html"

        def won(club):
            w = t["wins"][club]
            return f"لم يفز {club} في أي مباراة." if not w else f"فاز {club} في {games_n(w)}."

        draws = ("لم تنتهِ أي مباراة بالتعادل." if not t["draws"]
                 else f"انتهت {games_n(t['draws'], 'مباراتان')} بالتعادل.")
        lead = (f"لعب {a} و{b} {games_n(n)} منذ {H.ar_month_year(oldest['date'])} في كل البطولات. "
                f"{won(a)} {won(b)} {draws}")
        last_txt = (f"{H.score_line(last)} في {H.comp_base(last['comp'])} "
                    f"يوم {H.ar_date(last['date'])}.")

        def goals(club):
            return (f"سجل {club} "
                    + _cnt(t["goals"][club], "هدفًا واحدًا", "هدفين", "أهداف", "هدفًا") + ".")

        goals_txt = [goals(a), goals(b)]
        if t["awarded"]:
            # worded so the number needs no agreement (1, 2 or more read right)
            goals_txt.append(f"مباريات حُسمت بقرار إداري ولا تُحسب أهدافها: {t['awarded']}.")

        # the facts list: each line one fact, each from the list below it
        facts = [f"آخر مباراة: {last_txt}"]
        for club in (a, b):
            g = H.last_win(games, club)
            if g and g is not last:
                # an awarded result says so: «3 - 0» alone reads as a played win
                _nt = (notes.get(g["date"]) or {}).get("note")
                facts.append(f"آخر فوز لفريق {club}: {H.score_line(g)} يوم {H.ar_date(g['date'])}"
                             + (f" ({_nt})." if _nt else "."))
        big = H.biggest_win(games, notes)
        if big:
            facts.append(f"أكبر فوز: {H.score_line(big)} في {H.comp_base(big['comp'])} "
                         f"يوم {H.ar_date(big['date'])}.")
        run_club, run_n = H.unbeaten_run(games, pair)
        if run_n >= 3:
            facts.append(f"{run_club} لم يخسر في آخر {games_n(run_n)} بين الفريقين.")

        rows = []
        for g in games:
            nt = notes.get(g["date"]) or {}
            w = H.winner(g) or nt.get("winner")
            rows.append({"date": H.ar_date(g["date"]), "iso": Markup(g["date"]), "comp": g["comp"],
                         "home": g["home"], "away": g["away"],
                         "home_w": w == g["home"], "away_w": w == g["away"],
                         "pill": Markup(score_pill(g["hg"], g["ag"], "h2h-sc")),
                         "note": nt.get("note") or "",
                         "href": Markup(f"/m/{g['ours']}.html") if g["ours"] else ""})

        comps = [{"name": c, "n": k, "a": wa, "d": d, "b": wb}
                 for c, k, wa, d, wb in H.by_competition(games, pair)]

        next_row = ""
        if nxt:
            next_row = match_row(nxt, show_time=True, show_comp=True, show_date=True,
                                 link=match_url(nxt) if nxt.get("match_id") in m_all else None)
            next_txt = (f"{ar_team_in(nxt.get('home'), nxt.get('competition'))} ضد "
                        f"{ar_team_in(nxt.get('away'), nxt.get('competition'))} "
                        f"يوم {day_month(nxt.get('kickoff'), weekday=True)}"
                        + (f" الساعة {nxt.get('koff_time')} بتوقيت القاهرة" if nxt.get("koff_time") else "")
                        + f" في {comp_label(nxt.get('competition'))}.")
        else:
            next_txt = "لم يُعلن موعد المباراة القادمة بعد. يظهر هنا فور تحديده."

        # where the two stand before they meet (2026-12-31, item 11: the page
        # is opened on match day and held history only) - from the table of
        # the competition they meet in, one sentence a club, or nothing
        places = []
        _stc = (st_by_comp or {}).get(nxt.get("competition")) if nxt else None
        if _stc and _stc.get("table") and not _stc.get("zeroed"):
            from site_lib.reads import _ord_ar, _pts_phrase
            _by = {r.get("team"): r for r in _stc["table"]}
            _two = [(_by.get(nxt.get(k)), ar_team_in(nxt.get(k), nxt.get("competition"))) for k in ("home", "away")]
            if all(r and r.get("pos") is not None and r.get("pts") is not None for r, _n in _two):
                places = [f"{_n} في المركز {_ord_ar(int(r['pos']))} {_pts_phrase(r.get('pts'))} "
                          f"في {comp_label(nxt.get('competition'))}." for r, _n in _two]

        # «آخر مباراة بالأرقام»: the scorers, the match's numbers and its
        # video - only for a game that has our page, from what that page holds
        last_block = None
        if last.get("ours"):
            from site_lib import rounds as _RD
            from site_lib.matchdata import tag_label
            from site_lib.media import highlight_links
            from site_lib.tables import match_stats_html
            _lid = str(last["ours"])
            _sc = {"h": [], "a": []}
            for g in _RD.scored().get(_lid) or []:
                if g.get("side") in _sc and g.get("player"):
                    _mn = str(g.get("minute") or "")
                    _sc[g["side"]].append(g["player"] + (f" {_mn}′" if _mn else "")
                                          + (f" {tag_label(g['tag'])}" if g.get("tag") else ""))
            # the archive's own row says which side is at home - never guessed
            _row = m_all.get(last["ours"]) or m_all.get(int(_lid) if _lid.isdigit() else _lid) or {}
            _same = (not _row) or ar_team_in(_row.get("home"), _row.get("competition")) == last["home"]
            _hs, _as = (_sc["h"], _sc["a"]) if _same else (_sc["a"], _sc["h"])
            _n_goals = int(last["hg"]) + int(last["ag"])
            _lines = []
            # the lists are shown only when they add up to the score
            if _n_goals and len(_hs) == int(last["hg"]) and len(_as) == int(last["ag"]):
                _lines = [f"أهداف {t}: " + "، ".join(x) + "." for t, x in ((last["home"], _hs), (last["away"], _as)) if x]
            _stats = match_stats_html((mstats or {}).get(_lid), last["home"], last["away"]) if _same else ""
            _hl = highlight_links().get(_lid)
            if _lines or _stats or _hl:
                last_block = {"lines": _lines,
                              "stats": Markup(_stats.replace('<section class="minfo mstats"><h2>', '<div class="mstats h2h-st"><h3>', 1)
                                              .replace("</h2>", "</h3>", 1).replace("</section>", "</div>") if _stats else ""),
                              "href": Markup(f"/m/{_lid}.html"),
                              "video": (Markup(f"/m/{_lid}.html#mp-video") if _hl and _hl[2] else ""),
                              "yt": (Markup(esc(_hl[0])) if _hl and not _hl[2] else "")}

        # «آخر 5 مباريات بين X وY» (item 13): the query's own words as a
        # heading, with the five games' tally in one sentence
        five_txt = ""
        if n > 5:
            _t5 = H.tally(games[:5], pair, notes)
            _w5 = lambda c: (f"لم يفز {c}." if not _t5["wins"][c]                      # noqa: E731
                             else f"فاز {c} في {games_n(_t5['wins'][c])}.")
            five_txt = (f"في آخر 5 مباريات: {_w5(a)} {_w5(b)} "
                        + ("لم تنتهِ أي مباراة بالتعادل." if not _t5["draws"]
                           else f"انتهت {games_n(_t5['draws'], 'مباراتان')} بالتعادل."))

        tps = {tp["slug"]: tp for tp in TEAM_PAGES}
        ta, tb = tps.get(pair["a_slug"]), tps.get(pair["b_slug"])
        news = []
        # both clubs curated: their own news matchers; otherwise both names in the title
        _both = ((lambda x: _team_news(ta, x) and _team_news(tb, x)) if ta and tb
                 else (lambda x: a in (x.get("title") or "") and b in (x.get("title") or "")))
        for art in [x for x in articles if _both(x)][:6]:
            _t = art_reltime(art)
            _img = thumb_url(art.get("image_url"))
            news.append({"href": Markup(article_href(art)), "title": art["title"],
                         "th": Markup(f'<span class="al-th"><img src="{esc(_img)}" alt="" loading="lazy" decoding="async"></span>'
                                      if _img else '<span class="al-th noimg">⚽</span>'),
                         "when": Markup(_t) if _t else ""})

        times = lambda k: _cnt(k, "مرة واحدة", "مرتين", "مرات", "مرة")   # noqa: E731
        # GSC 2026-12-10: the page sat at 7-10 for «كم مرة فاز الزمالك على
        # بيراميدز» AND «كم مرة فاز بيراميدز على الزمالك» - one question per
        # side, in the searcher's words; the answer says the window (never
        # an all-time count: the feed starts in 2022)
        _since = f"لعب الفريقان {games_n(n)} منذ {H.ar_month_year(oldest['date'])}."

        def beat(x, y):
            w = t["wins"][x]
            return (f"كم مرة فاز {x} على {y}؟",
                    f"{_since} " + (f"فاز {x} على {y} {times(w)}." if w else f"لم يفز {x} على {y}.")
                    + " " + draws)
        faq = [beat(a, b), beat(b, a),
               (f"ما نتيجة آخر مباراة بين {a} و{b}؟", last_txt),
               (f"متى مباراة {a} و{b} القادمة؟", next_txt)]
        # the draws and the goals as questions of their own (item 13)
        faq.append((f"كم مرة تعادل {a} و{b}؟", f"{_since} {draws}"))
        for x in (a, b):
            faq.append((f"كم هدفًا سجل {x} في مباريات {a} و{b}؟", f"{_since} {goals(x)}"))
        if big:
            faq.append((f"ما أكبر فوز بين {a} و{b} في آخر {games_n(n)}؟",
                        f"{H.score_line(big)} في {H.comp_base(big['comp'])} يوم {H.ar_date(big['date'])}."))
        # «متى آخر مرة فاز النصر على الهلال» (Search Console 2026-12-25): the
        # fact sat under «أبرز الأرقام», the only «متى» question was the next match
        for x, y in ((a, b), (b, a)):
            _lw = H.last_win(games, x)
            if _lw:
                faq.append((f"متى آخر مرة فاز {x} على {y}؟",
                            f"فاز {x} على {y} آخر مرة يوم {H.ar_date(_lw['date'])}: {H.score_line(_lw)} في {H.comp_base(_lw['comp'])}."))
        faq_ld = jsonld({"@context": "https://schema.org", "@type": "FAQPage",
                         "mainEntity": [{"@type": "Question", "name": q,
                                         "acceptedAnswer": {"@type": "Answer", "text": ans}}
                                        for q, ans in faq]})

        # GSC 2026-12-10: 3,900 impressions at position 8.6, searched as
        # «تاريخ مواجهات X وY», «كم مرة فاز» and «آخر مباراة X وY» - the title
        # starts with the query, the description with the last result
        # 2026-12-25 (user: «نفّذ الحالتين»): the numbers in the title; and when
        # the two meet within a week the title and the description open with
        # THAT match - H.seo_title / H.seo_desc
        _d = H.days_to(nxt, REF_TODAY) if nxt else None
        _soon = _d is not None and 0 <= _d <= H.SOON_DAYS
        _tv = (nxt.get("channel") or match_tv(nxt)) if _soon else None
        _is_full = bool(full.get("games"))
        title = H.seo_title(a, b, n, t["wins"][a], t["wins"][b], _is_full, _soon, bool(_tv)) + f" | {SITE_NAME}"
        _next_line = ""
        if _soon:
            _next_line = (f"مباراة {ar_team_in(nxt.get('home'), nxt.get('competition'))} و"
                          f"{ar_team_in(nxt.get('away'), nxt.get('competition'))} "
                          f"يوم {day_month(nxt.get('kickoff'), weekday=True)}"
                          + (f" الساعة {nxt.get('koff_time')} بتوقيت القاهرة" if nxt.get("koff_time") else "")
                          + f" في {comp_label(nxt.get('competition'))}" + (f" على {_tv}." if _tv else "."))
            # the title says «والقناة»: the page's own answer names it too
            if _tv and _tv not in next_txt:
                next_txt = next_txt.rstrip(".") + f" على {_tv}."
                faq[3] = (faq[3][0], next_txt)
                faq_ld = jsonld({"@context": "https://schema.org", "@type": "FAQPage",
                                 "mainEntity": [{"@type": "Question", "name": q,
                                                 "acceptedAnswer": {"@type": "Answer", "text": ans}}
                                                for q, ans in faq]})
        desc = H.seo_desc(a, b, n, t["wins"][a], t["wins"][b], t["draws"], last_txt, lead, _next_line)
        _ua, _ub = crest_of(a, pair["league"]), crest_of(b, pair["league"])
        ca, cb = (local_crest(_ua) if _ua else ""), (local_crest(_ub) if _ub else "")
        # the link preview: the tally on our own card (og_card.py, designer
        # review 2026-11-13) - the page shared the site banner until then
        import og_card
        _og = og_card.h2h(a, b, n, H.ar_month_year(oldest["date"]), t["wins"][a], t["draws"],
                          t["wins"][b], _ua, _ub, os.path.join(DIST, "og", "h2h", f"{slug}.jpg"))
        # the card's address carries the tally: Facebook and WhatsApp keep a
        # picture by its address, so an unversioned card showed old numbers.
        # The same card is shown ON the page (site review 2026-12-13, item
        # 22): a picture only in og:image is not in Google's image search.
        _card = f"/og/h2h/{slug}.jpg?v={t['wins'][a]}-{t['draws']}-{t['wins'][b]}-{n}" if _og else ""
        page_head = head(title, desc, SITE_BASE + url,
                         image=(SITE_BASE + _card) if _og else None)
        crumbs_ld = breadcrumb_ld([("الرئيسية", SITE_BASE + "/"),
                                   (f"مواجهات {a} و{b}", SITE_BASE + url)])

        def crest_img(src, club):
            return Markup(f'<img class="h2h-crest" src="{esc(src)}" alt="{esc(club)}" '
                          'width="56" height="56" loading="eager">' if src else "")

        lslug = COMP_SLUG.get(pair["league"])
        write(f"h2h/{slug}.html", render(
            "h2h.html", page_head=Markup(page_head), crumbs_ld=Markup(crumbs_ld),
            a=a, b=b, a_slug=Markup(pair["a_slug"] or ""), b_slug=Markup(pair["b_slug"] or ""),
            card=Markup(_card), card_alt=(f"بطاقة حصيلة مواجهات {a} و{b} في {games_n(n)}: انتصارات {a} {t['wins'][a]}، "
                                          f"انتصارات {b} {t['wins'][b]}، التعادلات {t['draws']}"),
            crest_a=crest_img(ca, a), crest_b=crest_img(cb, b),
            n_txt=games_n(n), is_full=bool(full.get("games")), since_year=Markup(oldest["date"][:4]),
            since_note=((full.get("since_note") or "").rstrip(".") + ".") if full.get("since_note") else "",
            since=H.ar_month_year(oldest["date"]), lead=lead, last_txt=last_txt,
            wins_a=t["wins"][a], wins_b=t["wins"][b], draws=t["draws"],
            goals_txt=goals_txt, facts=facts, rows=rows, comps=comps,
            next_row=Markup(next_row), next_txt=next_txt, news=news,
            soon_line=_next_line, places=places, last_block=last_block,
            five_txt=five_txt, rows5=rows[:5] if n > 5 else [],
            faq=[{"q": q, "a": ans} for q, ans in faq], faq_ld=Markup(faq_ld),
            league_slug=Markup(lslug or ""), league_ar=comp_label(pair["league"]),
            friendlies=[{"date": H.ar_date(g["date"]), "iso": Markup(g["date"]), "home": g["home"], "away": g["away"],
                         "pill": Markup(score_pill(g["hg"], g["ag"], "h2h-sc"))}
                        for g in sorted(friendlies, key=lambda g: g["date"], reverse=True)],
            others_a=[{"name": o, "href": Markup(f"/h2h/{s}.html")} for o, s in H.others(pair, "a", ready)[:12]],
            others_b=[{"name": o, "href": Markup(f"/h2h/{s}.html")} for o, s in H.others(pair, "b", ready)[:12]],
            share_title=title.split(" | ")[0],
            share_href=Markup("https://wa.me/?text=" + _quote(f"{title.split(' | ')[0]} {SITE_BASE}/h2h/{slug}")),
            share_url=Markup(f"{SITE_BASE}/h2h/{slug}"),
            # a cup has rounds, no table: its /standings link was a 404 (2026-12-12)
            has_table=bool(lslug) and os.path.exists(os.path.join(DIST, "standings", f"{lslug}.html")),
            page_foot=Markup(foot())))
        urls.append(url)
        # <lastmod> (2026-12-30: none of the 425 pages carried one, and 136 sat
        # in «Discovered - not indexed»): the day the page last changed - its
        # newest meeting, or today while the title opens with the coming match
        _LASTMOD[url] = REF_TODAY if _soon else (str(last.get("date") or "")[:10] or REF_TODAY)
        written += 1
    print(f"  + head-to-head pages: {written}")
    return written
