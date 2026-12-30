# -*- coding: utf-8 -*-
"""The site's three touches of 2026-12-31 (the owner: «اعمل 1 و2 و3» of a
list of ideas for a nicer visit):

  1. the goal moment - LIVE_JS already popped the number; now the ROW lights
     up and the side that scored carries a ball for a few seconds (CSS in
     legends.css, the class is put on by live_js.html);
  2. the move between pages - a soft cross-fade on every visit inside the
     site, and from a match row to its page the two crests and the score
     travel to their place (cross-document View Transitions: Chrome/Edge
     126+, Safari 18.2+; any other browser opens the page as before). VT_JS
     goes in <head>: `pagereveal` fires before the first paint;
  3. the two clubs' colours behind the match page's top row (hero_tint).

Nothing here is read by a crawler and nothing changes a page's words.
"""

# The old page names the row that was pressed (pageswap), the new page names
# the row the reader comes BACK to (pagereveal); the match page's own top row
# is named in CSS. A name must be unique on a page, so it is put on one row
# only; the names of an earlier move are taken off first (a page kept by the
# browser's back cache would otherwise hold two rows under one name, and a
# name used twice cancels the move).
VT_JS = ("(function(){if(!('onpageswap' in window))return;"
         "var M=[];function clr(){M.forEach(function(x){x.style.viewTransitionName=''});M=[]}"
         "function nm(x,n){if(x){x.style.viewTransitionName=n;M.push(x)}}"
         "function id(u){var m=/\\/m\\/(\\d+)/.exec(u||'');return m?m[1]:''}"
         "function mark(n){if(!n)return;var a=document.querySelector('.mlist:not(.mp-hero) a.mstretch[href=\"/m/'+n+'\"]');"
         "var r=a&&a.parentNode;if(!r)return;"
         "var h=r.querySelector('.team.th img'),w=r.querySelector('.team.ta img'),s=r.querySelector('.mid');"
         "nm(h,'vt-h');nm(w,'vt-a');nm(s,'vt-m')}"
         "addEventListener('pageswap',function(e){try{clr();if(e.viewTransition&&e.activation&&!document.querySelector('.mp-hero'))mark(id(e.activation.entry.url))}catch(x){}});"
         "addEventListener('pagereveal',function(e){try{clr();var a=window.navigation&&navigation.activation;"
         "if(e.viewTransition&&a&&a.from&&!document.querySelector('.mp-hero'))mark(id(a.from.url))}catch(x){}})})()")


def _light(c):
    return sum(c) > 560


def _dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def _colour(name, comp, kits, by_comp):
    kit = by_comp.get((comp, name)) or kits.get(name)
    if not kit:
        return None
    # the shirt's own colours only - a white club is not its black or gold trim
    return next((c for c in kit[1] if not _light(c)), None)


def hero_tint(home, away, comp=None):
    """The style for the match page's top row: `--kh` / `--ka`, each club's
    own strong colour from our KITS table - never a guessed one, so a club
    the table lacks (and a white one) leaves its side plain. Two colours too
    close to tell apart (two reds) keep the home side's only.

    A NAME IS NOT A CLUB: Libya's «النصر» and «الهلال» took the Saudi clubs'
    yellow and blue in the first sample. So a side is coloured only when it
    is a club we hold a page for IN THIS competition (names.team_page_href,
    whole name + competition) - the same test that decides its link."""
    try:
        import matchup_card as MC
        from site_lib.names import team_page_href
    except Exception:
        return ""
    home = home if home and team_page_href(comp, home) else None
    away = away if away and team_page_href(comp, away) else None
    kits = dict(MC.KITS)
    kits.update({"مصر": MC.KITS.get("مصر") or ("solid", [(192, 12, 36)], ("solid", [(255, 255, 255)]))})
    h = _colour(home, comp, kits, MC.KITS_BY_COMP)
    a = _colour(away, comp, kits, MC.KITS_BY_COMP)
    if h and a and _dist(h, a) < 90:
        a = None
    hexc = lambda c: "#%02x%02x%02x" % tuple(c)
    return ";".join(f"{k}:{hexc(c)}" for k, c in (("--kh", h), ("--ka", a)) if c)
