"""The fixed pages: 404, privacy, about, contact, terms, editorial, reels,
videos.

Moved verbatim out of build_site.py (2026-09-26, tools/move_names.py):
source and comments exactly as they were there. Edit here; build_site
imports these back under the same names."""
from site_lib.config import SHOW_HEADLINES, CONTACT_EMAIL, EDITOR_EMAIL, EDITOR_NAME, EDITOR_ROLE, FB_PAGE_URL, PREDICTIONS_ON, REF_TODAY, SHOW_REELS, SHOW_VIDEOS, SITE_BASE, SITE_NAME, TG_CHANNEL_URL, VAPID_PUBLIC_KEY, _src
from site_lib.media import VIDEO_CATS
from site_lib.render import Markup, render
from site_lib.shell import foot, head, noindex, tg_live, write
from site_lib.snippets import REELS_FEED_JS, VIDEO_JS
from site_lib.text import esc, jsonld
from site_lib.widgets import reel_slide, video_facade

GOALS_DAYS = 30       # /goals shows the last month of highlights


def not_found_page():
    """/404 - served by Cloudflare for any missing asset; not in the sitemap on
    purpose. Text: site_src/templates/404.html. The auto-retry (snippets/
    nf_retry_js.html) exists for one real case: an article page can 404 for a
    minute or two right around a deploy while the reader already holds a newer
    home page - the page re-checks itself and reloads the moment the URL starts
    resolving. Bounded: a genuinely dead link stops polling after ~2 minutes."""
    page_head = Markup(head(f"الصفحة غير موجودة — {SITE_NAME}",
                            "الصفحة التي تبحث عنها غير موجودة.",
                            SITE_BASE + "/404.html"))
    # noindex (2026-11-05): it was indexable with a canonical of its own
    write("404.html", noindex(render("404.html", page_head=page_head,
                                     retry_js=Markup(_src("snippets/nf_retry_js.html")),
                                     page_foot=Markup(foot()))))


def privacy_page(urls):
    """/privacy (required for AdSense). The text is site_src/templates/privacy.html;
    this function only hands it the pieces that change (templated 2026-09-25)."""
    contact = (Markup(f'راسِلنا على <a href="mailto:{esc(CONTACT_EMAIL)}">{esc(CONTACT_EMAIL)}</a>.')
               if CONTACT_EMAIL else 'يمكنك التواصل معنا عبر قنواتنا الرسمية.')
    write("privacy.html", render(
        "privacy.html",
        page_head=Markup(head("سياسة الخصوصية — " + SITE_NAME,
                              "سياسة الخصوصية وملفات تعريف الارتباط والإعلانات في موقع الجون.",
                              SITE_BASE + "/privacy.html")),
        ref_today=REF_TODAY,
        contact=contact,
        push_on=bool(VAPID_PUBLIC_KEY),
        page_foot=Markup(foot())))
    urls.append("/privacy.html")


def about_page(urls):
    """/about and /editors (AdSense / E-E-A-T identity pages). Text:
    site_src/templates/about.html + editors.html (templated 2026-09-25)."""
    common = dict(site_name=SITE_NAME, show_headlines=SHOW_HEADLINES)
    write("about.html", render(
        "about.html",
        page_head=Markup(head("من نحن — " + SITE_NAME,
                              "تعرّف على الجون: موقع عربي لأخبار كرة القدم ونتائج المباريات وجداول الترتيب.",
                              SITE_BASE + "/about.html")),
        page_foot=Markup(foot()), **common))
    urls.append("/about.html")

    # /editors - publisher identity for the AdSense / E-E-A-T review (2nd
    # rejection 2026-09-04 cited low value content); linked from every
    # article byline, the footer and /about
    page_head = Markup(head("فريق التحرير — " + SITE_NAME,
                            f"من يقف خلف {SITE_NAME}: مدير التحرير، طريقة عملنا في التحقق من الأخبار، وكيف تتواصل معنا للتصحيح.",
                            SITE_BASE + "/editors.html"))
    page_ld = Markup(jsonld({
        "@context": "https://schema.org", "@type": "ProfilePage",
        "name": f"فريق التحرير — {SITE_NAME}", "url": SITE_BASE + "/editors.html",
        "mainEntity": {"@type": "Person", "name": EDITOR_NAME, "jobTitle": EDITOR_ROLE,
                       "email": f"mailto:{EDITOR_EMAIL}", "url": SITE_BASE + "/editors.html",
                       "worksFor": {"@type": "Organization", "name": SITE_NAME, "url": SITE_BASE}},
    }))
    write("editors.html", render(
        "editors.html", page_head=page_head, page_ld=page_ld, page_foot=Markup(foot()),
        editor_name=EDITOR_NAME, editor_role=EDITOR_ROLE, editor_email=EDITOR_EMAIL,
        fb_page_url=FB_PAGE_URL, tg_channel_url=tg_live(), **common))
    urls.append("/editors.html")


