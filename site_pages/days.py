# -*- coding: utf-8 -*-
"""/day/<date>.html - a page for every day but today (site_lib/daypages.py)."""
from site_lib import daypages as DP
from site_lib.config import REF_TODAY, SITE_BASE, SITE_NAME, load
from site_lib.dates import fmt_day
from site_lib.daylist import comp_hrefs, day_sections
from site_lib.render import Markup, render
from site_lib.shell import _LASTMOD, foot, head, noindex, write
from site_lib.urls import breadcrumb_ld


def day_pages(matches, ge_idx, st_by_comp, fx_by_comp, urls, today=None):
    """Write the pages; returns how many."""
    import story_events as SE
    today = today or REF_TODAY
    by_day = DP.pool(matches, load("matches_archive.json"), today, SE._finished)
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
        h1, title, desc = DP.texts(day, fmt_day(day), today, n, labels)
        url = f"/day/{day}.html"
        # the neighbours: the day before and the day after that HAVE a page; today is the home page
        prev_d = order[i - 1] if i else None
        next_d = order[i + 1] if i + 1 < len(order) else None
        nav = []
        if prev_d:
            nav.append(("/" if prev_d < today < day else f"/day/{prev_d}.html",
                        "مباريات اليوم" if prev_d < today < day else fmt_day(prev_d), "prev"))
        if next_d:
            nav.append(("/" if day < today < next_d else f"/day/{next_d}.html",
                        "مباريات اليوم" if day < today < next_d else fmt_day(next_d), "next"))
        html = render("day.html",
                      page_head=Markup(head(f"{title} | {SITE_NAME}", desc, SITE_BASE + url, active="matches")),
                      crumbs_ld=Markup(breadcrumb_ld([("الرئيسية", SITE_BASE + "/"), (h1, SITE_BASE + url)])),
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
