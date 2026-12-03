# -*- coding: utf-8 -*-
"""«مسار البطولة» - a cup's knockout rounds side by side on its fixtures page
(2026-12-03, item 55 of the rival-sites review).

Built from the feed's own stages (a round with a `label`): one column a round,
one box a tie, the winner in bold.

Bounded by what can be wrong:
  * the columns are the LAST labelled rounds whose number of matches keeps
    falling (32 -> 16 -> 8...). A qualifying round before them is not a
    column;
  * every round must be single-match ties: a pair that meets twice in a round
    (home and away legs) and there is no bracket at all - an aggregate is not
    in the feed;
  * a tie has a winner only when it is FINISHED and the score, or the
    shoot-out the feed gives, separates the two. A drawn match with no
    shoot-out in the feed shows its score and no winner;
  * who meets whom NEXT is never guessed: a tie sits beside the tie its
    winner went to only once the feed has announced that later match. Ties
    with no announced next match keep the feed's own order, and no line is
    drawn between boxes."""
from site_lib.text import esc

MIN_ROUNDS = 2


def columns(rounds):
    """The knockout rounds [{label, matches}] to draw, or []."""
    lab = [r for r in rounds or [] if r.get("label") and r.get("matches")]
    keep = []
    for r in reversed(lab):
        if keep and len(r["matches"]) <= len(keep[0]["matches"]):
            break
        keep.insert(0, r)
    if len(keep) < MIN_ROUNDS:
        return []
    for r in keep:
        pairs = [frozenset((m.get("home"), m.get("away"))) for m in r["matches"]]
        if len(set(pairs)) != len(pairs) or any(len(p) != 2 or None in p for p in pairs):
            return []
    return keep


def winner(m):
    """'h' / 'a' / None."""
    if (m.get("status") or "").upper() != "FINISHED":
        return None
    try:
        hs, as_ = int(m.get("home_score")), int(m.get("away_score"))
    except (TypeError, ValueError):
        return None
    if hs != as_:
        return "h" if hs > as_ else "a"
    try:
        hp, ap = int(m.get("home_pens")), int(m.get("away_pens"))
    except (TypeError, ValueError):
        return None
    return None if hp == ap else "h" if hp > ap else "a"


def ordered(cols):
    """Each column's matches, a tie beside the announced tie its sides went to."""
    key = lambda m: (m.get("kickoff") or "", m.get("koff_time") or "", str(m.get("match_id")))   # noqa: E731
    out = [sorted(cols[-1]["matches"], key=key)]
    for c in reversed(cols[:-1]):
        nxt = out[0]
        slot = {}
        for i, n in enumerate(nxt):
            slot[n.get("home")] = (i, 0)
            slot[n.get("away")] = (i, 1)

        def where(m):
            w = winner(m)
            side = m.get("home") if w == "h" else m.get("away") if w == "a" else None
            cands = [side] if side else [m.get("home"), m.get("away")]
            hit = [slot[t] for t in cands if t in slot]
            return (0,) + hit[0] if hit else (1, 0, 0)
        out.insert(0, sorted(c["matches"], key=lambda m: where(m) + key(m)))
    return out


def _box(m, name, link):
    w = winner(m)
    fin = (m.get("status") or "").upper() == "FINISHED" and m.get("home_score") is not None
    pens = m.get("home_pens") is not None and m.get("away_pens") is not None
    rows = []
    for s in ("h", "a"):
        side = "home" if s == "h" else "away"
        sc = ""
        if fin:
            sc = f'<b class="bk-s">{int(m[side + "_score"])}</b>'
            if pens and int(m["home_score"]) == int(m["away_score"]):
                sc = f'<small class="bk-p">({int(m[side + "_pens"])})</small>' + sc
        rows.append(f'<div class="bk-t{" bk-w" if w == s else ""}"><bdi>{esc(name(m.get(side)))}</bdi>{sc}</div>')
    foot = "" if fin else f'<small class="bk-d">{esc(link.get("when") or "")}</small>'
    inner = "".join(rows) + foot
    href = link.get("href")
    return f'<a class="bk-m" href="{href}">{inner}</a>' if href else f'<div class="bk-m">{inner}</div>'


def bracket_html(rounds, label, name, link_of, enrich=None):
    """name(raw) -> the side's name on the page; link_of(m) -> {"href", "when"};
    enrich(m) -> the fullest copy of the match we hold (the shoot-out lives on the match page's copy)."""
    cols = columns(rounds)
    if not cols:
        return ""
    if enrich:
        # only the shoot-out is taken from the other copy: the fixture keeps its own
        # date (a postponed match's page copy still carries the OLD one)
        def _full(m):
            o = enrich(m) or {}
            return dict(m, **{k: o[k] for k in ("home_pens", "away_pens") if o.get(k) is not None and m.get(k) is None})
        cols = [dict(c, matches=[_full(m) for m in c["matches"]]) for c in cols]
    cols_html = "".join(
        f'<div class="bk-col"><h3>{esc(c["label"])}</h3>' + "".join(_box(m, name, link_of(m)) for m in ms) + '</div>'
        for c, ms in zip(cols, ordered(cols)))
    return (f'<section class="minfo bk" id="fx-bracket"><h2>مسار {esc(label)}: الأدوار الإقصائية</h2>'
            f'<div class="bk-wrap">{cols_html}</div>'
            '<p class="hintline">الفائز بالخط العريض، وبين القوسين ركلات الترجيح. كل مباراة توضع بجوار مباراة الدور التالي '
            'التي تأهل إليها الفائز حين تُعلن. مباريات الأدوار التي لم تُعلن بعد لا تظهر. اسحب جانبًا لرؤية كل الأدوار.</p></section>')
