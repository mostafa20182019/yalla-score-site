# -*- coding: utf-8 -*-
"""The SEO gate: the rules the audit of 2026-11-06 put in the prompts, as checks.

    article_put.py --check draft.json            # runs them (validate -> seo_problems)
    python seo_gate.py draft.json [brief.json]   # the same, on its own

A rule the writer can ignore is a wish; a rule the gate refuses on is a rule
(the same reason every editorial rule here is a test). Each problem names the
fix, so a one-shot writer run can repair the draft and re-check.

What is checked (news, previews, reports and round reviews alike unless noted):

  title     30-72 characters; no colon prefix («تقرير:», «قبل المباراة:»,
            «تحليل:», «توقع الجون:», «عاجل:», «رسميًا:»); no «×» (people
            type «مباراة X وY»). Preview: «موعد مباراة» + both clubs.
            Report: both clubs + the score (or «نتيجة مباراة»). Round
            review: starts with «ترتيب …» or «نتائج الجولة …».
  summary   60-160 characters - it is the meta description.
  lead      the first paragraph does not repeat the summary.
  h2        at least three; at least one carries the story's entity (a word
            of the title, or a club of the match) - five bare template
            headings in 200+ articles was the audit's finding.
  links     internal links in the body: 3 for news, 2 for a match piece;
            each target must exist (/team/<slug>, /standings|/scorers|
            /fixtures/<slug>, /a/<id>, /m/<id>); a match piece never links
            its own match page (the article is rendered inside it).
  faq       at least two pairs; the first in the searcher's words (starts
            with متى / كم / من / ما / هل / أين); a preview's first asks
            the kick-off (موعد/متى), a report's first asks the result
            (نتيجة); no «متى لعبت» after the whistle.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

BAD_PREFIXES = ("تقرير:", "تقرير :", "قبل المباراة:", "تحليل:", "توقع الجون:", "عاجل:",
                "رسميًا:", "رسميا:", "رسمياً:")
GENERIC_H2 = {"ماذا حدث؟", "الخلفية", "ماذا قالت المصادر؟", "الأرقام", "ما التالي؟"}
QUESTION_STARTS = ("متى", "كم", "من", "ما", "هل", "أين", "ماذا", "لماذا", "كيف")
_STOP = {"مباراة", "الدوري", "أمام", "بعد", "قبل", "خلال", "اليوم", "المصري", "الفريق",
         "نادي", "لاعب", "الجولة", "موعد", "نتيجة", "المباراة", "بطولة", "دوري", "أبطال",
         "الموسم", "الجديد", "يعلن", "رسميًا", "رسميا", "مواجهة", "والقناة", "الناقلة",
         "أوروبا", "كأس", "مصر", "عاصمة", "بنتيجة", "يفوز", "فاز", "يهزم", "هزم", "على", "ضد"}

_cache = {}


def _load(name):
    p = os.path.join(HERE, "data", name)
    if name not in _cache:
        try:
            with open(p, encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, dict) and "results" in d:
                d = d["results"][0]["items"]
            _cache[name] = d
        except Exception:
            _cache[name] = None
    return _cache[name]


def _known_targets():
    """slug/id sets the link check resolves against (None = data not here)."""
    if "targets" in _cache:
        return _cache["targets"]
    sys.path.insert(0, HERE)
    try:
        from site_lib.clubs import TEAM_PAGES
        from site_lib.competitions import COMP_SLUG
        teams = {tp["slug"] for tp in TEAM_PAGES}
        comps = set(COMP_SLUG.values())
    except Exception:
        teams = comps = None
    arts = _load("articles.json")
    art_ids = {str(a.get("article_id")) for a in arts} if arts else None
    mids = set()
    for name in ("matches.json", "matches_archive.json"):
        d = _load(name)
        if d:
            mids |= {str(m.get("match_id")) for m in d if m.get("match_id")}
    fx = _load("fixtures.json")
    if fx:
        for comp in fx:
            for rd in comp.get("rounds") or []:
                mids |= {str(m.get("match_id")) for m in rd.get("matches") or [] if m.get("match_id")}
    _cache["targets"] = {"teams": teams, "comps": comps, "arts": art_ids, "matches": mids or None}
    return _cache["targets"]


# present-tense verbs a result headline reaches for; each has a past form
# «فاز تشيلسي على مضيفه كوفنتري سيتي 1-3» / «تشيلسي فاز على إبسويتش 0-4»
_WON_SCORE = re.compile(r"فاز(?:\s+[^\s\d]+){0,4}?\s+على(?:\s+[^\s\d]+){1,5}?\s+(\d+)\s*-\s*(\d+)")
_NO_CHANNEL = re.compile(r"(?:لم\s+ت[\u064F]?علن|لم\s+ي[\u064F]?علن|دون\s+إعلان|بلا\s+إعلان)[^.]{0,40}القناة"
                         r"|القناة\s+الناقلة[^.]{0,25}(?:لم\s+ت[\u064F]?علن|غير\s+معلنة)")
PRESENT_VERBS = {
    "يفوز", "تفوز", "يحسم", "تحسم", "يحسمان", "يقود", "تقود", "يقودان", "يهدي", "تهدي", "يهديان", "تهديان",
    "يعادل", "يسجل", "تسجل", "يسجلان", "ينقذ", "تنقذ", "يخطف", "تخطف", "يتعادل", "يتعادلان",
    "يكتسح", "يهزم", "تهزم", "يتغلب", "تتغلب", "يقلب", "تقلب", "يعود", "يحقق", "تحقق", "يمنح", "تمنح",
    "يكسر", "تكسر", "يسقط", "تسقط", "ينتزع", "يقتنص", "تقتنص", "يتصدر", "يتأهل", "يودع", "يخسر", "تخسر",
    "يحرم", "تحرم", "يضرب", "يتجاوز", "يعبر", "يطيح", "تطيح", "ينهي", "تنهي", "يواصل", "تواصل",
}


# ---- the wording review of 2026-12-31 (list items 26 to 30)
# a NUMBER piece's headline that opens on the table's own verb says nothing
# («يتصدر» 7, «يسجل» 5, «يحتل» 4 of 22 titles): the number, in the past
DATA_PRESENT = {"يتصدر": "تصدّر / فاز في N من M", "يحتل": "جمع N نقطة / تأخر N نقاط عن",
                "يسجل": "سجل", "يملك": "استقبل N / سجل N", "يمتلك": "استقبل N / سجل N",
                "يحقق": "فاز في N من M", "يستقبل": "استقبل", "يتلقى": "استقبل", "يحافظ": "لم يخسر في N"}
# a report's story is not «there was a video» nor the score said twice
_NO_STORY = re.compile(r"(?:[:：]|\.\.)\s*(?:تعادل\s+سلبي|تعادل\s+(?:بدون|بلا|دون)\s+أهداف)")
# what a link's words must carry, by where it goes
LINK_WORDS = {"standings": ("ترتيب", "جدول"), "scorers": ("هداف",),
              "fixtures": ("مباريات", "مواعيد", "جدول", "نتائج"),
              "team": ("صفحة", "مباريات", "نتائج", "أخبار", "ترتيب", "جدول", "تشكيل")}
SAME_TITLE = 0.6


def _title_words(t):
    return {w for w in _words(t) if len(w) >= 2}


def same_angle(title, old):
    """True when two headlines are one headline with a number moved."""
    a, b = _title_words(title), _title_words(old)
    return bool(a and b) and len(a & b) / len(a | b) >= SAME_TITLE


def link_problems(body, is_match=False, clubs=()):
    """What a link's words promise against where it goes (item 29)."""
    out = []
    arts = _load("articles.json") or []
    titles = {str(a.get("article_id")): a.get("title") or "" for a in arts}
    for href, text in re.findall(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>', body or "", re.S):
        t = _strip(text)
        paths = internal_links(f'href="{href}"')
        if not paths or not t:
            continue
        m = re.match(r"^/(team|standings|scorers|fixtures|a|m)/([^/]+)$", paths[0])
        if not m:
            continue
        sec, key = m.groups()
        if sec in LINK_WORDS and not any(w in t for w in LINK_WORDS[sec]):
            if sec == "team" and len(t.split()) >= 3:
                continue
            eg = {"team": "«مباريات الأهلي وترتيبه»", "standings": "«ترتيب الدوري المصري»",
                  "scorers": "«هدافو الدوري المصري»", "fixtures": "«مباريات كأس مصر»"}[sec]
            out.append(f"the link text «{t}» does not say what is behind /{sec}/{key} - a name alone is not enough: {eg}")
        elif sec in ("a", "m") and len(t.split()) < 3:
            out.append(f"the link text «{t}» does not say what is behind /{sec}/{key} - "
                       "write the piece's own news: «تعادل بيراميدز مع سموحة 0-0 في الجولة 12»")
        if sec == "a" and is_match and clubs and key in titles and not any(c and c in titles[key] for c in clubs):
            out.append(f"/a/{key} («{titles[key][:45]}») is about neither {clubs[0]} nor {clubs[1]} - "
                       "a match piece links only an article about one of its two sides")
    return out


def _strip(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def _words(s):
    return {w.strip("،:.,؟!\"'()«»—-") for w in (s or "").split()}


def _entity_words(title):
    return {w for w in _words(title) if len(w) >= 4 and w not in _STOP}


def internal_links(body):
    """(path, kind) for every link into our own site in the body."""
    out = []
    for href in re.findall(r'href="([^"]+)"', body or ""):
        h = href.strip()
        m = re.match(r"https?://(?:www\.)?(?:elgoon\.com|yallascore\.site)(/.*)?$", h)
        if m:
            h = m.group(1) or "/"
        if not h.startswith("/"):
            continue
        path = h.split("?")[0].split("#")[0]
        if path.endswith(".html"):
            path = path[:-5]
        out.append(path)
    return out


def seo_problems(rec, brief=None):
    out = []
    if os.environ.get("SEO_GATE") == "0":
        # tests of the OTHER gates (sources, numbers, rescue) use skeleton
        # drafts; they switch this one off. Never set in a workflow.
        return out
    kind = rec.get("kind")
    if kind == "analysis":
        return out
    is_match = kind in ("preview", "report")
    is_round = isinstance(brief, dict) and brief.get("kind") == "round-review"
    title = (rec.get("title") or "").strip()
    summary = (rec.get("summary") or "").strip()
    body = rec.get("body") or ""

    # ---- title
    if title and not 30 <= len(title) <= 72:
        out.append(f"title is {len(title)} characters - keep it 45-65 (Google cuts longer ones)")
    for p in BAD_PREFIXES:
        if title.startswith(p):
            out.append(f"title starts with «{p}» - no colon prefix; say the news or the match in the searcher's words")
            break
    if "×" in title or " x " in title.lower():
        out.append("title joins the clubs with «×» - write «مباراة X وY», that is what people type")
    mb = (brief or {}).get("match") if isinstance(brief, dict) else None
    if is_match and mb:
        h, a = mb.get("home") or "", mb.get("away") or ""
        if h and a and not (h in title and a in title):
            out.append(f"a {kind} title names BOTH clubs: «{h}» and «{a}»")
        if kind == "preview" and "موعد" not in title:
            out.append("a preview title starts with «موعد مباراة X وY …» (… «والقناة الناقلة» when it fits)")
        if kind == "report":
            # the match is over: its headline is in the past tense (the owner,
            # 2026-11-13; 9 of 40 report titles still said «يحسم», «يهديان»)
            now = [w for w in _words(title) if w in PRESENT_VERBS]
            if now:
                out.append(f"a report title is in the PAST tense - «{now[0]}» is the present: "
                           "«حسم», «قاد», «أهدى», «عادل», «سجل», «أنقذ», «فاز»")
            sc = mb.get("score")
            # «X فاز على Y» carries the winner's goals first, so the score an
            # away winner's title holds is the brief's «h-a» turned round
            _rv = "-".join(reversed(sc.split("-"))) if sc and sc.count("-") == 1 else None
            if "نتيجة مباراة" not in title and not (sc and (sc in title or (_rv and _rv in title))):
                out.append(f"a report title carries the result: «نتيجة مباراة X وY {sc or 'h-a'}: …» "
                           f"or «X فاز على Y {sc or 'h-a'}..»")
    if kind == "report":
        # the story after the score (item 27)
        if "ملخص" in title:
            out.append("a report title does not end on «أهداف وملخص» - after the score comes the match's story "
                       "(who scored and when, a red card, what changed in the table); the page's own title and "
                       "its video heading already say «ملخص»")
        if _NO_STORY.search(title):
            out.append("«تعادل سلبي» after 0-0 says the score twice - the story instead: a red card, "
                       "a missed penalty, a first draw of the season, where the point leaves the two sides")
    bkind = (brief or {}).get("kind") if isinstance(brief, dict) else ""
    if isinstance(bkind, str) and bkind.startswith("data-") and bkind != "data-h2h":
        # the number, in the past, and not last time's headline (items 26, 30)
        now = [w for w in title.split()[:4] if w.strip("،:.") in DATA_PRESENT]
        if now:
            w = now[0].strip("،:.")
            out.append(f"a number piece's title opens on the number in the PAST, not on «{w}» - "
                       f"«{DATA_PRESENT[w]}»: «الهلال السعودي فاز في 14 من 16 مباراة قبل مواجهة النصر»")
        prev = brief.get("previous_piece") or {}
        if prev.get("title") and same_angle(title, prev["title"]):
            out.append(f"the title repeats article {prev.get('article_id')} («{prev['title'][:50]}») - "
                       "the same angle again; lead with another number of the pack")
    if is_round and title and not (title.startswith("ترتيب") or title.startswith("نتائج الجولة")):
        out.append("a round review's title starts with «ترتيب {البطولة} بعد الجولة N:» "
                   "(or «نتائج الجولة N من {البطولة}:» when there is no table)")

    # ---- the score after «فاز X على Y» (2026-12-31: «تشيلسي فاز على إبسويتش
    # تاون 0-4» over a summary that said 4-0 - the home-order score written
    # after the WINNER's name reads as a defeat; six reports in a month)
    for where, txt in (("title", title), ("summary", summary)):
        m = _WON_SCORE.search(txt)
        if m and int(m.group(1)) < int(m.group(2)):
            out.append(f"the {where} says «{m.group(0)}» - after «فاز X على Y» the winner's goals come FIRST: "
                       f"«{m.group(2)}-{m.group(1)}» (the home-order score belongs only to «نتيجة مباراة X وY h-a»)")
    # ---- a preview that promises a channel it then says is not announced
    if kind == "preview" and "القناة الناقلة" in title and _NO_CHANNEL.search(summary + " " + _strip(body)):
        out.append("the title promises «والقناة الناقلة» but the piece says the channel is not announced - "
                   "write «موعد مباراة X وY في {البطولة}» and name the round instead")
    # ---- links that mislead (a .html address is fine: the briefs hand them
    # out and the build writes every one without its extension)
    for href, text in re.findall(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>', body, re.S):
        t = _strip(text)
        local = href.startswith("/") or "elgoon.com" in href
        if local and "ترتيب" in t and "/team/" in href:
            out.append(f"the link text «{t}» promises a table but goes to a club page ({href}) - link /standings/<slug>")
        if t in ("من هنا", "هنا", "اضغط هنا"):
            out.append(f"a link that says only «{t}» - the link text says what is behind it")
    _mb = (brief or {}).get("match") if isinstance(brief, dict) else None
    out += link_problems(body, is_match, ((_mb or {}).get("home") or "", (_mb or {}).get("away") or "") if _mb else ())

    # ---- summary = meta description
    if summary and len(summary) > 160:
        out.append(f"summary is {len(summary)} characters - it is the page's meta description, "
                   "keep it to ONE sentence of 110-155 characters that carries the answer")
    elif summary and len(summary) < 60:
        out.append(f"summary is {len(summary)} characters - too short for a meta description "
                   "(110-155, with the entity and the answer)")

    # ---- lead paragraph vs summary
    paras = [_strip(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", body, re.S)]
    paras = [p for p in paras if p]
    if paras and summary:
        lead = paras[0]
        if lead == summary or (len(summary) > 60 and (summary[:70] in lead or lead[:70] in summary)):
            out.append("the first paragraph repeats the summary - the page prints the summary "
                       "right above it; open with who/what/when and the one number that matters")

    # ---- h2s carry the entity
    h2s = [_strip(x) for x in re.findall(r"<h2[^>]*>(.*?)</h2>", body, re.S)]
    # the channel is in the first sentence already: its own section goes
    # last, after what the reader came for (item 28)
    _ch = [i for i, h in enumerate(h2s) if "القناة الناقلة" in h or "القنوات الناقلة" in h]
    if kind == "preview" and _ch and _ch[0] != len(h2s) - 1:
        out.append(f"the section «{h2s[_ch[0]]}» is the LAST one, and only when it adds what the lead did not say "
                   "(a second channel, an app, the commentator) - otherwise leave it out")
    if body and len(h2s) < 3:
        out.append(f"{len(h2s)} <h2> heading(s) - the structure needs at least three")
    if h2s:
        ents = _entity_words(title)
        if is_match and mb:
            ents |= {mb.get("home") or "", mb.get("away") or ""} - {""}
        carried = any(any(e and e in h for e in ents) for h in h2s)
        if not carried:
            out.append("no <h2> carries the story's entity (a club or a name from the title) - "
                       "«إصابة بن بوعلي: ماذا حدث؟», «ترتيب الدوري المصري بعد المباراة», not the bare template headings")

    # ---- internal links
    links = internal_links(body)
    need = 2 if is_match else 3
    if body and len(links) < need:
        out.append(f"{len(links)} internal link(s) in the body - at least {need}: "
                   "/team/<slug>, /standings/<slug>, /m/<match_id> or /a/<id>, each resolved from the data")
    T = _known_targets()
    own = f"/m/{rec.get('match_id')}" if is_match and rec.get("match_id") else None
    for path in links:
        if own and path == own:
            out.append(f"links its own match page {own} - the article is rendered INSIDE it; "
                       "link the club page or the standings instead")
            continue
        m = re.match(r"^/(team|standings|scorers|fixtures|a|m)/([^/]+)$", path)
        if not m:
            continue
        sec, key = m.groups()
        if sec == "team" and T["teams"] is not None and key not in T["teams"]:
            out.append(f"link target /team/{key} does not exist - slugs: {', '.join(sorted(T['teams']))}")
        elif sec in ("standings", "scorers", "fixtures") and T["comps"] is not None and key not in T["comps"]:
            out.append(f"link target /{sec}/{key} does not exist - slugs: {', '.join(sorted(T['comps']))}")
        elif sec == "a" and T["arts"] is not None and key not in T["arts"]:
            out.append(f"link target /a/{key} is not an article in data/articles.json - link one that exists")
        elif sec == "m" and T["matches"] is not None and key not in T["matches"]:
            out.append(f"link target /m/{key} is not a match in the data - take the id from data/matches.json or fixtures.json")

    # ---- faq in the searcher's words
    faq = [f for f in (rec.get("faq") or []) if isinstance(f, dict) and f.get("q") and f.get("a")]
    if body and len(faq) < 2:
        out.append(f"{len(faq)} FAQ pair(s) - at least two, in the words people search")
    if faq:
        q1 = faq[0]["q"].strip()
        if not q1.startswith(QUESTION_STARTS):
            out.append(f"the first FAQ question «{q1[:50]}» must start with متى / كم / من / ما / هل / لماذا / كيف")
        if kind == "preview" and not ("موعد" in q1 or q1.startswith("متى")):
            out.append("a preview's first FAQ asks the kick-off: «متى موعد مباراة X وY وما القناة الناقلة؟»")
        if kind == "report" and "نتيجة" not in q1:
            out.append("a report's first FAQ asks the result: «ما نتيجة مباراة X وY؟»")
        for f in faq:
            if "متى لعبت" in f["q"] or "متى أقيمت" in f["q"]:
                out.append(f"FAQ «{f['q'][:50]}» - nobody searches when a match was played after the whistle; "
                           "ask the result, the scorers or the table instead")
                break
    out += wording_problems(rec)
    return out


# ---------------------------------------------------------------- wording
# What the 2026-11-26 review found in PUBLISHED pieces, each a rule the
# prompts already state: a form string in Latin letters (10 articles), a
# date as 2026-11-28 inside a sentence, «فوزات», and a
# headline in the present for something that already happened (~10 of 27).
# Checked here because a rule that is only written gets broken. (The stand-in
# link /a/ID.html in fb_post is NOT refused: the writer has no number before
# the piece is saved - fb_post.own_link_text puts the real link at post time.)
_WDL = re.compile(r"(?<![A-Za-z])[WDL]{3,}(?![A-Za-z])")
_ISO_DATE = re.compile(r"(?<![\d/=])20\d\d-\d\d-\d\d(?!\d)")
# «جاشاري يقرر اللقاء» (user, 2026-12-08: «يعنى ايه يقرر اللقاء»): the English
# "decides the match" carried over word for word. A scorer SETTLES a match
# («حسم اللقاء»); «قرر» is for a choice somebody makes («الزمالك قرر معاقبة
# فتوح»), so it stays allowed everywhere except right before the match
# itself - and in a report's title, where nobody is choosing anything.
_DECIDE = re.compile(r"(?<![\u0621-\u064A])(?:ي|ت)?قر[\u0651]?ر(?:ت)?\s+"
                     r"(?:اللقاء|المباراة|المواجهة|القمة|الديربي|الكلاسيكو|النتيجة|الفوز)")
_DECIDE_T = re.compile(r"(?<![\u0621-\u064A])(?:ي|ت)?قر[\u0651]?ر(?:ت)?(?![\u0621-\u064A])")
BAD_WORDS = (("لا يتضمن هذا التقرير", "the fact itself - the writer never speaks about the report"),
             ("فوزات", "انتصارات"), ("في عقر داره", "على ملعبه"), ("توليًا", "تواليًا"))
# ONE name for a club or a competition (2026-11-27; the user left the choice
# to us). The name is the one the SITE shows on its match pages, tables and
# head-to-head pages (site_lib/names.AR_TEAM, competitions.COMP_LABEL) - the
# articles wrote «غلطة سراي» in three pieces and «جلطة سراي» in six, «بي إس في»
# in six and «آيندهوفن» in two. Changing the site's own name is another job:
# the stored data (h2h history, live goals, the clubs' matchers) is keyed by
# it. Only true alternates are here; a feed name that merely lacks a hamza
# («البنك الاهلي») is NOT enforced - the article's «البنك الأهلي» is the
# better Arabic.
SITE_NAMES = (("غلطة سراي", "جلطة سراي"), ("جالطة سراي", "جلطة سراي"), ("جالاتا سراي", "جلطة سراي"),
              ("غلطة سراى", "جلطة سراي"), ("بي إس في", "آيندهوفن"), ("أيندهوفن", "آيندهوفن"),
              ("دوري الكونفدرالية", "كأس الكونفدرالية"))
# a NEWS headline whose second word is one of these reads as happening now;
# the verb list is short on purpose - only acts that are over once reported
PRESENT_DONE = {"يرحل": "رحل", "يُحال": "أُحيل", "يحال": "أُحيل", "يصدر": "أصدر", "يصدرون": "أصدروا",
                "يستبعد": "استبعد / استُبعد", "يُستبعد": "استُبعد", "يقيل": "أقال", "يُقيل": "أقال"}


def wording_problems(rec):
    out = []
    title = (rec.get("title") or "").strip()
    text = " ".join([title, rec.get("summary") or "", _strip(rec.get("body") or ""), rec.get("fb_post") or ""]
                    + [f"{f.get('q') or ''} {f.get('a') or ''}" for f in rec.get("faq") or [] if isinstance(f, dict)])
    m = _WDL.search(text)
    if m:
        out.append(f"«{m.group(0)}» - a form string in Latin letters; say it in words: «فاز في 3 من آخر 5 مباريات وتعادل في واحدة»")
    m = _ISO_DATE.search(text)
    if m:
        out.append(f"the date «{m.group(0)}» is written as a number - write «السبت 28 نوفمبر»")
    m = _DECIDE.search(text)
    if not m and rec.get("kind") == "report":
        m = _DECIDE_T.search(title.split(":", 1)[-1] if ":" in title else "")
    if m:
        out.append(f"«{m.group(0)}» - a goal SETTLES a match, it does not «decide» it: write «حسم اللقاء» "
                   "(«جاشاري حسم اللقاء في الدقيقة 83»); «قرر» is only for a choice a person or a club makes")
    for bad, good in BAD_WORDS:
        if bad in text:
            out.append(f"«{bad}» - write «{good}»")
    for other, ours in SITE_NAMES:
        if other in text:
            out.append(f"«{other}» - the site's pages write «{ours}»; one name everywhere, the site's")
    if rec.get("kind") not in ("preview", "report"):
        words = title.split()
        if len(words) > 2 and words[1] in PRESENT_DONE or (len(words) > 3 and words[2] in PRESENT_DONE):
            w = words[1] if words[1] in PRESENT_DONE else words[2]
            out.append(f"the headline says «{w}» for something that already happened - the past: «{PRESENT_DONE[w]}» "
                       "(«جون إدوارد رحل عن الزمالك»); if it has NOT happened yet, say so: «يقترب من», «سيرحل»")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    with open(sys.argv[1], encoding="utf-8") as fh:
        rec = json.load(fh)
    if isinstance(rec, dict) and "results" in rec:
        rec = rec["results"][0]["items"][0]
    brief = None
    if len(sys.argv) > 2:
        with open(sys.argv[2], encoding="utf-8") as fh:
            brief = json.load(fh)
    probs = seo_problems(rec, brief)
    for p in probs:
        print("  - " + p)
    print("seo: ok" if not probs else f"seo: {len(probs)} problem(s)")
    sys.exit(1 if probs else 0)
