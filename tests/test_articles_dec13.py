# -*- coding: utf-8 -*-
r"""The article pipeline, SEO review items 14-18 (2026-12-13).

    python tests/test_articles_dec13.py     (from the repo root)

14 the club's table is not the data piece of every day
15 the head-to-head pack counts what the pair's page counts
16 a preview's brief can carry the kick-off on the Riyadh clock (behind a switch)
17 a report's headline is in the past tense; no table piece while a round is played
18 the club's identity card is not the image of every news piece
"""
import datetime
import importlib
import io
import json
import os
import sys
import tempfile
from zoneinfo import ZoneInfo

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
fails = []


def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)


os.environ.pop("DATA_KINDS_NEW", None)
os.environ.pop("MATCH_SAUDI_TIME", None)
import data_brief as DB                                    # noqa: E402

# ---------------------------------------------------------------- 14
ck("1 `standing` is the LAST kind the list offers", DB.KINDS[-1] == "standing" and DB.KINDS[0] != "standing", str(DB.KINDS))
ck("2 the new kinds are not offered until the owner's switch is on", not set(DB.NEW_KINDS) & set(DB.KINDS))
os.environ["DATA_KINDS_NEW"] = "on"
importlib.reload(DB)
ck("3 ... and are, once it is - still before `standing`",
   set(DB.NEW_KINDS) <= set(DB.KINDS) and DB.KINDS[-1] == "standing", str(DB.KINDS))
os.environ.pop("DATA_KINDS_NEW", None)

EG = "Egyptian Premier League"
arts = [{"article_id": "10", "pub_date": "2026-12-10", "sources": [{"note": "data:standing:pyramids:10"}]},
        {"article_id": "9", "pub_date": "2026-11-01", "sources": [{"note": "data:standing:arsenal:9"}]},
        {"article_id": "8", "pub_date": "2026-12-12", "sources": [{"note": "data:minutes:zamalek:9"}]}]
ck("4 a table piece of the league three days ago holds back every club of that league",
   DB.league_written(arts, EG, "2026-12-13") == "10")
ck("5 ... not another league's, not after the gap, and another kind does not count",
   DB.league_written(arts, "Premier League", "2026-12-13") is None
   and DB.league_written(arts, EG, "2026-12-16") is None
   and DB.league_written(arts[2:], EG, "2026-12-13") is None)


# ---------------------------------------------------------------- 17 (the table)
def rd(n, *ms):
    return {"round": n, "matches": [{"status": s, "kickoff": d} for s, d in ms]}


def fxt(*rounds):
    return [{"competition": EG, "rounds": list(rounds)}]


T = "2026-12-13"
ck("6 a round half played, the rest tomorrow: the table waits",
   DB.round_in_play(fxt(rd(11, ("FINISHED", "2026-12-12"), ("UPCOMING", "2026-12-14"))), EG, T) == (11, 1))
ck("7 a round all played, the next one not begun: the table is written",
   DB.round_in_play(fxt(rd(10, ("FINISHED", "2026-12-10")), rd(11, ("UPCOMING", "2026-12-14"))), EG, T) is None)
ck("8 a match put off for weeks does not hold the table back",
   DB.round_in_play(fxt(rd(9, ("FINISHED", "2026-11-25"), ("UPCOMING", "2027-01-20"))), EG, T) is None)
ck("9 a live match does", DB.round_in_play(fxt(rd(11, ("LIVE", T))), EG, T) == (11, 1))
ck("10 another league's round is not this league's", DB.round_in_play(fxt(rd(11, ("LIVE", T))), "Premier League", T) is None)

# ---------------------------------------------------------------- 15
DB.near_fixture = lambda *a, **k: True
from site_lib import h2h as H                              # noqa: E402

b = DB.h2h("al-ahly-zamalek")
pair = next(p for p in H.PAIRS if p["slug"] == "al-ahly-zamalek")
page = H.meetings(pair, H.page_history(pair), {})
ck("11 the pack of a pair with a checked record counts the page's games, from the page's first day",
   b["full_record"] and b["meetings_on_record"] >= len(page) >= 81 and b["first_on_record"] == "1997-12-12",
   str((b["meetings_on_record"], b["first_on_record"])))
ck("12 it hands the writer the page's link and the words to link it with",
   b["links"]["h2h"].endswith("/h2h/al-ahly-zamalek") and b["link_text"] == "تاريخ مواجهات الأهلي والزمالك")
