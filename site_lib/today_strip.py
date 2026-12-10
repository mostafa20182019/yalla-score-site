"""«مباريات اليوم» inside every article (2026-10-18).

The first automatic visitor reading said 1.18 pages per visit: a reader lands
on a story from Facebook, reads it and leaves. Under the body every article
now carries today's matches - live first, the curated clubs next, then the
rest by competition order and kick-off - each a link to its match page. The
rows reuse the ticker's contract so LIVE_JS paints the live score seconds
after load (`data-lv` + `data-h`/`data-a`, a `.tk-mid` holding a `tk-s`
pill): no second script, no baked live score (user rule 2026-08-31).
"""
from site_lib.competitions import COMP_ORDER, match_tv
from site_lib.config import REF_TODAY
from site_lib.crests import local_crest
from site_lib.matchdata import score_pill
from site_lib.names import _is_ticker_team, ar_team, comp_label
from site_lib.text import esc
from site_lib.urls import match_url

LIMIT = 8


def _rank(m):
    comp = m.get("competition") or ""
    order = COMP_ORDER.index(comp) if comp in COMP_ORDER else len(COMP_ORDER)
    live = 0 if (m.get("status") or "") == "LIVE" else 1
    curated = 0 if _is_ticker_team(m) else 1
    # OUR clubs first, then what is live (site review 2026-11-20: under a
    # Real Madrid story the strip was eight live under-17, Tunisian and Iraqi
    # matches and not one curated club - the strip exists to earn a second
    # page from THIS reader)
    return (curated, live, order, m.get("koff_time") or "99:99", ar_team(m.get("home") or ""))


def pick_today(matches, today=None, limit=LIMIT):
    """Today's matches worth a row: live first, curated clubs next, the rest
    by competition order and kick-off; postponed ones left out."""
    today = today or REF_TODAY
    todays = [m for m in (matches or [])
              if m.get("kickoff") == today and m.get("match_id")
              and (m.get("status") or "") != "POSTPONED"
              and m.get("home") and m.get("away")]
    return sorted(todays, key=_rank)[:limit]


def today_strip(matches, today=None, limit=LIMIT):
    """The section's HTML, or "" when nothing plays today."""
    rows = pick_today(matches, today, limit)
    if not rows:
        return ""
    its = []
    for m in rows:
        st = (m.get("status") or "").upper()
        h, a = ar_team(m.get("home")), ar_team(m.get("away"))
        hb = (f'<img class="tk-b" src="{esc(local_crest(m["home_badge"]))}" alt="" loading="lazy" width="22" height="22">'
              if m.get("home_badge") else "")
        ab = (f'<img class="tk-b" src="{esc(local_crest(m["away_badge"]))}" alt="" loading="lazy" width="22" height="22">'
              if m.get("away_badge") else "")
        if st == "LIVE":
            mid = score_pill(None, None, "tk-s tk-live") + '<span class="tk-dot"></span>'
        elif st == "FINISHED":
            mid = score_pill(m.get("home_score"), m.get("away_score"), "tk-s")
        else:
            mid = f'<span class="tk-t">{esc(m.get("koff_time") or "")}</span>'
        cls = "ts-item tk-item" + (" ts-live" if st == "LIVE" else " ts-fin" if st == "FINISHED" else "")
        its.append(
            f'<a class="{cls}" href="{esc(match_url(m))}" data-lv data-h="{esc(h)}" data-a="{esc(a)}" data-d="{esc(m.get("kickoff") or "")}">'
            f'<span class="ts-comp">{esc(comp_label(m.get("competition") or ""))}</span>'
            f'<span class="ts-teams">{hb}<bdi>{esc(h)}</bdi> <span class="tk-mid">{mid}</span> <bdi>{esc(a)}</bdi>{ab}</span>'
            f'</a>')
    return ('<section class="ts" aria-label="مباريات اليوم">'
            '<div class="ts-h"><h2>⚽ مباريات اليوم</h2><a class="ts-all" href="/">كل المباريات ←</a></div>'
            f'<div class="ts-row">{"".join(its)}</div></section>')


# ------------------------------------------------------------ the home cards
# User, 2026-10-22: «اليوزر بيدخل مواقع الكورة ليه؟ ... يشوف مواعيد مباريات ...
# اظهر اهم مباريات اليوم ويكون فيه بطاقة المباراة لما يضغط عليها يجبله معلومات
# المباراة». The home page opens with today's most important matches as
# cards - the same pick as the article strip (live first, the curated clubs,
# then competition order and kick-off), each card the competition, the
# kick-off (or the live score painted by LIVE_JS, or the final score), the
# two clubs with their crests, the TV channel, and a link into the match
# page, which is the «بطاقة المباراة»: lineups, events, the reading, the
# prediction. Nothing live is baked at build time (user rule 2026-08-31).
CARDS = 6


