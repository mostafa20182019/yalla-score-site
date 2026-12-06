# -*- coding: utf-8 -*-
"""«الغيابات قبل المباراة»: the players the feed lists as out of a coming match
(2026-12-03, item 65 of the rival-sites review).

Rival sites print this from news desks. Ours comes from the same feed as the
match itself: its page of a coming game lists each side's missing players -
injured (with the injury and an expected return), suspended (a red card or
yellow cards), or doubtful. fetch_data.fetch_upcoming_missing keeps them in
data/missing.json for the matches of the next two days.

It is the feed's statement, not ours, and the page says so. Bounded by what
can be wrong:
  * only a match still to be played, and only a list read in the last
    FRESH_H hours - an old list is not shown at all;
  * the pair exactly as the feed has it (home, away, day): the return leg is
    another match;
  * a reason is printed only when it is Arabic text of the feed or one of the
    feed's fixed codes; an expected return only in a form we can read
    (`back_ar`); anything else is left out, never guessed;
  * a doubtful player is listed apart: «مشكوك في مشاركته», he may play.
The older block «من غاب عن التشكيل المعتاد» (matchdata.absence_block) is a
different fact - computed from the announced eleven - and stays as it is."""
import datetime
import re

from site_lib.arabic import _AR_MONTHS
from site_lib.matchdata import _gnorm
from site_lib.names import ar_team
from site_lib.text import esc

FRESH_H = 36            # a list older than this is not shown
MAX_ROWS = 12           # a side, per group

_IDX = {}
_EN_MONTH = {m: i for i, m in enumerate(
    ["", "january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"]) if m}
_PART = {"early": "أوائل", "mid": "منتصف", "late": "أواخر"}
_SUS = {1: "موقوف: بطاقة حمراء", 2: "موقوف: تراكم البطاقات الصفراء"}


def _arabic(s):
    return bool(s) and any("؀" <= ch <= "ۿ" for ch in s) and not re.search(r"[A-Za-z]", s)


def back_ar(ret):
    """The feed's expected return in our words, or "" when it is not a form we
    know. The feed mixes Arabic phrases with English ones."""
    r = " ".join(str(ret or "").split())
    if not r:
        return ""
    m = re.fullmatch(r"(Early|Mid|Late) ([A-Za-z]+) (20\d\d)", r)
    if m and m.group(2).lower() in _EN_MONTH:
        return f"{_PART[m.group(1).lower()]} {_AR_MONTHS[_EN_MONTH[m.group(2).lower()]]} {m.group(3)}"
    if r == "About a week":
        return "خلال أسبوع تقريبًا"
    m = re.fullmatch(r"About (\d)-(\d) weeks", r)
    if m and m.group(1) == "1" and m.group(2) == "2":
        return "خلال أسبوع إلى أسبوعين"
    if m and int(m.group(1)) < int(m.group(2)):
        return f"خلال {m.group(1)} إلى {m.group(2)} أسابيع"
    if r.startswith("أنهى الموسم"):
        return "انتهى موسمه"
    if r.startswith("عاد إلى تدريبات"):
        return "عاد إلى التدريبات"
    return ""


def why_ar(p):
    """One short reason for a missing player, or "" when the feed gives none we can print."""
    if p.get("k") == "sus":
        return _SUS.get(p.get("sus"), "موقوف")
    why = " ".join(str(p.get("why") or "").split())
    if p.get("k") == "inj":
        return why if _arabic(why) else "إصابة"
    return ""


def setup(items, now=None):
    """Index the lists once a build. Returns how many matches have a fresh one."""
    _IDX.clear()
    now = now or datetime.datetime.now(datetime.timezone.utc)
    for e in items or []:
        ms = e.get("missing") or {}
        if not (ms.get("h") or ms.get("a")) or not e.get("home") or not e.get("away") or not e.get("date"):
            continue
        try:
            at = datetime.datetime.fromisoformat(str(e.get("at")))
            if at.tzinfo is None:
                continue
        except Exception:  # noqa: BLE001 - an entry with no readable time is not fresh
            continue
        if not (datetime.timedelta(0) <= now - at <= datetime.timedelta(hours=FRESH_H) or at > now):
            continue
        h, a = _gnorm(ar_team(e["home"])), _gnorm(ar_team(e["away"]))
        _IDX[(f"{h}|{a}", str(e["date"])[:10])] = dict(ms, at=at)
    return len(_IDX)


def for_match(m):
    if (m.get("status") or "").upper() in ("FINISHED", "LIVE", "IN_PLAY", "PAUSED"):
        return None
    h, a = _gnorm(ar_team(m.get("home"))), _gnorm(ar_team(m.get("away")))
    return _IDX.get((f"{h}|{a}", str(m.get("kickoff") or "")[:10]))


_LATIN = __import__("re").compile(r"[A-Za-z]{3,}")


def _rows(ps):
    out = []
    # a name the feed has not put into Arabic is not printed (2026-12-06:
    # «Geoffrey Kondogbia» beside «كوندوجبيا» on one page - the same player
    # twice, once in English; the deploy gate stopped every publish for hours)
    ps = [p for p in ps if not _LATIN.search(str(p.get("n") or ""))]
    for p in ps[:MAX_ROWS]:
        name = " ".join(str(p.get("n") or "").split())
        if not name:
            continue
        why, back = why_ar(p), ("" if p.get("doubt") or p.get("k") == "sus" else back_ar(p.get("ret")))
        tail = "".join([f' <span class="ms-w">{esc(why)}</span>' if why else "",
                        f' <small>العودة المتوقعة: {esc(back)}</small>' if back and back not in ("انتهى موسمه", "عاد إلى التدريبات")
                        else (f' <small>{esc(back)}</small>' if back else "")])
        out.append(f'<li><bdi>{esc(name)}</bdi>{tail}</li>')
    return out


def _side(label, ps):
    out_ = _rows([p for p in ps if not p.get("doubt")])
    dbt = _rows([p for p in ps if p.get("doubt")])
    if not out_ and not dbt:
        return ""
    return (f'<div class="abs-club"><h3>{esc(label)}</h3>'
            + (f'<p><b>غائبون:</b></p><ul class="ms-l">{"".join(out_)}</ul>' if out_ else "")
            + (f'<p><b>مشكوك في مشاركتهم:</b></p><ul class="ms-l">{"".join(dbt)}</ul>' if dbt else "")
            + '</div>')


def missing_html(m, h_ar, a_ar):
    """The block, or "" when the match has no fresh list."""
    ms = for_match(m)
    if not ms:
        return ""
    sides = _side(h_ar, ms.get("h") or []) + _side(a_ar, ms.get("a") or [])
    if not sides:
        return ""
    at = ms["at"].astimezone(datetime.timezone(datetime.timedelta(hours=2)))
    stamp = f"{at.day} {_AR_MONTHS[at.month]}، {at:%H:%M}"
    return ('<section class="minfo absences" id="mp-missing"><h2>الغيابات قبل المباراة</h2>' + sides
            + f'<p class="pd-note">القائمة كما وردت في بيانات المباراة حتى {stamp} بتوقيت القاهرة. '
              'قد تتغيّر قبل إعلان التشكيل، والمشكوك في مشاركته قد يلعب.</p></section>')
