# -*- coding: utf-8 -*-
"""What /tv shows: the channel of each match of today and tomorrow.

The page is a table the data already holds, said in one place (SEO review
2026-11-26; user 2026-11-27: «اعمل صفحة القنوات الناقلة»): the kick-off in
Cairo and Mecca time, the two sides, the channel. The channel is the one the
match's own feed names (matches.json `channel`, written by tv_feed.py) and,
where the feed names none, the competition's VERIFIED broadcaster
(competitions.COMP_TV through match_tv). A match with neither says «لم تُعلن
بعد» - a channel is never guessed.

Pure functions; site_pages/tv.py writes the page.
"""
import datetime
from zoneinfo import ZoneInfo

from site_lib.competitions import COMP_ORDER, match_tv
from site_lib.names import _is_ticker_team, ar_team_in, comp_label

CAIRO = ZoneInfo("Africa/Cairo")
MECCA = ZoneInfo("Asia/Riyadh")
NOT_YET = "لم تُعلن بعد"
INDEX_MIN = 3            # a day with fewer named channels than this is not a guide: built, not indexed
FAQ_MAX = 4


def cairo_today(now=None):
    return (now or datetime.datetime.now(CAIRO)).astimezone(CAIRO).date()


def channel_of(m):
    """The channel to print for one match, or '' when none is verified."""
    return (m.get("channel") or "").strip() or match_tv(m) or ""


def _times(m):
    """('18:00', '19:00') - Cairo and Mecca - or ('', '') without a time."""
    t = (m.get("koff_time") or "").strip()
    try:
        d = datetime.date.fromisoformat(str(m.get("kickoff") or "")[:10])
        hh, mm = (int(x) for x in t.split(":")[:2])
    except (TypeError, ValueError):
        return "", ""
    ko = datetime.datetime(d.year, d.month, d.day, hh, mm, tzinfo=CAIRO)
    return ko.strftime("%H:%M"), ko.astimezone(MECCA).strftime("%H:%M")


def _state(m):
    st = (m.get("status") or "").upper()
    return {"FINISHED": "انتهت", "LIVE": "جارية الآن"}.get(st, "")


def day_rows(matches, day):
    """The matches of `day` (YYYY-MM-DD), one dict a match, by the clock."""
    rows = []
    for m in matches or []:
        if str(m.get("kickoff") or "")[:10] != day or not m.get("match_id"):
            continue
        if (m.get("status") or "").upper() in ("POSTPONED", "CANCELLED", "CANCELED"):
            continue
        comp = m.get("competition") or ""
        cairo, mecca = _times(m)
        rows.append({"id": str(m["match_id"]), "comp": comp, "comp_label": comp_label(comp),
                     "home": ar_team_in(m.get("home"), comp), "away": ar_team_in(m.get("away"), comp),
                     "cairo": cairo, "mecca": mecca, "channel": channel_of(m), "state": _state(m),
                     "ours": bool(_is_ticker_team(m)), "upcoming": (m.get("status") or "").upper() == "UPCOMING"})
    rows.sort(key=lambda r: (r["cairo"] or "99:99", r["comp_label"], r["home"]))
    return rows


def by_competition(rows):
    """[(label, [row])] - the site's own order of competitions, then the
    earliest kick-off."""
    groups = {}
    for r in rows:
        groups.setdefault(r["comp"], []).append(r)

    def key(item):
        comp, rs = item
        return (COMP_ORDER.index(comp) if comp in COMP_ORDER else len(COMP_ORDER), rs[0]["cairo"] or "99:99")
    return [(rs[0]["comp_label"], rs) for _, rs in sorted(groups.items(), key=key)]


def named(rows):
    return [r for r in rows if r["channel"]]


