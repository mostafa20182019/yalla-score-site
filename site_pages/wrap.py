# -*- coding: utf-8 -*-
"""«حصاد <year>» - /wrap/<year> and /wrap/<year>/<slug> (2026-12-20, user:
«ابدأ بحصاد 2026 لفريقك»).

One function, called once by build(). The numbers are site_lib/yearwrap.py's,
from data/year_wrap.json (year_wrap.py); every sentence here is computed from
them - one fact per sentence, past tense, never generated. The «صورة» button
draws the page's own numbers as one image (snippets/shot_js.html drawWrap)."""
import json
import os

from site_lib import yearwrap as YW
from site_lib.cards import club_crest
from site_lib.clubs import TEAM_PAGES
from site_lib.config import DIST, SITE_BASE, SITE_NAME
from site_lib.render import Markup, render
from site_lib.shell import _LASTMOD, foot, head, write
from site_lib.text import esc
from site_lib.urls import breadcrumb_ld
from urllib.parse import quote as _quote

def wrap_pages(standings, matches, fixtures, urls):
    """Write the year's index and one page a club. Returns how many clubs."""
    year, clubs, goals = YW.load()
    if not year:
        return 0
    os.makedirs(os.path.join(DIST, "wrap", str(year)), exist_ok=True)
    tiles = []
    for tp in TEAM_PAGES:
        slug, name = tp["slug"], tp["name"]
        rec = clubs.get(slug)
        w = YW.compute(rec.get("games"), rec.get("id"), goals) if rec else None
        if not w:
            continue
        t = w["tot"]
        crest = club_crest(tp, standings, matches, fixtures)
        url = f"/wrap/{year}/{slug}"
        title = f"حصاد {name} في {year}: {YW.wins_ar(t['w'])} في {YW.games_ar(t['p'])} و{YW.goals_ar(t['gf'])}"
        desc = (f"أرقام {name} في عام {year} في كل البطولات: {t['w']} فوز و{t['d']} تعادل و{t['l']} خسارة، "
                f"{t['gf']} هدفًا له و{t['ga']} عليه، أكبر فوز وأطول سلسلة وكل مبارياته.")
        fx = YW.facts(name, year, w, over=YW.year_over(year))
        shot = json.dumps(YW.card(name, year, w, over=YW.year_over(year)), ensure_ascii=False, separators=(",", ":"))
        share = f"حصاد {name} في {year}: {t['w']} فوز في {t['p']} مباراة و{t['gf']} هدفًا."
        # the link preview: the year's four numbers on our own card (og_card.wrap,
        # 2026-12-26) - the page shared the site banner. The address carries the
        # numbers: Facebook and WhatsApp keep a picture by its address.
        import og_card
        _og = og_card.wrap(name, year, t["p"], t["w"], t["d"], t["l"], t["gf"], t["ga"],
                           club_crest(tp, standings, matches, fixtures, raw=True),
                           os.path.join(DIST, "og", "wrap", str(year), f"{slug}.jpg"))
        _img = (f"{SITE_BASE}/og/wrap/{year}/{slug}.jpg?v={t['p']}-{t['w']}-{t['d']}-{t['l']}-{t['gf']}-{t['ga']}"
                if _og else None)
        write(f"wrap/{year}/{slug}.html", render(
            "wrap.html", page_head=Markup(head(f"{title} | {SITE_NAME}", desc, SITE_BASE + url, image=_img)),
            crumbs_ld=Markup(breadcrumb_ld([("الرئيسية", SITE_BASE + "/"), (f"حصاد {year}", f"{SITE_BASE}/wrap/{year}"),
                                            (name, SITE_BASE + url)])),
            name=name, year=year, slug=Markup(slug), until=("" if YW.year_over(year) else YW.day_ar(w["last"])),
            crest=Markup(f'<img class="club-crest" src="{esc(crest)}" alt="{esc(name)}" width="64" height="64" loading="eager">'
                         if crest else ""),
            t=t, clean=w["clean"], facts=fx, comps=w["comps"], rows=YW.match_rows(name, w),
            scorers=[{"n": p, "g": n} for p, n in w["scorers"]],
            shot=shot, share_txt=share,
            share_href=Markup("https://wa.me/?text=" + _quote(f"{share} {SITE_BASE}{url}")),
            share_url=Markup(SITE_BASE + url),
            page_foot=Markup(foot())))
        urls.append(url)
        if len(str(w.get("last") or "")) >= 10:
            _LASTMOD[url] = str(w["last"])[:10]      # the club's last match of the year
        tiles.append({"name": name, "href": Markup(url), "crest": Markup(esc(crest)) if crest else "",
                      "line": f"{t['w']} فوز · {t['d']} تعادل · {t['l']} خسارة", "p": t["p"], "gf": t["gf"]})
    if not tiles:
        return 0
    url = f"/wrap/{year}"
    title = f"حصاد {year}: عام فريقك بالأرقام في صورة واحدة"
    desc = (f"اختر فريقك وشاهد حصاده في {year}: المباريات والانتصارات والأهداف وأكبر فوز وأطول سلسلة، "
            "في كل البطولات، مع صورة جاهزة للمشاركة.")
    import og_card
    _og = og_card.title(title, os.path.join(DIST, "og", "wrap", f"{year}.jpg"), kicker="اختر فريقك")
    _img = f"{SITE_BASE}/og/wrap/{year}.jpg?v={og_card.text_version(title)}" if _og else None
    write(f"wrap/{year}.html", render(
        "wrap_index.html", page_head=Markup(head(f"{title} | {SITE_NAME}", desc, SITE_BASE + url, image=_img)),
        crumbs_ld=Markup(breadcrumb_ld([("الرئيسية", SITE_BASE + "/"), (f"حصاد {year}", SITE_BASE + url)])),
        year=year, tiles=tiles, page_foot=Markup(foot())))
    urls.append(url)
    print(f"  + year wrap {year}: {len(tiles)} club(s)")
    return len(tiles)
