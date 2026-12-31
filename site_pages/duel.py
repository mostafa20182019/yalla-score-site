# -*- coding: utf-8 -*-
"""/challenge - «تحدّى صاحبك» (user, 2026-12-20). site_lib/duel.py says what
the challenge is; this writes the page (one shell, filled in the browser by
snippets/duel_js.html) and the day files /challenge/<day>.json. Not indexed:
the page changes every day and holds nothing a search asks for."""
import json
import os

from site_lib import duel as DU
from site_lib.config import DIST, REF_TODAY, SITE_BASE, SITE_NAME, _src
from site_lib.dates import fmt_day
from site_lib.render import Markup, render
from site_lib.shell import foot, head, noindex, write

URL = "/challenge.html"


def duel_page(matches, today=None):
    """Write /challenge.html and the day files; returns how many matches
    today's file offers."""
    today = str(today or REF_TODAY)[:10]
    os.makedirs(os.path.join(DIST, "challenge"), exist_ok=True)
    offered = 0
    for day in DU.days(today):
        doc = DU.day_doc(matches, day, fmt_day(day))
        if day == today:
            offered = sum(1 for r in doc["m"] if r.get("top"))
        with open(os.path.join(DIST, "challenge", f"{day}.json"), "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    ds = DU.days(today)
    title = "تحدّى صاحبك: توقّع مباريات اليوم وشوف مين يكسب"
    desc = "توقّع مباريات اليوم وابعت الرابط لصاحبك. صاحبك يتوقع على نفس الرابط، وبعد الصافرة تعرفان من توقّع أكثر."
    # the link preview: a link sent to a friend IS this page's whole
    # distribution. It arrived as the site banner, then as the headline on
    # three lines (og_card.title, 2026-12-26); since 2026-12-31 it is the
    # challenge's own card - the name on one line and the three calls
    # (og_card.challenge, design item 20). A new file name: Facebook and
    # WhatsApp keep a picture by its address.
    import og_card
    _og = og_card.challenge(os.path.join(DIST, "og", "challenge-1x2.jpg"))
    _img = f"{SITE_BASE}/og/challenge-1x2.jpg?v={og_card.text_version('1x2', title)}" if _og else None
    html = render("duel.html", page_head=Markup(head(f"{title} | {SITE_NAME}", desc, SITE_BASE + URL, image=_img, active="")),
                  days=Markup(",".join(ds[DU.BACK:])), min_open=DU.MIN_OPEN, share_url=Markup(SITE_BASE + "/challenge"),
                  duel_js=Markup(_src("snippets/duel_js.html")), page_foot=Markup(foot()))
    write("challenge.html", noindex(html))
    print(f"  + /challenge: {offered} match(es) offered today, {len(ds)} day file(s)")
    return offered