ck("13 the note refuses «محفوظة لدى الجون» and an all-time claim",
   "لا تكتب «محفوظة لدى الجون»" in b["note"] and "ولا تكتب «عبر التاريخ»" in b["note"])
other = next((p["slug"] for p in H.PAIRS if not H.load_full(p).get("games")
              and len(H.meetings(p, H.load_history(p), {})) >= DB.MIN_MEETINGS and p.get("a_slug")), None)
if other:
    try:
        o = DB.h2h(other)
        ck("14 a pair without one says so: «في آخر N مواجهة»", not o["full_record"] and "في آخر N مواجهة" in o["note"])
    except DB.NoPack:
        pass

# ---------------------------------------------------------------- the new kinds
os.environ["DATA_KINDS_NEW"] = "on"
try:
    s = DB.scorers("egypt")
    g = [r["goals"] for r in s["scorers"]]
    ck("15 scorers: ten at most, most goals first, the leaders named, a key that changes with the round",
       len(g) <= DB.SCORERS_N and g == sorted(g, reverse=True) and all(r["goals"] == g[0] for r in s["leaders"])
       and s["data_source"]["note"].startswith("data:scorers:egypt:r"), str(s["data_source"]))
except DB.NoPack as e:
    print("  --   15 no scorers pack on today's data:", e)
try:
    u = DB.upcoming("al-ahly")
    ds = [m["kickoff"] for m in u["matches"]]
    ck("16 upcoming: the club's next matches in order, each with its page, one piece a month",
       DB.UPCOMING_MIN <= len(ds) <= DB.UPCOMING_N and ds == sorted(ds) and all(m["url"].startswith("https://elgoon.com/m/") for m in u["matches"])
       and u["data_source"]["note"] == f"data:upcoming:al-ahly:{DB.REF_TODAY[:7]}", str(u["data_source"]))
except DB.NoPack as e:
    print("  --   16 no upcoming pack on today's data:", e)
os.environ.pop("DATA_KINDS_NEW", None)

# ---------------------------------------------------------------- 16
import match_brief as MB                                   # noqa: E402

ko = datetime.datetime(2026, 12, 14, 21, 0, tzinfo=ZoneInfo("Africa/Cairo"))
ck("17 no Saudi time in the brief until the switch is on", MB._saudi(ko) == {})
os.environ["MATCH_SAUDI_TIME"] = "on"
ck("18 on: 21:00 in Cairo is 22:00 in Riyadh in winter", MB._saudi(ko) == {"kickoff_saudi": "22:00"})
ck("19 ... and the same hour in summer, when Cairo moves its clock",
   MB._saudi(datetime.datetime(2026, 7, 14, 21, 0, tzinfo=ZoneInfo("Africa/Cairo"))) == {"kickoff_saudi": "21:00"})
ck("20 a match with no kick-off has none", MB._saudi(None) == {})
os.environ.pop("MATCH_SAUDI_TIME", None)
pm = io.open(os.path.join(".github", "prompts", "match-article.md"), encoding="utf-8").read()
ck("21 the prompt writes it only from the brief", "`kickoff_saudi`" in pm and "never \ncomputed" not in pm and "never computed" in pm.replace("\n", " "))
wf = io.open(os.path.join(".github", "workflows", "match-article.yml"), encoding="utf-8").read()
wd = io.open(os.path.join(".github", "workflows", "daily-article.yml"), encoding="utf-8").read()
ck("22 the two switches reach their runs",
   "MATCH_SAUDI_TIME: ${{ vars.MATCH_SAUDI_TIME }}" in wf and "DATA_KINDS_NEW: ${{ vars.DATA_KINDS_NEW }}" in wd)

# ---------------------------------------------------------------- 17 (the headline)
import seo_gate as SG                                      # noqa: E402

brief = {"kind": "report", "match": {"home": "ليفربول", "away": "سندرلاند", "score": "2-1", "match_id": 1}}


def title_problems(t):
    rec = {"kind": "report", "match_id": 1, "title": t, "summary": "", "body": "", "faq": []}
    return [p for p in SG.seo_problems(rec, brief) if "PAST tense" in p]


ck("23 a report headline in the present is refused, with the verb named",
   any("يهديان" in p for p in title_problems("نتيجة مباراة ليفربول وسندرلاند 2-1: فيرتز وباركولا يهديان الفوز")))
