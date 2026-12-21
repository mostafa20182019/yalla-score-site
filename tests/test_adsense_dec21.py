# -*- coding: utf-8 -*-
r"""Three fixes after the AdSense-style read of 2026-12-21.

    python tests/test_adsense_dec21.py      (from the repo root)

1. the policy pages say what the site does (they were 46-183 words);
2. a data article shows the competition's official site beside our own data
   source - added when the page is rendered, never guessed;
3. a player the feed sends in Latin letters gets the feed's OWN Arabic
   spelling (by athlete id) or a spelling from player_names.json - never a
   transliteration by rule.
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

from site_lib import articles as A          # noqa: E402
from site_lib import matchdata as MD        # noqa: E402
from site_lib.competitions import COMP_SLUG, OFFICIAL_NOTE, OFFICIAL_SITE   # noqa: E402

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


def tpl(name):
    return io.open(f"site_src/templates/{name}.html", encoding="utf-8").read()


def words(src):
    src = re.sub(r"(?s)\{#.*?#\}", " ", src)
    return len(re.sub(r"(?s)<[^>]+>|\{[{%].*?[%}]\}", " ", src).split())


print("1. the policy pages")
n = {p: words(tpl(p)) for p in ("about", "contact", "terms", "privacy")}
ck("each page is a page, not a stub", n["about"] >= 350 and n["contact"] >= 180 and n["terms"] >= 330 and n["privacy"] >= 550, str(n))
pv = tpl("privacy")
ck("privacy: Google's ad cookies, the two opt-outs, the host, what stays in the browser, video on a click",
   all(x in pv for x in ("Google AdSense", "google.com/settings/ads", "aboutads.info", "Cloudflare", "في متصفحك أنت",
                         "youtube-nocookie.com", "اختياراتك")))
ck("no analytics is described while none runs (CF_ANALYTICS_TOKEN is empty)", "Analytics" not in pv and "تحليلات" not in pv)
ck("the old name is on no policy page", not any("يلا سكور" in tpl(p) or "yallascore" in tpl(p).lower()
                                                 for p in ("about", "contact", "terms", "privacy", "editorial", "editors")))
ck("contact says how to ask for a correction and about an image; terms cover the videos, the games and betting",
   "طلب تصحيح" in tpl("contact") and "حقوق الصور" in tpl("contact")
   and all(x in tpl("terms") for x in ("يوتيوب", "بلا جوائز", "المراهنة", "آليًا بالجملة")))
ck("the templates keep their variables", "{{ contact_email }}" in tpl("contact") and "{{ site_name }}" in tpl("terms")
   and "{% if push_on %}" in pv and "{% if show_headlines %}" in tpl("about"))

print("2. the official reference of a data article")
ours = {"name": "بيانات الجون", "url": "https://elgoon.com/standings/england", "note": "data:number:england:17"}
r = A.official_reference([ours])
ck("a league piece gets its league's own site, with the note that says what it is",
   r == {"name": OFFICIAL_SITE["Premier League"][0], "url": OFFICIAL_SITE["Premier League"][1], "note": OFFICIAL_NOTE}, str(r))
ck("a club piece gets its club's league", (A.official_reference([dict(ours, note="data:minutes:al-ahly:11")]) or {}).get("url")
   == OFFICIAL_SITE["Egyptian Premier League"][1])
ck("a round piece too", (A.official_reference([dict(ours, note="round:italy:16")]) or {}).get("url") == OFFICIAL_SITE["Serie A"][1])
ck("no line for a pair, a news article, a league without an address, or an unknown subject",
   A.official_reference([dict(ours, note="data:h2h:al-ahly-zamalek:15")]) is None
   and A.official_reference([{"name": "في الجول", "url": "https://www.filgoal.com/x"}]) is None
   and A.official_reference([dict(ours, note="data:number:syria:9")]) is None
   and A.official_reference([dict(ours, note="data:number:no-such:9")]) is None
   and A.official_reference([]) is None and A.official_reference(None) is None)
ck("never twice: an article that already links the official host is left alone",
   A.official_reference([ours, {"name": "x", "url": "https://www.premierleague.com/news/1"}]) is None)
ck("every address is https, every competition is one of ours",
   all(u.startswith("https://") and nm for nm, u in OFFICIAL_SITE.values()) and set(OFFICIAL_SITE) <= set(COMP_SLUG))
ck("the reader's note is shown, our key is not", A.shown_note(OFFICIAL_NOTE) == OFFICIAL_NOTE and A.shown_note(ours["note"]) == "")
ck("the article page asks for it once, after the sources are read",
   io.open("site_pages/articles.py", encoding="utf-8").read().count("official_reference(_src)") == 1)

print("3. Arabic names")


def e(mid, xi_h, goals=(), subs=(), cards=()):
    return {"match_id": mid, "goals": list(goals), "cards": list(cards), "subs": list(subs),
            "lineups": {"h": {"formation": "4-4-2", "xi": [dict(p) for p in xi_h]}}}


E = [e(1, [{"name": "Moussa Kanté", "aid": 7}, {"name": "John Smith", "aid": 8}, {"name": "Ali Musa", "aid": 9}],
       goals=[{"side": "h", "player": "Moussa Kanté", "minute": "34"}, {"side": "h", "player": "John Smith", "minute": "50"}],
       subs=[{"side": "h", "in": "Ali Musa", "out": "Moussa Kanté", "minute": "70"}],
       cards=[{"side": "h", "player": "Unknown Guy", "minute": "80", "color": "y"}]),
     e(2, [{"name": "موسى كانتي", "aid": 7}, {"name": "John Smith", "aid": 18}, {"name": "علي موسى", "aid": 9}]),
     e(3, [{"name": "علي موسي", "aid": 9}, {"name": "جون سميث", "aid": 18}])]
names = MD.arabic_names(E)
ck("the feed's own spelling of the same athlete id is taken", names.get("Moussa Kanté") == "موسى كانتي", str(names))
ck("a Latin name two players carry is left alone", "John Smith" not in names)
ck("a player the feed spells two ways in Arabic is left alone", "Ali Musa" not in names)
ck("a squad list counts as the feed's spelling; the hand list wins over both",
   MD.arabic_names(E, [(8, "جون سميث الأول")]).get("John Smith") is None
   and MD.arabic_names([E[0]], [(7, "موسى كانتيه")]).get("Moussa Kanté") == "موسى كانتيه"
   and MD.arabic_names(E, (), {"Unknown Guy": "مجهول"})["Unknown Guy"] == "مجهول")
changed = MD.apply_names(E, MD.arabic_names(E, (), {"Unknown Guy": "مجهول"}))
ck("written everywhere the entry carries it: line-up, goal, substitution, card",
   changed == 4 and E[0]["goals"][0]["player"] == "موسى كانتي" and E[0]["subs"][0]["out"] == "موسى كانتي"
   and E[0]["lineups"]["h"]["xi"][0]["name"] == "موسى كانتي" and E[0]["cards"][0]["player"] == "مجهول", str(changed))
ck("...and nothing else is touched", E[0]["goals"][1]["player"] == "John Smith" and E[0]["subs"][0]["in"] == "Ali Musa")
ck("nothing to do is nothing done", MD.apply_names(E, {}) == 0 and MD.arabic_names([]) == {})
doc = json.load(io.open("player_names.json", encoding="utf-8"))
hand = MD.hand_names()
ar, lat = re.compile(r"^[\u0600-\u06FF ]+$"), re.compile(r"[A-Za-z]")
ck("player_names.json: Latin keys, Arabic values, no doubtful name among them",
   len(hand) == len(doc["names"]) >= 50 and all(lat.search(k) and ar.match(v) for k, v in hand.items())
   and not set(hand) & {x for xs in doc["pending"].values() for x in xs})
ck("a missing or broken file is an empty list, not a crash", MD.hand_names("no-such-file.json") == {})
src = io.open("site_lib/matchdata.py", encoding="utf-8").read()
ck("every reader of the details gets the names: merge_details returns through _named on both paths",
   src.count("return _named(") == 2 and "translit" not in src.lower().replace("transliterated by rule", ""))

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
