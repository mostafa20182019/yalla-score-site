# -*- coding: utf-8 -*-
r"""A page for every club of the Egyptian and the Saudi league (2026-11-20).

    python tests/test_league_pages.py      (from the repo root, after a build)

clubs.LEAGUE_PAGES adds thirty-five page-only entries, and fifteen more
for the Premier League (2026-12-01). The danger is names:
«الأهلي», «الهلال», «الاتحاد» and «المصري» each mean something else on this
site. So: every entry is matched by the feed's exact name inside its own
league's competitions, a Saudi namesake's page says «السعودي», no bare news
token can catch another club's story, and slugs are unique and never those
of an existing page.
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

from site_lib import clubs as CL                # noqa: E402
from site_lib.config import load                # noqa: E402
from site_lib.names import _team_match, _team_news   # noqa: E402

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


LP = CL.LEAGUE_PAGES
by = {tp["slug"]: tp for tp in CL.TEAM_PAGES}

print("1. what a league page is")
ENG = [tp for tp in LP if tp["league"] == "Premier League"]
ESP = [tp for tp in LP if tp["league"] == "Primera Division"]
ITA = [tp for tp in LP if tp["league"] == "Serie A"]
ck("every one is page_only + league_page, with one exact feed name and a scope (a football-data league's club: one per feed)",
   all(tp.get("page_only") and tp.get("league_page") and len(tp["match_tokens"]) == (2 if tp in ENG + ESP + ITA else 1)
       and all(isinstance(sc, tuple) for _, sc in tp["match_tokens"]) for tp in LP))
ck("slugs: ASCII, unique across every club page", len(by) == len(CL.TEAM_PAGES)
   and all(re.fullmatch(r"[a-z0-9-]{2,40}", tp["slug"]) for tp in LP))
ck("none of them is a curated side (no ticker, no live cards, no match pieces, no form posts)",
   not any(tp in CL.CURATED_PAGES or tp in CL.MATCH_PIECE_PAGES for tp in LP))

print("2. names that mean something else here")
M = lambda comp, h, a: {"competition": comp, "home": h, "away": a}      # noqa: E731
ck("«الأهلي» in the Saudi league is the Saudi club's page, in the Egyptian league the Egyptian one",
   _team_match(by["al-ahli-saudi"], M("Saudi Pro League", "الأهلي", "النصر"))
   and not _team_match(by["al-ahli-saudi"], M("Egyptian Premier League", "الأهلي", "سموحة"))
   and not _team_match(by["al-ahly"], M("Saudi Pro League", "الأهلي", "النصر")))
ck("«الهلال» in the Saudi league is not الهلال السوداني, and the other way round",
   _team_match(by["al-hilal-saudi"], M("Saudi Pro League", "الهلال", "الفتح"))
   and not _team_match(by["al-hilal-saudi"], M("CAF Champions League", "الهلال السوداني", "حوريا"))
   and not _team_match(by["al-hilal-sudan"], M("Saudi Pro League", "الهلال", "الفتح")))
ck("«الاتحاد» (Saudi) and «الاتحاد السكندري» never share a match",
   not _team_match(by["al-ittihad-saudi"], M("Egyptian Premier League", "الاتحاد السكندري", "زد"))
   and not _team_match(by["al-ittihad-alexandria"], M("Saudi Pro League", "الاتحاد", "نيوم")))
ck("«المصري» the club is not «مصر» the national team",
   _team_match(by["al-masry"], M("Egyptian Premier League", "المصري", "زد"))
   and not _team_match(by["al-masry"], M("Africa Cup of Nations Qualification", "مصر", "مالاوي"))
   and not _team_match(by["egypt"], M("Egyptian Premier League", "المصري", "زد")))
ck("a Saudi namesake's page says so in its name",
   all("السعودي" in by[s]["name"] for s in ("al-ahli-saudi", "al-hilal-saudi", "al-ittihad-saudi",
                                             "al-nassr", "al-shabab-saudi", "al-faisaly-saudi")))
A = lambda t: {"title": t, "summary": ""}      # noqa: E731
ck("news: «الدوري المصري» is not a story of المصري; a bare «الأهلي» / «الهلال» / «الاتحاد» is nobody's league page",
   not any(_team_news(tp, A("ترتيب الدوري المصري بعد الجولة 12")) for tp in LP)
   and not any(_team_news(tp, A("الأهلي يفوز على الزمالك")) for tp in LP)
   and not any(_team_news(tp, A("الهلال يتعادل مع الاتحاد")) for tp in LP))
ck("news: the club's own phrase does land on its page",
   _team_news(by["al-masry"], A("المصري البورسعيدي يعلن قائمته")) and _team_news(by["al-ahli-saudi"], A("الأهلي السعودي يضم لاعبًا"))
   and _team_news(by["smouha"], A("سموحة يفوز")))
ck("no league page's news token is a bare name another page answers to",
   not [(tp["slug"], t) for tp in LP for t in tp["news_tokens"]
        if t in ("الأهلي", "الهلال", "الاتحاد", "المصري", "النصر", "الشباب", "الفتح", "الخليج", "الرياض", "زد", "القناة", "الجونة")])

print("2b. the Premier League (2026-12-01)")
PL, UCL, UEL = "Premier League", "UEFA Champions League", "UEFA Europa League"
ck("fifteen pages: with the five curated clubs, the twenty of the table", len(ENG) == 15)
ck("the league and the Champions League under football-data's name, the Europa League under the feed's Arabic one",
   _team_match(by["tottenham"], M(PL, "Tottenham Hotspur FC", "Fulham FC"))
   and _team_match(by["newcastle"], M(UCL, "FC Porto", "Newcastle United FC"))
   and _team_match(by["sunderland"], M(UEL, "سندرلاند", "سيلتيك"))
   and not _team_match(by["sunderland"], M("Saudi Pro League", "سندرلاند", "النصر")))
ck("a match of two of them is on both pages and on nobody else's",
   sorted(tp["slug"] for tp in CL.TEAM_PAGES if _team_match(tp, M(PL, "Everton FC", "Leeds United FC"))) == ["everton", "leeds-united"])
ck("a curated club's match is not theirs: «Manchester United FC» is not Leeds or Newcastle United",
   [tp["slug"] for tp in CL.TEAM_PAGES if _team_match(tp, M(PL, "Manchester United FC", "Manchester City FC"))] == ["man-united", "man-city"])
ck("news: the club's name lands on its page, and only there",
   [tp["slug"] for tp in CL.TEAM_PAGES if _team_news(tp, A("نيوكاسل يضم مهاجمًا جديدًا"))] == ["newcastle"]
   and [tp["slug"] for tp in CL.TEAM_PAGES if _team_news(tp, A("نوتنغهام فورست يقيل مدربه"))] == ["nottingham-forest"]
   and not any(_team_news(tp, A("مانشستر يونايتد يفوز على مانشستر سيتي")) for tp in ENG))
ck("the home page's Tottenham tile opens the club page",
   next(g for g in CL.GLOBAL_CLUBS if g["name"] == "توتنهام")["slug"] == "tottenham")

print("2c. La Liga (2026-12-01)")
PD, UECL = "Primera Division", "UEFA Conference League"
ck("eighteen pages: with ريال مدريد and برشلونة, the twenty of the table", len(ESP) == 18)
ck("the league and the Champions League under football-data's name, Europe's other two under the feed's Arabic one",
   _team_match(by["atletico-madrid"], M(UCL, "Club Atlético de Madrid", "Liverpool FC"))
   and _team_match(by["getafe"], M(UECL, "خيتافي", "غينت")) and _team_match(by["celta-vigo"], M(UEL, "سيلتيك", "سيلتا فيجو"))
   and not _team_match(by["getafe"], M(PL, "Getafe CF", "Fulham FC")))
ck("the Madrid and Barcelona derbies: each club on its own page only",
   sorted(tp["slug"] for tp in CL.TEAM_PAGES if _team_match(tp, M(PD, "Real Madrid CF", "Club Atlético de Madrid"))) == ["atletico-madrid", "real-madrid"]
   and sorted(tp["slug"] for tp in CL.TEAM_PAGES if _team_match(tp, M(PD, "RCD Espanyol de Barcelona", "FC Barcelona"))) == ["barcelona", "espanyol"]
   and [tp["slug"] for tp in CL.TEAM_PAGES if _team_match(tp, M(PD, "Rayo Vallecano de Madrid", "Athletic Club"))] == ["athletic-bilbao", "rayo-vallecano"])
ck("news: «ريال مدريد» is not ريال بيتيس or ريال سوسيداد, «برشلونة» is not إسبانيول, «أتلتيكو مينيرو» is nobody's",
   not any(_team_news(tp, A("ريال مدريد يفوز على برشلونة")) for tp in ESP)
   and not any(_team_news(tp, A("أتلتيكو مينيرو يتعاقد مع مهاجم")) for tp in ESP)
   and [tp["slug"] for tp in CL.TEAM_PAGES if _team_news(tp, A("أتلتيكو مدريد يجدد عقد مدربه"))] == ["atletico-madrid"]
   and [tp["slug"] for tp in CL.TEAM_PAGES if _team_news(tp, A("سيلتا فيغو يتعادل"))] == ["celta-vigo"])
ck("the home page's Atlético tile opens the club page",
   next(g for g in CL.GLOBAL_CLUBS if g["name"] == "أتلتيكو مدريد")["slug"] == "atletico-madrid")

print("2d. Serie A (2026-12-01)")
SA = "Serie A"
ck("twenty pages: the whole table", len(ITA) == 20)
ck("the Milan derby: each club on its own page, in the league and in Europe",
   sorted(tp["slug"] for tp in CL.TEAM_PAGES if _team_match(tp, M(SA, "AC Milan", "FC Internazionale Milano"))) == ["ac-milan", "inter-milan"]
   and [tp["slug"] for tp in CL.TEAM_PAGES if _team_match(tp, M(UEL, "ميلان", "سيلتيك"))] == ["ac-milan"]
   and sorted(tp["slug"] for tp in CL.TEAM_PAGES if _team_match(tp, M(UCL, "FC Internazionale Milano", "Arsenal FC"))) == ["arsenal", "inter-milan"])
news_of = lambda t: sorted(tp["slug"] for tp in ITA if _team_news(tp, A(t)))      # noqa: E731
ck("news: «إنتر ميلان» is Inter's story and not Milan's; «ميلان» alone is Milan's; both named = both",
   news_of("إنتر ميلان يفوز على نابولي") == ["inter-milan", "napoli"] and news_of("ميلان يضم مهاجمًا") == ["ac-milan"]
   and news_of("ميلان يواجه إنتر ميلان في الديربي") == ["ac-milan", "inter-milan"])
ck("news: Romania, Fabrizio Romano, the city of Turin, Poland and Inter Miami are no Italian club's story",
   not news_of("منتخب رومانيا يتأهل") and not news_of("فابريزيو رومانو: الصفقة تمت")
   and news_of("يوفنتوس يعود إلى تورينو") == ["juventus"] and not news_of("منتخب بولونيا يفوز") and not news_of("ميسي يقود إنتر ميامي"))
ck("news: the club's own phrase does land («نادي روما»)", news_of("نادي روما يعلن مدربه الجديد") == ["roma"])
ck("the home page's four Italian tiles open their club pages",
   {g["name"]: g["slug"] for g in CL.GLOBAL_CLUBS if g["league"] == SA}
   == {"يوفنتوس": "juventus", "إنتر ميلان": "inter-milan", "ميلان": "ac-milan", "نابولي": "napoli"})

print("3. kept out of the short lists")
from site_lib.follow import pick_data_js, pick_dialog_html       # noqa: E402
# 2026-11-26 (user: five leagues on the row, a league's clubs in its dialog): the ROW
# stays short - it lists no club at all - and a league page's club is followed from its league's list
_pk = pick_data_js()
ck("the star's dialog carries no club in the page; a league page's club is in its league's list, once",
   "data-slug" not in pick_dialog_html() and all(_pk.count(f'["{tp["slug"]}",') == 1 for tp in LP))

print("4. the built site")
st = {s.get("competition"): s for s in load("standings.json") or []}
for comp, page in (("Egyptian Premier League", "egypt"), ("Saudi Pro League", "saudi"), ("Premier League", "england"),
                   ("Primera Division", "spain"), ("Serie A", "italy")):
    path = os.path.join("dist", "standings", page + ".html")
    table = (st.get(comp) or {}).get("table") or []
    if not os.path.exists(path) or not table:
        continue
    html = open(path, encoding="utf-8").read()
    linked = set(re.findall(r'class="lt-tb" href="/team/([a-z0-9-]+)"', html))
    want = {tp["slug"] for tp in CL.TEAM_PAGES
            if any(_team_match(tp, {"competition": comp, "home": r.get("team") or "", "away": ""}) for r in table)}
    ck(f"/standings/{page}: every club of the table that has a page is linked ({len(want)} of {len(table)})",
       want <= linked and all(os.path.exists(os.path.join("dist", "team", s + ".html")) for s in linked),
       str(sorted(want - linked)))
    if page in ("england", "spain", "italy"):
        ck(f"/standings/{page} links all twenty clubs", len(want) == len(table) == 20, f"{len(want)} of {len(table)}")
    if page == "saudi":
        ck("/standings/saudi never links the Egyptian الأهلي or الهلال السوداني", not ({"al-ahly", "al-hilal-sudan"} & linked))
if os.path.exists(os.path.join("dist", "team", "al-ahly.html")):
    h = open(os.path.join("dist", "team", "al-ahly.html"), encoding="utf-8").read()
    ck("a curated club's page lists its own league's pages, not the Saudi ones",
       'href="/team/smouha' in h and 'href="/team/al-ittihad-saudi' not in h)   # النصر is curated since 2026-12-28

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
