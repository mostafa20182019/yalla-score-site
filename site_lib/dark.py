# -*- coding: utf-8 -*-
"""«الوضع الليلي» (2026-11-27): the dark theme, GENERATED from the light one.

WHY generated: style.css holds ~400 colours written straight into ~1,900
rules. A hand-written dark sheet would be a second stylesheet to keep in
step for ever; this reads the light sheet at build time and writes, for
every rule that paints a light surface or dark text, the same rule under
html[data-theme=dark] with the colour moved. A rule added tomorrow gets its
dark twin with no further work.

OPT-IN: the reader switches it on (the round button beside the bell in the
header - user, 2026-11-29: «جنب الجرس فوق» - kept in the browser's
localStorage). It never follows the device by itself - a theme
nobody has looked at on every page is not shipped as the default.

The rules, all on the colour's lightness (HSL):
  * a SURFACE (background, border, outline, shadow) lighter than SURF_MIN
    becomes a dark one of the same hue - white -> the card tone, a tint a
    shade lighter than the card, a pastel chip a dark chip of its colour;
  * TEXT (color, fill, stroke) darker than TEXT_MAX becomes light text of
    the same hue;
  * a mid or saturated surface (a blue button, a yellow badge) is LEFT, and
    the rule that paints it keeps its own dark text - or gets dark text
    written in, when it relied on the page's ink;
  * translucent colours are left (they sit over a photo or the blue header);
  * the footer (dark already) and anything over a photo are left: SKIP. The
    blue header needs no entry: its whites are translucent or text.
The five theme variables are set by hand at the top (VARS).

Colour pass of 2026-12-01 (contrast measured page by page, WCAG AA):
  * TEXT_MAX 0.45 -> 0.52: the slate #64748b (dates, the phone tab bar), the
    live red #e11d48 and #dc2626 stayed as written and read 3.5:1 on a card;
    var(--live) as TEXT turns into the same light red (LIVE_TXT);
  * a dark twin outranks every light rule (it carries the theme's selector),
    so the state that a light rule painted WITHOUT a colour we move - the lit
    chip «.mf-chip.is-on{background:var(--green-d)}», a hover, a transparent
    variant, the white text of the current page number - was lost under the
    twin of its base rule. Such a declaration is now written again in its own
    place (RESTATE), so the dark rules follow one another as the light ones do;
  * the keyboard focus ring uses the light link blue (it was 2.6:1);
  * a competition logo drawn in dark ink gets a thin light edge (EXTRA).
"""
import colorsys
import re

ROOT = "html[data-theme=dark]"
# --card is the tone surface("#fff") gives, so a card painted with the variable
# and one painted white are the same surface (they were #161f30 and #161d2d)
VARS = ("--ink:#d3dce8;--muted:#9db0c8;--card:#161d2d;--bg:#0b1220;--line:#27344a;"
        "--fin:#94a3b8;--up:#2563eb")     # --up is the «قادمة» pill's BACKGROUND under white text: #7ab8ff gave 2.0:1
