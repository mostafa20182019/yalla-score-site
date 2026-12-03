# -*- coding: utf-8 -*-
"""/quiz - «اختبار اليوم» (2026-12-03, item 58 of the rival-sites review).
The questions are site_lib/quiz.py's: computed from the tables, the scorers'
charts and the week's results. The page is not indexed (it changes every
day and holds nothing a search asks for); the footer links it."""
import datetime

from site_lib import quiz as QZ
from site_lib.config import SITE_BASE, SITE_NAME, _src
from site_lib.dates import fmt_day
from site_lib.render import Markup, render
from site_lib.shell import foot, head, noindex, write
from site_lib.urls import match_url

URL = "/quiz.html"


def quiz_page(st_by_comp, sc_by_comp, sc_ok, matches, m_all, today=None):
    """Write /quiz.html; returns how many questions it asks."""
    today = today or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2))).date()
    qs = QZ.build(today, st_by_comp, sc_by_comp, sc_ok, matches, fmt_day=fmt_day,
                  url_of=lambda m: match_url(m) if (m_all is None or m.get("match_id") in m_all) else None)
    # a day with too few questions still has its page (the footer links it):
    # it says there is no test today
    title = f"اختبار الجون اليوم: {len(qs)} أسئلة من أرقام الكرة" if qs else "اختبار الجون اليوم"
    desc = "أسئلة اليوم من جداول الترتيب والهدافين ونتائج الأسبوع. أجب وشارك نتيجتك."
    html = render("quiz.html", page_head=Markup(head(f"{title} | {SITE_NAME}", desc, SITE_BASE + URL, active="")),
                  day=fmt_day(today.isoformat()), n=len(qs), share_url=Markup(SITE_BASE + "/quiz"),
                  qs=[{"q": q["q"], "opts": q["opts"], "a": q["a"], "why": q["why"],
                       "url": Markup(q["url"]) if q.get("url") else ""} for q in qs],
                  quiz_js=Markup(_src("snippets/quiz_js.html")), page_foot=Markup(foot()))
    write("quiz.html", noindex(html))
    print(f"  + /quiz: {len(qs)} question(s)")
    return len(qs)
