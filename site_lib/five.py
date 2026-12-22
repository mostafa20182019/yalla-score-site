# -*- coding: utf-8 -*-
"""«أرقام من المباراة» - up to five numbers of ONE finished match, as short
lines and as an image (2026-12-03, item 47 of the rival-sites review: the
stats bars are read on the page, but nobody shares a bar chart; a card of
five numbers is what the rivals post after a match).

Every line is a number the site already holds for this match - the stats row
(data/match_stats.json) and the match's own events - and nothing is compared
with another match:
  * an event line is written only when the goal list adds up to the score
    (a list with a goal missing would name the wrong «first goal»);
  * a card counts only by its plain colour; an entry with any other colour
    code drops the cards line (never a guess at a second yellow);
  * «هدف من بديل» needs the scorer's own side to have brought him ON;
  * under MIN_LINES lines there is no block.
The markup is the pre-match facts' (.pf / .pf-l), so the «شارك كصورة» button
and shot_js's facts image work on it unchanged."""
from site_lib.method import how
from site_lib.matchdata import _side_of
from site_lib.text import esc

MIN_LINES = 3
MAX_LINES = 5
MAX_STATS = 3            # then the events, then what is left of the stats
LATE_FROM = 76
OWN_GOAL = "عكسية"


def _minute(mn):
    try:
        return int(str(mn).split("+")[0].strip())
    except (TypeError, ValueError):
        return None


def _num(v):
    return f"{v:.2f}" if isinstance(v, float) else str(v)


def stat_lines(row, h_ar, a_ar):
    if not row or row.get("status") != "ok":
        return []
    h, a = row.get("h") or {}, row.get("a") or {}
    both = lambda k: h.get(k) is not None and a.get(k) is not None      # noqa: E731
    out = []
    if both("shots") and both("sot"):
        out.append(f"التسديدات: {h_ar} {h['shots']} منها {h['sot']} على المرمى، {a_ar} {a['shots']} منها {a['sot']} على المرمى.")
    if both("poss") and h["poss"] + a["poss"] == 100:
        out.append(f"الاستحواذ: {h_ar} {h['poss']}%، {a_ar} {a['poss']}%.")
    if both("xg"):
        out.append(f"الأهداف المتوقعة (xG): {h_ar} {_num(float(h['xg']))}، {a_ar} {_num(float(a['xg']))}.")
    if both("big") and (h["big"] or a["big"]):
        out.append(f"الفرص الخطيرة: {h_ar} {h['big']}، {a_ar} {a['big']}.")
    return out


def event_lines(m, e, flipped, h_ar, a_ar):
    if not e:
        return []
    sd = _side_of(flipped)
    name = {"h": h_ar, "a": a_ar}
    out = []
    goals = [(sd(g.get("side")), (g.get("player") or "").strip(), g.get("tag") or "", _minute(g.get("minute")),
              str(g.get("minute") or "")) for g in e.get("goals") or []]
    try:
        hs, as_ = int(m.get("home_score")), int(m.get("away_score"))
    except (TypeError, ValueError):
        return []
    whole = (sum(1 for g in goals if g[0] == "h") == hs and sum(1 for g in goals if g[0] == "a") == as_
             and all(g[1] and g[3] is not None for g in goals))
    if whole and goals:
        first = min(goals, key=lambda g: g[3])
        if sum(1 for g in goals if g[3] == first[3]) == 1:       # two goals in one minute: the order is not ours to say
            who = f"{first[1]} ({name[first[0]]})" if first[2] != OWN_GOAL else f"{first[1]} بالخطأ في مرماه لصالح {name[first[0]]}"
            out.append(f"الهدف الأول: {who} في الدقيقة {first[4]}.")
        came = {}
        for s in e.get("subs") or []:
            side, who, mn = sd(s.get("side")), (s.get("in") or "").strip(), _minute(s.get("minute"))
            if side in name and who and mn is not None:
                came[(side, who)] = (mn, str(s.get("minute")))
        subs = []
        for side, who, tag, mn, _txt in goals:
            on = came.get((side, who))
            if tag != OWN_GOAL and on and on[0] <= mn and (who, side) not in [(x[0], x[1]) for x in subs]:
                subs.append((who, side, on[1]))
        if len(subs) == 1:
            out.append(f"هدف من بديل: {subs[0][0]} ({name[subs[0][1]]}) سجّل بعد نزوله في الدقيقة {subs[0][2]}.")
        elif len(subs) > 1:
            out.append("أهداف من البدلاء: " + "، ".join(f"{w} ({name[s]})" for w, s, _ in subs) + ".")
        late = sum(1 for g in goals if g[3] >= LATE_FROM)
        if late and len(goals) > 1:
            out.append(f"أهداف بعد الدقيقة 75: {late} من {len(goals)}.")
    cards = [(c.get("color") or "") for c in e.get("cards") or []]
    if cards and all(c in ("y", "r") for c in cards):
        y, r = cards.count("y"), cards.count("r")
        out.append(f"البطاقات: {y} صفراء، {r} حمراء." if r else f"البطاقات الصفراء: {y}.")
    return out


def lines(m, row, e, flipped, h_ar, a_ar):
    st, ev = stat_lines(row, h_ar, a_ar), event_lines(m, e, flipped, h_ar, a_ar)
    out = st[:MAX_STATS] + ev
    out = (out + st[MAX_STATS:])[:MAX_LINES]
    return out if len(out) >= MIN_LINES else []


def five_html(m, row, e, flipped, h_ar, a_ar, shot_attrs="", shot_btn=""):
    ls = lines(m, row, e, flipped, h_ar, a_ar)
    if not ls:
        return ""
    n = len(ls)
    return (f'<section class="minfo pf five" id="mp-five"{shot_attrs}>'
            f'<div class="shot-h"><h2>{n} أرقام من مباراة {esc(h_ar)} و{esc(a_ar)}</h2>{shot_btn}</div><ul class="pf-l">'
            + "".join(f"<li>{esc(x)}</li>" for x in ls)
            + '</ul><p class="pd-note">المصدر: 365scores · ' + how("five") + '</p></section>')
