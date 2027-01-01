# -*- coding: utf-8 -*-
"""A cup's stage as its own page: /fixtures/<slug>/round-of-16 (2027-01-01).

The league rounds have had pages since 2026-11-27 (site_lib/rounds.py); a cup
numbers nothing - its rounds are NAMED («دور الـ 16») - so Egypt's and Saudi
Arabia's cups had one page for the whole season. The owner, 2027-01-01:
«صفحات جولات لكأس مصر وكأس الملك ... يلا نعمل دول».

Everything is computed from the stage's own rows; pure functions, the writer
is site_pages/cupstages.py. What a stage says that a league round cannot: who
went THROUGH, and on what (a shoot-out included)."""
from site_lib.competitions import COMP_SLUG, COMP_TV
from site_lib.config import REF_TODAY
from site_lib.dates import fmt_day
from site_lib.names import ar_team_in, comp_label
from site_lib.rounds import COMING_INDEX_D, TITLE_MAX, _counts, _span, state
from site_lib.stats import _cnt
from site_lib.tables import relisted

CUP_COMPS = ("Egypt Cup", "Saudi King Cup")
# the feed's label -> (URL piece, the stage before the cup's name, matches in a
# whole stage or None). A label not listed here gets no page, and the FINAL is
# one match: its page is the match page.
STAGES = {
    "تصفيات": ("qualifying", "تصفيات {cup}", None),
    "دور الـ 64": ("round-of-64", "دور الـ 64 من {cup}", 32),
    "دور الـ 32": ("round-of-32", "دور الـ 32 من {cup}", 16),
    "دور الـ 16": ("round-of-16", "دور الـ 16 من {cup}", 8),
    "ربع النهائي": ("quarter-final", "ربع نهائي {cup}", 4),
    "نصف النهائي": ("semi-final", "نصف نهائي {cup}", 2),
}
ORDER = list(STAGES)


def _key(label):
    """The feed's label in the one spelling STAGES uses, or None."""
    s = " ".join(str(label or "").split()).replace("دور ال ", "دور الـ ").replace("دور الـ", "دور الـ ")
    s = " ".join(s.split())
    s = {"الدور ربع النهائي": "ربع النهائي", "الدور نصف النهائي": "نصف النهائي",
         "دور الـ 8": "ربع النهائي", "دور الـ 4": "نصف النهائي"}.get(s, s)
    return s if s in STAGES else None


def stage_url(comp, key):
    return f"/fixtures/{COMP_SLUG[comp]}/{STAGES[key][0]}.html"


def stage_name(comp, key):
    """«دور الـ 16 من كأس مصر»."""
    return STAGES[key][1].format(cup=comp_label(comp))


def stages(comp, fx, rows=None):
    """[(key, matches)] in playing order. The feed's own stages, without the
    postponed rows it listed again (tables.relisted); a stage it no longer
    lists comes back from the season's results (`rows`) when it is WHOLE."""
    if comp not in CUP_COMPS or comp not in COMP_SLUG:
        return []
    ghost, by = relisted(fx), {}
    for r in (fx or {}).get("rounds") or []:
        k = _key(r.get("label"))
        ms = [m for m in r.get("matches") or [] if m.get("match_id") not in ghost]
        if k and len(ms) > 1:
            by[k] = ms
    old = {}
    for m in rows or []:
        k = _key(m.get("stage"))
        if k and k not in by and (m.get("status") or "").upper() == "FINISHED" and m.get("home_score") is not None:
            old.setdefault(k, {})[str(m.get("match_id"))] = m
    for k, ms in old.items():
        if STAGES[k][2] and len(ms) == STAGES[k][2]:
            by[k] = list(ms.values())
    return [(k, by[k]) for k in ORDER if k in by]