def contact_page(urls):
    """/contact - text in site_src/templates/contact.html (templated 2026-09-25)."""
    write("contact.html", render(
        "contact.html",
        page_head=Markup(head("اتصل بنا — " + SITE_NAME,
                              "تواصل مع فريق الجون للاستفسارات والتصحيحات والإعلانات.",
                              SITE_BASE + "/contact.html")),
        contact_email=CONTACT_EMAIL, fb_url=FB_PAGE_URL, tg_url=tg_live(),
        page_foot=Markup(foot())))
    urls.append("/contact.html")


def terms_page(urls):
    """/terms - text in site_src/templates/terms.html (templated 2026-09-25)."""
    write("terms.html", render(
        "terms.html",
        page_head=Markup(head("شروط الاستخدام — " + SITE_NAME,
                              "شروط استخدام موقع الجون: حدود المسؤولية وقواعد استخدام المحتوى.",
                              SITE_BASE + "/terms.html")),
        site_name=SITE_NAME, page_foot=Markup(foot())))
    urls.append("/terms.html")


def editorial_page(urls):
    """/editorial (the E-E-A-T editorial policy, incl. the AI disclosure) - text in
    site_src/templates/editorial.html (templated 2026-09-25)."""
    write("editorial.html", render(
        "editorial.html",
        page_head=Markup(head("السياسة التحريرية — " + SITE_NAME,
                              "منهج الجون التحريري: التحقق من مصادر متعددة، صياغة أصلية، صور مرخصة، وتصحيح علني للأخطاء.",
                              SITE_BASE + "/editorial.html")),
        editor_name=EDITOR_NAME, pred_on=PREDICTIONS_ON, show_headlines=SHOW_HEADLINES, page_foot=Markup(foot())))
    urls.append("/editorial.html")


def method_page(urls):
    """/method - «كيف نحسب»: the explanations the match pages used to repeat
    under every section (2026-12-22). Text: site_src/templates/method.html;
    the links to it come from site_lib/method.py."""
    write("method.html", render(
        "method.html",
        page_head=Markup(head("كيف نحسب أرقام المباريات؟ — " + SITE_NAME,
                              "من أين تأتي أرقام صفحات المباريات على الجون وكيف تُحسب: الأهداف المتوقعة، التشكيل المعتاد، خط الدقائق، وأرقام قبل المباراة وبعدها.",
                              SITE_BASE + "/method.html")),
        site_name=SITE_NAME, page_foot=Markup(foot())))
    urls.append("/method.html")


def reels_page(reels, urls):
    """/reels - vertical shorts. Template: site_src/templates/reels.html."""
    page_head = Markup(head(f"ريلز كرة القدم — {SITE_NAME}",
                            "ريلز كرة القدم — مقاطع قصيرة: مهارات وأهداف ولقطات ممتعة بالفيديو.",
                            SITE_BASE + "/reels.html", active="reels"))
    slides = [Markup(reel_slide(r, first=(i == 0))) for i, r in enumerate(reels or [])]
    html_ = render("reels.html", page_head=page_head, slides=slides,
                   video_js=Markup(VIDEO_JS), reels_js=Markup(REELS_FEED_JS),
                   page_foot=Markup(foot()))
    if SHOW_REELS:
        write("reels.html", html_)
        urls.append("/reels.html")


def videos_page(videos, urls):
    """/videos, grouped by competition (item.cat: "wc" | "epl" | "laliga" | absent
    -> "misc"); empty groups are skipped. Template: site_src/templates/videos.html."""
    page_head = Markup(head(f"فيديوهات كرة القدم — {SITE_NAME}",
                            "فيديوهات كأس العالم 2026 والدوري الإنجليزي والدوري الإسباني على الجون.",
                            SITE_BASE + "/videos.html", active="videos"))
    groups = []
    if videos:
        by_cat = {}
        for v in videos:
            by_cat.setdefault((v.get("cat") or "misc"), []).append(v)
        for key, label in VIDEO_CATS:
            if by_cat.get(key):
                # the label was always printed raw (it is our own constant)
                groups.append((Markup(label), [Markup(video_facade(v)) for v in by_cat[key]]))
    html_ = render("videos.html", page_head=page_head, has_videos=bool(videos),
                   groups=groups, video_js=Markup(VIDEO_JS), page_foot=Markup(foot()))
    if SHOW_VIDEOS:
        write("videos.html", html_)
        urls.append("/videos.html")


