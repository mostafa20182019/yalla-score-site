# -*- coding: utf-8 -*-
"""«حصاد <year>» - a club's calendar year in every competition (2026-12-20,
user: «ابدأ بحصاد 2026 لفريقك»; the card a supporter shares at the end of
the year).

Pure: compute(games, club_id, goals) reads data/year_wrap.json (year_wrap.py
fetched it from the feed's own list of the club's matches) and returns the
numbers. Nothing here is typed by hand and nothing is generated.

Bounded by what can be wrong:
  * the score is the playing-time one. A match settled on penalties is a DRAW
    in the tally (the page says who went through); nothing is «a win on
    penalties»;
  * «أكبر فوز», «أفضل شهر» and the two runs are printed only when ONE answer
    exists (or, for the biggest win, at most MAX_LEVEL level ones);
  * a final is a match whose stage the feed names «النهائي». The page says
    «فاز بنهائي ...» / «خسر نهائي ...» - it never counts titles: a league
    title is not a match, and this file holds matches only;
  * «هداف العام» only when EVERY match the club scored in has its scorers and
    they add up to the score (fetch_data._goal_rows refuses a match that does
    not). Own goals by an opponent are goals of the club but nobody's goals.
"""
import datetime
import functools
import json
import os

from site_lib.matchdata import score_pill
from site_lib.render import Markup
from site_lib.stats import _cnt

MAX_LEVEL = 3
MIN_GAMES = 10
MIN_MONTH = 3            # a month with fewer matches is not «the best month»
MIN_WIN_RUN = 3
MIN_UNBEATEN = 5
FINAL = "النهائي"
SHOOTOUT = "ركلات الترجيح"
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
          "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
# the feed's spellings -> ours
SPELL = (("اوروبا", "أوروبا"), ("الاوروبي", "الأوروبي"), ("كاس ", "كأس "), ("الافريقية", "الأفريقية"),
         ("الامارات", "الإمارات"), ("بلاي اوف", "الملحق"))


@functools.lru_cache(maxsize=1)
def latest_year():
    """The newest year data/year_wrap.json holds clubs for, or None."""
    from site_lib.config import DATA
    try:
        years = json.load(open(os.path.join(DATA, "year_wrap.json"), encoding="utf-8")).get("years") or {}
    except (OSError, ValueError):
        return None
    full = [int(y) for y, v in years.items() if v]
    return max(full) if full else None


def spell(s):
    s = " ".join((s or "").split())
    for a, b in SPELL:
        s = s.replace(a, b)
    return s


def family(comp):
    """«الدوري المصري - المرحلة النهائية - مجموعة البطولة» -> «الدوري المصري»."""
    return spell((comp or "").split(" - ")[0])


def stage(comp):
    """The round's name when the competition has one: «ربع النهائي»."""
    parts = [p.strip() for p in (comp or "").split(" - ")]
    return spell(parts[-1]) if len(parts) > 1 else ""