def through(comp, ms):
    """[(winner, on penalties?)] of the played ties, in playing order. A level
    score with no shoot-out on record names nobody, and a pair that meets
    twice (two legs) is not decided by one match."""
    pairs = [frozenset((m.get("home"), m.get("away"))) for m in ms]
    out = []
    for m in sorted(_counts(ms)[1], key=lambda m: (m.get("kickoff") or "", m.get("koff_time") or "")):
        if pairs.count(frozenset((m.get("home"), m.get("away")))) != 1:
            continue
        h, a, pens = int(m["home_score"]), int(m["away_score"]), False
        if h == a:
            if m.get("home_pens") is None or m.get("away_pens") is None or m["home_pens"] == m["away_pens"]:
                continue
            h, a, pens = int(m["home_pens"]), int(m["away_pens"]), True
        out.append((ar_team_in(m["home"] if h > a else m["away"], comp), pens))
    return out


def title(comp, key, ms):
    nm, st = stage_name(comp, key), state(ms)
    opts = {"coming": (f"مواعيد مباريات {nm} والقنوات الناقلة", f"مواعيد مباريات {nm}"),
            "on": (f"نتائج {nm} والمباريات المتبقية", f"نتائج {nm}"),
            "done": (f"نتائج {nm} والفرق المتأهلة", f"نتائج {nm}")}[st]
    return next((t for t in opts if len(t) <= TITLE_MAX), opts[-1])


def _games(n):
    return _cnt(n, "مباراة واحدة", "مباراتان", "مباريات", "مباراة")


def intro(comp, key, ms):
    nm, st = stage_name(comp, key), state(ms)
    live, done = _counts(ms)
    d1, d2 = _span(live or ms)
    when = (f"يوم {fmt_day(d1)}" if d1 == d2 else f"من {fmt_day(d1)} إلى {fmt_day(d2)}") if d1 else ""
    if st == "coming":
        out = f"مباريات {nm} {when}: {_games(len(live or ms))}."
    elif st == "on":
        out = f"لُعبت {_games(len(done))} من {nm}. المتبقي: {_games(len(live) - len(done))}."
    else:
        out = f"انتهت مباريات {nm} ({when}): {_games(len(live))}."
    goals = sum(int(m["home_score"]) + int(m["away_score"]) for m in done)
    if goals:
        out += f" عدد الأهداف: {goals}."
    pens = sum(1 for _, p in through(comp, ms) if p)
    if pens:
        out += f" حُسمت {_games(pens)} بركلات الترجيح."
    return out


def through_line(comp, ms):
    """«بيراميدز، الأهلي (بركلات الترجيح)» or ''."""
    return "، ".join(t + (" (بركلات الترجيح)" if p else "") for t, p in through(comp, ms))


def faq(comp, key, ms):
    nm = stage_name(comp, key)
    live, done = _counts(ms)
    todo = sorted((m for m in live if m not in done and m.get("kickoff")), key=lambda m: m["kickoff"])
    out = []
    if todo:
        d1, d2 = todo[0]["kickoff"][:10], todo[-1]["kickoff"][:10]
        out.append((f"متى المباريات المتبقية من {nm}؟" if done else f"متى مباريات {nm}؟",
                    f"تقام يوم {fmt_day(d1)}." if d1 == d2 else f"تبدأ يوم {fmt_day(d1)}. تنتهي يوم {fmt_day(d2)}."))
    who = through_line(comp, ms)
    if who:
        out.append((f"من تأهل من {nm}؟", who + "."))
    if todo and COMP_TV.get(comp):
        out.append((f"ما القناة الناقلة لمباريات {nm}؟", f"{COMP_TV[comp]} في المنطقة العربية."))
    return out


def near(ms):
    """A stage to come is advertised only this near (rounds.COMING_INDEX_D)."""
    from datetime import date
    first = min((str(m.get("kickoff") or "")[:10] for m in _counts(ms)[0] if m.get("kickoff")), default="")
    try:
        return (date.fromisoformat(first) - date.fromisoformat(REF_TODAY[:10])).days <= COMING_INDEX_D
    except ValueError:
        return False


def hub_links(comp, fx, rows=None):
    """[(url, name)] of every stage page of the cup, the newest first."""
    return [(stage_url(comp, k), stage_name(comp, k)) for k, _ in reversed(stages(comp, fx, rows))]