def today_cards(matches, today=None, limit=CARDS, pills=""):
    """The home block's HTML, or "" when nothing plays today. `pills` = the
    follow pills' HTML for the heading row (the top of the home page)."""
    rows = pick_today(matches, today, limit)
    if not rows:
        return ""
    its = []
    for m in rows:
        st = (m.get("status") or "").upper()
        h, a = ar_team(m.get("home")), ar_team(m.get("away"))

        def crest(u):
            return (f'<img src="{esc(local_crest(u))}" alt="" loading="lazy" width="26" height="26">'
                    if u else '<span class="ph">⚽</span>')
        if st == "LIVE":
            when, mid, cls = "مباشر الآن", score_pill(None, None, "tk-s tk-live") + '<span class="tk-dot"></span>', " tc-live"
        elif st == "FINISHED":
            when, mid, cls = "انتهت", score_pill(m.get("home_score"), m.get("away_score"), "tk-s"), " tc-fin"
        else:
            t = m.get("koff_time") or ""
            # the time sits in the middle pill; the top says only «اليوم»
            when, mid, cls = "اليوم", f'<span class="tk-t">{esc(t)}</span>', ""
        tv = m.get("channel") or match_tv(m)
        tv_html = f'<span class="tc-tv">📺 {esc(str(tv))}</span>' if tv else "<span></span>"
        its.append(
            f'<a class="tc-card tk-item{cls}" href="{esc(match_url(m))}" data-lv data-h="{esc(h)}" data-a="{esc(a)}" data-d="{esc(m.get("kickoff") or "")}">'
            f'<span class="tc-top"><span class="tc-comp">{esc(comp_label(m.get("competition") or ""))}</span>'
            f'<span class="tc-when">{esc(when)}</span></span>'
            f'<span class="tc-t">{crest(m.get("home_badge"))}<bdi>{esc(h)}</bdi></span>'
            f'<span class="tc-t">{crest(m.get("away_badge"))}<bdi>{esc(a)}</bdi></span>'
            f'<span class="tc-mid tk-mid">{mid}</span>'
            f'<span class="tc-foot">{tv_html}<span class="tc-go">بطاقة المباراة ←</span></span>'
            f'</a>')
    # the heading: «أهم مباريات اليوم» (user, 2026-10-22, after seeing it live)
    return ('<section class="tc" aria-label="أهم مباريات اليوم">'
            '<div class="sec-h"><h2 class="page-h">⚽ أهم مباريات اليوم</h2>'
            f'<span class="tc-side">{pills}</span></div>'
            f'<div class="tc-row">{"".join(its)}</div>'
            '<div class="blk-more"><a class="see-all" href="/">كل المباريات ←</a></div></section>')