def faq(rows):
    """[(question, answer)] for the matches still to play whose channel is
    named - ours first, then by the clock; FAQ_MAX at most."""
    pick = sorted((r for r in rows if r["upcoming"] and r["channel"] and r["cairo"]),
                  key=lambda r: (not r["ours"], r["cairo"]))[:FAQ_MAX]
    return [(f"ما القناة الناقلة لمباراة {r['home']} و{r['away']} اليوم؟",
             f"تُنقل مباراة {r['home']} و{r['away']} اليوم الساعة {r['cairo']} بتوقيت القاهرة "
             f"({r['mecca']} بتوقيت مكة المكرمة) على {r['channel']}.") for r in pick]



# ---------------------------------------------------------------- a page per channel
# /tv/<slug> (2026-12-03, item 52 of the rival-sites review: «مباريات اليوم
# على بي إن سبورت» is searched by the channel's name). A page is a channel
# FAMILY - beIN Sports 1..9 and Xtra are one page, the row says which of them -
# because the feed names the exact channel late and a page per number would
# be empty most days. A name no rule knows gets no page (never a guess).
FAMILIES = (
    # (slug, the name on the page, what the reader may type, pattern)
    ("bein-sports", "beIN Sports", "بي إن سبورت", r"bein"),
    ("on-sport", "أون سبورت", "On Sport", r"أون سبورت|ontime|on sport"),
    ("thmanyah", "ثمانية", "Thmanyah", r"ثمانية"),
    ("mbc-action", "MBC Action", "إم بي سي أكشن", r"mbc action"),
    ("shahid", "شاهد", "Shahid", r"شاهد|shahid"),
    ("starzplay", "STARZPLAY", "ستارز بلاي", r"starzplay"),
    ("abu-dhabi-sports", "أبوظبي الرياضية", "AD Sports", r"أبوظبي الرياضية"),
    ("shasha", "تطبيق شاشا", "Shasha", r"شاشا"),
    ("al-iraqiya", "العراقية الرياضية", "Al Iraqiya Sport", r"العراقية"),
    ("arryadia", "الرياضية المغربية", "Arryadia", r"الرياضية المغربية"),
    ("alkass", "قنوات الكأس", "Alkass", r"الكأس"),
)
CHANNEL_DAYS = 7         # today and the six days after it
CHANNEL_INDEX_MIN = 5    # fewer matches: the page is written, not indexed (3 until 2026-12-21: a 4-match page was 123 words)


def families(channel):
    """[slug] of every family the channel text names («MBC Action وشاهد» is two)."""
    import re
    low = (channel or "").lower()
    return [slug for slug, _n, _alt, pat in FAMILIES if re.search(pat, low)]


def channel_link(channel, pages):
    """The channel text of a match page, linked to its /tv/<slug> page
    (2026-12-30: the channel was plain text, and /tv/<channel> was reached
    from /tv only). `pages` = the slugs written by this build. One family ->
    the whole text is the link; several («MBC Action وشاهد») -> the text, then
    a link a family. No family with a page -> None, the caller keeps the text."""
    from site_lib.text import esc
    fams = [s for s in families(channel) if s in (pages or ())]
    if not fams:
        return None
    if len(fams) == 1 and len(families(channel)) == 1:
        return f'<a href="/tv/{fams[0]}.html">{esc(channel)}</a>'
    return esc(channel) + " · " + " · ".join(
        f'<a href="/tv/{s}.html">مباريات {esc(family(s)["name"])}</a>' for s in fams)


def family(slug):
    return next(({"slug": s, "name": n, "alt": a} for s, n, a, _p in FAMILIES if s == slug), None)


def channel_days(matches, today, days=CHANNEL_DAYS):
    """{slug: [{"date", "rows"}]} - each family's matches from `today` on, a
    day at a time, days without a match left out. Finished matches of today
    stay (the page says «انتهت»), like /tv."""
    out = {}
    for off in range(days):
        d = (today + datetime.timedelta(days=off)).isoformat()
        hit = {}
        for r in day_rows(matches, d):
            for slug in families(r["channel"]):
                hit.setdefault(slug, []).append(r)
        for slug, rows in hit.items():
            out.setdefault(slug, []).append({"date": d, "rows": rows})
    return out
