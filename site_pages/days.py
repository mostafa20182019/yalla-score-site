# -*- coding: utf-8 -*-
"""/day/<date>.html - a page for every day, today included (site_lib/daypages.py)."""
from site_lib import daypages as DP
from site_lib.config import REF_TODAY, SITE_BASE, SITE_NAME, load
from site_lib.dates import fmt_day
from site_lib.competitions import match_tv
from site_lib.daylist import comp_hrefs, day_sections
from site_lib.names import ar_team, comp_label
from site_lib.text import jsonld
from site_lib.render import Markup, render
from site_lib.shell import _LASTMOD, foot, head, noindex, write
from site_lib.urls import breadcrumb_ld


OG_DAYS = 7        # days either side of today whose page gets its own preview image


def day_pages(matches, ge_idx, st_by_comp, fx_by_comp, urls, today=None):
    """Write the pages; returns how many."""
    import story_events as SE
    today = today or REF_TODAY
    by_day = DP.pool(matches, load("matches_archive.json"), today, SE._finished, with_today=True)
    hrefs = comp_hrefs({c for c, st in (st_by_comp or {}).items() if (st or {}).get("table")}, set(fx_by_comp or {}))
    keys = sorted(by_day)
    days, _ = day_sections([m for k in keys for m in by_day[k]], ge_idx, hrefs)
    days = [d for d in days if d["comps"]]
    order = [d["day"] for d in days]
    n_idx = 0
    import os
    from site_lib.config import DIST
    os.makedirs(os.path.join(DIST, "day"), exist_ok=True)
    for i, d in enumerate(days):
        day = d["day"]
        for c in d["comps"]:              # «توقّع وشارك» lives on the home page (its script is there)
            c["pick"] = False
        n = sum(len(c["rows"]) for c in d["comps"])
        labels = [c["label"] for c in d["comps"] if c.get("label")]
        # the channels and the questions of a day that has not passed (2026-12-25)
        tv, qa = [], []
        if day >= today:
            _ms = sorted(by_day[day], key=lambda m: (m.get("koff_time") or "99", str(m.get("match_id"))))
            tv = DP.tv_rows(_ms, comp_label, match_tv)
            _f = next((m for m in _ms if m.get("koff_time")), None)
            first = (ar_team(_f["home"]), ar_team(_f["away"]), comp_label(_f.get("competition") or ""),
                     _f["koff_time"]) if _f else None
            qa = DP.faq(fmt_day(day), n, labels, first, tv, is_today=day == today)
        h1, title, desc = DP.texts(day, fmt_day(day), today, n, labels, tv=bool(tv))
        url = f"/day/{day}.html"
        # the neighbours: the day before and the day after that HAVE a page
        prev_d = order[i - 1] if i else None
        next_d = order[i + 1] if i + 1 < len(order) else None
        nav = []
        if prev_d:
            nav.append((f"/day/{prev_d}.html", fmt_day(prev_d), "prev"))
        if next_d:
            nav.append((f"/day/{next_d}.html", fmt_day(next_d), "next"))
        # the link preview: the day's first three matches on our own card
        # (og_card.day, 2026-12-31, design item 16) - for the days people
        # share, the same window the match pages use. The file is named by
        # the date. Any other day keeps the banner.
        _og_img = None
        try:
            import datetime as _dt
            _near = abs((_dt.date.fromisoformat(day) - _dt.date.fromisoformat(str(today)[:10])).days) <= OG_DAYS
        except ValueError:
            _near = False
        if _near:
            import og_card
            _dc = og_card.day(by_day[day], day, os.path.join(DIST, "og", "day"), today=today)
            if _dc:
                _og_img = f"{SITE_BASE}/og/day/{_dc[0]}?v={_dc[1]}"
        html = render("day.html",
                      page_head=Markup(head(f"{title} | {SITE_NAME}", desc, SITE_BASE + url, active="matches",
                                            image=_og_img)),
                      crumbs_ld=Markup(breadcrumb_ld([("الرئيسية", SITE_BASE + "/"), (h1, SITE_BASE + url)])),
                      tv=tv, qa=qa, day_txt=fmt_day(day),
                      faq_ld=Markup(jsonld({"@context": "https://schema.org", "@type": "FAQPage",
                                            "mainEntity": [{"@type": "Question", "name": q,
                                                            "acceptedAnswer": {"@type": "Answer", "text": a}}
                                                           for q, a in qa]}) if qa else ""),
                      week=[(f"/day/{x}.html", " ".join(fmt_day(x).split()[:3])) for x in DP.week_strip(order, i)],
                      h1=h1, d=d, nav=nav, past=day < today, summary=f"{DP.n_matches(n)} في {DP.n_comps(len(labels))}",
                      page_foot=Markup(foot()))
        if DP.indexed(day, today, n):
            urls.append(url)
            _LASTMOD[url] = day if day < today else today
            n_idx += 1
        else:
            html = noindex(html)
        write(f"day/{day}.html", html)
    print(f"  + /day: {len(days)} day page(s), {n_idx} indexed ({order[0] if order else '-'} .. {order[-1] if order else '-'})")
    return len(days)
