# -*- coding: utf-8 -*-
"""Writes the cup stage pages (site_lib/cupstages.py says what they hold).
Called once by build(), right after the league rounds; same template."""
import os

from site_lib import cupstages as CS
from site_lib import rounds as RD
from site_lib.competitions import COMP_SLUG, COMP_TV
from site_lib.config import DIST, REF_TODAY, SITE_BASE, SITE_NAME
from site_lib.names import comp_label
from site_lib.render import Markup, render
from site_lib.shell import _LASTMOD, foot, head, noindex, write
from site_lib.tables import match_row
from site_lib.text import esc, jsonld
from site_lib.urls import breadcrumb_ld, match_url


def cup_stage_pages(fx_by_comp, m_all, urls, bycomp=None):
    pool, n_pages = m_all or {}, 0
    by_id = {str(k): m for k, m in pool.items()}
    scored = RD.scored()
    for comp in CS.CUP_COMPS:
        fx = (fx_by_comp or {}).get(comp)
        sts = CS.stages(comp, fx, (bycomp or {}).get(comp))
        if not sts:
            continue
        slug, label = COMP_SLUG[comp], comp_label(comp)
        os.makedirs(os.path.join(DIST, "fixtures", slug), exist_ok=True)
        keys = [k for k, _ in sts]
        for i, (key, raw) in enumerate(sts):
            ms = sorted((by_id.get(str(m.get("match_id")), m) for m in raw),
                        key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or ""))
            st, nm, url = RD.state(ms), CS.stage_name(comp, key), CS.stage_url(comp, key)
            ttl = CS.title(comp, key, ms)
            rows = [match_row(m, show_time=True, show_comp=False, show_date=True, card_link=False,
                              goals=(m.get("goals") or scored.get(str(m.get("match_id"))))
                              if (m.get("status") or "").upper() == "FINISHED" else None,
                              link=match_url(m) if str(m.get("match_id")) in by_id else None) for m in ms]
            qa = CS.faq(comp, key, ms)
            faq_html = (f'<section class="minfo faq"><h2>أسئلة شائعة عن {esc(nm)}</h2>'
                        + "".join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in qa)
                        + '</section>'
                        + jsonld({"@context": "https://schema.org", "@type": "FAQPage",
                                  "mainEntity": [{"@type": "Question", "name": q,
                                                  "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]})
                        ) if qa else ""
            who = CS.through_line(comp, ms)
            links = []
            if i:
                links.append(f'<a href="{CS.stage_url(comp, keys[i - 1])}">→ {esc(keys[i - 1])}</a>')
            if i + 1 < len(keys):
                links.append(f'<a href="{CS.stage_url(comp, keys[i + 1])}">{esc(keys[i + 1])} ←</a>')
            links.append(f'<a href="/fixtures/{slug}.html">جدول مباريات {esc(label)} كاملًا ←</a>')
            if st != "done":
                links.append('<a href="/tv.html">القنوات الناقلة لمباريات اليوم ←</a>')
            html = render(
                "round.html",
                page_head=Markup(head(f"{ttl} | {SITE_NAME}", CS.intro(comp, key, ms), SITE_BASE + url, active="leagues")),
                crumbs_ld=Markup(breadcrumb_ld([("الرئيسية", SITE_BASE + "/"), ("البطولات", SITE_BASE + "/leagues.html"),
                                                (f"جدول {label}", SITE_BASE + f"/fixtures/{slug}.html"),
                                                (key, SITE_BASE + url)])),
                label=label, slug=slug, step=key, title=ttl, intro=CS.intro(comp, key, ms),
                rows_h=f"مباريات {nm}" if st == "coming" else f"نتائج ومباريات {nm}",
                rows=[Markup(r) for r in rows], tv=(COMP_TV.get(comp) or "") if st != "done" else "",
                before=RD.before_lines(comp, ms, None, pool) if st != "done" else [],
                before_h=f"قبل {nm}: آخر لقاء",
                table_h="", table="", faq=Markup(faq_html),
                team=Markup(f'<section class="minfo cup-thru"><h2>المتأهلون من {esc(nm)}</h2><p>{esc(who)}.</p></section>'
                            if who else ""),
                links=[Markup(x) for x in links], page_foot=Markup(foot()))
            idx = st != "coming" or CS.near(ms)
            write(f"fixtures/{slug}/{CS.STAGES[key][0]}.html", html if idx else noindex(html))
            if idx:
                urls.append(url)
                _LASTMOD[url] = (RD.last_day(ms) or REF_TODAY) if st == "done" else REF_TODAY
            n_pages += 1
        print(f"  + cup stage pages, {label}: {len(sts)}")
    return n_pages