def goals_page(videos, m_all, urls):
    """/goals - «أهداف المباريات» (user, 2026-11-02): highlight LINKS from
    beIN SPORTS (European matches) and ON Sport (Egyptian matches), each tied
    to one of our finished matches by highlights.py. One card per match and
    channel - ON Sport uploads «أهداف مباراة» and «ملخص مباراة» of the same
    game, the summary wins - newest first, the last GOALS_DAYS only. A match
    with a /m page links to it. Template: site_src/templates/goals.html."""
    import datetime
    from site_lib.crests import local_crest
    from site_lib.dates import fmt_day
    from site_lib.matchdata import score_pill
    from site_lib.names import comp_label
    from site_lib.snippets import GOALS_JS
    from site_lib.media import plays_here as _plays_here
    cut = (datetime.date.fromisoformat(REF_TODAY) - datetime.timedelta(days=GOALS_DAYS)).isoformat()
    best = {}
    for v in videos or []:
        if (v.get("kickoff") or "") < cut or not v.get("vid"):
            continue
        k = (v.get("match_id"), v.get("ch"))
        rank = 1 if "ملخص" in (v.get("title") or "") else 0
        if k not in best or rank > best[k][0]:
            best[k] = (rank, v)
    rows = sorted((v for _, v in best.values()),
                  key=lambda v: (v.get("kickoff") or "", v.get("published") or ""), reverse=True)

    def crest(u):
        return Markup(f'<img src="{esc(local_crest(u))}" alt="" loading="lazy" width="22" height="22">'
                      if u else "")
    cards = []
    for v in rows:
        mid = v.get("match_id")
        cards.append({
            "ch": v["ch"], "channel": v.get("channel") or "", "title": v.get("title") or "",
            # the chip it answers to: مصر / السعودية / أوروبا (entries from before
            # 2026-11-03 carry no region - beIN was Europe, ON Sport Egypt)
            "reg": v.get("region") or {"bein": "eu", "on": "eg"}.get(v["ch"], "eu"),
            "yt": f"https://www.youtube.com/watch?v={v['vid']}",
            # 2026-12-10 (user): a video that plays on our page opens its match
            # page at the player; beIN and the rest open YouTube
            "here": bool(_plays_here(v) and (m_all is None or mid in {str(k) for k in m_all})),
            "img": f"https://i.ytimg.com/vi/{v['vid']}/mqdefault.jpg",
            "comp": comp_label(v.get("competition") or ""),
            "home": v.get("home") or "", "away": v.get("away") or "",
            "home_crest": crest(v.get("home_badge")), "away_crest": crest(v.get("away_badge")),
            "score": Markup(score_pill(v.get("home_score"), v.get("away_score"), "gl-sc sc-in")),
            "day": fmt_day(v.get("kickoff")),
            # the card's own heading (SEO review 2026-11-19: the page had no
            # H2 while «ملخص مباراة X» is what is searched for)
            "h": f"ملخص وأهداف مباراة {v.get('home') or ''} و{v.get('away') or ''}",
            "match_url": f"/m/{mid}.html" if m_all is None or mid in {str(k) for k in m_all} else ""})
    page_head = Markup(head(f"ملخصات المباريات اليوم — أهداف الدوري المصري والدوريات الأوروبية | {SITE_NAME}",
                            "شاهد أهداف وملخصات مباريات الدوري المصري والدوريات الأوروبية ودوري أبطال أوروبا "
                            "من القنوات الرسمية beIN SPORTS وON Sport على يوتيوب.",
                            SITE_BASE + "/goals.html", active="goals"))
    # the list as data: each highlight's MATCH PAGE (ours), in page order. No
    # VideoObject - the videos are not on this page, they open on YouTube.
    from site_lib.urls import breadcrumb_ld
    _items = [c for c in cards if c["match_url"]]
    list_ld = (jsonld({"@context": "https://schema.org", "@type": "ItemList", "name": "ملخصات وأهداف المباريات",
                       "itemListElement": [{"@type": "ListItem", "position": i, "name": c["h"],
                                            "url": SITE_BASE + c["match_url"]}
                                           for i, c in enumerate(_items[:30], 1)]}) if _items else "")
    crumbs_ld = breadcrumb_ld([("الرئيسية", SITE_BASE + "/"), ("ملخصات المباريات", SITE_BASE + "/goals.html")])
    write("goals.html", render("goals.html", page_head=page_head, cards=cards,
                               list_ld=Markup(list_ld), crumbs_ld=Markup(crumbs_ld),
                               goals_js=Markup(GOALS_JS), page_foot=Markup(foot())))
    urls.append("/goals.html")
    print(f"  + goals page: {len(cards)} highlight links")
