# -*- coding: utf-8 -*-
"""/season/<slug>-<years>.html - last season's table and numbers, computed
from its results (site_lib/pastseason.py)."""
import os

from site_lib import pastseason as PS
from site_lib.config import DIST, SITE_BASE, SITE_NAME
from site_lib.dates import fmt_day
from site_lib.matchdata import score_pill
from site_lib.names import comp_label
from site_lib.render import Markup, render
from site_lib.shell import _LASTMOD, foot, head, write
from site_lib.stats import _cnt
from site_lib.urls import breadcrumb_ld


def past_season_pages(seasons, urls):
    """Write a page for every season PS.set_ready kept; returns how many."""
    os.makedirs(os.path.join(DIST, "season"), exist_ok=True)
    for s in seasons or []:
        comp, names, label = s["competition"], s["names"], comp_label(s["competition"])
        rows, level = PS.table(s["matches"], comp)
        nb = PS.numbers(s["matches"])
        for r in rows:
            r["name"] = names[r["team"]]
        top = rows[0]
        game = lambda m: {"home": names[m["home"]], "away": names[m["away"]],  # noqa: E731
                          "score": Markup(score_pill(m["home_score"], m["away_score"], "sc-in")),
                          "date": fmt_day(m["date"]) if m.get("date") else ""}
        h1 = f"ترتيب {label} {s['years']}: الجدول النهائي من نتائج الموسم"
        g_txt = _cnt(nb["goals"], "هدف واحد", "هدفان", "أهداف", "هدفًا")
        desc = (f"جدول {label} موسم {s['years']} محسوبًا من نتائج {nb['n']} مباراة: تصدّره {top['name']} بـ{top['pts']} نقطة. "
                f"سُجّل {g_txt} بمعدل {nb['avg']} في المباراة.")
        html = render("pastseason.html",
                      page_head=Markup(head(f"ترتيب {label} {s['years']} النهائي | {SITE_NAME}", desc, SITE_BASE + s["url"],
                                            active="leagues")),
                      crumbs_ld=Markup(breadcrumb_ld([("الرئيسية", SITE_BASE + "/"), ("البطولات", SITE_BASE + "/leagues.html"),
                                                      (f"{label} {s['years']}", SITE_BASE + s["url"])])),
                      h1=h1, label=label, years=s["years"], slug=s["slug"], rows=rows, nb=nb, top=top, g_txt=g_txt,
                      level=[[names[t] for t in grp] for grp in level],
                      h2h_first=comp in PS.H2H_FIRST,
                      # more than three matches level on a line: the line is dropped, never cut inside the tie
                      biggest=[game(m) for m in nb["biggest"]] if len(nb["biggest"]) <= 3 else [],
                      most=[game(m) for m in nb["most"]] if len(nb["most"]) <= 3 else [],
                      has_table=os.path.exists(os.path.join(DIST, "standings", f"{s['slug']}.html")),
                      page_foot=Markup(foot()))
        urls.append(s["url"])
        _LASTMOD[s["url"]] = max(m.get("date") or "" for m in s["matches"])[:10]
        write(s["url"].lstrip("/"), html)
    print(f"  + last-season pages: {len(seasons or [])} ({', '.join(s['slug'] for s in seasons or [])})")
    return len(seasons or [])