def _rec():
    return {"p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0}


def _add(r, f, g):
    r["p"] += 1
    r["gf"] += f
    r["ga"] += g
    r["w" if f > g else "d" if f == g else "l"] += 1


def rows_of(games, club_id):
    """The club's matches oldest first, from its own side."""
    out = []
    for x in sorted(games or [], key=lambda x: (x.get("date") or "", x.get("id") or 0)):
        home = x.get("home_id") == club_id
        if not home and x.get("away_id") != club_id:
            continue
        f, g = (x["hg"], x["ag"]) if home else (x["ag"], x["hg"])
        won_tie = bool(x.get("home_won") if home else x.get("away_won"))
        lost_tie = bool(x.get("away_won") if home else x.get("home_won"))
        out.append({"id": x.get("id"), "date": x["date"], "comp": family(x.get("comp")), "stage": stage(x.get("comp")),
                    "opp": spell(x["away"] if home else x["home"]), "home": home, "f": f, "g": g,
                    "res": "w" if f > g else "d" if f == g else "l",
                    "pens": SHOOTOUT in (x.get("status") or ""),
                    "won_tie": won_tie, "lost_tie": lost_tie,
                    "final": stage(x.get("comp")) == FINAL})
    return out


def _runs(rows, ok):
    """Every maximal run of rows that pass `ok`: [(length, first, last)]."""
    out, cur = [], []
    for r in rows:
        if ok(r):
            cur.append(r)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [(len(c), c[0], c[-1]) for c in out]


def _one_longest(rows, ok, least):
    runs = _runs(rows, ok)
    n = max((r[0] for r in runs), default=0)
    best = [r for r in runs if r[0] == n]
    if n < least or len(best) != 1:
        return None
    return {"n": n, "from": best[0][1]["date"], "to": best[0][2]["date"], "open": best[0][2] is rows[-1]}


def _finals(rows):
    """One entry per final (a two-legged one is one final): the last leg says who won."""
    by = {}
    for r in rows:
        if r["final"]:
            by.setdefault(r["comp"], []).append(r)
    out = []
    for comp, legs in by.items():
        last = legs[-1]
        if not (last["won_tie"] or last["lost_tie"]):
            continue                                   # the feed does not say who took it
        out.append({"comp": comp, "opp": last["opp"], "date": last["date"], "won": last["won_tie"],
                    "pens": last["pens"], "legs": [(x["f"], x["g"]) for x in legs]})
    return sorted(out, key=lambda x: x["date"])


def _scorers(rows, goals):
    """(chart [(player, goals)], complete?) - the club's own scorers of the year."""
    tally, complete = {}, True
    for r in rows:
        if not r["f"]:
            continue
        rec = (goals or {}).get(str(r["id"]))
        if not rec or not rec.get("ok"):
            complete = False
            continue
        side = "h" if r["home"] else "a"
        mine = [x for x in rec["g"] if x.get("side") == side]
        if len(mine) != r["f"]:
            complete = False
            continue
        for x in mine:
            who = " ".join((x.get("player") or "").split())      # the feed pads some names
            if x.get("tag") != "عكسية" and who:
                tally[who] = tally.get(who, 0) + 1
    return sorted(tally.items(), key=lambda kv: (-kv[1], kv[0])), complete


def compute(games, club_id, goals=None):
    """The year's numbers of one club, or None when it played too little."""
    rows = rows_of(games, club_id)
    if len(rows) < MIN_GAMES:
        return None
    tot, home, away, comps = _rec(), _rec(), _rec(), {}
    for r in rows:
        _add(tot, r["f"], r["g"])
        _add(home if r["home"] else away, r["f"], r["g"])
        _add(comps.setdefault(r["comp"], _rec()), r["f"], r["g"])
    wins = [r for r in rows if r["res"] == "w"]
    top = max(((r["f"] - r["g"], r["f"]) for r in wins), default=None)
    biggest = [r for r in wins if (r["f"] - r["g"], r["f"]) == top] if top else []
    months = {}
    for r in rows:
        _add(months.setdefault(int(r["date"][5:7]), _rec()), r["f"], r["g"])
    key = lambda m: (3 * m["w"] + m["d"], m["gf"] - m["ga"])             # noqa: E731
    full = {k: v for k, v in months.items() if v["p"] >= MIN_MONTH}
    best = max((key(v) for v in full.values()), default=None)
    best_m = [k for k, v in full.items() if key(v) == best]
    chart, complete = _scorers(rows, goals)
    top_g = chart[0][1] if chart else 0
    return {
        "rows": rows, "tot": tot, "home": home, "away": away,
        "comps": sorted(({"name": k, **v} for k, v in comps.items()), key=lambda c: (-c["p"], c["name"])),
        "clean": sum(1 for r in rows if r["g"] == 0), "blank": sum(1 for r in rows if r["f"] == 0),
        "biggest": biggest if len(biggest) <= MAX_LEVEL else [],
        "win_run": _one_longest(rows, lambda r: r["res"] == "w", MIN_WIN_RUN),
        "unbeaten": _one_longest(rows, lambda r: r["res"] != "l", MIN_UNBEATEN),
        "month": ({"m": best_m[0], "name": MONTHS[best_m[0] - 1], **full[best_m[0]]} if len(best_m) == 1 else None),
        "finals": _finals(rows),
        "pens": [r for r in rows if r["pens"]],
        "scorers": chart[:5] if complete else [],
        "top": ([p for p, n in chart if n == top_g] if complete and top_g and
                sum(1 for _, n in chart if n == top_g) <= MAX_LEVEL else []),
        "top_goals": top_g if complete else 0,
        "first": rows[0]["date"], "last": rows[-1]["date"],
    }


def day_ar(iso, year=False):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {MONTHS[d.month - 1]}" + (f" {d.year}" if year else "")


def card(name, year, w, over=False):
    """The dict the «صورة» button draws (snippets/shot_js.html drawWrap): the
    page's own numbers, nothing else."""
    t = w["tot"]
    # `over`: the year has ended - the image says «كل البطولات», no «حتى» date
    d = {"n": name, "y": year, "to": "" if over else day_ar(w["last"]), "p": t["p"], "w": t["w"], "d": t["d"], "l": t["l"],
         "gf": t["gf"], "ga": t["ga"], "cs": w["clean"]}
    if len(w["top"]) == 1:
        d["sc"] = {"n": w["top"][0], "g": w["top_goals"]}
    if len(w["biggest"]) == 1:
        b = w["biggest"][0]
        d["big"] = {"s": f'{b["f"]} - {b["g"]}', "o": b["opp"]}
    if w["win_run"]:
        d["run"] = w["win_run"]["n"]
    if w["unbeaten"]:
        d["unb"] = w["unbeaten"]["n"]
    if w["month"]:
        d["mo"] = {"n": w["month"]["name"], "w": w["month"]["w"], "p": w["month"]["p"]}
    won = [f["comp"] for f in w["finals"] if f["won"]]
    if won:
        d["fin"] = won[:3]
    return d


# ---- the page's words (site_pages/wrap.py renders them)
def load():
    """(year, {slug: {id, games}}, {game id: goals}) of the newest year on file."""
    try:
        from site_lib.config import DATA
        d = json.load(open(os.path.join(DATA, "year_wrap.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return None, {}, {}
    years = d.get("years") or {}
    if not years:
        return None, {}, {}
    y = max(years, key=int)
    return int(y), years[y], d.get("goals") or {}


@functools.lru_cache(maxsize=1)
def ready():
    """{slug: year} of the clubs that get a page - what a club page links."""
    year, clubs, goals = load()
    return {s: year for s, v in clubs.items() if compute(v.get("games"), v.get("id"), goals)}


def games_ar(n):
    return _cnt(n, "مباراة واحدة", "مباراتين", "مباريات", "مباراة")


def goals_ar(n):
    return _cnt(n, "هدفًا واحدًا", "هدفين", "أهداف", "هدفًا")


def wins_ar(n):
    return _cnt(n, "انتصار واحد", "انتصارين", "انتصارات", "انتصارًا")


def year_over(year, today=None):
    """True once the calendar year is behind us: the count is then the whole
    year's, and «حتى <date>» says a thing that is no longer open (user,
    2027-01-01: «سنة 2026 انتهت ظبط حصاد 2026»)."""
    if today is None:
        from site_lib.config import REF_TODAY as today
    return int(str(today)[:4]) > int(year)


def facts(name, year, w, over=False):
    """The page's sentences. Each is one computed fact. `over`: the year has
    ended, so the first sentence gives the year's count with no «حتى» date."""
    t = w["tot"]
    out = [f"لعب {name} {games_ar(t['p'])} رسمية في {year}." if over else
           f"لعب {name} {games_ar(t['p'])} رسمية في {year} حتى {day_ar(w['last'])}.",
           f"فاز في {t['w']} وتعادل في {t['d']} وخسر {t['l']}.",
           f"سجل {goals_ar(t['gf'])} واستقبل {goals_ar(t['ga'])}.",
           f"حافظ على نظافة شباكه في {games_ar(w['clean'])}."]
    if len(w["top"]) == 1:
        out.append(f"هدافه في {year} هو {w['top'][0]} برصيد {goals_ar(w['top_goals'])} في كل البطولات.")
    elif len(w["top"]) > 1:
        out.append(f"يتصدر هدافيه في {year} {' و'.join(w['top'])} برصيد {goals_ar(w['top_goals'])} لكل منهم.")
    for b in w["biggest"][:1] if len(w["biggest"]) == 1 else []:
        out.append(f"أكبر فوز له كان {b['f']} - {b['g']} على {b['opp']} في {b['comp']} يوم {day_ar(b['date'])}.")
    if len(w["biggest"]) > 1:
        b = w["biggest"][0]
        out.append(f"أكبر فوز له كان بنتيجة {b['f']} - {b['g']}، وحققه {'مرتين' if len(w['biggest']) == 2 else str(len(w['biggest'])) + ' مرات'}: على "
                   + " و".join(x["opp"] for x in w["biggest"]) + ".")
    r = w["win_run"]
    if r:
        out.append(f"أطول سلسلة انتصارات له {r['n']} مباريات متتالية، من {day_ar(r['from'])} إلى {day_ar(r['to'])}."
                   if 3 <= r["n"] <= 10 else
                   f"أطول سلسلة انتصارات له {r['n']} مباراة متتالية، من {day_ar(r['from'])} إلى {day_ar(r['to'])}.")
    u = w["unbeaten"]
    if u and (not r or u["n"] > r["n"]):
        out.append(f"لم يخسر في {games_ar(u['n'])} متتالية، من {day_ar(u['from'])} إلى {day_ar(u['to'])}.")
    m = w["month"]
    if m:
        out.append(f"أفضل شهوره {m['name']}: {wins_ar(m['w'])} في {games_ar(m['p'])}.")
    for f in w["finals"]:
        how = " بركلات الترجيح" if f["pens"] else ""
        if f["won"]:
            out.append(f"فاز بنهائي {f['comp']} على {f['opp']}{how}.")
        else:
            out.append(f"خسر نهائي {f['comp']} أمام {f['opp']}{how}.")
    return out


def match_rows(name, w):
    out = []
    for r in reversed(w["rows"]):
        home, away = (name, r["opp"]) if r["home"] else (r["opp"], name)
        hs, as_ = (r["f"], r["g"]) if r["home"] else (r["g"], r["f"])
        note = ""
        if r["pens"]:
            note = ("تأهل بركلات الترجيح" if r["won_tie"] else "خرج بركلات الترجيح") if not r["final"] else \
                   ("فاز بركلات الترجيح" if r["won_tie"] else "خسر بركلات الترجيح")
        out.append({"iso": Markup(r["date"]), "date": day_ar(r["date"]),
                    "comp": r["comp"] + (f" · {r['stage']}" if r["stage"] else ""),
                    "home": home, "away": away, "pill": Markup(score_pill(hs, as_, "h2h-sc")),
                    "home_w": hs > as_, "away_w": as_ > hs, "note": note})
    return out
