# -*- coding: utf-8 -*-
"""«أضف للتقويم»: a club's coming matches, or one match, in the reader's own
calendar (2026-12-03, item 34 of the rival-sites review - FotMob's «Sync to
calendar»).

WHY: a calendar entry is a reminder at kick-off that carries OUR link, and it
needs no notification permission and no Facebook. Every event's link is the
match page marked ?f=cal, so /e/stats.json says how many visits it brings.

Two forms, both plain files or plain links - no script:
  /team/<slug>.ics   the club's coming matches, a calendar the phone SUBSCRIBES
                     to (webcal://): it refreshes itself, so a moved kick-off
                     moves in the calendar too;
  /m/<id>.ics        one coming match, added once (and a Google Calendar
                     «add event» link for the same match).

Only a match with a kick-off TIME gets an event: a date without an hour would
sit in the calendar as a wrong time. Times are written in UTC from the feed's
Cairo time. Pure functions; the page builders write the files.
"""
import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

from site_lib.config import SITE_BASE, SITE_NAME
from site_lib.names import ar_team_in, comp_label

CAIRO = ZoneInfo("Africa/Cairo")
MATCH_MIN = 120              # an event's length: the match and its break
MATCH_ICS_DAYS = 10          # one-match files are written for the coming days only (the file count of the deploy)
# The match page's «أضف للتقويم» button is HIDDEN for now (user, 2027-01-01:
# «اخفيه مؤقتا ممكن نبقى نظهره بعدين»). True brings it back with its one-match
# files; the club page's own button and the calendars readers already follow
# (/team/<slug>.ics) are not touched by it.
MATCH_BUTTON = False
HOST = SITE_BASE.split("://", 1)[-1]


def span(m):
    """(start, end) of the match in UTC, or None without a kick-off time."""
    try:
        t = datetime.datetime.fromisoformat(f"{str(m.get('kickoff'))[:10]}T{m.get('koff_time')}:00").replace(tzinfo=CAIRO)
    except (TypeError, ValueError):
        return None
    t = t.astimezone(datetime.timezone.utc)
    return t, t + datetime.timedelta(minutes=MATCH_MIN)


def _stamp(dt):
    return dt.strftime("%Y%m%dT%H%M%SZ")


def _esc(s):
    return (str(s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r", "").replace("\n", "\\n"))


def _fold(line):
    """RFC 5545: a content line is at most 75 OCTETS; the rest continues on a
    line that starts with a space. Cut between characters, never inside one."""
    out, cur, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > 73:
            out.append(cur)
            cur, size = " ", 1
        cur += ch
        size += n
    return "\r\n".join(out + [cur])


def title(m):
    comp = m.get("competition") or ""
    return f"{ar_team_in(m.get('home'), comp)} × {ar_team_in(m.get('away'), comp)} — {comp_label(comp)}"


def link(m, has_page=True):
    """The address the event carries: the match page, marked ?f=cal."""
    return (f"{SITE_BASE}/m/{m['match_id']}?f=cal" if has_page and m.get("match_id") else f"{SITE_BASE}/?f=cal")


def details(m, channel="", has_page=True):
    return ((f"القناة الناقلة: {channel}\n" if channel else "")
            + f"النتيجة لحظة بلحظة على «{SITE_NAME}»: {link(m, has_page)}")


def event(m, channel="", has_page=True, now=None):
    """The VEVENT lines of one match, or [] without a kick-off time."""
    sp = span(m)
    if not sp or not m.get("match_id"):
        return []
    now = now or datetime.datetime.now(datetime.timezone.utc)
    return ["BEGIN:VEVENT",
            f"UID:m{m['match_id']}@{HOST}",
            f"DTSTAMP:{_stamp(now)}",
            f"DTSTART:{_stamp(sp[0])}",
            f"DTEND:{_stamp(sp[1])}",
            f"SUMMARY:{_esc(title(m))}",
            f"DESCRIPTION:{_esc(details(m, channel, has_page))}",
            f"URL:{link(m, has_page)}",
            "END:VEVENT"]


def calendar(name, events):
    """The .ics text of a list of event() results ("" when none)."""
    events = [e for e in events if e]
    if not events:
        return ""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{HOST}//matches//AR", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", f"X-WR-CALNAME:{_esc(name)}", "X-WR-TIMEZONE:Africa/Cairo",
             "REFRESH-INTERVAL;VALUE=DURATION:PT6H", "X-PUBLISHED-TTL:PT6H"]
    for e in events:
        lines += e
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(x) for x in lines) + "\r\n"


def google_event(m, channel="", has_page=True):
    """Google Calendar's «add this event» link for one match ("" without a time)."""
    sp = span(m)
    if not sp:
        return ""
    return ("https://calendar.google.com/calendar/render?action=TEMPLATE"
            f"&text={quote(title(m))}&dates={_stamp(sp[0])}/{_stamp(sp[1])}"
            f"&details={quote(details(m, channel, has_page))}")


def google_subscribe(path):
    """Google Calendar's «add a calendar from its address» link."""
    return "https://calendar.google.com/calendar/render?cid=" + quote(f"webcal://{HOST}{path}", safe="")


def menu_html(label, google_href, ics_href, other="تقويم آيفون أو تقويم آخر"):
    """The button and its two choices - a <details>, so it works with no script."""
    from site_lib.text import esc
    return ('<details class="cal-d"><summary class="cal-s share-btn">' + esc(label) + '</summary>'
            '<div class="cal-m">'
            f'<a href="{esc(google_href)}" target="_blank" rel="noopener nofollow">تقويم جوجل</a>'
            f'<a href="{esc(ics_href)}" rel="nofollow">{esc(other)}</a>'
            '</div></details>')
