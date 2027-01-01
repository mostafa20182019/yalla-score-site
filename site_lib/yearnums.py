# -*- coding: utf-8 -*-
"""«<club> في <league> عام 2026 بالأرقام» on a club page (2026-12-03, item 56
of the rival-sites review).

The calendar year is two half-seasons: the second half of LAST season (the
whole-season files of data/season_prev) and what has been played of this one
(the season pool). So the block is the club's LEAGUE matches of the year and
says so in its heading and its line - no cup, no continental match: we do not
hold those for the first half of the year.

Bounded by what can be wrong:
  * only a league whose last season is whole on disk (site_lib.pastseason),
    and only a club that played in it - a promoted club spent the spring in a
    division we do not hold, so it gets nothing;
  * this season's half must close on the league table: the club's matches,
    points and goals in the pool equal its row there;
  * «أكبر فوز» is dropped when more than MAX_LEVEL matches share the margin;
  * the year's place among the clubs is printed only when every club of both
    seasons played the same number of league matches in the year."""
from site_lib.matchdata import score_pill
from site_lib.text import esc

MIN_GAMES = 10
MAX_LEVEL = 3


def _rec():
    return {"p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "pts": 0}


def _add(r, f, g):
    r["p"] += 1
    r["gf"] += f
    r["ga"] += g
    r["w" if f > g else "d" if f == g else "l"] += 1
    r["pts"] += 3 if f > g else 1 if f == g else 0


def _now_rows(games, year):
    """This season's finished league matches as (date, home, away, hs, as), all of them and the year's."""
    out, seen = [], set()
    for m in games or []:
        if (m.get("status") or "").upper() != "FINISHED" or not m.get("kickoff"):
            continue
        try:
            hs, as_ = int(m.get("home_score")), int(m.get("away_score"))
        except (TypeError, ValueError):
            continue
        k = m.get("match_id") or (m.get("home"), m.get("away"), m.get("kickoff"))
        if k in seen:
            continue
        seen.add(k)
        out.append((str(m["kickoff"])[:10], m.get("home"), m.get("away"), hs, as_))
    return out


def year_numbers(team, year, prev, games, srow):
    """The club's league numbers of calendar `year`, or None.
    prev  = {"season": int, "matches": [{date, home, away, home_score, away_score}]} (a WHOLE last season)
    games = this season's league pool; srow = the club's row in the league table."""
    if not prev or prev.get("season") != year - 1 or not srow:
        return None
    y0, y1 = f"{year}-01-01", f"{year}-12-31"
    old = [(str(m.get("date"))[:10], m["home"], m["away"], m["home_score"], m["away_score"]) for m in prev["matches"]]
    if not any(team in (h, a) for _, h, a, _, _ in old):
        return None
    new = _now_rows(games, year)
    # this season's half closes on the league table
    chk = _rec()
    for _, h, a, hs, as_ in new:
        if team == h:
            _add(chk, hs, as_)
        elif team == a:
            _add(chk, as_, hs)
    try:
        if (chk["p"], chk["pts"], chk["gf"], chk["ga"]) != \
                (int(srow.get("played")), int(srow.get("pts")), int(srow.get("gf")), int(srow.get("ga"))):
            return None
    except (TypeError, ValueError):
        return None
    rows = sorted(r for r in old + new if y0 <= r[0] <= y1)
    mine = [r for r in rows if team in (r[1], r[2])]
    if len(mine) < MIN_GAMES:
        return None
    tot, home, away = _rec(), _rec(), _rec()
    clean, blank, wins = 0, 0, []
    for d, h, a, hs, as_ in mine:
        f, g = (hs, as_) if team == h else (as_, hs)
        _add(tot, f, g)
        _add(home if team == h else away, f, g)
        clean += g == 0
        blank += f == 0
        if f > g:
            wins.append((f - g, d, h, a, hs, as_))
    margin = max((w[0] for w in wins), default=0)
    biggest = [w[1:] for w in wins if w[0] == margin]
    # the year's table over the clubs of BOTH seasons, when they all played the same number
    both = ({r[1] for r in old} | {r[2] for r in old}) & ({r[1] for r in new} | {r[2] for r in new})
    tab = {t: _rec() for t in both}
    for _, h, a, hs, as_ in rows:
        if h in tab:
            _add(tab[h], hs, as_)
        if a in tab:
            _add(tab[a], as_, hs)
    rank = None
    if team in tab and len({r["p"] for r in tab.values()}) == 1:
        key = lambda t: (tab[t]["pts"], tab[t]["gf"] - tab[t]["ga"], tab[t]["gf"])   # noqa: E731
        rank = {"pos": 1 + sum(1 for t in tab if key(t) > key(team)), "of": len(tab)}
    return {"year": year, "tot": tot, "home": home, "away": away, "clean": clean, "blank": blank,
            "biggest": biggest if len(biggest) <= MAX_LEVEL else [], "rank": rank,
            "n_old": sum(1 for r in mine if r[0] < new[0][0]) if new else len(mine),
            "prev_years": f"{year - 1}/{year}", "now_years": f"{year}/{year + 1}"}


def _wdl(r):
    return f'{r["w"]} فوز · {r["d"]} تعادل · {r["l"]} خسارة'


def year_html(nb, name, league_ar, ar_name):
    """ar_name(raw) -> the Arabic spelling of a club of the league, or None."""
    if not nb:
        return ""
    t = nb["tot"]
    out = [f'<section class="minfo" id="club-year"><h2>{esc(name)} في {esc(league_ar)} عام {nb["year"]} بالأرقام</h2>'
           f'<ul class="ps-nums"><li><b>{t["p"]}</b><span>مباريات الدوري في {nb["year"]}</span></li>'
           f'<li><b>{t["pts"]}</b><span>النقاط</span></li>'
           f'<li><b>{t["w"]}</b><span>الانتصارات</span></li><li><b>{t["d"]}</b><span>التعادلات</span></li>'
           f'<li><b>{t["l"]}</b><span>الهزائم</span></li>'
           f'<li><b>{t["gf"]}</b><span>الأهداف المسجلة</span></li><li><b>{t["ga"]}</b><span>الأهداف المستقبلة</span></li>'
           f'<li><b>{nb["clean"]}</b><span>مباريات بشباك نظيفة</span></li></ul>'
           f'<p class="yr-l"><b>على أرضه:</b> {_wdl(nb["home"])} في {nb["home"]["p"]} مباراة.</p>'
           f'<p class="yr-l"><b>خارج أرضه:</b> {_wdl(nb["away"])} في {nb["away"]["p"]} مباراة.</p>']
    if nb["rank"]:
        out.append(f'<p class="yr-l"><b>ترتيبه بنقاط {nb["year"]}:</b> {nb["rank"]["pos"]} بين {nb["rank"]["of"]} ناديًا '
                   f'لعبوا الموسمين في {esc(league_ar)}.</p>')
    big = [(d, ar_name(h), ar_name(a), hs, as_) for d, h, a, hs, as_ in nb["biggest"]]
    if big and all(h and a for _, h, a, _, _ in big):
        out.append(f'<h3 class="tv-comp">أكبر فوز له في الدوري عام {nb["year"]}</h3>'
                   + "".join(f'<p class="ps-g"><bdi>{esc(h)}</bdi> {score_pill(hs, as_, "sc-in")} <bdi>{esc(a)}</bdi></p>'
                             for _, h, a, hs, as_ in big))
    from site_lib.config import REF_TODAY
    # a finished year is not «حتى اليوم» (2027-01-01: the block stays on into the new year)
    till = f'31 ديسمبر {nb["year"]}' if int(REF_TODAY[:4]) > nb["year"] else "اليوم"
    out.append(f'<p class="hintline">مباريات {esc(league_ar)} فقط منذ 1 يناير {nb["year"]}: ما لُعب من النصف الثاني لموسم '
               f'{nb["prev_years"]} وما لُعب من موسم {nb["now_years"]} حتى {till}. لا يشمل الكؤوس ولا البطولات القارية.</p></section>')
    return "".join(out)