SURF_MIN = 0.80          # a surface this light is repainted dark
TEXT_MAX = 0.52          # text this dark is repainted light (0.45 left #64748b / #e11d48 / #dc2626 at 3.5:1)
KEEP_LO, KEEP_HI = 0.50, 0.80     # a surface in this band is kept: its text must stay dark
INK = "#0f172a"
LINK = "#6cc0ee"         # var(--green-d) / var(--green-b) as TEXT on a dark surface
# selectors that stay as they are: the footer (dark already), text and veils laid over a photo
SKIP = (".site-foot", ".foot-links", ".credit", ".hero", ".a-credit", ".ad-top")
# classes the scripts put on <html> ITSELF (shot_js, the team card's scroll
# lock): «.shot-on .comp-shot» has no ancestor to hang the theme on, so the
# theme joins the same element - html[data-theme=dark].shot-on .comp-shot
ROOT_CLASSES = (".shot-on", ".lt-lock")
_LINK_VAR = re.compile(r"var\(--green-[db](?:,[^)]*)?\)")     # with or without a fallback colour
_LIVE_VAR = re.compile(r"var\(--live(?:,[^)]*)?\)")          # the live red as TEXT (as a surface it stays)
LIVE_TXT = "#dc6d85"     # = text("#e11d48"): 5.3:1 on a card, where #e11d48 reads 3.6:1
# hand-written rules the light sheet cannot give (each starts with the theme):
# a competition logo drawn in dark ink (Premier League, Champions League,
# Ligue 1) vanished on the dark card - a thin light edge, no box behind it
# - and the lit tab's white underline on the blue header is a line on a
# saturated surface, not a light surface: it stays white
# Eye-comfort pass of 2026-12-31 (the owner asked «هل ده أريح للعين؟», saw a
# before/after sample and chose all three):
#   * --ink #e6edf6 -> #d3dce8: 14.3:1 on a card with a heavy face glared at
#     night; 12.2:1 still reads at a glance;
#   * headings and the table's played/won/drawn/lost numbers take the ink -
#     the light blue is kept for links, the lit tab and the points column, so
#     it marks something again;
#   * the header a shade deeper. NOT deeper than this: the wordmark is drawn
#     in black ink and is lost on a darker band (a light wordmark first).
# One selector a rule, each with its own weight, written last.
CALM = "".join(f"html[data-theme=dark] {x}{{color:var(--ink)}}" for x in
               (".page-h", ".day-h", ".mp-h", ".a-body h2", ".lt-head", ".lt-n", "summary")) \
    + "html[data-theme=dark] .site-head{background:linear-gradient(90deg,#114f72,#135d8a)}"
# the lifted crest (style.css, .mrow .team img): on a dark row the slate shadow
# is invisible - a black one, a little wider
CALM += "html[data-theme=dark] .mrow .team img{filter:drop-shadow(0 4px 4px rgba(0,0,0,.8))}"
# the three taps of a match row (style.css): the same parts on the dark surface
_ROW = "html[data-theme=dark] .mlist:not(.mp-hero)>.mrow"
CALM += ("".join(f"{_ROW}:has(.mstretch) .mid>{x}{{background:#1c3147;box-shadow:inset 0 0 0 1px #2c4a66}}" for x in (".score", ".ko")) +
         f"{_ROW} .team[data-ti] img{{background:#22344a;box-shadow:0 0 0 1.5px #3a5674}}"
         f"{_ROW} .team[data-ti]:active{{background:#1f4466;box-shadow:0 0 0 5px #1f4466}}"
         f"{_ROW}:has(.mstretch:active){{background:#182a3d}}"
         "html[data-theme=dark] .tap-hint{background:#2b2714;border-color:#5a4d1c;color:#e9dca6}"
         "html[data-theme=dark] .tap-hint b{color:#7cc4f0}")
EXTRA = ("html[data-theme=dark] .lg-logo{filter:drop-shadow(0 0 1px rgba(255,255,255,.75))}"
         "html[data-theme=dark] .navtab.is-active{border-bottom-color:#fff}"
         + CALM)
TEXT_PROPS = ("color", "fill", "stroke", "caret-color", "text-decoration-color", "-webkit-text-fill-color")
SURF_PREFIX = ("background", "border", "outline", "box-shadow", "column-rule")
_COL = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|\bwhite\b|\bblack\b")


