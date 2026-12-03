# -*- coding: utf-8 -*-
"""«من يفوز؟» - the readers' vote on a match still to be played (2026-12-03,
item 57 of the rival-sites review; kooora and yallakora both carry one).

The build only writes the block - three buttons and an empty results list,
[hidden] until snippets/vote_js.html finds it can work. The counting is the
Worker's (worker.js handleVote: D1 table match_votes, one row a match and a
choice; a day's votes over the whole site stop at VOTE_CAP, so a flood cannot
spend the store's write budget).

What it is and is not, said on the page: the visitors' votes, one a browser,
for fun - not a forecast of ours («توقّع» is not used: the model's predictions
are switched off, and this is not one). Voting closes at kick-off; a played
match shows nothing."""
import datetime

from site_lib.text import esc


def kickoff_ms(m):
    """The kick-off as epoch milliseconds (Cairo time), or None."""
    try:
        from zoneinfo import ZoneInfo
        dt = datetime.datetime.fromisoformat(f"{m['kickoff']}T{m['koff_time']}:00").replace(tzinfo=ZoneInfo("Africa/Cairo"))
        return int(dt.timestamp() * 1000)
    except Exception:  # noqa: BLE001 - no readable kick-off: no vote
        return None


def vote_html(m, mid, h_ar, a_ar):
    """The block for a match that is still to be played and has a kick-off
    time and a numeric id; "" otherwise."""
    if (m.get("status") or "").upper() in ("FINISHED", "LIVE", "IN_PLAY", "PAUSED", "POSTPONED", "CANCELLED"):
        return ""
    ko = kickoff_ms(m)
    if not ko or not str(mid).isdigit():
        return ""

    def row(p, label):
        return (f'<div class="vt-row" data-p="{p}"><span class="vt-l"><bdi>{esc(label)}</bdi></span>'
                f'<span class="vt-bar"><i></i></span><b class="vt-pc"></b></div>')
    return (f'<section class="minfo vote" id="mp-vote" data-mid="{int(mid)}" data-ko="{ko}" hidden>'
            '<h2>من يفوز؟</h2>'
            '<div class="vt-b">'
            f'<button type="button" data-p="h"><bdi>{esc(h_ar)}</bdi></button>'
            '<button type="button" data-p="d">تعادل</button>'
            f'<button type="button" data-p="a"><bdi>{esc(a_ar)}</bdi></button></div>'
            f'<div class="vt-r" hidden>{row("h", h_ar)}{row("d", "تعادل")}{row("a", a_ar)}</div>'
            '<p class="pd-note vt-n">تصويت زوار الجون للتسلية: صوت واحد من كل متصفح، ويُغلق مع انطلاق المباراة.</p>'
            '</section>')
