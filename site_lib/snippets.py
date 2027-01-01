"""The page CSS and the <script>/<div> snippets read from site_src/.

Moved verbatim out of build_site.py (2026-09-26, tools/move_names.py):
source and comments exactly as they were there. Edit here; build_site
imports these back under the same names."""
from site_lib.clubs import LEGENDS
from site_lib.config import _src


# ---------------------------------------------------------------- styles
CSS = _src("style.css")
# static face-circle tiles: name tooltip via title/alt.
LEGENDS_HTML = "".join(
    f'<span class="lg-ava"><img src="{u}" alt="{n}" title="{n}" loading="lazy"'
    f' style="object-position:{p};transform:scale({z});transform-origin:{p}"></span>'
    for n, u, p, z in LEGENDS)
LEGENDS_CSS = _src("legends.css")
# progressive-enhancement: show one day at a time with prev/next (like the live app).
# Without JS, every day-section stays visible (crawlable).
ROUNDS_JS = _src("snippets/rounds_js.html")
# FotMob-style filter bar for the matches day view (user ask 2026-09-02):
# live-only, by-time (flat list sorted by kickoff, league label under each
# match) and a free-text team/league filter. Wired in MATCHES_JS. (An on-TV
# chip existed for a few hours on 2026-09-02; the user asked to remove it.)
FILTERS_HTML = (
    '<div id="mfilters" class="mfilters" hidden>'
    '<button type="button" class="mf-chip" data-f="live" aria-pressed="false"><span class="mf-dot"></span>مباشر</button>'
    '<button type="button" class="mf-chip" data-f="time" aria-pressed="false">⏱ حسب الوقت</button>'
    '<label class="mf-search"><span aria-hidden="true">🔍</span>'
    '<input type="search" id="mfQ" placeholder="فريق أو بطولة" autocomplete="off" aria-label="فلتر المباريات"></label>'
    '</div>')
MATCHES_JS = _src("snippets/matches_js.html")
# the camera button on a league heading of the day list: one image of that
# league's matches, drawn in the browser from the rows on screen (2026-11-24)
# /standings/<slug>: table · scorers · assists as tabs (2026-10-31)
ST_TABS_JS = _src("snippets/st_tabs_js.html")
# /standings/<slug>: «لعب / ف / ت / خ» open the team's matches (2026-11-01)
LT_GAMES_JS = _src("snippets/lt_games_js.html")
PITCH_JS = _src("snippets/pitch_js.html")     # the player card on the lineup pitch (2026-11-06)
# /goals: الكل · مصر · أوروبا chips (2026-11-02)
GOALS_JS = _src("snippets/goals_js.html")
H2H_RANGE_JS = _src("snippets/h2h_range_js.html")     # /h2h: last 5 / 10 / 15 / all (2027-01-01)
FBCOPY_JS = _src("snippets/fbcopy_js.html")
SHELF_JS = _src("snippets/shelf_js.html")
REELS_FEED_JS = _src("snippets/reels_feed_js.html")
VIDEO_JS = _src("snippets/video_js.html")