def _rgba(tok):
    """(r, g, b, alpha) in 0..1, or None for a token we do not read."""
    t = tok.strip().lower()
    if t == "white":
        return (1.0, 1.0, 1.0, 1.0)
    if t == "black":
        return (0.0, 0.0, 0.0, 1.0)
    if t.startswith("#"):
        h = t[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8):
            return None
        v = [int(h[i:i + 2], 16) / 255 for i in range(0, len(h), 2)]
        return (v[0], v[1], v[2], v[3] if len(v) == 4 else 1.0)
    m = re.match(r"rgba?\(([^)]*)\)", t)
    if not m:
        return None
    parts = [p for p in re.split(r"[,\s/]+", m.group(1).strip()) if p]
    if len(parts) < 3:
        return None
    try:
        r, g, b = (float(p.rstrip("%")) / (100 if p.endswith("%") else 255) for p in parts[:3])
        a = 1.0 if len(parts) < 4 else (float(parts[3].rstrip("%")) / 100 if parts[3].endswith("%") else float(parts[3]))
    except ValueError:
        return None
    return (r, g, b, a)


def _hex(r, g, b):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(x * 255))) for x in (r, g, b))


def lightness(tok):
    c = _rgba(tok)
    return None if c is None else colorsys.rgb_to_hls(*c[:3])[1]


def surface(tok):
    """The dark twin of a light surface colour; the token itself otherwise."""
    c = _rgba(tok)
    if c is None or c[3] < 1.0:
        return tok
    h, l, s = colorsys.rgb_to_hls(*c[:3])
    if l < SURF_MIN:
        return tok
    if s < 0.08:
        h, s = 0.61, 0.35          # white and the greys take the card's slate, not a flat grey
    return _hex(*colorsys.hls_to_rgb(h, 0.13 + (1.0 - l) * 0.9, min(s, 0.35)))


def text(tok):
    """The light twin of a dark text colour; the token itself otherwise."""
    c = _rgba(tok)
    if c is None or c[3] < 1.0:
        return tok
    h, l, s = colorsys.rgb_to_hls(*c[:3])
    if l > TEXT_MAX:
        return tok
    return _hex(*colorsys.hls_to_rgb(h, 0.92 - l * 0.55, s * 0.8))


def _decls(body):
    """Split a rule's body on the ';' that are not inside brackets or quotes
    (a data: URI carries its own)."""
    out, depth, quote, cur = [], 0, "", []
    for ch in body:
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == ";" and depth == 0:
            out.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    out.append("".join(cur))
    return [d.strip() for d in out if ":" in d]


def _role(prop):
    if prop in TEXT_PROPS:
        return "text"
    if prop.startswith(SURF_PREFIX):
        return "surface"
    return ""


def _sels(sel):
    """A selector list split on the commas that are not inside brackets
    (:is(a,button) is one selector)."""
    out, depth, cur = [], 0, []
    for ch in sel:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            out.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    out.append("".join(cur))
    return [x.strip() for x in out if x.strip()]


def rule(selector, body, restate=None):
    """The dark twin of one rule ("" when nothing in it changes).
    restate(selectors, prop) -> True writes an UNCHANGED declaration again,
    in its place: a twin of a weaker rule would outrank it otherwise."""
    sel = selector.strip()
    if not sel or sel.startswith(("@", ":root")) or any(k in sel for k in SKIP):
        return ""
    decls = [(d.split(":", 1)[0].strip().lower(), d.split(":", 1)[1].strip()) for d in _decls(body)]
    # does this rule paint a surface we keep light-ish (a yellow badge)? then
    # the text on it stays dark
    kept_light = False
    for prop, val in decls:
        if prop in ("background", "background-color") and "url(" not in val and "gradient" not in val:
            m = _COL.search(val)
            c = _rgba(m.group(0)) if m else None
            if c and c[3] == 1.0 and KEEP_LO <= colorsys.rgb_to_hls(*c[:3])[1] < KEEP_HI:
                kept_light = True
    out, has_color = [], False
    parts = _sels(sel)
    for prop, val in decls:
        role = _role(prop)
        if prop == "color":
            has_color = True
        new = val
        if role and "url(" not in val:
            if role == "text":
                if kept_light:
                    if "var(--ink)" in val or "var(--muted)" in val:
                        out.append(f"{prop}:{INK}")
                        continue
                else:
                    new = _COL.sub(lambda m: text(m.group(0)),
                                   _LIVE_VAR.sub(LIVE_TXT, _LINK_VAR.sub(LINK, val)))
            else:
                if prop.startswith("outline"):          # a focus ring is a line, never a fill
                    new = _LINK_VAR.sub(LINK, new)
                new = _COL.sub(lambda m: surface(m.group(0)), new)
        if new != val:
            out.append(f"{prop}:{new}")
        elif restate is not None and restate(parts, prop):
            out.append(f"{prop}:{val}")
    if kept_light and not has_color:
        out.append(f"color:{INK}")
    if not out:
        return ""
    sels = ",".join(_under_root(s) for s in parts)
    return f"{sels}{{{';'.join(out)}}}"


