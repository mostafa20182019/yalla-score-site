"""The site's /m/ page for a live-feed game.

The live payload (worker /live.json, the goal and whistle dispatches) carries
the 365scores game id. Arab leagues are built under that id, but the European
leagues' pages are built under football-data's id - so /m/<365 id> of a
Premier League game is a 404 (2026-12-06: the Tottenham x Arsenal push opened
«الصفحة غير موجودة»; the page was /m/560672, the push said the 365 id).

The pairing is the one LIVE_JS paints rows with: both Arabic names (either
order - the sources can disagree on who is at home) and the same day.
"""
from site_lib.config import SITE_BASE, load
from site_lib.names import _gnorm, ar_team

# LIVE_JS norm()'s two spelling folds (the reader's spelling = the feed's)
_FOLDS = (("غلطهسراي", "جلطهسراي"), ("الهلال(الرديف)", "الهلالالسوداني"))


def _n(s):
    s = _gnorm(s).replace(" ", "")
    for a, b in _FOLDS:
        s = s.replace(a, b)
    return s


def page_id(g, matches=None):
    """The match_id whose page shows game `g`, or None when matches.json
    cannot tell (not in it, or two rows fit)."""
    rows = load("matches.json") if matches is None else matches
    gid = str(g.get("id") or "")
    if gid and any(str(m.get("match_id")) == gid for m in rows):
        return gid
    pair = {_n(g.get("h")), _n(g.get("a"))}
    day = g.get("d") or ""
    hits = [m for m in rows
            if m.get("match_id") and {_n(ar_team(m.get("home"))), _n(ar_team(m.get("away")))} == pair
            and (not day or not m.get("kickoff") or m["kickoff"] == day)]
    return str(hits[0]["match_id"]) if len(hits) == 1 else None


def page_url(g, matches=None):
    """Full URL of the game's page. A game outside matches.json (an older one,
    or a run without data) keeps its own id: the archive builds Arab-league
    pages under the 365 id, so that link is right for them."""
    pid = page_id(g, matches) or str(g.get("id") or "")
    return f"{SITE_BASE}/m/{pid}" if pid else f"{SITE_BASE}/"
