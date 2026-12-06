# -*- coding: utf-8 -*-
r"""Item 65 of the rival-sites review (2026-12-03): «الغيابات قبل المباراة».

    python tests/test_dec03_rivals8.py      (from the repo root; the built-site part needs a build)
"""
import datetime
import glob
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


def rd(*p):
    return io.open(os.path.join(*p), encoding="utf-8").read()


import fetch_data as FD                             # noqa: E402
import data_store as DS                             # noqa: E402
from site_lib import missing as MS                  # noqa: E402

print("65. the feed's list")
GAME = {"members": [{"id": 1, "name": "هاري كين\t"}, {"id": 2, "name": "كيميتش"}, {"id": 3, "name": "أوباميكانو"},
                    {"id": 4, "name": "المدرب"}, {"id": 5, "name": "أساسي"}, {"id": 6, "name": "غائب بلا سبب"}, {"id": 8, "name": "ضيف"}],
        "homeCompetitor": {"lineups": {"members": [
            {"id": 1, "status": 3, "injury": {"categoryId": 1, "reason": "اصابة في الكاحل", "expectedReturn": "Early March 2027"}},
            {"id": 2, "status": 3, "injury": None, "suspension": {"id": 1, "name": "بطاقة حمراء"}},
            {"id": 3, "status": 5, "isDoubtful": True, "injury": {"categoryId": 1, "reason": "اصابة الركبة", "expectedReturn": "شكوك حول مشاركة"}},
            {"id": 4, "status": 4}, {"id": 5, "status": 1}, {"id": 6, "status": 3, "injury": {"categoryId": 3}},
            {"id": 7, "status": 3, "injury": {"categoryId": 1}}]}},
        "awayCompetitor": {"lineups": {"members": [{"id": 8, "status": 3, "suspension": {"id": 2}}]}}}
ms = FD._missing_of(GAME)
by = {p["n"]: p for p in ms["h"]}
ck("an injured player: the injury and the expected return as the feed words them",
   by["هاري كين"] == {"n": "هاري كين", "doubt": False, "k": "inj", "why": "اصابة في الكاحل", "ret": "Early March 2027"})
ck("a suspended player: the card", by["كيميتش"]["k"] == "sus" and by["كيميتش"]["sus"] == 1 and ms["a"][0]["sus"] == 2)
ck("a doubtful player is marked", by["أوباميكانو"]["doubt"] is True)
ck("the coach, a starter and a player with no name are not in it", len(ms["h"]) == 4 and "المدرب" not in by and "أساسي" not in by)
ck("listed with no reason: no reason", by["غائب بلا سبب"]["k"] == "out")
ck("no game: two empty sides", FD._missing_of(None) == {"h": [], "a": []})

now = datetime.datetime(2026, 12, 3, 12, 0, tzinfo=FD.CAIRO)


def g(i, day, hour=18, **kw):
    return dict({"id": i, "statusGroup": 2, "hasMissingPlayers": True, "startTime": f"2026-12-{day:02d}T{hour:02d}:00:00+02:00",
                 "homeCompetitor": {"name": f"h{i}"}, "awayCompetitor": {"name": f"a{i}"}}, **kw)


calls = []


def feed(path):
    calls.append(path)
    if path.startswith("games/current"):
        return {"games": [g(1, 4), g(2, 5, hasMissingPlayers=False), g(3, 9), g(4, 3, statusGroup=4), g(5, 3, hour=10)]}
    return {"game": GAME}


FD.time.sleep = lambda s: None
items, dbg = FD.fetch_upcoming_missing([], fetch=feed, now=now)
ck("only a coming match the list flags, inside the window, is asked",
   [e["match_id"] for e in items] == [1] and len(calls) == 2, str(calls))
ck("the entry: the pair, the day, the time of the read, both sides",
   items[0]["home"] == "h1" and items[0]["date"] == "2026-12-04" and items[0]["at"] == "2026-12-03T12:00:00+02:00" and len(items[0]["missing"]["h"]) == 4)
calls.clear()
FD.fetch_upcoming_missing(items, fetch=feed, now=now + datetime.timedelta(hours=2))
ck("two hours later it is not asked again", len(calls) == 1)
calls.clear()
FD.fetch_upcoming_missing(items, fetch=feed, now=now + datetime.timedelta(hours=FD.MISSING_REFRESH_H, minutes=1))
ck("after MISSING_REFRESH_H hours it is", len(calls) == 2)
many = {"games": [g(100 + k, 4) for k in range(30)]}
calls.clear()
FD.fetch_upcoming_missing([], fetch=lambda p: (calls.append(p), many if p.startswith("games/current") else {"game": GAME})[1], now=now)
ck("never more than MISSING_CAP game pages a run", len(calls) == 1 + FD.MISSING_CAP, str(len(calls)))
ck("a dead feed keeps what we had", FD.fetch_upcoming_missing(items, fetch=lambda p: 1 / 0, now=now)[0] == items)
ck("missing.json is a store file, merged by match id, not committed",
   "missing.json" in DS.STORE_FILES and DS.ACCUMULATING["missing.json"]({"match_id": 7}) == "7" and "data/missing.json" in rd(".gitignore"))