ck("24 the same headline in the past passes", not title_problems("نتيجة مباراة ليفربول وسندرلاند 2-1: فيرتز وباركولا أهديا الفوز"))
ck("25 «تعادل» the noun is not a present verb", not title_problems("نتيجة مباراة ليفربول وسندرلاند 2-1: تعادل ضاع في الدقيقة 90"))
ck("26 «ليفربول فاز على سندرلاند 2-1» passes", not title_problems("ليفربول فاز على سندرلاند 2-1.. أهداف وملخص المباراة"))

# ---------------------------------------------------------------- 18
import article_put as AP                                   # noqa: E402

reg = {"photos": [
    {"file": "x-card.jpg", "slug": "x", "subject": "شعار إكس", "is_person": False, "credit": "الصورة: تصميم الجون"},
    {"file": "x-ground.jpg", "slug": "x", "subject": "ملعب إكس", "is_person": False, "credit": "صورة: الملعب"},
    {"file": "x-player.jpg", "slug": "x", "subject": "لاعب", "is_person": True, "credit": "صورة: لاعب"},
    {"file": "y-card.jpg", "slug": "y", "subject": "شعار واي", "is_person": False, "credit": "الصورة: تصميم الجون"},
]}
tmp = os.path.join(tempfile.mkdtemp(), "reg.json")
json.dump(reg, io.open(tmp, "w", encoding="utf-8"), ensure_ascii=False)


def art(i, img, **kw):
    return dict({"article_id": str(i), "image_url": f"https://elgoon.com/media/{img}"}, **kw)


rec = {"title": "خبر", "image_url": "https://elgoon.com/media/x-card.jpg", "image_credit": "الصورة: تصميم الجون"}
used = [art(1, "x-card.jpg"), art(2, "other.jpg")]
p = AP.image_repeat_problems(rec, used, tmp)
ck("27 the card again while the folder holds an unused photo of the ground: refused, and the photo is named",
   len(p) == 1 and "x-ground.jpg" in p[0] and "x-player.jpg" not in p[0], str(p))
ck("28 the card's first use in the window passes", AP.image_repeat_problems(rec, [art(2, "other.jpg")], tmp) == [])
ck("29 a club with nothing but its card keeps it",
   AP.image_repeat_problems(dict(rec, image_url="https://elgoon.com/media/y-card.jpg"), [art(1, "y-card.jpg")], tmp) == [])
ck("30 when every photo of the ground was used too, the card stands",
   AP.image_repeat_problems(rec, used + [art(3, "x-ground.jpg")], tmp) == [])
ck("31 a match piece is not judged (its card is the fixture's)",
   AP.image_repeat_problems(dict(rec, kind="report", match_id=5), used, tmp) == [])
ck("32 a match piece's image does not fill the window",
   AP.image_repeat_problems(rec, [art(1, "x-card.jpg", kind="report", match_id=7)] + [art(i, "o.jpg") for i in range(2, 4)], tmp) == [])
ck("33 only the last ten news pieces count",
   AP.image_repeat_problems(rec, [art(1, "x-card.jpg")] + [art(i, "o.jpg") for i in range(2, 13)], tmp) == [])
ck("34 a photo, used again, is the designer's business, not this guard's",
   AP.image_repeat_problems(dict(rec, image_url="https://elgoon.com/media/x-ground.jpg"), [art(1, "x-ground.jpg")], tmp) == [])
keep = AP.b.load
AP.b.load = lambda name: used if name == "articles.json" else keep(name)
out = AP.club_image_fallback({"title": "خبر بلا صورة"}, ["x"], tmp)
ck("35 a story with no image takes the club's unused photo before its card",
   out.get("image_url", "").endswith("/x-ground.jpg") and out.get("image_credit") == "صورة: الملعب", str(out))
out = AP.club_image_fallback({"title": "خبر بلا صورة"}, ["y"], tmp)
ck("36 ... and the card when the folder has nothing else", out.get("image_url", "").endswith("/y-card.jpg"))
AP.b.load = keep

pd = io.open(os.path.join(".github", "prompts", "daily-article.md"), encoding="utf-8").read()
ck("37 the daily prompt: the table last, one a league, the pair's count as the page shows it",
   "`standing` is LAST" in pd and "one table piece a league, not one a club" in pd and "never «محفوظة لدى الجون»" in pd)

print()
if fails:
    print(f"{len(fails)} FAILED: " + "; ".join(fails))
    sys.exit(1)
print("all good")
