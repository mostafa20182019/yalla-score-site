# -*- coding: utf-8 -*-
"""«نظام البطولة» on a league's standings page (2026-12-03, item 60 of the
rival-sites review).

Unlike every other block of the site these lines are NOT computed: they are
facts about a competition's rules, written by hand in league_rules.json. A
wrong rule on the page is a wrong fact with our name on it, so:
  * a league is shown only when its entry carries the date the owner checked
    it (`"checked": "YYYY-MM-DD"`) - a drafted entry stays in the file;
  * the block says when it was checked;
  * the number of clubs a line states must be the number of clubs in the
    table the page shows (`teams`): a rule drafted for 20 clubs is not shown
    under a table of 18."""
import json
import os
import re

from site_lib.arabic import _AR_MONTHS
from site_lib.text import esc

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(HERE, "league_rules.json")
_DATA = None


def load(path=None, force=False):
    global _DATA
    if _DATA is None or force or path:
        try:
            with open(path or PATH, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:  # noqa: BLE001 - no file: no block anywhere
            d = {}
        if path:
            return d
        _DATA = d
    return _DATA


def checked(entry):
    """The date the owner checked the entry, as (y, m, d), or None."""
    m = re.fullmatch(r"(20\d\d)-(\d\d)-(\d\d)", str((entry or {}).get("checked") or ""))
    if not m or not (1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(3)) <= 31):
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def clubs_stated(facts):
    """The number of clubs the lines state («20 ناديًا»), or None."""
    for f in facts:
        m = re.search(r"(\d+) ناديًا", f)
        if m:
            return int(m.group(1))
    return None


def rules_html(comp, label, teams, data=None):
    """The block, or "" (no entry, not checked, or the table disagrees)."""
    e = (data if data is not None else load()).get(comp)
    when = checked(e) if isinstance(e, dict) else None
    facts = [str(f).strip() for f in (e or {}).get("facts") or [] if str(f).strip()] if when else []
    if not facts:
        return ""
    n = clubs_stated(facts)
    if n is not None and teams and n != teams:
        return ""
    y, mo, d = when
    return (f'<section class="minfo rules" id="lg-rules"><h2>نظام {esc(label)}</h2><ul class="rl-l">'
            + "".join(f"<li>{esc(f)}</li>" for f in facts)
            + f'</ul><p class="pd-note">قواعد البطولة كما راجعناها في {d} {_AR_MONTHS[mo]} {y}.</p></section>')