print("65. the words")
ck("the feed's English returns are read", MS.back_ar("Early March 2027") == "أوائل مارس 2027" and MS.back_ar("Mid December 2026") == "منتصف ديسمبر 2026"
   and MS.back_ar("Late January 2027") == "أواخر يناير 2027" and MS.back_ar("About a week") == "خلال أسبوع تقريبًا"
   and MS.back_ar("About 1-2 weeks") == "خلال أسبوع إلى أسبوعين" and MS.back_ar("About 3-4 weeks") == "خلال 3 إلى 4 أسابيع")
ck("its Arabic ones too", MS.back_ar("أنهى الموسم ") == "انتهى موسمه" and MS.back_ar("عاد إلى تدريبات") == "عاد إلى التدريبات")
ck("a form we do not know is left out, never guessed", MS.back_ar("Unknown") == "" and MS.back_ar("Early Smarch 2027") == ""
   and MS.back_ar("شكوك حول مشاركة") == "" and MS.back_ar(None) == "")
ck("an English injury name is not printed: plain «إصابة»", MS.why_ar({"k": "inj", "why": "Knock injury"}) == "إصابة"
   and MS.why_ar({"k": "inj", "why": ""}) == "إصابة" and MS.why_ar({"k": "inj", "why": "ارتجاج"}) == "ارتجاج")
ck("a suspension names its card; no reason stays none",
   "حمراء" in MS.why_ar({"k": "sus", "sus": 1}) and "الصفراء" in MS.why_ar({"k": "sus", "sus": 2}) and MS.why_ar({"k": "sus", "sus": 9}) == "موقوف"
   and MS.why_ar({"k": "out"}) == "")

print("65. the block")
T = datetime.datetime(2026, 12, 3, 18, 0, tzinfo=datetime.timezone.utc)
E = {"match_id": 1, "home": "الأهلي", "away": "الزمالك", "date": "2026-12-04", "at": "2026-12-03T12:00:00+02:00", "missing": ms}
m = {"home": "الأهلي", "away": "الزمالك", "kickoff": "2026-12-04", "status": "UPCOMING"}
ck("a fresh list is indexed", MS.setup([E], now=T) == 1 and MS.for_match(m) is not None)
h = MS.missing_html(m, "الأهلي", "الزمالك")
ck("the block: both sides, the injury, the return, the card", 'id="mp-missing"' in h and "هاري كين" in h and "اصابة في الكاحل" in h
   and "العودة المتوقعة: أوائل مارس 2027" in h and "موقوف: بطاقة حمراء" in h and "موقوف: تراكم البطاقات الصفراء" in h)
ck("a doubtful player is listed apart, with no return date",
   h.index("مشكوك في مشاركتهم") < h.index("أوباميكانو") and h.index("غائبون") < h.index("هاري كين") < h.index("مشكوك في مشاركتهم")
   and "العودة المتوقعة" not in h[h.index("أوباميكانو"):h.index("أوباميكانو") + 120])
ck("it says whose list it is, when it was read, and that it can change", "بيانات المباراة حتى 3 ديسمبر، 12:00" in h and "قد تتغيّر" in h)
ck("no English word reaches the page", not re.search(r"[A-Za-z]{3,}", re.sub(r"<[^>]+>", " ", h)))
ck("a played or running match shows nothing", MS.missing_html(dict(m, status="FINISHED"), "a", "b") == "" and MS.missing_html(dict(m, status="LIVE"), "a", "b") == "")
ck("the return leg and another day are other matches", MS.for_match(dict(m, home="الزمالك", away="الأهلي")) is None
   and MS.for_match(dict(m, kickoff="2026-12-11")) is None)
ck("a list older than FRESH_H hours is not shown at all",
   MS.setup([E], now=T + datetime.timedelta(hours=MS.FRESH_H + 1)) == 0 and MS.missing_html(m, "a", "b") == "")
ck("an entry with no readable time, or with two empty sides, is not shown",
   MS.setup([dict(E, at="x"), dict(E, at=None), dict(E, missing={"h": [], "a": []})], now=T) == 0)
MS.setup([dict(E, missing={"h": [{"n": "", "k": "inj"}], "a": []})], now=T)
ck("a side with no printable player: no block", MS.missing_html(m, "a", "b") == "")
# 2026-12-06: the feed sent «Geoffrey Kondogbia» untranslated and every publish stopped
ck("a player whose name is still in English is left out", MS._rows([{"n": "Geoffrey Kondogbia", "k": "inj"}]) == []
   and len(MS._rows([{"n": "Geoffrey Kondogbia", "k": "inj"}, {"n": "كوندوجبيا", "k": "inj"}])) == 1)

dist = "dist"
if os.path.isdir(dist):
    print("built site")
    pages = [p for p in glob.glob(os.path.join(dist, "m", "*.html")) if 'id="mp-missing"' in rd(p)]
    print(f"       match pages with the block: {len(pages)}")
    bad = [os.path.basename(p) for p in pages
           if re.search(r"[A-Za-z]{3,}", re.sub(r"<[^>]+>", " ", re.search(r'id="mp-missing">(.*?)</section>', rd(p), re.S).group(1)))]
    ck("no block carries an English word", not bad, str(bad[:3]))
    ck("no finished match's page carries it", not any('class="mp-ribbon"' in rd(p) or 'id="mp-ribbon"' in rd(p) for p in pages))

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
