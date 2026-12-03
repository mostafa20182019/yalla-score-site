# -*- coding: utf-8 -*-
"""/abroad - «المحترفون المصريون في الخارج» (2026-12-03, item 35 of the
rival-sites review: yallakora and filgoal keep a section for them; ours is the
owner's own list, abroad_players.json, the one «محترفونا هذا الأسبوع» reads).

One card a player: his club, the club's last result and next match (each
linked to its match page), and the goals he scored for the club in the
matches the site holds. COMPUTED, and never wider than the data:
  * a goal is his only by his EXACT name in his OWN club's matches, scored
    for the club's side (story_social.abroad_week's rule);
  * the page says how many of the club's matches the count comes from - it
    never says how many HE played (the list does not know);
  * a player whose club has no match in our data gets a line that says so.
"""
import datetime

from site_lib import abroad as AB
from site_lib.config import SITE_BASE, SITE_NAME
from site_lib.render import Markup, render
from site_lib.shell import _LASTMOD, foot, head, noindex, write
from site_lib.text import jsonld
from site_lib.urls import breadcrumb_ld

URL = "/abroad.html"
MIN_PLAYERS = 5          # fewer players with a club in our data: the page is not indexed


def abroad_page(m_all, urls, today=None):
    """Write /abroad.html; returns how many players have a club in our data."""
    import story_events as SE
    import story_social as SS
    players = SS.load_abroad()
    if not players:
        return 0
    d = SE.load_data()
    rows = AB.player_rows(players, SE.results_pool(d.get("matches"), d.get("archive")),
                       SE.upcoming_pool(d.get("matches"), d.get("fixtures")), (m_all or {}).keys(), SE._side_names)
    known = sum(1 for r in rows if r["played"] or r["next"])
    today = today or datetime.date.today().isoformat()
    scorers = sorted((r for r in rows if r["goals"]), key=lambda r: -r["goals"])
    title = "المحترفون المصريون في الخارج: نتائج فرقهم ومواعيد مبارياتهم"
    desc = (f"{len(rows)} لاعبًا مصريًا في أندية خارج مصر: آخر نتيجة لفريق كل لاعب، موعد مباراته القادمة وأهدافه هذا الموسم"
            + (f"، يتقدمهم {scorers[0]['name']} بـ{AB._goals(scorers[0]['goals']).replace('هدفًا واحدًا', 'هدف واحد')}." if scorers else "."))
    ld = jsonld({"@context": "https://schema.org", "@type": "ItemList", "name": title,
                 "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": r["name"]} for i, r in enumerate(rows)]})
    html = render("abroad.html",
                  page_head=Markup(head(f"{title} | {SITE_NAME}", desc, SITE_BASE + URL, active="matches")),
                  crumbs_ld=Markup(breadcrumb_ld([("الرئيسية", SITE_BASE + "/"), ("المحترفون في الخارج", SITE_BASE + URL)])),
                  rows=rows, n=len(rows), list_ld=Markup(ld), page_foot=Markup(foot()))
    if known >= MIN_PLAYERS:
        urls.append(URL)
        _LASTMOD[URL] = today
    else:
        html = noindex(html)
    write("abroad.html", html)
    print(f"  + /abroad: {len(rows)} player(s), {known} with a club in the data, {sum(r['goals'] for r in rows)} goal(s)")
    return known
