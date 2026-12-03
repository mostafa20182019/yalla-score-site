# -*- coding: utf-8 -*-
"""«تابع فريقك» (2026-11-19, the user's ask after the fourth AdSense answer:
«محتوى يخلى المستخدم يرجعلك تانى»): a visitor picks his clubs (four at most).

Nothing is stored with us: the choice lives in the visitor's browser
(snippets/follow_js.html, localStorage). The build only prepares what that
script shows:

  STAR             the header's star, on every page (2026-11-29)
  pick_dialog_html()  its dialog's frame, in every page's foot; the leagues
                   and clubs are NOT in the page - pick_data_js() puts them
                   in app.js, once, cached
  my_block_html()  one club's block, written by the club builder to
                   /my/<slug>.json from the very rows its /team/<slug> page
                   prints (so it can never say something the club page does
                   not)

The block is SMALL on purpose (site review, the same evening: the first one
was 433 px tall and pushed the day's matches off the first screen - the home
page is the matches tab): one header line, ONE match row, one news line.
"""
import json

from site_lib.clubs import TEAM_PAGES
from site_lib.text import esc

# the five leagues of the dialog, in its order (user, 2026-11-26: «نحط هنا اكتر
# خمس دوريات مميزة واليوزر يضغط على الدورى يفتحله popup فيها فرق الدورى ده»);
# every other club page - the national teams, a club of another league - sits
# under the last button
PICK_LEAGUES = (("Egyptian Premier League", "egypt", "الدوري المصري"),
                ("Saudi Pro League", "saudi", "الدوري السعودي"),
                ("Premier League", "england", "الدوري الإنجليزي"),
                ("Primera Division", "spain", "الدوري الإسباني"),
                ("Turkish Super Lig", "turkey", "الدوري التركي"))
PICK_OTHER = ("other", "منتخبات وأندية أخرى")


def pick_groups():
    """[(key, label, [club pages])] - every club page in exactly one group,
    a group with no club left out. Only a club with a page can be followed
    (its page, its matches and its notifications hang on the slug)."""
    own = {lg for lg, _k, _l in PICK_LEAGUES}
    out = [(k, label, [tp for tp in TEAM_PAGES if tp["league"] == lg]) for lg, k, label in PICK_LEAGUES]
    out.append((PICK_OTHER[0], PICK_OTHER[1], [tp for tp in TEAM_PAGES if tp["league"] not in own]))
    return [g for g in out if g[2]]


# The header's star (user, 2026-11-29: «احط نجمة ولما اضغط عليها يظهرلى بعض
# الدوريات popup واختار منهم الفرق المميزة لى واستغنى عن الجزء اللى تحت»):
# drawn as the bell is, [hidden] until follow_js finds storage it can use,
# filled (.is-on) while the reader follows a club.
STAR = ('<button type="button" class="my-star head-bell" hidden aria-haspopup="dialog" aria-pressed="false" '
        'aria-label="فرقك المفضلة" title="فرقك المفضلة">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="bell-fill" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linejoin="round" '
        'd="M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8L3.5 9.7l5.9-.8z"/></svg></button>')


def pick_dialog_html(push=True):
    """The dialog's frame: his clubs, the leagues as tabs, the tapped
    league's clubs, the notifications line. follow_js fills the three lists
    from window.__pick. The notifications button is in the page itself:
    push_js wires every .push-btn when it runs, before the dialog is filled."""
    return ('<div id="myDlg" class="pick-box" role="dialog" aria-modal="true" aria-labelledby="myDlgT" hidden>'
            '<div class="pick-in"><div class="pick-hd"><div><h2 id="myDlgT" class="pick-t">⭐ فرقك المفضلة</h2>'
            '<p id="myDlgS" class="pick-s"></p></div>'
            '<button type="button" class="pick-x" data-dlg-x aria-label="إغلاق">×</button></div>'
            '<div class="pick-mine" hidden></div>'
            '<div class="pick-tabs" role="tablist" aria-label="الدوريات"></div>'
            '<div class="pick-ls mp-dlg"></div>'
            # what following gives: shown once a club is marked; the bell
            # beside it is push_js's own button, so the line and the real
            # state of the notifications never disagree
            # (no button without a VAPID key: a site with no push carries no push markup)
            '<p id="myNote" class="mp-note" hidden><span class="mp-note-t">ستصلك إشعارات مباريات هذه الفرق.</span>'
            + ('<button type="button" class="push-btn follow-push mp-push" hidden aria-pressed="false">'
               '<span class="push-lbl">فعّل الإشعارات</span></button>' if push else "") + '</p>'
            '<div class="pick-ft"><span class="pick-n"></span>'
            '<button type="button" class="pick-go" data-dlg-x>تم</button></div></div></div>')


def pick_data_js():
    """window.__pick = [[key, label, [[slug, name], ...]], ...] - the dialog's
    leagues and clubs, written once into app.js."""
    data = [[k, label, [[tp["slug"], tp["name"]] for tp in clubs]] for k, label, clubs in pick_groups()]
    # a club's name as the reader sees it (clubs.DISPLAY_SPELLINGS): names only here
    from site_lib.shell import show_names
    return show_names("window.__pick=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";")


def my_block_html(name, slug, crest, chip, row, news, calc=None):
    """The followed club's block. chip = a few words on where the club stands
    («المركز 2 · 20 نقطة») or ""; row = ONE of the club page's own match rows
    (HTML: its next match, else its last result) or ""; news = [{"href",
    "title"}, ...] - the first one is shown, on one line."""
    img = (f'<img class="my-crest" src="{esc(crest)}" alt="" width="28" height="28">' if crest else "")
    first = news[0] if news else None
    return ('<section class="minfo my-box">'
            '<div class="my-h">'
            f'<a class="my-name" href="/team/{esc(slug)}.html">{img}<span class="my-lbl">فريقك</span><b>{esc(name)}</b></a>'
            + (f'<span class="my-chip">{esc(chip)}</span>' if chip else "")
            + '<button type="button" class="my-x" data-my-x aria-label="إلغاء متابعة ' + esc(name) + '">إلغاء</button>'
            '</div>'
            + (f'<div class="mlist">{row}</div>' if row else "")
            + (f'<a class="my-n" href="{esc(first["href"])}">{esc(first["title"])}</a>' if first else "")
            + (f'<a class="my-calc" href="{esc(calc["href"])}">{esc(calc["label"])} ←</a>' if calc else "")
            + '</section>')


def my_json(html, ko=""):
    """ko = when the club plays next ("2026-11-28 18:00", "" = nothing
    scheduled): a reader who follows several clubs sees the one that plays
    soonest first (2026-11-26)."""
    return json.dumps({"html": html, "ko": ko}, ensure_ascii=False)
