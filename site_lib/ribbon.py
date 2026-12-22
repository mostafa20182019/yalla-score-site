# -*- coding: utf-8 -*-
"""«الأهداف والبطاقات على خط الدقائق» - a finished match's goals and cards laid
on one line of minutes, the home side above it and the away side under it
(2026-12-03, item 53 of the rival-sites review).

It is a picture of the events the page already lists, nothing more: it never
says which side «pressed» or «controlled» - the feed has no such number.

Bounded by what can be wrong:
  * only a FINISHED match whose goal list adds up to its score;
  * every event needs a minute that reads (45, 45+3, 105); one that does not
    and the whole ribbon is dropped, never drawn with a hole;
  * a stoppage-time minute sits AT 45 or 90 (or 105 / 120) - the mark carries
    the real minute in its text;
  * kicks of a shoot-out are not events of the match and are never here."""
from site_lib.method import how
from site_lib.matchdata import _side_of, tag_label
from site_lib.text import esc

NEAR = 7.0      # two goals of one side closer than this (in % of the line) - the second is lifted


def minute(mn):
    """'45+3' -> (45, 3); None when it does not read as a minute of a match."""
    base, _, add = str(mn or "").strip().partition("+")
    if not base.isdigit() or (add and not add.isdigit()):
        return None
    b, a = int(base), int(add or 0)
    if not 1 <= b <= 120 or a > 30:
        return None
    return b, a


def events(m, e, flipped):
    """{"h": {"g": [...], "c": [...]}, "a": {...}, "end": 90 | 120} or None."""
    if (m.get("status") or "").upper() != "FINISHED" or not e:
        return None
    try:
        hs, as_ = int(m.get("home_score")), int(m.get("away_score"))
    except (TypeError, ValueError):
        return None
    sd = _side_of(flipped)
    out = {"h": {"g": [], "c": []}, "a": {"g": [], "c": []}}
    top = 0
    for kind, rows in (("g", e.get("goals") or []), ("c", e.get("cards") or [])):
        for x in rows:
            s, mn = sd(x.get("side")), minute(x.get("minute"))
            if s not in ("h", "a") or mn is None:
                return None
            if kind == "c" and x.get("color") not in ("y", "r"):
                return None
            top = max(top, mn[0])
            out[s][kind].append({"b": mn[0], "a": mn[1], "player": (x.get("player") or "").strip(),
                                 "color": x.get("color") or "", "tag": x.get("tag") or ""})
    if len(out["h"]["g"]) != hs or len(out["a"]["g"]) != as_:
        return None
    if not (out["h"]["g"] or out["a"]["g"] or out["h"]["c"] or out["a"]["c"]):
        return None
    out["end"] = 120 if top > 90 else 90
    return out


def _txt(ev):
    return f'{ev["b"]}+{ev["a"]}' if ev["a"] else str(ev["b"])


def _pct(ev, end):
    return round(min(ev["b"], end) * 100.0 / end, 1)


def _row(side, end, cls):
    out, last = [], None
    for g in sorted(side["g"], key=lambda x: (x["b"], x["a"])):
        p = _pct(g, end)
        up = last is not None and p - last[0] < NEAR and not last[1]
        last = (p, up)
        who = f'{g["player"]} ' if g["player"] else ""
        tag = f' ({tag_label(g["tag"])})' if g["tag"] else ""
        out.append(f'<span class="rb-e rb-g{" rb-up" if up else ""}" style="inset-inline-start:{p}%" '
                   f'title="{esc(who)}{_txt(g)}{esc(tag)}"><i></i><small dir="ltr">{_txt(g)}</small></span>')
    for c in sorted(side["c"], key=lambda x: (x["b"], x["a"])):
        col = "rb-r" if c["color"] == "r" else "rb-y"
        who = f'{c["player"]} ' if c["player"] else ""
        out.append(f'<span class="rb-e rb-c {col}" style="inset-inline-start:{_pct(c, end)}%" '
                   f'title="{esc(who)}{_txt(c)}"><i></i></span>')
    return f'<div class="rb-row {cls}">{"".join(out)}</div>'


def ribbon_html(m, e, flipped, h_ar, a_ar):
    ev = events(m, e, flipped)
    if not ev:
        return ""
    end = ev["end"]
    ticks = [0, 45, 90] + ([105, 120] if end == 120 else [])
    axis = "".join(f'<span style="inset-inline-start:{round(t * 100.0 / end, 1)}%">{t}</span>' for t in ticks)
    n_g = len(ev["h"]["g"]) + len(ev["a"]["g"])
    n_c = len(ev["h"]["c"]) + len(ev["a"]["c"])
    label = f'خط دقائق المباراة: {n_g} هدف و{n_c} بطاقة'
    return (f'<section class="minfo rb" id="mp-ribbon"><h2>الأهداف والبطاقات على خط الدقائق</h2>'
            f'<div class="rb-box" role="img" aria-label="{esc(label)}">'
            f'<div class="rb-name"><bdi>{esc(h_ar)}</bdi></div>'
            + _row(ev["h"], end, "rb-h")
            + f'<div class="rb-axis">{axis}</div>'
            + _row(ev["a"], end, "rb-a")
            + f'<div class="rb-name"><bdi>{esc(a_ar)}</bdi></div></div>'
            '<p class="hintline rb-key"><span class="rb-k rb-kg"></span> هدف <span class="rb-k rb-ky"></span> بطاقة صفراء '
            '<span class="rb-k rb-kr"></span> بطاقة حمراء · ' + how("ribbon") + '</p></section>')
