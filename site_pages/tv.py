# -*- coding: utf-8 -*-
"""/tv - «القنوات الناقلة لمباريات اليوم» (user 2026-11-27).

One function, called once by build(); what a row holds and which channel is
printed live in site_lib/tvguide.py. Today's matches and tomorrow's, each
with its kick-off (Cairo and Mecca) and its channel. Never a guessed channel:
a match with none says «لم تُعلن بعد»."""
import datetime

from site_lib import tvguide as TV
from site_lib.config import SITE_BASE, SITE_NAME
from site_lib.dates import day_month
from site_lib.render import Markup, render
from site_lib.shell import _LASTMOD, foot, head, noindex, write
from site_lib.stats import _cnt
from site_lib.text import esc, jsonld
from site_lib.urls import breadcrumb_ld


def tv_page(m_all, urls, today=None):
    """Write /tv.html; returns how many of today's matches carry a named
    channel. In the sitemap only on a day with TV.INDEX_MIN named channels."""
    today = today or TV.cairo_today()
    days = []
    for off, word in ((0, "اليوم"), (1, "غدًا")):
        d = (today + datetime.timedelta(days=off)).isoformat()
        rows = TV.day_rows((m_all or {}).values(), d)
        days.append({"word": word, "date_txt": day_month(d, weekday=True), "rows": rows,
                     "groups": [{"label": lb, "rows": rs} for lb, rs in TV.by_competition(rows)]})
    t_rows = days[0]["rows"]
    n_named = len(TV.named(t_rows))
    date_txt = days[0]["date_txt"]
    _t = next((t for t in (f"القنوات الناقلة لمباريات اليوم {date_txt}: الموعد والقناة لكل مباراة",
                           f"القنوات الناقلة لمباريات اليوم {date_txt}: الموعد والقناة",
                           f"القنوات الناقلة لمباريات اليوم {date_txt}") if len(t) <= 62),
              "القنوات الناقلة لمباريات اليوم")
    m_txt = _cnt(len(t_rows), "مباراة واحدة", "مباراتان", "مباريات", "مباراة")
    if t_rows:
        first = next((r for r in t_rows if r["channel"] and r["cairo"]), None)
        desc = (f"القنوات الناقلة لمباريات اليوم {date_txt}: {m_txt} بمواعيدها بتوقيت القاهرة ومكة المكرمة"
                + (f"، منها {first['home']} و{first['away']} الساعة {first['cairo']} على {first['channel']}." if first else "."))
        intro = (f"{m_txt} اليوم {date_txt}. "
                 + (f"القناة معلنة لـ{_cnt(n_named, 'مباراة واحدة', 'مباراتين', 'مباريات', 'مباراة')} منها."
                    if n_named else "لم تُعلن قناة أي مباراة منها بعد."))
    else:
        desc = f"القنوات الناقلة لمباريات اليوم {date_txt} ومباريات الغد بمواعيدها بتوقيت القاهرة ومكة المكرمة."
        intro = f"لا مباريات اليوم {date_txt} في البطولات التي يتابعها الموقع."
    faq = TV.faq(t_rows)
    faq_html = ""
    if faq:
        faq_html = ('<section class="minfo faq"><h2>أسئلة شائعة عن القنوات الناقلة اليوم</h2>'
                    + "".join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in faq)
                    + '</section>'
                    + jsonld({"@context": "https://schema.org", "@type": "FAQPage",
                              "mainEntity": [{"@type": "Question", "name": q,
                                              "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}))
    url = "/tv.html"
    html = render("tv.html",
                  page_head=Markup(head(f"{_t} | {SITE_NAME}", desc, SITE_BASE + url, active="matches")),
                  crumbs_ld=Markup(breadcrumb_ld([("الرئيسية", SITE_BASE + "/"),
                                                  ("القنوات الناقلة", SITE_BASE + url)])),
                  date_txt=date_txt, intro=intro, days=days, not_yet=TV.NOT_YET,
                  channels=[dict(TV.family(s), n=sum(len(d["rows"]) for d in ds))
                            for s, ds in sorted(TV.channel_days((m_all or {}).values(), today).items(),
                                                key=lambda kv: -sum(len(d["rows"]) for d in kv[1]))],
                  faq=Markup(faq_html), page_foot=Markup(foot()))
    if n_named >= TV.INDEX_MIN:
        urls.append(url)
        _LASTMOD[url] = today.isoformat()
    else:
        html = noindex(html)          # a day without channels is not a guide
    write("tv.html", html)
    print(f"  + /tv: {len(t_rows)} match(es) today, {n_named} with a named channel"
          + ("" if n_named >= TV.INDEX_MIN else " (not indexed today)"))
    return n_named



def tv_channel_pages(m_all, urls, today=None):
    """Write /tv/<slug>.html for every channel family with a match in the
    coming days (site_lib/tvguide.channel_days); returns how many."""
    import os
    from site_lib.config import DIST
    today = today or TV.cairo_today()
    os.makedirs(os.path.join(DIST, "tv"), exist_ok=True)
    pages = TV.channel_days((m_all or {}).values(), today)
    n_idx = 0
    for slug, ds in pages.items():
        fam = TV.family(slug)
        n = sum(len(d["rows"]) for d in ds)
        today_rows = next((d["rows"] for d in ds if d["date"] == today.isoformat()), [])
        days = [{"date_txt": ("اليوم " if d["date"] == today.isoformat() else "") + day_month(d["date"], weekday=True),
                 "rows": d["rows"]} for d in ds]
        h1 = f"مباريات {fam['name']} اليوم وهذا الأسبوع"
        m_txt = _cnt(n, "مباراة واحدة", "مباراتان", "مباريات", "مباراة")
        first = next((r for d in ds for r in d["rows"] if r["cairo"] and not r["state"]), None)
        desc = (f"{m_txt} على {fam['name']} ({fam['alt']}) خلال {TV.CHANNEL_DAYS} أيام بمواعيدها بتوقيت القاهرة ومكة المكرمة"
                + (f"، أقربها {first['home']} و{first['away']} الساعة {first['cairo']}." if first else "."))
        intro = (f"{m_txt} على {fam['name']} من اليوم {day_month(today.isoformat(), weekday=True)} ولمدة {TV.CHANNEL_DAYS} أيام"
                 + (f"، منها {_cnt(len(today_rows), 'مباراة واحدة', 'مباراتان', 'مباريات', 'مباراة')} اليوم."
                    if today_rows else "، ولا مباراة منها اليوم."))
        url = f"/tv/{slug}.html"
        html = render("tv_channel.html",
                      page_head=Markup(head(f"{h1}: الموعد والقناة | {SITE_NAME}", desc, SITE_BASE + url, active="matches")),
                      crumbs_ld=Markup(breadcrumb_ld([("الرئيسية", SITE_BASE + "/"), ("القنوات الناقلة", SITE_BASE + "/tv.html"),
                                                      (fam["name"], SITE_BASE + url)])),
                      h1=h1, fam=fam, intro=intro, days=days, page_foot=Markup(foot()))
        if n >= TV.CHANNEL_INDEX_MIN:
            urls.append(url)
            _LASTMOD[url] = today.isoformat()
            n_idx += 1
        else:
            html = noindex(html)
        write(f"tv/{slug}.html", html)
    print(f"  + /tv/<channel>: {len(pages)} page(s), {n_idx} indexed")
    return len(pages)
