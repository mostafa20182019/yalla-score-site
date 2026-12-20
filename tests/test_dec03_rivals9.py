# -*- coding: utf-8 -*-
r"""Items 57-60 and 62 of the rival-sites review (2026-12-03).

    python tests/test_dec03_rivals9.py      (from the repo root; the built-site part needs a build)

57  «من يفوز؟» - the readers' vote on a match still to play (the Worker's side: test_worker_vote.mjs)
58  «اختبار اليوم» - questions computed from the tables, the charts and the week's results
59  the WhatsApp channel's link, the day its address is written
60  «نظام البطولة» - hand-written rules, shown only once the owner checked them
62  /player/<athlete id> for the squads of the curated clubs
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


print("57. the vote")
from site_lib import vote as VT                     # noqa: E402
m = {"home": "الأهلي", "away": "الزمالك", "kickoff": "2026-12-10", "koff_time": "20:00", "status": "UPCOMING"}
h = VT.vote_html(m, 4886683, "الأهلي", "الزمالك")
ck("a coming match: three choices, hidden until the script runs",
   'id="mp-vote"' in h and " hidden>" in h and h.count("<button") == 3 and 'data-p="h"' in h and 'data-p="d"' in h and 'data-p="a"' in h)
ck("the kick-off rides in Cairo time", f'data-ko="{int(datetime.datetime(2026, 12, 10, 18, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)}"' in h)
ck("it is a vote, never a forecast: no «توقّع»", "توقّع" not in h and "توقع" not in h and "للتسلية" in h)
ck("a played, running or postponed match has none", all(VT.vote_html(dict(m, status=s), 1, "a", "b") == "" for s in ("FINISHED", "LIVE", "PAUSED", "POSTPONED")))
ck("no kick-off time or no numeric id: none", VT.vote_html(dict(m, koff_time=None), 1, "a", "b") == "" and VT.vote_html(m, "x1", "a", "b") == "")
ck("a name cannot break the markup", "<script>" not in VT.vote_html(m, 1, "<script>", "b"))
js = rd("site_src", "snippets", "vote_js.html")
ck("the script votes once a browser and never after kick-off", "elgoonVote:" in js and "Date.now()>=ko" in js and "method:'POST'" in js)
w = rd("worker.js")
ck("the Worker counts under a day's cap and stores nothing about the reader",
   "/*vote_day*/" in w and "/*vote_add*/" in w and "VOTE_CAP" in w and 'url.pathname.startsWith("/vote/")' in w)

print("58. the quiz")
from site_lib import quiz as QZ                     # noqa: E402


def table(names, pts, played=10):
    return {"table": [{"pos": i + 1, "team": n, "pts": p, "played": played} for i, (n, p) in enumerate(zip(names, pts))]}


N8 = ["أ", "ب", "ج", "د", "هـ", "و", "ز", "ح"]
st = table(N8, [30, 27, 25, 20, 18, 15, 12, 9])
q = QZ.q_leader("Premier League", st)
ck("the leader is asked when he is alone on points", q and q["a"] == "أ" and len(q["opts"]) == 4 and "30" in q["why"])
ck("two clubs level on points: not asked", QZ.q_leader("Premier League", table(N8, [30, 30, 25, 20, 18, 15, 12, 9])) is None)
ck("a table a few matches old, a zeroed one, a group stage: not asked",
   QZ.q_leader("Premier League", table(N8, [9, 7, 6, 5, 4, 3, 2, 1], played=3)) is None
   and QZ.q_leader("Premier League", dict(st, zeroed=True)) is None and QZ.q_leader("Premier League", dict(st, groups=[1])) is None)
sc = [{"name": "هالاند", "team": "Manchester City FC", "value": 11}, {"name": "إيزاك", "team": "x", "value": 7},
      {"name": "باري", "team": "x", "value": 6}, {"name": "صلاح", "team": "x", "value": 6}]
ck("the top scorer is asked only when the chart is trusted and he leads alone",
   QZ.q_scorer("Premier League", sc, True)["a"] == "هالاند" and QZ.q_scorer("Premier League", sc, False) is None
   and QZ.q_scorer("Premier League", [dict(sc[0], value=7)] + sc[1:], True) is None)
import random                                       # noqa: E402
qp = QZ.q_points("Premier League", st, random.Random(1))
ck("the points question: four different numbers, none negative, the right one among them",
   qp and len(set(qp["opts"])) == 4 and qp["a"] in qp["opts"] and all(int(o) >= 0 for o in qp["opts"]))
fin = {"match_id": 9, "competition": "Premier League", "home": "أ", "away": "ب", "home_score": 2, "away_score": 1,
       "kickoff": "2026-12-01", "status": "FINISHED"}
qw = QZ.q_winner(fin, "الثلاثاء")
ck("the winner question never prints a score between two names", qw["a"] == "أ" and qw["opts"] == ["أ", "ب", "تعادل"]
   and not re.search(r"\d", qw["why"]) and QZ.q_winner(dict(fin, home_score=1), "x")["a"] == "تعادل")
ck("a match with no score is not asked", QZ.q_winner(dict(fin, home_score=None), "x") is None)
day = datetime.date(2026, 12, 3)
ms = [dict(fin, match_id=i, home=f"h{i}", away=f"a{i}", kickoff="2026-11-30") for i in range(6)] \
    + [dict(fin, match_id=50, home="قديم", kickoff="2026-11-20"), dict(fin, match_id=51, home="اليوم_نفسه", kickoff="2026-12-03"),
       dict(fin, match_id=52, competition="Iraq Stars League", home="فريق_عراقي", away="خصمه")]
qs = QZ.build(day, {"Premier League": st}, {"Premier League": sc}, {"Premier League": True}, ms)
ck("a day's test: N_Q questions, each answer inside its choices", len(qs) == QZ.N_Q and all(0 <= q["a"] < len(q["opts"]) for q in qs))
ck("the same day draws the same test; another day another",
   qs == QZ.build(day, {"Premier League": st}, {"Premier League": sc}, {"Premier League": True}, ms)
   and qs != QZ.build(day + datetime.timedelta(days=1), {"Premier League": st}, {"Premier League": sc}, {"Premier League": True}, ms))
ck("no question twice", len({q["q"] for q in qs}) == len(qs))
allq = " ".join(q["q"] for q in qs)
ck("an old match, today's match and a league outside the list are not asked", "فريق_عراقي" not in allq and "قديم" not in allq and "اليوم_نفسه" not in allq)
ck("too little data: no test", QZ.build(day, {}, {}, {}, ms[:2]) == [])

print("59. the WhatsApp channel")
from site_lib import config as CF                   # noqa: E402
from site_lib import shell as SH                    # noqa: E402
ck("no address: no link", CF.WA_CHANNEL_URL == "" and "واتساب</a>" not in SH.foot())
CF.WA_CHANNEL_URL = "https://whatsapp.com/channel/TEST"
ck("an address: the footer links it", 'href="https://whatsapp.com/channel/TEST"' in SH.foot())
CF.WA_CHANNEL_URL = ""

print("60. the rules")
from site_lib import rules as RL                    # noqa: E402
D = {"X": {"checked": "2026-12-05", "facts": ["يشارك 20 ناديًا.", "الفوز بثلاث نقاط."]}, "Y": {"checked": "", "facts": ["a"]},
     "Z": {"checked": "soon", "facts": ["a"]}, "W": {"checked": "2026-12-05", "facts": []}}
h = RL.rules_html("X", "الدوري", 20, data=D)
ck("a checked league: its lines and the date they were checked", 'id="lg-rules"' in h and h.count("<li>") == 2 and "5 ديسمبر 2026" in h)
ck("not checked, a date that is no date, no lines, an unknown league: nothing",
   all(RL.rules_html(k, "x", 20, data=D) == "" for k in ("Y", "Z", "W", "Q")))
ck("the lines say 20 clubs and the table has 18: nothing", RL.rules_html("X", "x", 18, data=D) == "")
real = RL.load(force=True)
# the owner read the five drafts and approved them on 2026-12-03 («صحيحة، أظهرها»)
ck("every league in the file is either dated by the owner or stays off the site",
   len([k for k in real if not k.startswith("_")]) >= 5
   and all(RL.checked(v) or RL.rules_html(k, "x", 0, data=real) == "" for k, v in real.items() if not k.startswith("_")))
ck("every draft states its clubs and stays off European places",
   all(RL.clubs_stated(v["facts"]) for k, v in real.items() if not k.startswith("_"))
   and not any("أبطال أوروبا" in f for k, v in real.items() if not k.startswith("_") for f in v["facts"]))

print("62. the player pages")
from site_lib import players as PL                  # noqa: E402
tp = {"slug": "t", "name": "النادي", "league": "L", "match_tokens": [("النادي", ("L",))]}
P = [{"id": 1, "name": "أحمد علي"}, {"id": 2, "name": "محمد حسن"}, {"id": 3, "name": "بديل"}, {"id": 4, "name": "لم يلعب"}]
xi = [{"name": "أحمد", "aid": 1, "rt": 7.0}, {"name": "محمد حسن", "aid": 2, "rt": 6.0}] + [{"name": f"x{i}", "aid": 100 + i} for i in range(9)]
E = {"lineups": {"h": {"xi": xi}}, "subs": [{"side": "h", "in": "بديل"}, {"side": "a", "in": "لم يلعب"}],
     "goals": [{"side": "h", "player": "أحمد", "minute": "10"}, {"side": "h", "player": "بديل", "minute": "80"},
               {"side": "a", "player": "محمد حسن", "minute": "5"}, {"side": "h", "player": "خصم", "minute": "50", "tag": "عكسية"}],
     "cards": [{"side": "h", "player": "محمد حسن", "color": "y"}, {"side": "h", "player": "المدرب", "color": "r"}]}
M = {"match_id": 1, "home": "النادي", "away": "خصم", "competition": "L", "status": "FINISHED", "kickoff": "2026-12-01"}
PL.match_details_for = lambda idx, m: (E, False)
PL._our_side = lambda t, m: "h"
used, n = PL.numbers(tp, [M, dict(M), dict(M, match_id=2, status="UPCOMING")], {"x": 1}, P)
ck("one match with a line-up is one match, counted once", used == 1)
ck("a start is his by the athlete id, whatever name the eleven printed", n[1]["starts"] == 1 and n[1]["apps"] == 1)
ck("...and the goal printed under that name is his", n[1]["goals"] == 1 and n[1]["scored"][0][1] == "10")
ck("a substitute's appearance and goal by his exact squad name", n[3]["apps"] == 1 and n[3]["starts"] == 0 and n[3]["goals"] == 1)
ck("the other side's substitute and goal are not ours; an own goal is nobody's", n[4]["apps"] == 0 and n[2]["goals"] == 0)
ck("a card is his; a booked coach is not a player", n[2]["yellow"] == 1 and sum(r["red"] for r in n.values()) == 0)
ck("an average rating needs MIN_RATED rated starts", n[1]["rating"] == "")
# 2026-12-07 - the enriched page: his matches one by one, the record when he starts
E2 = dict(E, subs=[{"side": "h", "in": "بديل", "out": "أحمد", "minute": "63"}, {"side": "a", "in": "x", "out": "محمد حسن", "minute": "70"}])
PL.match_details_for = lambda idx, m: (E2, False)
M2 = dict(M, home_score=2, away_score=1)
_, n2 = PL.numbers(tp, [M2], {"x": 1}, P)
ck("the log has one line per match he played, none for a match he missed", len(n2[1]["log"]) == 1 and n2[4]["log"] == [])
ck("a starter's line carries the minute he went off, his goal and his rating",
   n2[1]["log"][0]["start"] and n2[1]["log"][0]["off"] == "63" and n2[1]["log"][0]["goals"] == 1 and n2[1]["log"][0]["rt"] == 7.0)
ck("a substitute's line carries the minute he came on", (not n2[3]["log"][0]["start"]) and n2[3]["log"][0]["on"] == "63")
ck("the other side's change takes nobody of ours off", n2[2]["log"][0]["off"] == "")
ck("the card is on the line of its match", n2[2]["log"][0]["yellow"] == 1)
rc = PL.started_record(tp, n2[1]["log"])
ck("the record counts the matches he STARTED, with the club's goals", rc == {"n": 1, "w": 1, "d": 0, "l": 0, "gf": 2, "ga": 1})
ck("a substitute's match is not in the started record", PL.started_record(tp, n2[3]["log"])["n"] == 0)
ck("a match without a stored score is left out of the record", PL.started_record(tp, PL.numbers(tp, [M], {"x": 1}, P)[1][1]["log"])["n"] == 0)
ck("the place in the squad: 1 + those with more; none for a zero", PL.place(n2, 1, "goals") == 1 and PL.place(n2, 4, "apps") == 0)
PL._TABLES.clear()
PL._TABLES.update({"scorers": [{"competition": "L", "scorers": [{"photo": "x/Athletes/9", "value": 5}, {"photo": "x/Athletes/1", "value": 3},
                                                                 {"photo": "x/Athletes/12", "value": 3}]}], "assists": []})
ck("the league table place is his by the athlete id (1 is not 12)", PL.league_place(1) == [{"kind": "scorers", "comp": "L", "value": 3, "place": 2}]
   and PL.league_place(2) == [])
PL._TABLES.clear()
ck("an indexed page needs five appearances", PL.MIN_APPS == 5)
PL.reset()
ck("a player listed in two squads gets ONE page, the first club's", PL.claim(7, "a") and not PL.claim(7, "b") and PL.claim(7, "a"))
PL.reset()

dist = "dist"
if os.path.isdir(dist):
    print("built site")
    pages = glob.glob(os.path.join(dist, "player", "*.html"))
    print(f"       player pages: {len(pages)}")
    ck("player pages are written", len(pages) > 50)
    sm = "".join(rd(p) for p in glob.glob(os.path.join(dist, "sitemap*.xml")))
    listed = set(re.findall(r"/player/(\d+)", sm))
    thin = [os.path.basename(p) for p in pages if os.path.basename(p)[:-5] not in listed and 'content="noindex"' not in rd(p)]
    # 2026-12-13 (SEO review item 21): the sitemap names FEWER pages than are
    # indexable (players.in_sitemap). A page left out of it is either not
    # indexed, or indexable with at least MIN_APPS of his matches.
    thin = [t for t in thin if rd(dist, "player", t).count('class="pl-w"') < PL.MIN_APPS]
    ck("an indexable page out of the sitemap still lists MIN_APPS of his matches", not thin, str(thin[:3]))
    fat = [i for i in list(listed)[:60] if 'id="pl-nums"' not in rd(dist, "player", i + ".html") or 'content="noindex"' in rd(dist, "player", i + ".html")]
    thin = [i for i in list(listed)[:60] if rd(dist, "player", i + ".html").count('class="pl-w"') < PL.MIN_APPS]
    # 2026-12-20: with players.PLAYERS_INDEXED off the sitemap names no player page at all
    _on = PL.PLAYERS_INDEXED
    ck("a page in the sitemap lists at least MIN_APPS of his matches", (bool(listed) == _on) and not thin, str(thin[:3]))
    ck("a page in the sitemap has the player's numbers and is indexed", (bool(listed) == _on) and not fat, str(fat[:3]))
    ah = rd(dist, "team", "al-ahly.html")
    ck("a curated club's squad table links its players", len(re.findall(r'href="/player/\d+', ah)) >= 11)
    ck("every linked player page exists", all(os.path.exists(os.path.join(dist, "player", i + ".html")) for i in re.findall(r'href="/player/(\d+)', ah)))
    ck("a page-only club's squad links none", "/player/" not in rd(dist, "team", "al-merrikh.html"))
    qz = rd(dist, "quiz.html")
    ck("the quiz page is built, not indexed, linked from the footer", 'content="noindex"' in qz and 'href="/quiz.html"' in rd(dist, "index.html") or 'href="/quiz"' in rd(dist, "index.html"))
    ck("every question has its answer among its choices",
       all(int(a) < len(re.findall(r"<button", blk)) for a, blk in re.findall(r'<div class="qz-q" data-a="(\d+)">(.*?)<p class="qz-w">', qz, re.S)))
    vp = [p for p in glob.glob(os.path.join(dist, "m", "*.html")) if 'id="mp-vote"' in rd(p)]
    print(f"       match pages with the vote: {len(vp)}")
    ck("no finished match's page carries the vote", not any('id="mp-ribbon"' in rd(p) for p in vp[:200]))
    from site_lib.competitions import COMP_SLUG
    ok_slugs = {COMP_SLUG.get(k) for k, v in real.items() if not k.startswith("_") and RL.checked(v)}
    shown = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(dist, "standings", "*.html")) if 'id="lg-rules"' in rd(p)}
    print(f"       standings pages with the rules: {sorted(shown)}")
    ck("no standings page shows rules the owner has not checked", shown <= ok_slugs, str(shown - ok_slugs))
    ck("the vote script is in the bundle", "elgoonVote:" in rd(dist, "assets", "app.js"))

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
