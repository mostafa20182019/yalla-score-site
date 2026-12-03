# -*- coding: utf-8 -*-
"""The ground a match is played on, and the SportsEvent markup that needs it
(2026-12-03, item 61 of the rival-sites review; revisits the rule of
2026-09-23).

The markup was removed on 2026-09-23 because Google requires a location and we
held no venue: «do NOT re-add SportsEvent unless a real venue field is fetched
first». It is fetched now - the feed's page of a game names THAT game's ground
(fetch_data: every details entry carries `venue`, and data/venues.json holds
the coming matches'). It is the match's own ground, never the home club's
usual one: a final on neutral ground, or a club playing away from its stadium,
is named as the feed names it.

Bounded by what can be wrong:
  * no ground in the feed for the match: no line on the page and NO markup;
  * the markup also needs the ground's country (Google's location needs an
    address): a ground with no country code gets its line on the page and no
    markup - the country is never inferred from the competition;
  * the line and the markup say the same ground: markup is never printed for
    something the page does not show."""
import datetime

from site_lib.matchdata import _gnorm
from site_lib.names import ar_team
from site_lib.text import jsonld, strip_tags

_IDX = {}


def clean(v):
    """{"n": name, "cc": "EG"} from a stored venue, or None."""
    if not isinstance(v, dict):
        return None
    n = (v.get("n") or v.get("name") or "").strip()
    if not n:
        return None
    cc = (v.get("cc") or v.get("countryCode") or "").strip().upper()
    return {"n": n, "cc": cc if len(cc) == 2 and cc.isalpha() else ""}


def setup(details, venues):
    """Index the grounds once a build: the coming matches' file first, a details
    entry (the match as it was played) over it. Returns how many matches have one."""
    _IDX.clear()
    for src in (venues or [], details or []):
        for e in src:
            v = clean(e.get("venue") if "venue" in e else e)
            if not v or not e.get("home") or not e.get("away") or not e.get("date"):
                continue
            h, a = _gnorm(ar_team(e["home"])), _gnorm(ar_team(e["away"]))
            _IDX[(f"{h}|{a}", str(e["date"])[:10])] = v
    return len(_IDX)


def for_match(m):
    """The match's ground, or None. Only the pair as the feed has it: home and away
    the other way round is another match (the return leg), on another ground."""
    h, a = _gnorm(ar_team(m.get("home"))), _gnorm(ar_team(m.get("away")))
    return _IDX.get((f"{h}|{a}", str(m.get("kickoff") or "")[:10]))


def event_ld(m, v, h_ar, a_ar, comp, desc, url):
    """The SportsEvent block, or "" when the ground or its country is not known."""
    if not v or not v.get("n") or not v.get("cc") or not m.get("kickoff"):
        return ""
    try:
        from zoneinfo import ZoneInfo
        start = datetime.datetime.fromisoformat(
            f"{m['kickoff']}T{m.get('koff_time') or '00:00'}:00").replace(tzinfo=ZoneInfo("Africa/Cairo")).isoformat()
    except Exception:  # noqa: BLE001 - a date that does not read stays a plain date
        start = str(m["kickoff"])
    st = (m.get("status") or "").upper()
    return jsonld({
        "@context": "https://schema.org", "@type": "SportsEvent",
        "name": f"{h_ar} ضد {a_ar} — {comp}",
        "description": strip_tags(desc),
        "url": url,
        "startDate": start,
        "eventStatus": "https://schema.org/EventPostponed" if st == "POSTPONED" else "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "location": {"@type": "StadiumOrArena", "name": v["n"],
                     "address": {"@type": "PostalAddress", "addressCountry": v["cc"]}},
        "homeTeam": {"@type": "SportsTeam", "name": h_ar},
        "awayTeam": {"@type": "SportsTeam", "name": a_ar},
        "organizer": {"@type": "SportsOrganization", "name": comp},
    })
