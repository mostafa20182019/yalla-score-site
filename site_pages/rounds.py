# -*- coding: utf-8 -*-
"""/fixtures/<slug>/round-N - a league round as its own page (2026-11-27).

One function, called once by build(); what a round's page says lives in
site_lib/rounds.py. The rows are the site's own match rows, freshened from
the day's pool, each linked to its match page."""
import os

from site_lib import rounds as RD
from site_lib import roundteam as _RT
from site_lib.competitions import COMP_SLUG, COMP_TV
from site_lib.config import DIST, REF_TODAY, SITE_BASE, SITE_NAME
from site_lib.names import comp_label
from site_lib.render import Markup, render
from site_lib.shell import _LASTMOD, foot, head, noindex, write
from site_lib.tables import match_row, standings_table
from site_lib.text import esc, jsonld
from site_lib.urls import breadcrumb_ld, match_url


def round_pages(fx_by_comp, st_by_comp, forms, m_all, urls, md_idx=None, bycomp=None):
    """One page per numbered round of every league in RD.ROUND_COMPS - the
    feed's rounds plus the played rounds the feed no longer lists, rebuilt
    from the season's results (`bycomp`, RD.with_archive). In the sitemap:
    every played round (its last match day as lastmod) and, of the rounds to
    come, the window's. Returns how many pages were written."""
    n_pages = 0
    pool = m_all or {}
    # The results archive writes a match id as TEXT ("4804786"), the match
    # pages' pool keys it as a NUMBER - so a round rebuilt from the archive
    # linked none of its matches (2026-12-31: 91 of 196 played rounds, under a
    # title that says «كل المباريات والأهداف»). Both forms are asked.
    paged = {str(k) for k in pool}

    def _has_page(m):
        return m.get("match_id") is not None and str(m["match_id"]) in paged
    for comp in RD.ROUND_COMPS:
        fx = RD.with_archive((fx_by_comp or {}).get(comp), (bycomp or {}).get(comp))
        slug = COMP_SLUG.get(comp)
        rounds = RD.numbered(fx)
        if not slug or not rounds:
            continue
        os.makedirs(os.path.join(DIST, "fixtures", slug), exist_ok=True)
        label = comp_label(comp)
        win = RD.window(fx)
        in_sm = []
        nums = [n for n, _ in rounds]
        table = (st_by_comp.get(comp) or {}).get("table") if st_by_comp else None
        # the scorers of a played match, from the season's results (the feed's
        # round rows carry none): the «الأهداف» the title promises
        scored = RD.scored()
        for n, raw in rounds:
            ms = sorted((pool.get(m.get("match_id"), m) for m in raw),
                        key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or ""))
            latest = RD.is_latest(fx, n)
            st = RD.state(ms)
            ttl = RD.title(comp, n, ms, latest and bool(table))
            url = RD.round_url(comp, n)
            rows = [match_row(m, show_time=True, show_comp=False, show_date=True, card_link=False,
                              goals=(m.get("goals") or scored.get(str(m.get("match_id"))))
                              if (m.get("status") or "").upper() == "FINISHED" else None,
                              link=match_url(m) if _has_page(m) else None) for m in ms]
            qa = RD.faq(comp, n, ms)
            faq_html = ""
            if qa:
                faq_html = (f'<section class="minfo faq"><h2>أسئلة شائعة عن الجولة {n} من {esc(label)}</h2>'
                            + "".join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in qa)
                            + '</section>'
                            + jsonld({"@context": "https://schema.org", "@type": "FAQPage",
                                      "mainEntity": [{"@type": "Question", "name": q,
                                                      "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}))
            # the table is «after this round» only while no later round has begun
            table_html, table_h = "", ""
            if table and latest and st != "coming":
                table_h = f"ترتيب {label} بعد الجولة {n}" if st == "done" else f"ترتيب {label} الآن"
                table_html = standings_table(comp, table, form_map=(forms or {}).get(comp, {}), embedded=True)
            links = []
            if n - 1 in nums:
                links.append(f'<a href="{RD.round_url(comp, n - 1)}">→ الجولة {n - 1}</a>')
            if n + 1 in nums:
                links.append(f'<a href="{RD.round_url(comp, n + 1)}">الجولة {n + 1} ←</a>')
            links.append(f'<a href="/fixtures/{slug}.html">جدول مباريات {esc(label)} كاملًا ←</a>')
            if table:
                links.append(f'<a href="/standings/{slug}.html">ترتيب {esc(label)} ←</a>')
            if st != "done":
                links.append('<a href="/tv.html">القنوات الناقلة لمباريات اليوم ←</a>')
            html = render(
                "round.html",
                page_head=Markup(head(f"{ttl} | {SITE_NAME}", RD.description(comp, n, ms), SITE_BASE + url, active="leagues")),
                crumbs_ld=Markup(breadcrumb_ld([("الرئيسية", SITE_BASE + "/"), ("البطولات", SITE_BASE + "/leagues.html"),
                                                (f"جدول {label}", SITE_BASE + f"/fixtures/{slug}.html"),
                                                (f"الجولة {n}", SITE_BASE + url)])),
                label=label, slug=slug, step=f"الجولة {n}", title=ttl, intro=RD.intro(comp, n, ms),
                rows_h=(f"مباريات الجولة {n} من {label}" if st == "coming" else f"نتائج ومباريات الجولة {n} من {label}"),
                rows=[Markup(r) for r in rows],
                tv=(COMP_TV.get(comp) or "") if st != "done" else "",
                before=RD.before_lines(comp, ms, table, pool) if st != "done" else [],
                before_h=f"قبل الجولة {n}: المراكز وآخر لقاء",
                table_h=table_h, table=Markup(table_html), faq=Markup(faq_html),
                team=Markup(_RT.html(ms, md_idx, comp, n, label) if st == "done" else ""),
                links=[Markup(x) for x in links], page_foot=Markup(foot()))
            idx = RD.indexable(fx, n, ms)
            if not idx:
                html = noindex(html)        # a round weeks away: built and linked, not advertised
            write(f"fixtures/{slug}/round-{n}.html", html)
            # never a noindexed page in the sitemap. A finished round stays
            # listed after it leaves the window (2026-12-30: 130 indexable
            # round pages, 32 in the sitemap), dated by its last match
            if idx and (n in win or st == "done"):
                urls.append(url)
                _LASTMOD[url] = REF_TODAY if n in win else (RD.last_day(ms) or REF_TODAY)
                in_sm.append(n)
            n_pages += 1
        print(f"  + round pages, {label}: {len(rounds)} ({len(in_sm)} in the sitemap: {in_sm})")
    return n_pages