def _under_root(s):
    for c in ROOT_CLASSES:
        if s.startswith(c) and s[len(c):len(c) + 1] in (" ", ">", ""):
            return f"{ROOT}{s}"
    if s.startswith(("html", "body")):
        return f"{ROOT}{s[4:]}" if s.startswith("html") else f"{ROOT} {s}"
    return f"{ROOT} {s}"


def _block_end(css, i):
    """The index just after the '}' that closes the '{' at css[i]."""
    depth = 0
    for j in range(i, len(css)):
        if css[j] == "{":
            depth += 1
        elif css[j] == "}":
            depth -= 1
            if depth == 0:
                return j + 1
    return len(css)


def _walk(css, restate=None, seen=None):
    """The twins of every rule, in the sheet's order. seen (a list) collects
    (selector, twin) for the index RESTATE is read from."""
    out, i = [], 0
    while True:
        j = css.find("{", i)
        if j < 0:
            break
        prelude = css[i:j].strip()
        end = _block_end(css, j)
        inner = css[j + 1:end - 1]
        if prelude.startswith(("@media", "@supports")):
            sub = _walk(inner, restate, seen)
            if sub:
                out.append(f"{prelude}{{{sub}}}")
        elif not prelude.startswith("@"):
            r = rule(prelude, inner, restate)
            if r:
                out.append(r)
                if seen is not None:
                    seen.append((prelude, r))
        i = end
    return "".join(out)


# ---- RESTATE ---------------------------------------------------------------
# A twin is «html[data-theme=dark] .chip{background:<dark>}»: one attribute and
# one element stronger than ANY light rule. So «.chip.is-on{background:
# var(--green-d)}», which the theme has no reason to touch, lost to the twin of
# «.chip» and the lit chip went dark with the rest. Every declaration a twin
# can reach that way is written again under the theme, in the place its rule
# has in the sheet - the dark rules then outrank one another exactly as the
# light rules do.
_PSEUDO_EL = re.compile(r"::[\w-]+|:(?:before|after|placeholder|first-line|first-letter)\b")
_SIMPLE = re.compile(r"[.#][\w-]+|:[\w-]+(?:\([^)]*\))?|\[[^\]]+\]|^[a-zA-Z][\w-]*")
_BORDER_SIDES = ("top", "bottom", "left", "right", "inline-start", "inline-end", "block-start", "block-end")
_NOT_PAINT = ("border-radius", "border-collapse", "border-spacing", "border-image",
              "border-top-left", "border-top-right", "border-bottom-left", "border-bottom-right",
              "border-start-", "border-end-", "outline-offset")


def _target(s):
    """(the simple selectors of the last compound, its pseudo-element) - what
    one selector points at."""
    last = re.split(r"[\s>+~]+", re.sub(r"\([^)]*\)", lambda m: m.group(0).replace(" ", ""), s.strip()))[-1]
    pe = "".join(_PSEUDO_EL.findall(last))
    return frozenset(_SIMPLE.findall(_PSEUDO_EL.sub("", last))), pe