def match_centre(standings, matches, articles, ge_idx, fixtures=None):
    """The top of the home page like FotMob's (user, 2026-10-26: phones «الموقع
    يفتح على المباريات», then the desktop «زى fotmob على الكمبيوتر»): the
    /matches columns - leagues | the matches | news. The middle column IS the
    /matches day list - same partial (_days.html), same data
    (daylist.day_sections), same filters and day arrows (MATCHES_JS): the
    phone home «تجيب كل المباريات زى ما كانت صفحة المباريات بتجيب بالظبط».
    Phones show only that column (style.css)."""
    from site_lib.daylist import comp_hrefs, day_sections, inline_days
    from site_lib.render import Markup, render
    from site_lib.snippets import FILTERS_HTML, MATCHES_JS
    from site_lib.competitions import COMP_SLUG, LEAGUE_BAR
    from site_lib.crests import comp_icon
    from site_lib.shell import thumb_url
    from site_lib.urls import article_href
    rows = standings if isinstance(standings, list) else (standings or {}).get("results") or []
    with_table = {r.get("competition") for r in rows if isinstance(r, dict) and r.get("table")}
    leagues = "".join(
        f'<a class="lg-item" href="/standings/{COMP_SLUG[c]}.html">{comp_icon(c)} '
        f'<span class="lg-name">{esc(comp_label(c))}</span></a>'
        for c in LEAGUE_BAR if c in with_table and c in COMP_SLUG)
    news = articles[:6]          # analyses are news too since 2026-10-26
    feat = next((a for a in news if a.get("image_url")), None)
    side = ""
    if feat:
        side += (f'<a class="mp-feat" href="{esc(article_href(feat))}">'
                 f'<img class="mp-feat-img" src="{esc(thumb_url(feat["image_url"]))}" alt="" loading="lazy" decoding="async">'
                 f'<b class="mp-feat-t">{esc(feat.get("title"))}</b><span class="mp-feat-cta">اقرأ الخبر ←</span></a>')
    items = []
    for a in news:
        if a is feat:
            continue
        img = thumb_url(a.get("image_url"))
        th = (f'<span class="mn-th"><img src="{esc(img)}" alt="" loading="lazy" decoding="async"></span>'
              if img else '<span class="mn-th noimg">⚽</span>')
        items.append(f'<a class="mn-item" href="{esc(article_href(a))}">{th}'
                     f'<span class="mn-b"><span class="mn-t">{esc(a.get("title"))}</span></span></a>')
    side += f'<div class="mp-news">{"".join(items)}</div>'
    # league headings open the league's page - same rule as /matches
    with_rounds = {f.get("competition") for f in (fixtures or [])
                   if isinstance(f, dict) and f.get("rounds")}
    days, _ = day_sections(matches, ge_idx, comp_hrefs(with_table, with_rounds))
    # today +-INLINE_SPAN inline; the other days are the /matches/d fragments
    # matches_page writes (same rows: same builder, same hrefs)
    near, all_days = inline_days(days, REF_TODAY)
    days_html = render("_days.html", filters=Markup(FILTERS_HTML), today=REF_TODAY,
                       days=near, all_days=all_days)
    from site_lib import prefacts as _PF
    _facts = _PF.news_html(matches, REF_TODAY)
    # «تاريخ المواجهات» under the leagues (2026-12-10, GSC: the /h2h pages sat
    # at 8.6 with no link from the home page): this week's pairs, then the
    # big derbies. Desktop rail only - phones hide it with the rail
    from site_lib import h2h as _H2H
    _hp = _H2H.home_pairs(matches, REF_TODAY)
    # «ترتيب الهدافين» under it (2026-12-10, GSC: /scorers/spain 876
    # impressions at 16.8, /scorers/egypt at 12, «ترتيب صناع الأهداف» at 7-10)
    # - the searched leagues only, each page exists while its table does
    # «مواعيد الدوريات العربية» (2026-12-10, GSC: Syria / Libya / Iraq
    # fixtures at 8-11 with few links in): their season pages
    from site_lib.competitions import ARAB_LEAGUES
    _ar_c = [c for c in ARAB_LEAGUES if c in with_rounds and c in COMP_SLUG][:6]
    _arab = ('<h2 class="mp-h mp-h2h">مواعيد الدوريات العربية</h2><div class="lg-list">'
             + "".join(f'<a class="lg-item lg-h2h" href="/fixtures/{COMP_SLUG[c]}.html">'
                       f'<span class="lg-name">مباريات {esc(comp_label(c))}</span></a>' for c in _ar_c)
             + '</div>') if _ar_c else ""
    _scl_c = [c for c in ("Egyptian Premier League", "Primera Division", "UEFA Champions League",
                          "Premier League", "Saudi Pro League") if c in with_table and c in COMP_SLUG]
    _scl = ('<h2 class="mp-h mp-h2h">ترتيب الهدافين</h2><div class="lg-list">'
            + "".join(f'<a class="lg-item lg-h2h" href="/scorers/{COMP_SLUG[c]}.html">'
                      f'<span class="lg-name">هداف {esc(comp_label(c))}</span></a>' for c in _scl_c)   # «هداف X»: the most searched form
            + '</div>') if _scl_c else ""
    _h2h = ('<h2 class="mp-h mp-h2h">تاريخ المواجهات</h2><div class="lg-list">'
            + "".join(f'<a class="lg-item lg-h2h" href="/h2h/{esc(p["slug"])}.html">'
                      f'<span class="lg-name">{esc(p["a"])} و{esc(p["b"])}</span></a>' for p in _hp)
            + '</div>') if _hp else ""
    return ('<div class="mpage home-mc">'
            # the IMPORTANT leagues here; every competition is on /leagues, the
            # «البطولات» tab (user, 2026-10-27: «اعمل تاب للبطولات على جهاز
            # الكمبيوتر يكون فيها كل البطولات، اما البطولات الموجودة فى صفحة
            # المباريات فهتكون عارضة البطولات المهمة»)
            f'<aside class="mp-side mp-leagues"><h2 class="mp-h">أهم البطولات</h2><div class="lg-list">{leagues}</div>'
            '<a class="see-all" href="/leagues.html">كل البطولات ←</a>'
            f'{_h2h}{_scl}{_arab}</aside>'
            # no heading over the list (user, 2026-10-26: «شيل كلمة المباريات»);
            # the follow icons moved next to the header bell
            # the live card sits INSIDE the middle column (user 2026-12-10: «ارفع جزء
            # البطولات ده فوق وكمان الاخبار»): the two rails start at the top
            f'<div class="mp-main"><div id="favLive" class="fav-wrap" hidden></div><section class="ph-today" aria-label="المباريات">{days_html}</section></div>'
            # «أرقام قبل المباريات» (2026-11-26): the site's own news, from the
            # data - above the articles since the rewritten news stopped
            f'<aside class="mp-side mp-extra">{_facts}<h2 class="mp-h">آخر الأخبار</h2>'
            f'{side}<a class="see-all" href="/news.html">كل الأخبار ←</a></aside></div>'
            + MATCHES_JS)
