"""The home page (/). Its standing rules live in site_src/templates/home.html.

Moved verbatim out of build_site.py (2026-09-26, tools/move_names.py):
source and comments exactly as they were there. Edit here; build_site
imports these back under the same names."""
import json
from site_lib.articles import pinned_first
from site_lib.config import FB_PAGE_URL, SAME_AS, SITE_BASE, SITE_DESC, SITE_NAME, SITE_TAGLINE, TG_CHANNEL_URL
from site_lib.crests import local_crest
from site_lib.names import _is_ticker_team, ar_team, fav_club_names
from site_lib.render import Markup, render
from site_lib.shell import adsense_slot, foot, head, write
from site_lib.text import jsonld, strip_tags
from site_lib.today_strip import match_centre
from site_lib.urls import match_url


# ONE name (SEO review 2026-12-12, the owner's go): the old name was kept as
# an alias through the move of 2026-11-04; five weeks on it only ties the
# site to a name older sites own
BRAND_ALIASES = ["Elgoon", "elgoon", "elgoon.com", "الجون"]


HOME_TITLE = f"{SITE_NAME}: نتائج مباريات اليوم ومواعيدها وأخبار الكرة المصرية"
HOME_DESC = (f"{SITE_NAME}: نتائج مباريات اليوم لحظة بلحظة، مواعيد المباريات القادمة، ترتيب الدوريات "
             "والهدافين، وآخر أخبار الأهلي والزمالك ومنتخب مصر والكرة العالمية.")


def home_page(articles, fixtures, ge_idx, matches, standings):
    """/ - the match centre and nothing else (user, 2026-10-26: phones first,
    then the desktop «دى هتكون الرئيسية، والاخبار اللى تحت تظهر فى تاب اسمها
    اخبار وشيل ترتيب الدوريات»): leagues | every day's matches with the
    /matches filters | latest news, under the live card of the featured clubs.
    The news, analyses, clubs block and its league tables live in their tabs
    (/news, /insights, /leagues). Markup: site_src/templates/home.html."""
    articles = pinned_first(articles)   # HOME_PIN (site_lib/config.py)
    # query-form title + a full-length description (site-check 2026-11-12: the
    # title was 30 characters and the description 67). Only this page: the
    # footer, the feed and the schema keep SITE_TAGLINE / SITE_DESC.
    # the link preview: today's first three matches (og_card.day, 2026-12-31,
    # design item 16) - the same file /day/<today> uses. A day without a
    # match keeps the site's banner (image=None).
    import os
    import og_card
    from site_lib.config import DIST, REF_TODAY
    _dc = og_card.day(matches, REF_TODAY, os.path.join(DIST, "og", "day"), today=REF_TODAY)
    page_head = head(HOME_TITLE, HOME_DESC, SITE_BASE + "/",
                     image=f"{SITE_BASE}/og/day/{_dc[0]}?v={_dc[1]}" if _dc else None, active="home")
    org_ld = jsonld({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Organization", "@id": SITE_BASE + "/#org",
             "name": SITE_NAME, "url": SITE_BASE + "/",
             # GSC 2026-11-04: «yallascore» ranks 3rd and «يلا سكور» 75th for
             # our own site - the Latin and Arabic spellings are one entity
             "alternateName": BRAND_ALIASES,
             "logo": {"@type": "ImageObject", "url": SITE_BASE + "/assets/logo.png"},
             "sameAs": SAME_AS,
             "email": "elgoon.eg@gmail.com"},
            {"@type": "WebSite", "@id": SITE_BASE + "/#website",
             "name": SITE_NAME, "alternateName": BRAND_ALIASES, "url": SITE_BASE + "/",
             "inLanguage": "ar", "description": strip_tags(SITE_DESC),
             "publisher": {"@id": SITE_BASE + "/#org"}}]})
    ad = adsense_slot()
    # the follow pills live in the header now, next to the bell (2026-10-26)
    _centre = match_centre(standings, matches, articles, ge_idx, fixtures)
    # crests + per-match page URL for the live card, curated clubs only
    # (keyed by the Arabic name pair - LIVE_JS normalizes both sides)
    # ONE match a pair, the one nearest today (user, 2026-12-31: the «مباشر
    # الآن» card of بيراميدز v البنك الاهلي in the cup opened their LEAGUE
    # match of another day - the same two sides the other way round, and the
    # script reads a pair in both orders, so the later one overwrote today's).
    # The card is only ever drawn for a match being played, so the nearest
    # fixture of the pair is the one the row below it opens.
    from datetime import date as _date
    from site_lib.config import REF_TODAY as _today

    def _far(m):
        try:
            return abs((_date.fromisoformat(str(m.get("kickoff") or "")[:10]) - _date.fromisoformat(_today[:10])).days)
        except ValueError:
            return 10 ** 6
    fav_meta, _pair_far = {}, {}
    for m in matches:
        if _is_ticker_team(m) and m.get("match_id"):
            h, a = ar_team(m.get("home")), ar_team(m.get("away"))
            pair = frozenset((h, a))
            if pair in _pair_far and _pair_far[pair][0] <= _far(m):
                continue
            if pair in _pair_far:
                fav_meta.pop(_pair_far[pair][1], None)
            _pair_far[pair] = (_far(m), f"{h}|{a}")
            fav_meta[f"{h}|{a}"] = {
                "hb": local_crest(m["home_badge"]) if m.get("home_badge") else "",
                "ab": local_crest(m["away_badge"]) if m.get("away_badge") else "",
                "u": match_url(m)}
    fav_script = ('<script>window.__favClubs='
                  + json.dumps(fav_club_names(standings, fixtures), ensure_ascii=False)
                  + ';window.__favMeta='
                  + json.dumps(fav_meta, ensure_ascii=False)
                  + ';</script>')
    write("index.html", render(
        "home.html", page_head=Markup(page_head), org_ld=Markup(org_ld), ad=Markup(ad),
        match_centre=Markup(_centre), fav_script=Markup(fav_script), page_foot=Markup(foot())))