def _side(prop):
    return next((x for x in _BORDER_SIDES if prop.startswith("border-" + x)), "")


def _reaches(twin_prop, prop):
    """Does a twin's declaration override this one on the same element?"""
    if prop.startswith(_NOT_PAINT) or twin_prop.startswith(_NOT_PAINT):
        return False
    if twin_prop == prop or prop.startswith(twin_prop + "-") or twin_prop.startswith(prop + "-"):
        return True
    if twin_prop.startswith("border") and prop.startswith("border"):
        if twin_prop.endswith(("-width", "-style")) or prop.endswith(("-width", "-style")):
            return False
        a, b = _side(twin_prop), _side(prop)
        return not a or not b or a == b
    return False


def _restate_from(seen):
    """restate(selectors, prop) for rule(): True when a twin of the same or a
    weaker selector (its last compound holds nothing this one lacks) paints
    over the declaration."""
    index = {}                      # first word of the property -> {(property, simple selectors, pseudo-element)}
    for prelude, twin in seen:
        body = twin[twin.index("{") + 1:-1]
        props = {d.split(":", 1)[0] for d in _decls(body)}
        for s in _sels(prelude):
            simple, pe = _target(s)
            if simple:
                for p in props:
                    index.setdefault(p.split("-")[0], set()).add((p, simple, pe))
    memo = {}

    def restate(selectors, prop):
        key = (tuple(selectors), prop)
        if key not in memo:
            cands = index.get(prop.split("-")[0], ())
            hit = False
            for s in selectors:
                simple, pe = _target(s)
                if any(tpe == pe and tsimple <= simple and _reaches(tp, prop) for tp, tsimple, tpe in cands):
                    hit = True
                    break
            memo[key] = hit
        return memo[key]
    return restate


def dark_css(css):
    """The dark theme for the (minified, comment-free) light stylesheet."""
    seen = []
    out = _walk(css, None, seen)    # first pass: which rules get a twin, and for which properties
    for _ in range(6):              # a declaration written again can reach a stronger rule in turn: until it settles
        again = []
        nxt = _walk(css, _restate_from(seen), again)
        if nxt == out:
            break
        out, seen = nxt, again
    return f"{ROOT}{{{VARS};color-scheme:dark}}" + out + EXTRA


# ---- the switch -----------------------------------------------------------
# In <head>, before the stylesheet paints: a reader who chose the dark theme
# never sees a white flash.
HEAD_JS = "try{if(localStorage.getItem('theme')==='dark')document.documentElement.setAttribute('data-theme','dark')}catch(e){}"
# The header's button, beside the bell and drawn as the bell is (.head-bell):
# [hidden] until the script finds storage it can use. The moon switches the
# dark theme on, the sun switches it off; the words are in aria-label / title.
BUTTON = ('<button type="button" class="theme-btn head-bell" hidden aria-pressed="false" '
          'aria-label="الوضع الليلي" title="الوضع الليلي">🌙</button>')
BUTTON_JS = """<script>
(function(){
  var b=document.querySelector('.theme-btn'); if(!b) return;
  var LS; try{ LS=window.localStorage; LS.setItem('_t','1'); LS.removeItem('_t'); }catch(e){ return; }
  var root=document.documentElement;
  function paint(){ var on=root.getAttribute('data-theme')==='dark';
    var t=on?'الوضع الفاتح':'الوضع الليلي';
    b.setAttribute('aria-pressed',on?'true':'false'); b.setAttribute('aria-label',t); b.title=t; b.textContent=on?'☀️':'🌙'; }
  b.hidden=false; paint();
  b.addEventListener('click',function(){
    var on=root.getAttribute('data-theme')==='dark';
    if(on){ root.removeAttribute('data-theme'); LS.removeItem('theme'); }
    else { root.setAttribute('data-theme','dark'); LS.setItem('theme','dark'); }
    paint();
  });
})();
</script>"""
