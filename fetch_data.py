#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fetch Elgoon content DIRECTLY from the sources (no Oracle), so the site can
be rebuilt anywhere (e.g. GitHub Actions) 24/7 without the local PC.

Writes data/headlines.json and data/matches.json in the SAME
{"results":[{"items":[...]}]} shape that build_site.py already reads.
Does NOT touch data/articles.json (editorial content is kept in the repo).

Env:
  FD_TOKEN  - football-data.org API token (for matches). If missing, matches
              are left as-is (keeps the last matches.json).
"""
import json, os, re, html, time, urllib.request, urllib.parse
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
FD_TOKEN = os.environ.get("FD_TOKEN", "").strip()
CAIRO = ZoneInfo("Africa/Cairo")
UA = "Mozilla/5.0 (Elgoon static-site builder)"
FD_COMPS = ["CL", "PL", "PD", "SA", "BL1", "FL1"]  # UCL, PL, La Liga, Serie A, Bundesliga, Ligue 1 (WC removed 2026-08-12: tournament over)

def http_get(url, headers=None, timeout=40, retries=2):
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    last = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            last = e
            if attempt < retries:
                time.sleep(5 * (attempt + 1))
    raise last

# football-data's free tier allows 10 requests a minute. The standings fetch
# guarded that with fixed waits - 60 s before its first call and 7 s before
# every other - whether or not the minute was already clear: 146 s of a
# 366 s fetch on 27 November, although the 365scores leagues (110 s) had run
# between the match calls and the standings calls. fd_wait() waits only when
# FD_PER_MIN calls really sit inside the last minute, and only as long as the
# oldest of them needs to leave it. One call of margin under the limit.
FD_PER_MIN = 9
_FD_CALLS = []


def fd_wait(now=None, sleep=time.sleep):
    """Call before EVERY football-data request. Returns the seconds waited."""
    t = time.time() if now is None else now
    recent = [c for c in _FD_CALLS if t - c < 60.0]
    waited = 0.0
    if len(recent) >= FD_PER_MIN:
        waited = max(0.0, 60.5 - (t - recent[-FD_PER_MIN]))
        sleep(waited)
        t += waited
    _FD_CALLS[:] = [c for c in recent if t - c < 60.0] + [t]
    return waited


# The «did a match of the main stage finish this season?» call answers a
# question whose answer never goes back to no. Once a competition's season is
# known to have started it is not asked again: {competition code: the
# season's start date}, kept in fetch_debug.json between runs.
_FD_STARTED = {}


def write_items(name, items):
    with open(os.path.join(DATA, name), "w", encoding="utf-8") as f:
        json.dump({"results": [{"items": items}]}, f, ensure_ascii=False)

PRE_KEYS = ("played", "won", "draw", "lost", "gf", "ga", "gd", "pts")


def keep_pre(new, old):
    """THE ROW BEFORE THE MATCH IN PLAY (2026-12-28, the owner: the live table
    «بيتحدث بعد وقت طويل»). Some sources count a match in their table from
    its kick-off, at the score of that minute. The page's live table then had
    nothing safe to add the live score to (it would count the match twice),
    so it stood still on the source's numbers until the next fetch.
    When a row's «لعب» goes up by exactly one between two fetches, the row as
    it was BEFORE is kept beside it (row["pre"]); it is carried while «لعب»
    stays the same. The page uses it only while that extra match is one our
    data has not finished (tables.py), and adds the live score to it."""
    was = {}
    for s in old or []:
        for r in s.get("table") or []:
            was[(s.get("competition"), r.get("team"))] = r
    for s in new or []:
        for r in s.get("table") or []:
            o = was.get((s.get("competition"), r.get("team")))
            r.pop("pre", None)
            try:
                if not o or any(o.get(k) is None or r.get(k) is None for k in PRE_KEYS):
                    continue
                if int(r["played"]) == int(o["played"]) + 1:
                    r["pre"] = [int(o[k]) for k in PRE_KEYS]
                elif int(r["played"]) == int(o["played"]) and isinstance(o.get("pre"), list) and len(o["pre"]) == 8:
                    r["pre"] = [int(x) for x in o["pre"]]
            except (TypeError, ValueError):
                r.pop("pre", None)
    return new


def read_items(name):
    """Previous committed copy of a data file (empty list when absent/broken)."""
    try:
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            return json.load(f)["results"][0]["items"]
    except Exception:
        return []

# Every match ever seen, keyed by match_id, so build_site's per-match pages
# (/m/<id>.html) keep existing after the match leaves matches.json's day
# window — an indexed page must not 404 two weeks later. The freshest copy
# of a match wins (final score/status); entries older than ARCHIVE_DAYS are
# pruned. Persisted by the workflow's commit-back of data/.
ARCHIVE_DAYS = 120

# How far ahead the matches-page day view reaches. Replaced the old
# out[:60] row cap (2026-08-24): sorted oldest-first, the cap silently cut
# the FUTURE end — the page never showed beyond ~Friday. A date horizon
# bounds the size without eating upcoming days.
UPCOMING_DAYS = 14

def reread_old_pens(rows, ask=None):
    """A shoot-out count read by an earlier rule (PENS_OLD; pens_src
    "stages" = stage - score: اليونان × الإكوادور 1-1 says 3-2, the feed says
    4-3) on a row the list no longer brings: its game page is asked once
    more, the row takes the stage's own count and the new mark. A page that
    does not answer leaves the row for the next run. A row whose game was
    already read for the fixtures (_PENS_DONE) takes that count, marked or not:
    المقاولون العرب × القناة stood in the archive with the list's stale 4-2.
    Returns how many rows changed."""
    n = 0
    for m in rows:
        known = (_PENS_DONE or {}).get(m.get("match_id"))
        if known and m.get("home_pens") is not None:
            if any(m.get(k) != v for k, v in known.items()):
                m.update(known)
                n += 1
            continue
        if m.get("pens_src") not in PENS_OLD or not m.get("match_id"):
            continue
        try:
            got = pens_from_stages((ask or _s365)(f"game/?gameId={m['match_id']}&langId=27&timezoneName=Africa/Cairo").get("game"))
        except Exception as e:          # noqa: BLE001 - a repair, never a reason to stop a fetch
            print(f"  ! old shoot-out of game {m['match_id']} not re-read: {e}")
            continue
        if got:
            hs, as_ = regular_score(m.get("home_score"), m.get("away_score"), got["home_pens"], got["away_pens"])
            m.update(got, pens_src=PENS_SRC, home_score=hs, away_score=as_)
            n += 1
    return n


def update_matches_archive(matches):
    cutoff = (datetime.now(CAIRO).date()
              - timedelta(days=ARCHIVE_DAYS)).isoformat()
    merged = {}
    for m in read_items("matches_archive.json"):
        if m.get("match_id") and (m.get("kickoff") or "") >= cutoff:
            merged[m["match_id"]] = m
    for m in matches:
        if m.get("match_id"):
            merged[m["match_id"]] = m
    reread_old_pens(merged.values())
    out = sorted(merged.values(),
                 key=lambda x: (x.get("kickoff") or "", x.get("koff_time") or ""))
    write_items("matches_archive.json", out)
    return len(out)

def _unescape(s):
    s = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", s or "", flags=re.S)
    return html.unescape(s).strip()

# ------------------------------------------------------------------ news
_AR_TRANS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي",
                           "ؤ": "و", "ئ": "ي"})

def _title_tokens(title, source):
    """Normalized word set of a headline (for near-duplicate detection)."""
    t = (title or "").strip()
    if source and t.endswith(" - " + source):          # drop the " - المصدر" suffix
        t = t[: -(len(source) + 3)]
    t = t.translate(_AR_TRANS)
    t = re.sub(r"[ً-ْ]", "", t)              # tashkeel
    t = re.sub(r"[^\wء-ي ]+", " ", t)        # punctuation -> space
    return {w for w in t.split() if len(w) >= 3}

def _same_story(a, b):
    """Same story from another outlet: high Jaccard overlap, OR one headline
    (near-)contained in the other (short rewrites of the same news)."""
    if not a or not b:
        return False
    inter = len(a & b)
    if inter / (len(a) + len(b) - inter) >= 0.5:
        return True
    return inter / min(len(a), len(b)) >= 0.7

def _dedup_stories(items):
    kept, seen = [], []
    for it in items:                                    # items arrive newest-first
        tok = _title_tokens(it.get("title"), it.get("source"))
        if any(_same_story(tok, s) for s in seen):
            continue
        kept.append(it)
        seen.append(tok)
    return kept

# Outlets blocked inside Egypt (user request 2026-08-08): their pages don't
# open for Egyptian visitors, so a headline linking there is a dead card.
# Matched against the RSS <source> name AND the decoded publisher domain.
BLOCKED_SOURCE_NAMES = ("الجزيرة", "العربي الجديد", "عربي21", "عربي بوست",
                        "TRT", "مدى مصر", "نون بوست", "ساسة بوست", "رصد")
BLOCKED_DOMAINS = ("aljazeera.", "alaraby.", "arabi21.", "arabicpost.",
                   "trtarabi.", "madamasr.", "noonpost.", "sasapost.", "rassd.")

def _blocked_in_egypt(item):
    src = item.get("source") or ""
    if any(b in src for b in BLOCKED_SOURCE_NAMES):
        return True
    host = urllib.parse.urlparse(item.get("source_url") or "").netloc.lower()
    return any(b in host for b in BLOCKED_DOMAINS)

def fetch_news():
    q = urllib.parse.quote("كرة القدم")
    url = f"https://news.google.com/rss/search?q={q}&hl=ar&gl=EG&ceid=EG:ar"
    xml = http_get(url)
    items = []
    for m in re.finditer(r"<item\b[^>]*>(.*?)</item>", xml, re.S):
        block = m.group(1)
        def tag(t):
            mm = re.search(rf"<{t}\b[^>]*>(.*?)</{t}>", block, re.S)
            return _unescape(mm.group(1)) if mm else ""
        link = tag("link")
        title = tag("title")
        if not link or not title:
            continue
        pub_iso, pub_date = "", ""
        praw = tag("pubDate")
        if praw:
            try:
                dtu = parsedate_to_datetime(praw).astimezone(timezone.utc)
                pub_iso = dtu.strftime("%Y-%m-%dT%H:%M:%SZ")
                pub_date = dtu.strftime("%Y-%m-%d")
            except Exception:
                pass
        items.append({"title": title, "link": link, "source": tag("source"),
                      "pub_date": pub_date, "pub_iso": pub_iso})
    items = [it for it in items if not _blocked_in_egypt(it)]   # by source name
    items.sort(key=lambda x: x.get("pub_iso") or "", reverse=True)
    items = _dedup_stories(items)   # one card per story, not per outlet
    items = items[:60]              # home shows 15; /headlines.html shows all
    _attach_images(items)           # best-effort og:image per headline
    # second pass: _attach_images decoded google links -> real publisher
    # domains, so blocked outlets hiding behind a different RSS name drop here
    items = [it for it in items if not _blocked_in_egypt(it)]
    return items

# How many of the newest headlines get an image lookup each run. The home page
# shows 15; a little margin covers dedup shifts between runs.
IMG_ENRICH_TOP = 24

def _attach_images(items):
    """Resolve each Google News link to the publisher page (direct source_url,
    so cards land straight on the outlet like Yahoo does) and hotlink its
    og:image thumbnail (aggregator-style: image stays on the publisher's CDN,
    the card links to the source). Best-effort — any failure just leaves the
    card image-less / on the google link, exactly like before. Results are
    cached in the previous headlines.json so a link is only decoded once."""
    try:
        from googlenewsdecoder import gnewsdecoder
    except Exception as e:
        print(f"  ! googlenewsdecoder not available ({e}) - headline images skipped")
        return
    import ssl
    from concurrent.futures import ThreadPoolExecutor

    # cache from the previous run: link -> (source_url, image)
    cache = {}
    try:
        with open(os.path.join(DATA, "headlines.json"), encoding="utf-8") as f:
            for old in json.load(f)["results"][0]["items"]:
                if old.get("link") and ("image" in old or "source_url" in old):
                    cache[old["link"]] = (old.get("source_url", ""), old.get("image", ""))
    except Exception:
        pass

    lax = ssl.create_default_context()
    lax.check_hostname = False
    lax.verify_mode = ssl.CERT_NONE

    def og_image(page_url):
        req = urllib.request.Request(page_url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        try:
            body = urllib.request.urlopen(req, timeout=12).read(400000)
        except Exception:
            body = urllib.request.urlopen(req, timeout=12, context=lax).read(400000)
        head = body.decode("utf-8", "replace")
        m = (re.search(r"property=[\"']og:image[\"'][^>]*content=[\"']([^\"']+)", head)
             or re.search(r"content=[\"']([^\"']+)[\"'][^>]*property=[\"']og:image", head))
        url = html.unescape(m.group(1)).strip() if m else ""
        return url if url.startswith("http") else ""

    def decode_link(h):
        cached_url, cached_img = cache.get(h["link"], ("", ""))
        h["image"] = cached_img
        if cached_url:                       # fully cached — done
            h["source_url"] = cached_url
            return
        # not cached, or cached before source_url existed — (re)decode
        try:
            r = gnewsdecoder(h["link"], interval=0)
            h["source_url"] = (r.get("decoded_url") or "") if r.get("status") else ""
        except Exception:
            h["source_url"] = ""

    def fetch_image(h):
        if h.get("image") or not h.get("source_url"):
            return
        try:
            h["image"] = og_image(h["source_url"])
        except Exception:
            h["image"] = ""

    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(decode_link, items))                 # direct link for ALL cards
        list(ex.map(fetch_image, items[:IMG_ENRICH_TOP]))  # thumbnails for the top
    direct = sum(1 for h in items if h.get("source_url"))
    got = sum(1 for h in items[:IMG_ENRICH_TOP] if h.get("image"))
    print(f"  + headline direct links: {direct}/{len(items)}, images: {got}/{min(len(items), IMG_ENRICH_TOP)}")

# ----------------------------------------------------------------- reels
# Auto-pull the newest uploads of chosen SHORTS-ONLY channels into
# data/reels_auto.json (merged after the hand-picked data/reels.json).
# Empty list = feature off (nothing is written). Add channel ids like:
#   REEL_CHANNELS = ["UCxxxxxxxxxxxxxxxxxxxxxx", ...]
# NOTE: pick channels that post ONLY vertical shorts - the RSS feed can't
# tell a short from a long video.
REEL_CHANNELS = []
REELS_PER_CHANNEL = 4

def fetch_reels_auto():
    if not REEL_CHANNELS:
        return None
    out = []
    for ch in REEL_CHANNELS:
        try:
            xml = http_get(f"https://www.youtube.com/feeds/videos.xml?channel_id={ch}")
        except Exception as e:
            print(f"  ! reels RSS failed ({ch}): {e}")
            continue
        n = 0
        for m in re.finditer(r"<entry>(.*?)</entry>", xml, re.S):
            block = m.group(1)
            vid = re.search(r"<yt:videoId>([^<]+)</yt:videoId>", block)
            tit = re.search(r"<title>([^<]*)</title>", block)
            pub = re.search(r"<published>(\d{4}-\d{2}-\d{2})", block)
            if not vid:
                continue
            out.append({"video_id": _unescape(vid.group(1)),
                        "title": _unescape(tit.group(1)) if tit else "",
                        "pub_date": pub.group(1) if pub else ""})
            n += 1
            if n >= REELS_PER_CHANNEL:
                break
    out.sort(key=lambda x: x.get("pub_date") or "", reverse=True)
    return out

# --------------------------------------------------------------- matches
_FIXTURES = None   # per-league full-season fixtures by round, set by fetch_matches
_FIX_MERGE_NOTE = None   # set by fetch_matches when a league had to be merged with the previous file


def merge_fixture_rounds(by_league, prev_items):
    """A degraded fetch must not shrink a season (2026-09-13).

    football-data's /competitions/{code}/matches returns the FULL season. When
    that one call fails (429 from two overlapping runs, a timeout) only the
    day-window pulls fill the league, and La Liga collapsed from 38 rounds to
    [4, 5] in one refresh: the «آخر 5» column showed one or two dots, the
    rounds panel lost the season. So for every league this feed gave us
    before (previous fixtures.json entry marked src "fd", or simply present in
    this fetch) whose NEW set is smaller than the previous one, the previous
    rows are kept and the fresh rows override them match by match. A complete
    fetch (380 >= 380) never merges, so the feed stays the source of truth
    whenever it answers. Returns (by_league, note-or-None)."""
    notes = []
    prev_fd = {f.get("competition"): f for f in prev_items or []
               if f.get("src") == "fd" or f.get("competition") in by_league}

    def key(m):
        return m.get("match_id") or (m.get("home"), m.get("away"), m.get("kickoff"))

    for name, pf in prev_fd.items():
        prev_rows = [(rd.get("round"), m) for rd in pf.get("rounds", [])
                     for m in rd.get("matches", []) if rd.get("round") is not None]
        new_n = sum(len(v) for v in by_league.get(name, {}).values())
        if not prev_rows or new_n >= len(prev_rows):
            continue
        merged = {key(m): (rd, m) for rd, m in prev_rows}
        for rd, rows in by_league.get(name, {}).items():
            for m in rows:
                merged[key(m)] = (rd, m)
        rebuilt = {}
        for rd, m in merged.values():
            rebuilt.setdefault(int(rd), []).append(m)
        by_league[name] = rebuilt
        notes.append(f"{name}: {new_n} fetched < {len(prev_rows)} kept -> "
                     f"{sum(len(v) for v in rebuilt.values())} merged")
    return by_league, ("; ".join(notes) or None)

_WIN_MERGE_NOTE = None   # set by fetch_matches when the day window had to be merged with the previous file


def _is_fd_row(m):
    """A football-data row (the 365scores leagues are merged in later and
    carry imagecache.365scores.com crests)."""
    return "crests.football-data.org" in ((m.get("home_badge") or "") + (m.get("away_badge") or ""))


def merge_window_matches(out, prev_items, cutoff, horizon):
    """The day window gets the same guard as the season (2026-10-09, user:
    «احمى ملف نافذة الايام بنفس القاعدة»).

    On 2026-10-09 football-data answered the Premier League and the Champions
    League with 0 matches for one refresh: merge_fixture_rounds kept the
    season in fixtures.json, but matches.json - built from the same raw
    answer - simply lost both leagues, and everything keyed on it (the home
    hold rule, the match focus) lost those matches too. So, per
    football-data league the previous matches.json held inside the SAME
    window [cutoff, horizon], when this fetch brought back FEWER rows the
    previous rows are kept and the fresh ones override them match by match.
    A complete answer never merges. Kept rows keep their stored status: a
    match played during the outage stays UPCOMING until the feed answers
    again (the live layer covers the Egyptian leagues on its own).
    Returns (rows, note-or-None)."""
    notes = []
    def inside(m):
        return cutoff.isoformat() <= (m.get("kickoff") or "") <= horizon.isoformat()
    prev_by = {}
    for m in prev_items or []:
        if _is_fd_row(m) and inside(m) and m.get("competition"):
            prev_by.setdefault(m["competition"], []).append(m)
    new_by = {}
    for m in out:
        if m.get("competition"):
            new_by.setdefault(m["competition"], []).append(m)
    rows = list(out)
    for name, prev_rows in prev_by.items():
        new_n = len(new_by.get(name, []))
        if new_n >= len(prev_rows):
            continue
        fresh = {m.get("match_id"): m for m in new_by.get(name, [])}
        kept = [m for m in prev_rows if m.get("match_id") not in fresh]
        rows.extend(kept)
        notes.append(f"{name}: {new_n} fetched < {len(prev_rows)} kept -> {new_n + len(kept)} merged")
    rows.sort(key=lambda x: (x["kickoff"], x["koff_time"] or ""))
    return rows, ("; ".join(notes) or None)


def s365_pens(h, a, status):
    """{home_pens, away_pens} of a 365scores game decided on penalties, else {}.
    The competitors carry `penaltyScore` (Wadi Degla 2-3 Kahraba Ismailia,
    Egypt Cup 2026-11-09, whose score is 0-0); a negative or missing value =
    no shoot-out. Only on a finished game - a live one's comes from /live.json."""
    hp, ap = (h or {}).get("penaltyScore"), (a or {}).get("penaltyScore")
    if status != "FINISHED" or hp is None or ap is None or hp < 0 or ap < 0:
        return {}
    return {"home_pens": int(hp), "away_pens": int(ap)}


def kicks_scored(game):
    """(home, away) kicks SCORED in a finished shoot-out, counted from the
    feed's own kick events (stage 11, event type 1 = scored), or None when
    the list of kicks is not whole.

    2027-01-01 (the owner: «الرقم يتعد من الركلات نفسها»): المقاولون العرب ×
    القناة ended 1-1 and 5-3 on kicks, and its stage said 6-4 - the kicks PLUS
    the goal each side had. Whole = every round from the first is there for
    both sides, and the count is one a shoot-out can end on. A kick taken
    again is two events of one round: a miss, then the one that counted."""
    try:
        hid, aid = game["homeCompetitor"]["id"], game["awayCompetitor"]["id"]
        taken, scored = {hid: set(), aid: set()}, {hid: 0, aid: 0}
        for e in game.get("events") or []:
            if e.get("stageId") != 11:
                continue
            taken[e["competitorId"]].add(int(e["gameTimeDisplay"]))
            scored[e["competitorId"]] += (e.get("eventType") or {}).get("id") == 1
    except (TypeError, KeyError, ValueError):
        return None
    nh, na = len(taken[hid]), len(taken[aid])
    if not nh or not na or abs(nh - na) > 1 or taken[hid] != set(range(1, nh + 1)) or taken[aid] != set(range(1, na + 1)):
        return None
    h, a = scored[hid], scored[aid]
    # over: the side behind cannot catch up with the kicks it has left of five
    left = max(5 - (na if h > a else nh), 0) if max(nh, na) <= 5 else abs(nh - na)
    return (h, a) if abs(h - a) > left else None


def pens_from_stages(game):
    """{home_pens, away_pens} of a finished shoot-out from the game's own
    page, else {}. The LIST's penaltyScore is a counter the feed stops
    updating: اليونان × الإكوادور تحت 17 (2026-12-01) stayed 2-2 on the site -
    a shoot-out that nobody won - and كرواتيا × أوروغواي said 3-1. The game
    page's «ركلات الترجيح» stage (id 11) carries the final count.

    2026-12-07 (user: «النتيجة غير صحيحة»): the stage IS the kicks. Until
    today the kicks were read as stage - score, from one match (Greece 1-1,
    stage 4-3 -> «3-2»). Four matches of 2026-12-07 say otherwise, each with
    the feed's own sentence («فازت 3-4 بعد ركلات الترجيح») and its kick
    events: إسبانيا × الأرجنتين 2-2, stage 4-3, four kicks scored to three -
    the site said 2-1. A level count is not a result and is not returned.

    2027-01-01: the kicks themselves first (kicks_scored); the stage only when
    the feed has no whole list of them."""
    k = kicks_scored(game)
    if k:
        return {"home_pens": k[0], "away_pens": k[1]}
    st = next((x for x in (game or {}).get("stages") or [] if x.get("id") == 11), None)
    try:
        hp, ap = int(st["homeCompetitorScore"]), int(st["awayCompetitorScore"])
    except (TypeError, KeyError, ValueError):
        return {}
    if hp < 0 or ap < 0 or hp == ap:
        return {}
    return {"home_pens": hp, "away_pens": ap}


def regular_score(hs, as_, hp, ap):
    """(home, away) goals of a match that went to a shoot-out, without the
    kicks. A shoot-out starts from a LEVEL score, so a level score is the
    score. The feed sometimes hands the kicks in the score itself: مالي ×
    السنغال تحت 17 (2026-12-07) arrived 7-8 = 2-2 and 5-6 in kicks, إيطاليا ×
    البرازيل 3-2 = 0-0 and 3-2 in kicks. Score minus kicks, when THAT is
    level, is the match; anything else is left as the feed gave it."""
    try:
        hs, as_, hp, ap = int(hs), int(as_), int(hp), int(ap)
    except (TypeError, ValueError):
        return hs, as_
    if hs != as_ and hs - hp == as_ - ap and hs - hp >= 0:
        return hs - hp, as_ - ap
    return hs, as_


_PENS_DONE = None      # match_id -> pens already read from a game page (a finished shoot-out never changes)
PENS_SRC = "kicks"     # the mark of a count read from the game page (see s365_shootout)
PENS_OLD = ("stages", "stages2")    # read by an earlier rule: the game page is asked once more


def s365_shootout(g, h, a, status):
    """The pens fields of a 365scores list row: the game page's count
    (pens_from_stages, marked pens_src so the next run does not ask again),
    else the list's own penaltyScore - unless it is level, which no
    shoot-out ends on: better no line than a wrong one."""
    base = s365_pens(h, a, status)
    if status != "FINISHED" or not (base or "ترجيح" in (g.get("statusText") or "")):
        return {}
    global _PENS_DONE
    if _PENS_DONE is None:
        _PENS_DONE = {}
        try:
            prev = list(read_items("matches.json") or [])
            prev += [m for f in read_items("fixtures.json") or [] for r in f.get("rounds") or []
                     for m in r.get("matches") or []]
            for m in prev:
                # a row marked by an earlier rule (PENS_OLD) is asked again
                if m.get("pens_src") == PENS_SRC and m.get("home_pens") is not None:
                    _PENS_DONE[m.get("match_id")] = {"home_pens": m["home_pens"], "away_pens": m["away_pens"],
                                                     "pens_src": PENS_SRC}
        except Exception as e:          # noqa: BLE001 - a cache, never a reason to stop a fetch
            print(f"  ! shoot-out cache not read: {e}")
    gid = g.get("id")
    if gid not in _PENS_DONE:
        try:
            time.sleep(1)
            got = pens_from_stages(_s365(f"game/?gameId={gid}&langId=27&timezoneName=Africa/Cairo").get("game"))
        except Exception as e:          # noqa: BLE001
            print(f"  ! shoot-out of game {gid} not read: {e}")
            got = None
        if got is None:                 # the call failed: ask again next run
            return base if base and base["home_pens"] != base["away_pens"] else {}
        _PENS_DONE[gid] = dict(got, pens_src=PENS_SRC) if got else {}
    return _PENS_DONE[gid] or (base if base and base["home_pens"] != base["away_pens"] else {})


def fd_score(score):
    """(home, away, pens dict) from a football-data `score`. Its fullTime ADDS
    the shoot-out to the goals on a PENALTY_SHOOTOUT match, so the score is
    regularTime + extraTime there and the kicks go to their own fields."""
    score = score or {}
    ft = score.get("fullTime") or {}
    pen = score.get("penalties") or {}
    if score.get("duration") == "PENALTY_SHOOTOUT" and pen.get("home") is not None and pen.get("away") is not None:
        rt, et = score.get("regularTime") or {}, score.get("extraTime") or {}
        if rt.get("home") is not None and rt.get("away") is not None:
            hs = rt["home"] + (et.get("home") or 0)
            as_ = rt["away"] + (et.get("away") or 0)
        else:
            hs, as_ = ft.get("home") - pen["home"], ft.get("away") - pen["away"]
        return hs, as_, {"home_pens": pen["home"], "away_pens": pen["away"]}
    return ft.get("home"), ft.get("away"), {}


def _norm_status(s):
    s = (s or "").upper()
    if s in ("IN_PLAY", "PAUSED"):
        return "LIVE"
    if s in ("FINISHED", "AWARDED"):
        return "FINISHED"
    if s in ("POSTPONED", "CANCELLED", "SUSPENDED"):
        return "POSTPONED"
    return "UPCOMING"


LIVE_JSON_URL = "https://elgoon.com/live.json"

def _live_norm(s):
    """Same normalization LIVE_JS / build_site._gnorm use to pair names."""
    s = (s or "")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي")):
        s = s.replace(a, b)
    return "".join(ch for ch in s if ch not in ".'’ \t")

def reconcile_with_live(matches, dbg=None):
    """football-data's final scores are not always final: on 2026-09-04 it
    reported Betis-Real Madrid FINISHED 1-1 while 365scores (and the pitch)
    said 1-0, and a result card went out with the wrong number. Our own
    /live.json is 365scores detail-verified for every league we cover, so for
    every football-data row that kicked off in the last 12h and is LIVE or
    FINISHED, take score + status from the live pair when one exists.
    Egyptian-scope rows already come from 365scores and are left alone."""
    try:
        import build_site as _b                   # AR_TEAM: FD English -> 365scores Arabic
        games = json.loads(http_get(f"{LIVE_JSON_URL}?b={int(time.time())}", retries=1)).get("games") or []
    except Exception as e:
        if dbg is not None:
            dbg["reconcile"] = f"FAIL: {e!r}"
        return 0
    by_pair = {}
    for g in games:
        by_pair[(_live_norm(g.get("h")), _live_norm(g.get("a")))] = g
    now = datetime.now(CAIRO)
    changed = 0
    for m in matches:
        # UPCOMING rows too (2026-10-24): football-data served Aston Villa x
        # Man City as TIMED with no score eight hours after kick-off, so the
        # row never entered here and the home tile still said «القادمة · اليوم
        # 14:30» while our own report of the 2-1 sat under it. A match that
        # kicked off and has a live pair with a score is live or over,
        # whatever the schedule feed still believes.
        if m.get("status") not in ("UPCOMING", "LIVE", "FINISHED") or not m.get("kickoff"):
            continue
        try:
            ko = datetime.fromisoformat(f"{m['kickoff']}T{m.get('koff_time') or '00:00'}:00").replace(tzinfo=CAIRO)
        except Exception:
            continue
        if not (0 <= (now - ko).total_seconds() <= 12 * 3600):
            continue
        h, a = _live_norm(_b.ar_team(m.get("home"))), _live_norm(_b.ar_team(m.get("away")))
        g = by_pair.get((h, a))
        flip = False
        if g is None:
            g = by_pair.get((a, h))              # sources can disagree on who is at home
            flip = g is not None
        if g is None or g.get("hs") is None or g.get("as") is None:
            continue
        hs, aws = (g["as"], g["hs"]) if flip else (g["hs"], g["as"])
        status = "LIVE" if g.get("live") else "FINISHED"
        if (m.get("home_score"), m.get("away_score"), m.get("status")) != (hs, aws, status):
            print(f"  reconcile: {m.get('home')} {m.get('home_score')}-{m.get('away_score')} {m.get('status')}"
                  f" -> {hs}-{aws} {status} (365scores)")
            m["home_score"], m["away_score"], m["status"] = hs, aws, status
            changed += 1
    if dbg is not None:
        dbg["reconcile"] = f"ok ({changed} row(s) corrected, {len(games)} live games)"
    return changed


# A football match (incl. extra time + shoot-out) is over within ~3h of
# kick-off. Anything football-data still labels LIVE - or scheduled-with-a-
# score - beyond that is a stale upstream status, not a live game.
LIVE_MAX_H = 3

def _fix_status(row, dt, now):
    """Sanity-check a football-data row's status against the clock.

    * scheduled + score + kicked off <3h ago  -> LIVE   (FD status lag, seen 2026-08-16)
    * scheduled/LIVE + score + kicked off >3h -> FINISHED (FD served days-old
      matches as non-FINISHED on 2026-09-04: Aug-30/31 PL, Serie A and Ligue 1
      games came through as LIVE and sat in the ticker with a red dot)
    * LIVE without a score past 3h            -> UPCOMING (never fake a live game)
    """
    age = (now - dt).total_seconds() / 3600
    has_score = row.get("home_score") is not None and row.get("away_score") is not None
    st = row.get("status")
    if st == "UPCOMING" and has_score and 0 <= age <= LIVE_MAX_H:
        row["status"] = "LIVE"
    elif st in ("UPCOMING", "LIVE") and age > LIVE_MAX_H:
        row["status"] = "FINISHED" if has_score else "UPCOMING"
    return row

def final_rows_seen():
    """{match_id (str): row} of every match our own files already hold as
    FINISHED with a score (the day window, the season rounds, the archive)."""
    seen = {}

    def take(r):
        if (isinstance(r, dict) and r.get("status") == "FINISHED" and r.get("match_id") is not None
                and r.get("home_score") is not None and r.get("away_score") is not None):
            seen[str(r["match_id"])] = r
    for r in read_items("matches_archive.json"):
        take(r)
    for lg in read_items("fixtures.json"):
        for rd in (lg.get("rounds") or []) if isinstance(lg, dict) else []:
            for r in rd.get("matches") or []:
                take(r)
    for r in read_items("matches.json"):          # last: it carries the reconciled score
        take(r)
    return seen


def keep_final(row, seen):
    """A final result never goes back to «لم تبدأ» (2026-12-15): football-data
    answered Juventus-Monza and Atalanta-Genoa as scheduled with no score the
    morning after both were played, on and off between refreshes. Their pages
    lost the score and the video, and the deploy gate stopped ten Publish runs.
    reconcile_with_live covers only the first 12 hours after kick-off.

    A row that arrives UPCOMING with no score, for a match we already hold as
    FINISHED with a score ON THE SAME DAY, keeps what we hold. A new date is a
    real change (a replay, an annulled match) and is taken as it comes."""
    old = seen.get(str(row.get("match_id")))
    if (old and row.get("status") == "UPCOMING" and row.get("home_score") is None
            and row.get("away_score") is None and old.get("kickoff") == row.get("kickoff")):
        for k in ("status", "home_score", "away_score", "home_pens", "away_pens"):
            if k in old:
                row[k] = old[k]
        return True
    return False


def fetch_matches():
    if not FD_TOKEN:
        print("  ! FD_TOKEN not set - skipping matches (keeping existing matches.json)")
        return None
    hdr = {"X-Auth-Token": FD_TOKEN}
    raw = {}
    def pull(url):
        try:
            fd_wait()
            j = json.loads(http_get(url, hdr))
            for mm in j.get("matches", []):
                raw[mm["id"]] = mm
        except Exception as e:
            print(f"  ! FD call failed ({url.split('?')[0]}): {e}")
    for comp in FD_COMPS:
        # NO status filter: ?status=SCHEDULED silently dropped matches whose
        # kickoff got officially confirmed (football-data flips them to
        # TIMED) - La Liga rounds 1-4 vanished from the rounds panel that
        # way (2026-08-10). Unfiltered = full season, every status.
        pull(f"https://api.football-data.org/v4/competitions/{comp}/matches")
    today = datetime.now(CAIRO).date()
    frm = (today - timedelta(days=7)).isoformat()
    to = (today + timedelta(days=1)).isoformat()
    pull(f"https://api.football-data.org/v4/matches?status=FINISHED&dateFrom={frm}&dateTo={to}")
    pull("https://api.football-data.org/v4/matches?status=LIVE")

    def to_row(m, dt):
        comp = m.get("competition") or {}
        ht = m.get("homeTeam") or {}
        at = m.get("awayTeam") or {}
        fhs, fas, pens = fd_score(m.get("score"))
        return {
            "match_id": m.get("id"),
            "competition": comp.get("name"),
            "home": ht.get("name"), "away": at.get("name"),
            "home_badge": ht.get("crest"), "away_badge": at.get("crest"),
            "kickoff": dt.strftime("%Y-%m-%d"),
            # football-data stamps a match whose HOUR is not set yet with
            # midnight UTC and leaves it SCHEDULED (it turns TIMED when the
            # league confirms the hour). Printed as it came, 600 fixtures of
            # the Spanish, Italian, French and German leagues read «02:00 /
            # 03:00 بتوقيت القاهرة» - a time nobody announced (SEO review
            # 2026-12-12). No hour is shown until there is one.
            "koff_time": ("" if (m.get("status") or "").upper() == "SCHEDULED"
                          and (m.get("utcDate") or "")[11:19] == "00:00:00" else dt.strftime("%H:%M")),
            "status": _norm_status(m.get("status")),
            "home_score": fhs, "away_score": fas,
            "round": m.get("matchday"),
            "channel": None,
            **(pens if _norm_status(m.get("status")) == "FINISHED" else {}),
        }

    cutoff = today - timedelta(days=5)
    horizon = today + timedelta(days=UPCOMING_DAYS)
    out = []
    # full-season fixtures grouped by league -> round (for the FotMob rounds view)
    by_league = {}   # comp_name -> {round -> [rows]}
    _finals, _kept = final_rows_seen(), []
    for m in raw.values():
        utc = m.get("utcDate")
        if not utc:
            continue
        try:
            dt = datetime.fromisoformat(utc.replace("Z", "+00:00")).astimezone(CAIRO)
        except Exception:
            continue
        comp = m.get("competition") or {}
        if (comp.get("code") or "") not in FD_COMPS:
            continue  # keep only our competitions
        row = _fix_status(to_row(m, dt), dt, datetime.now(CAIRO))
        if keep_final(row, _finals):
            _kept.append(f"{row.get('home')} v {row.get('away')}")
        # rounds view: every fixture, keyed by matchday (skip if no matchday)
        rd = m.get("matchday")
        if rd is not None:
            by_league.setdefault(comp.get("name"), {}).setdefault(int(rd), []).append(row)
        # main day view: recent + a bounded upcoming window (the FD
        # competition endpoint returns the FULL season - without the
        # horizon the day view would carry hundreds of far-future rows)
        if cutoff <= dt.date() <= horizon:
            out.append(row)
    if _kept:
        print(f"  ! football-data took {len(_kept)} final result(s) back - kept ours: {', '.join(_kept[:6])}")
    out.sort(key=lambda x: (x["kickoff"], x["koff_time"] or ""))
    # the day window keeps a league the feed dropped this refresh (same rule
    # as the season below; see merge_window_matches)
    global _WIN_MERGE_NOTE
    out, _WIN_MERGE_NOTE = merge_window_matches(out, read_items("matches.json"), cutoff, horizon)
    if _WIN_MERGE_NOTE:
        print(f"  ! matches merged with the previous file: {_WIN_MERGE_NOTE}")

    # a league whose full-season call failed keeps its previous rounds (see
    # merge_fixture_rounds); the fresh rows still override the old ones
    global _FIX_MERGE_NOTE
    by_league, _FIX_MERGE_NOTE = merge_fixture_rounds(by_league, read_items("fixtures.json"))
    if _FIX_MERGE_NOTE:
        print(f"  ! fixtures merged with the previous file: {_FIX_MERGE_NOTE}")

    # build fixtures.json structure: [{competition, current, rounds:[{round,matches}]}]
    global _FIXTURES
    fixtures = []
    today_s = today.isoformat()
    for name, rounds in by_league.items():
        rlist = []
        for rd in sorted(rounds.keys()):
            ms = sorted(rounds[rd], key=lambda x: (x["kickoff"], x["koff_time"] or ""))
            rlist.append({"round": rd, "matches": ms})
        # "current" round = earliest round that still has a match today-or-later
        current = rlist[0]["round"] if rlist else 1
        for r in rlist:
            if any(mm["kickoff"] >= today_s for mm in r["matches"]):
                current = r["round"]
                break
        fixtures.append({"competition": name, "current": current, "rounds": rlist,
                         "src": "fd"})      # "fd" = football-data; the merge above relies on it
    _FIXTURES = fixtures
    return out

# -------------------------------------------------------------- standings
# league tables for the domestic leagues + UCL league phase
# (World Cup has groups, not a table)
FD_TABLE_COMPS = ["PL", "PD", "SA", "BL1", "FL1", "CL"]

def fetch_standings():
    if not FD_TOKEN:
        print("  ! FD_TOKEN not set - skipping standings")
        return None
    hdr = {"X-Auth-Token": FD_TOKEN}
    out = []
    got_any = False
    today = datetime.now(CAIRO).strftime("%Y-%m-%d")
    # the calls are spaced by fd_wait(): it knows what fetch_matches spent
    # and when, and waits only if the minute is really full
    for i, comp in enumerate(FD_TABLE_COMPS):
        try:
            fd_wait()
            j = json.loads(http_get(
                f"https://api.football-data.org/v4/competitions/{comp}/standings", hdr))
        except Exception as e:
            print(f"  ! standings {comp} failed: {e}")
            continue
        got_any = True
        table = None
        for s in j.get("standings", []):
            if s.get("type") == "TOTAL":
                table = s.get("table")
                break
        if not table:
            continue
        # Before kickoff football-data still serves LAST season's FINAL table
        # under the new season id. The site should show the NEW season instead:
        # the new season's team list (incl. promoted clubs) with everything 0.
        start = (j.get("season") or {}).get("startDate") or ""
        started = bool(start) and start[:10] <= today
        maxplayed = max((r.get("playedGames") or 0) for r in table)
        # two pre-season shapes, ONE uniform outcome (badge + alphabetical zeros):
        #  - old_table: API still serves LAST season's final table -> rebuild
        #    from the new season's team list
        #  - fresh_empty: API already serves the new season, nothing played yet
        old_table = (not started) and maxplayed > 0
        fresh_empty = maxplayed == 0
        if maxplayed > 0 and started and _FD_STARTED.get(comp) == start[:10]:
            pass                                   # asked in an earlier run: this season's main stage has begun
        elif maxplayed > 0 and started:
            # the served table may STILL be last edition's (e.g. UCL before the
            # league-phase draw: qualifiers make the season "started" while the
            # 36-team table is last season's). Ground truth: did any match of
            # the MAIN stage finish this season?
            stage = "LEAGUE_STAGE" if comp == "CL" else "REGULAR_SEASON"
            try:
                fd_wait()
                fj = json.loads(http_get(
                    f"https://api.football-data.org/v4/competitions/{comp}/matches"
                    f"?status=FINISHED&stage={stage}", hdr))
                n_fin = (fj.get("resultSet") or {}).get("count")
                if n_fin is None:
                    n_fin = len(fj.get("matches") or [])
                if int(n_fin) > 0:
                    _FD_STARTED[comp] = start[:10]       # never asked again this season
                if int(n_fin) == 0:
                    old_table = True
                    print(f"  · standings {comp}: table has results but no {stage} "
                          f"match finished this season -> stale, rebuilding")
            except Exception as e:
                print(f"  ! finished-check {comp} failed ({e}) - keeping table as-is")
        name = (j.get("competition") or {}).get("name") or comp
        if (not old_table) and maxplayed > 0 and _FIXTURES is not None:
            # second stale signal: a table with results while the competition
            # has NO fixture rounds at all this season (UCL before the draw)
            # cannot belong to the current season.
            has_rounds = any(f.get("competition") == name and f.get("rounds")
                             for f in _FIXTURES)
            if not has_rounds:
                old_table = True
                print(f"  · standings {comp}: results present but no fixtures "
                      f"exist this season -> stale, rebuilding")
        zeroed = old_table or fresh_empty
        season_label = ""
        if zeroed:
            # season start year; if the API still reports LAST season (stale
            # UCL case) bump to the current football season (starts ~July)
            now_c = datetime.now(CAIRO)
            cur_y = now_c.year if now_c.month >= 7 else now_c.year - 1
            try:
                y = int(start[:4])
            except Exception:
                y = cur_y
            y = max(y, cur_y)
            season_label = f"{y}/{y+1}"          # the season about to start
        if fresh_empty:
            # already the right clubs — just normalize to alphabetical order
            table.sort(key=lambda r: ((r.get("team") or {}).get("name") or ""))
            for i, r in enumerate(table):
                r["position"] = i + 1
            print(f"  · standings {comp}: new season, nothing played -> badge ({season_label})")
        if old_table:
            teams = None
            try:
                fd_wait()                        # stay inside 10 req/min
                tj = json.loads(http_get(
                    f"https://api.football-data.org/v4/competitions/{comp}/teams", hdr))
                teams = tj.get("teams") or None
            except Exception as e:
                print(f"  ! teams {comp} failed ({e}) - zeroing last season's team list instead")
            if teams:
                teams.sort(key=lambda t: (t.get("name") or ""))
                table = [{"position": i + 1, "team": t} for i, t in enumerate(teams)]
            else:
                # fallback: same clubs as last season, alphabetical, all zeros
                table.sort(key=lambda r: ((r.get("team") or {}).get("name") or ""))
                table = [{"position": i + 1, "team": r.get("team") or {}}
                         for i, r in enumerate(table)]
            for r in table:
                r.update({"playedGames": 0, "won": 0, "draw": 0, "lost": 0,
                          "goalsFor": 0, "goalsAgainst": 0,
                          "goalDifference": 0, "points": 0})
            print(f"  · standings {comp}: new season not started -> zeroed table ({season_label})")
        rows = []
        for r in table:
            t = r.get("team") or {}
            rows.append({
                "pos": r.get("position"), "team": t.get("name"), "crest": t.get("crest"),
                "played": r.get("playedGames"), "won": r.get("won"),
                "draw": r.get("draw"), "lost": r.get("lost"),
                "gf": r.get("goalsFor"), "ga": r.get("goalsAgainst"),
                "gd": r.get("goalDifference"), "pts": r.get("points"),
            })
        out.append({"competition": name, "table": rows,
                    "zeroed": zeroed, "season_label": season_label})
    # any real response -> write the result. ALL calls failed (network) ->
    # None -> keep the last file.
    return out if got_any else None

# --------------------------------------- Egyptian Premier League (365scores)
# football-data.org's free tier has no Egyptian league, and TheSportsDB's
# data for it proved stale/wrong (2026-08: old 24-team list, no new-season
# fixtures days after the draw). 365scores' public web API has the full
# fixture list the day the draw happens, native Arabic team names, and
# Cairo kickoff times. Entirely best-effort: any failure just means the
# Egyptian league is absent this run, FD data is untouched.
S365 = "https://webws.365scores.com/web"
# leagues served from 365scores (football-data's free tier lacks them):
# (competition id, data-comp key used across the site)
S365_LEAGUES = [
    (552, "Egyptian Premier League"),   # الدوري المصري
    (78,  "Turkish Super Lig"),         # الدوري التركي (Salah's Trabzonspor)
    (649, "Saudi Pro League"),          # الدوري السعودي
    (624, "CAF Champions League"),      # دوري أبطال أفريقيا (user ask 2026-09-02)
    # تصفيات كأس أمم إفريقيا (user ask 2026-09-20; AFCON 2027 group stage
    # kicked off 2026-09-24). National teams: no analysis model, and the
    # multi-group standings are skipped by the len(sts)==1 guard like CAF CL.
    (588, "Africa Cup of Nations Qualification"),
    # دوري الأمم الأوروبية (user ask 2026-09-21; 2026/27 edition, first window
    # 2026-09-24 — Netherlands x Germany). id verified against 365scores' own
    # URLs (uefa-nations-league-7016; the women's edition is 7995). National
    # teams again: no model, multi-group standings skipped by the guards.
    (7016, "UEFA Nations League"),
    # الدوري الأوروبي (user ask 2026-10-15). 365scores id verified against its
    # own URL (uefa-europa-league-573; 572 is the Champions League). A
    # 36-club league phase = ONE standings entry, one group -> rendered as
    # a table like the UCL; the knockout rounds later carry no table.
    (573, "UEFA Europa League"),
    # كأس الكونفدرالية الأفريقية (user ask 2026-10-17). 365scores id verified
    # (nameForURL caf-confederation-cup; 624 is the Champions League). The
    # Egyptian clubs play in it, so it joins EGY_SCOPE and the live-post scope.
    # Preliminary rounds carry no table; the group stage is multi-group and
    # the standings guards skip it like the CAF CL.
    (627, "CAF Confederation Cup"),
    # user ask 2026-11-02: «ضفلى الدورى المغربى والجزائرى والتونسى والليبى
    # ودورى المؤتمر الاوروبى». Ids from 365scores' own search (langId=27):
    # 557 botola-pro, 560 ligue-1 (Algeria), 554 division-1 (Tunisia),
    # 559 premier-league (Libya), 7685 uefa-conference-league. Probed the
    # same day: one-group tables of 16 (MAR/ALG/TUN) and 36 (UECL); Libya
    # plays in TWO groups, so the multi-group guard leaves it without a table
    # (rounds and results only).
    (557, "Moroccan Botola Pro"),
    (560, "Algerian Ligue 1"),
    (554, "Tunisian Ligue 1"),
    (559, "Libyan Premier League"),
    (7685, "UEFA Conference League"),
    # user, 2026-11-19 («نركز برضه على الدورى السورى والعراقى» → «ضيف
    # الاتنين»): the readers who find the site in Syria and Iraq. Ids from
    # 365scores' own search (langId=27): 6822 «الدوري العراقي» (20 clubs,
    # one table, goal events + line-ups + a scorers chart), 564 «الدوري
    # السوري الممتاز» (14 clubs, one table, fixtures and results ONLY - the
    # feed carries no goal events, no line-ups and an empty scorers chart).
    (6822, "Iraq Stars League"),
    (564, "Syrian Premier League"),
    # user, 2026-12-03 (item 66 of the rival-sites review; the Facebook
    # audience grows from Sudan): 5481 «الدوري السوداني». Its 2026-27 season
    # reached the feed in late November - 33 clubs in FOUR groups (one
    # standings entry, rows with groupNum -> GROUP_TABLES), rounds numbered,
    # fixtures and results ONLY: no goal events, no line-ups, no chart.
    (5481, "Sudan Premier League"),
    # user ask 2026-11-03: «ضيف بطولتى كأس مصر وكأس عاصمة مصر». 553 egypt-cup
    # (knock-out: no table, no round numbers - its matches, results and
    # match pages, no rounds panel); 7808 = 365scores' «كأس الرابطة المصرية»
    # (egypt-league-cup), the competition sold as «كأس عاصمة مصر» - verified
    # the same day: الأهلي / الزمالك / بيراميدز in it, 4 groups, rounds 1-5
    # (multi-group -> no table, rounds panel yes).
    (553, "Egypt Cup"),
    (7808, "Egyptian League Cup"),
    # user ask 2026-11-11: «بطولة كأس العالم للشباب تحت 17 سنة ... ودورى
    # المحترفين المصرى ... والدورى السودانى لو فيه بيانات ليه». Ids from
    # 365scores' own lists the same day: 6994 «دوري المحترفين المصري - ممتاز أ»
    # (second-division, 20 clubs, one table, round 12 on 11-12); 5582
    # u17-world-cup (48 teams, groups from 2026-11-19 - twelve groups in ONE
    # standings entry, so the multi-group guard leaves it without a table:
    # rounds, results and match pages). The Sudanese league (5481) has no
    # fixture and no result after 2026-05-16 - nothing to show, not added.
    (6994, "Egyptian Second Division"),
    (5582, "FIFA U-17 World Cup"),
    # user ask 2026-12-28: «ضفلى بطولتى دورى ابطال اسيا وكأس الملك فى
    # السعودية». Ids from 365scores' own search the same day: 623 «دوري أبطال
    # آسيا للنخبة» (league phase in TWO regions - one standings entry, rows
    # with groupNum, «منطقة الغرب» / «منطقة الشرق» -> GROUP_TABLES; rounds
    # numbered 1-8); 5501 «كأس الملك» (Saudi Arabia, knock-out: no table, no
    # round numbers, stages «دور الـ 32» / «دور الـ 16» -> STAGE_ROUNDS).
    (623, "AFC Champions League Elite"),
    (5501, "Saudi King Cup"),
]
EGY_ENABLED = True
# Group stages shown GROUP BY GROUP (user ask 2026-11-13: «عايز فى بطولة تصفيات
# امم افريقيا وبطولة الامم الاوروبية يجيب المجموعات زى مبجيب الجولات»).
# 365scores returns ONE standings entry holding every group's rows (each row
# carries groupNum, the entry lists the groups' names) - the single-table
# guard below rightly refuses it as «the table»; for these competitions it is
# kept split, as {"groups": [{num, name, table}]}, and "table" stays absent so
# nothing that reads a league table ever sees it.
# + the CAF Champions League (624) and the Confederation Cup (627), SEO review
# 2026-11-19: search shows «مجموعة الزمالك في دوري ابطال افريقيا» at 13 with
# no page answering it. Probed the same day: stage 2 of both carries four
# named groups (rows with groupNum; the preliminary rounds' teams have none
# and are dropped by s365_group_tables). Group stage from 27 Nov 2026.
GROUP_TABLES = {588, 7016, 624, 627, 5481, 559, 623}   # + the Sudanese league's four groups (2026-12-03), the Libyan league's two (2026-12-25: /standings/libya was a 404)


def _group_name(name, num):
    """365scores' group label in our words. The Nations League arrives as
    «دوري ا - بيت 1» (League A, Group 1) -> «المستوى أ · المجموعة 1»."""
    import re as _re
    m = _re.match(r"\s*دوري\s*([اأبجد])\s*-\s*بيت\s*(\d+)", name or "")
    if m:
        return f"المستوى {'أ' if m.group(1) in 'اأ' else m.group(1)} · المجموعة {m.group(2)}"
    return (name or "").strip() or f"المجموعة {num}"


def s365_group_tables(st):
    """[{num, name, table}] from ONE 365scores standings entry whose rows span
    several groups; rows with no groupNum (a preliminary round's teams that
    went out) are dropped. Each table is in the feed's order, numbered 1..n."""
    n = lambda v: int(v or 0)
    names = {g.get("num"): g.get("name") for g in (st or {}).get("groups") or []}
    by = {}
    for r in (st or {}).get("rows") or []:
        g = r.get("groupNum")
        if g is not None:
            by.setdefault(g, []).append(r)
    out = []
    for g in sorted(by):
        rows = sorted(by[g], key=lambda r: (n(r.get("position")) or 999))
        out.append({"num": g, "name": _group_name(names.get(g), g),
                    "table": [{"pos": i + 1,
                               "team": (r.get("competitor") or {}).get("name"),
                               "crest": _s365_badge(r.get("competitor") or {}),
                               "played": n(r.get("gamePlayed")), "won": n(r.get("gamesWon")),
                               "draw": n(r.get("gamesEven")), "lost": n(r.get("gamesLost")),
                               "gf": n(r.get("for")), "ga": n(r.get("against")),
                               "gd": n(r.get("for")) - n(r.get("against")),
                               "pts": n(r.get("points"))}
                              for i, r in enumerate(rows)]})
    return out
# knock-out cups whose page is built STAGE by stage (no round numbers in the
# feed): كأس مصر (user ask 2026-11-03: «اعمل صفحة لكأس مصر مقسمة بالأدوار»)
STAGE_ROUNDS = {553, 5501}                      # master switch for the 365scores leagues
# GROUPS FIRST, THEN A KNOCK-OUT (كأس العالم تحت 17, found 2026-12-01): the
# group games carry roundNum 1-3, the knock-out games none - only a stage
# («دور الـ 32», stageNum 2). The day the round of 32 began, results/ held
# knock-out games only: no game had a round, the competition left
# fixtures.json and /fixtures/u17-world-cup stopped being built in the middle
# of the tournament. Here a game without a round goes under its stage, the
# stages after the group rounds (STAGE_BASE + stageNum, labelled), and the
# older results pages are walked so the group rounds stay on the page.
STAGE_AFTER_ROUNDS = {5582}
STAGE_BASE = 100


def round_key(row, lid):
    """(round key, labelled?) of a 365scores row in its competition's rounds
    panel - None when it belongs to no round."""
    if row.get("round"):
        return row["round"], lid in STAGE_ROUNDS
    if lid in STAGE_ROUNDS and row.get("stage_num"):
        return row["stage_num"], True
    if lid in STAGE_AFTER_ROUNDS and row.get("stage_num"):
        return STAGE_BASE + int(row["stage_num"]), True
    return None, False

def _s365(path):
    # full browser-ish headers: webws.365scores.com sits behind Cloudflare and
    # a bare python UA from a datacenter IP (GitHub runner) risks a 403
    h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/126.0.0.0 Safari/537.36",
         "Accept": "application/json, text/plain, */*",
         "Accept-Language": "ar,en;q=0.9",
         "Origin": "https://www.365scores.com",
         "Referer": "https://www.365scores.com/"}
    return json.loads(http_get(f"{S365}/{path}", headers=h, timeout=30, retries=1))

def _s365_badge(c):
    return ("https://imagecache.365scores.com/image/upload/"
            "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,d_Competitors:default1.png/"
            f"v{c.get('imageVersion', 1)}/Competitors/{c.get('id')}")

def season_start(today=None):
    """July 1 of the season in progress, ISO. 365scores' games/current/ for
    the Conference League returned 30 FINISHED games of November 2025 under
    the CURRENT seasonNum (2026-11-03) - they reached its rounds panel and the
    archive. A game before this date is never this season's, whatever its
    seasonNum says."""
    t = today or datetime.now(CAIRO).date()
    return f"{t.year if t.month >= 7 else t.year - 1}-07-01"

def _egy_season():
    now = datetime.now(CAIRO)
    y = now.year if now.month >= 7 else now.year - 1
    return f"{y}-{y+1}"

def fetch_s365_league(matches_out, lid, comp_name):
    """Append one 365scores league's rows to matches_out, add its rounds
    panel to _FIXTURES, and return a standings entry (or None)."""
    q = f"competitions={lid}&langId=27&timezoneName=Africa/Cairo"
    comp = (_s365(f"competitions/?{q}").get("competitions") or [{}])[0]
    season_num = comp.get("currentSeasonNum")   # e.g. 74 = 2026/27

    def game_row(g):
        st = g.get("statusGroup")               # 2 scheduled, 3 live, 4 ended
        status = "LIVE" if st == 3 else ("FINISHED" if st == 4 else "UPCOMING")
        # a POSTPONED game arrives as statusGroup 4 with no scores (بترول
        # اسيوط x بتروجت 22/08 rendered as "انتهت -") - ended without a
        # result isn't finished, it never happened
        h0, a0 = (g.get("homeCompetitor") or {}).get("score"), (g.get("awayCompetitor") or {}).get("score")
        if status == "FINISHED" and ((h0 is None or h0 < 0) or (a0 is None or a0 < 0)):
            status = "POSTPONED"
        date, tm = "", ""
        try:
            dt = datetime.fromisoformat(g.get("startTime") or "").astimezone(CAIRO)
            date, tm = dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")
        except Exception:
            s = g.get("startTime") or ""
            date, tm = s[:10], s[11:16]
        h, a = g.get("homeCompetitor") or {}, g.get("awayCompetitor") or {}
        hs, aws = h.get("score"), a.get("score")
        scored = status != "UPCOMING" and (hs or 0) >= 0 and (aws or 0) >= 0
        # a shoot-out's kicks (2026-11-10) - and a score that carries them is
        # cleaned of them (2026-12-07, regular_score)
        pens = s365_shootout(g, h, a, status)
        if pens and scored and hs is not None and aws is not None:
            hs, aws = regular_score(hs, aws, pens["home_pens"], pens["away_pens"])
        rd = g.get("roundNum")
        return {
            "match_id": g.get("id"), "competition": comp_name,
            "home": h.get("name"), "away": a.get("name"),
            "home_badge": _s365_badge(h), "away_badge": _s365_badge(a),
            "kickoff": date, "koff_time": tm,
            "status": status,
            "home_score": int(hs) if scored else None,
            "away_score": int(aws) if scored else None,
            "round": int(rd) if rd else None,
            "channel": None,
            **pens,
            # a knock-out cup's stage («تصفيات», «دور الـ 32»): its rounds
            # panel is built from these (STAGE_ROUNDS, 2026-11-03)
            **({"stage": g.get("stageName") or "", "stage_num": g.get("stageNum")}
               if lid in STAGE_ROUNDS or lid in STAGE_AFTER_ROUNDS else {}),
        }

    rows, seen = [], set()
    today = datetime.now(CAIRO).date()
    _start = season_start(today)
    # fixtures/ only returns the next batch (~2 rounds), which stalled the
    # day view around Friday (2026-08-24) - the dated games/ call tops the
    # window up to UPCOMING_DAYS ahead (365scores date params are dd/mm/yyyy)
    rng = (f"&startDate={today.strftime('%d/%m/%Y')}"
           f"&endDate={(today + timedelta(days=UPCOMING_DAYS)).strftime('%d/%m/%Y')}")
    # current/ FIRST: a match that is IN PLAY is in NEITHER fixtures nor
    # results (it vanished from the day view for 90 minutes - user caught
    # it twice, 2026-08-16); listing current first also makes the live
    # version win the match_id dedup
    for path in (f"games/current/?{q}&showOdds=false",
                 f"games/fixtures/?{q}&showOdds=false",
                 f"games/results/?{q}&showOdds=false",
                 f"games/?{q}{rng}&showOdds=false"):
        try:
            time.sleep(1)
            for g in (_s365(path).get("games") or []):
                # results/ also returns last season's games - keep current only
                if season_num and g.get("seasonNum") != season_num:
                    continue
                r = game_row(g)
                if r["match_id"] not in seen and r["kickoff"] and r["kickoff"] >= _start:
                    seen.add(r["match_id"])
                    rows.append(r)
        except Exception as e:
            print(f"  ! 365scores {path.split('?')[0]} failed: {e}")
    if lid in STAGE_ROUNDS or lid in STAGE_AFTER_ROUNDS:
        # a cup page shows EVERY stage, but results/ returns only ~3 weeks:
        # walk its previousPage links to the season start (a cup season is a
        # handful of pages)
        try:
            path = f"games/results/?{q}&showOdds=false"
            for _ in range(BACKFILL_PAGES):
                time.sleep(1)
                page = _s365(path)
                games = page.get("games") or []
                for g in games:
                    if g.get("seasonNum") == season_num:
                        r = game_row(g)
                        if r["match_id"] not in seen and r["kickoff"] and r["kickoff"] >= _start:
                            seen.add(r["match_id"])
                            rows.append(r)
                prev_page = (page.get("paging") or {}).get("previousPage") or ""
                if not games or any(g.get("seasonNum") != season_num for g in games) or not prev_page:
                    break
                path = prev_page.split("/web/", 1)[-1]
        except Exception as e:
            print(f"  ! {comp_name} stages walk failed ({e}) - this run's rows only")

    cutoff = (today - timedelta(days=5)).isoformat()
    horizon = (today + timedelta(days=UPCOMING_DAYS)).isoformat()
    day_rows = [r for r in rows
                if (cutoff <= r["kickoff"] <= horizon) or r["status"] == "LIVE"]
    matches_out.extend(day_rows)

    # rounds panel
    global _FIXTURES
    rounds, labelled = {}, set()
    for r in rows:
        # a cup's stage number stands in for the round (round_key)
        rk, lab = round_key(r, lid)
        if rk:
            rounds.setdefault(rk, []).append(r)
            if lab:
                labelled.add(rk)
    if rounds:
        rlist = [{"round": rd,
                  **({"label": next((m.get("stage") for m in ms if m.get("stage")), "")}
                     if rd in labelled else {}),
                  "matches": sorted(ms, key=lambda x: (x["kickoff"], x["koff_time"] or ""))}
                 for rd, ms in sorted(rounds.items())]
        today_s = today.isoformat()
        current = rlist[0]["round"]
        for rr in rlist:
            if any(mm["kickoff"] >= today_s for mm in rr["matches"]):
                current = rr["round"]
                break
        if _FIXTURES is None:
            _FIXTURES = []
        _FIXTURES.append({"competition": comp_name, "current": current, "rounds": rlist})

    # standings
    entry = None
    try:
        time.sleep(1)
        sts = _s365(f"standings/?{q}&live=false").get("standings") or []
        # a cup group stage returns one standings entry PER GROUP (CAF CL);
        # rendering [0] alone would silently show group A as "the table" -
        # skip the table instead (site rule: never show possibly-wrong data)
        srows = (sts[0].get("rows") or []) if len(sts) == 1 else []
        # ...and the AFCON qualifiers (588) return ONE entry with EVERY
        # group's rows concatenated inside it (each row carries groupNum) -
        # one 52-row "table" mixing nine groups. Same rule, second shape:
        # rows from more than one group are not a league table.
        if len({r.get("groupNum") for r in srows}) > 1:
            srows = []
            if lid in GROUP_TABLES:
                _groups = s365_group_tables(sts[0])
                if _groups:
                    entry = {"competition": comp_name, "groups": _groups}
    except Exception as e:
        print(f"  ! 365scores standings failed: {e}")
        srows = []
    n = lambda v: int(v or 0)
    if srows:
        played = max(n(r.get("gamePlayed")) for r in srows)
        entry = {"competition": comp_name, "zeroed": played == 0,
                 "season_label": _egy_season().replace("-", "/") if played == 0 else "",
                 "table": [{"pos": n(r.get("position")) or i + 1,
                            "team": (r.get("competitor") or {}).get("name"),
                            "crest": _s365_badge(r.get("competitor") or {}),
                            "played": n(r.get("gamePlayed")), "won": n(r.get("gamesWon")),
                            "draw": n(r.get("gamesEven")), "lost": n(r.get("gamesLost")),
                            "gf": n(r.get("for")), "ga": n(r.get("against")),
                            "gd": n(r.get("for")) - n(r.get("against")),
                            "pts": n(r.get("points"))}
                           for i, r in enumerate(srows)]}
    print(f"  + {comp_name} (365scores): {len(day_rows)} matches, "
          f"{len(rounds)} rounds, table: "
          + (f"{len(entry['groups'])} groups" if entry and entry.get("groups")
             else "yes" if entry else "no"))
    if entry and entry.get("table") and not entry.get("zeroed"):
        try:
            note = backfill_results(lid, comp_name, season_num, entry["table"], game_row)
            if note and "_DBG" in globals():
                _DBG[f"backfill:{comp_name}"] = note
        except Exception as e:                           # noqa: BLE001
            print(f"  ! {comp_name} backfill failed ({e}) - the archive is unchanged")
    return entry

# --------------------------------- missing results of the season (backfill)
# games/results/ returns only the last ~3 weeks, so a match that slipped past
# every run (Europa League matchday 1, before the league was added on 10-17;
# seven Turkish teams one or two short) was never stored - and the standings'
# «لعب / ف / ت / خ» lists stay plain numbers while we hold fewer matches than
# the table counts (user, 2026-11-01: «اسحب النتائج الناقصة»). When a table
# counts more matches than the results archive holds, walk the results'
# previousPage links back to the season start and fold what is missing into
# results_archive.json (unfrozen: score only - the pool needs no scorers).
# At most once per BACKFILL_EVERY_H per league: a gap that cannot close (a
# match 365scores lists without a score) must not cost pages on every run.
BACKFILL_EVERY_H = 6
BACKFILL_PAGES = 12


def backfill_gap(comp_name, table, archive):
    """How many finished matches the table counts beyond the archive's."""
    counted = sum(int(r.get("played") or 0) for r in table or []) // 2
    held = sum(1 for r in archive.values() if r.get("competition") == comp_name
               and r.get("home_score") is not None)
    return counted - held


def backfill_results(lid, comp_name, season_num, table, game_row):
    """Fill the season's missing results for one 365scores league. Returns a
    note for fetch_debug.json, or None when nothing was needed."""
    import results_archive as RA                      # noqa: PLC0415
    key = f"backfill:{comp_name}"
    prev = (globals().get("_PREV_DBG") or {}).get(key) or ""
    last = prev.split(" @ ")[-1] if " @ " in prev else ""
    try:
        if last and (datetime.now(timezone.utc) - datetime.fromisoformat(last)).total_seconds() < BACKFILL_EVERY_H * 3600:
            return prev
    except ValueError:
        pass
    arch = RA.load()
    gap = backfill_gap(comp_name, table, arch)
    if gap <= 0 or not season_num:
        return None
    q = f"competitions={lid}&langId=27&timezoneName=Africa/Cairo"
    rows, path = [], f"games/results/?{q}&showOdds=false"
    for _ in range(BACKFILL_PAGES):
        time.sleep(1)
        page = _s365(path)
        games = page.get("games") or []
        # a ROUND number = the phase the table counts. The Conference League
        # files its August qualifiers under the SAME seasonNum, without a
        # round (stageName «تصفيات الجولة الفاصلة»): they would add matches the
        # table never counts, and walking back through them reached a page
        # 365scores answered only after a timeout (2026-11-02)
        league = [g for g in games if g.get("seasonNum") == season_num and g.get("roundNum")]
        rows += [game_row(g) for g in league]
        prev_page = (page.get("paging") or {}).get("previousPage") or ""
        # older than this season reached, the qualifiers reached, or the start
        if (not games or any(g.get("seasonNum") != season_num for g in games)
                or not league or not prev_page):
            break
        path = prev_page.split("/web/", 1)[-1]
    fin = [r for r in rows if r["status"] == "FINISHED" and str(r["match_id"]) not in arch
           and (r.get("kickoff") or "") >= season_start()]
    added = RA.update(arch, fin, lambda m: None)[0]
    if added:
        RA.save(arch)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    note = (f"gap {gap}: {len(rows)} season rows read, +{added} added, "
            f"gap now {backfill_gap(comp_name, table, arch)} @ {now}")
    print(f"  + {comp_name} backfill: {note}")
    return note

# ------------------------------------------- Top transfers (365scores)
# FotMob-style "أبرز الانتقالات" widget on the home page. Confirmed moves
# only (no rumors, no contract extensions), newest first, Arabic native.
# Only these clubs' deals appear (user pick 2026-08-08) — 365scores
# competitor ids, matched by id (names like "الأهلي" collide across leagues):
# Real Madrid 131, Barcelona 132, Man United 105, Man City 110, Arsenal 104,
# Chelsea 106, Liverpool 108, Al Ahly 8200, Zamalek 8201, Trabzonspor 950.
# ---------------------------------------------------------------- goal events
# Who scored, per match — 365scores game detail (Arabic player names). Shown
# under the match rows on /matches.html. Only games that can still be on the
# page need details: LIVE ones and FINISHED ones from the last few days, and
# only when at least one goal was scored. The game/ endpoint shape follows the
# other web/ endpoints; a raw sample of the first response is reported through
# fetch_debug.json so a wrong field guess is diagnosable from the runner.
GOAL_DAYS_BACK = 4          # matches this recent keep their scorer lines
GOAL_DETAIL_CAP = 65        # per-run ceiling on game/ detail calls
# clubs whose scorer lines must survive the cap — checked as substrings of
# the 365scores Arabic names, order-only (no display effect)
GOAL_PRIORITY = ("الأهلي", "الزمالك", "بيراميدز", "ريال مدريد", "برشلونة",
                 "مانشستر", "أرسنال", "ليفربول", "تشيلسي", "طرابزون سبور")
S365_ALL_COMPS = "552,78,649,7,11,17,25,35,572,624,588,7016,573,627,557,560,554,559,7685,553,7808,6994,5582,6822,564,5481,623,5501"

def _is_shootout(ev):
    """True for an event of the penalty shoot-out (365scores stage 11, status
    11, or a minute past 120 - extra time ends there)."""
    try:
        gt = float(ev.get("gameTime") or 0)
    except (TypeError, ValueError):
        gt = 0
    return ev.get("stageId") == 11 or ev.get("statusId") == 11 or gt > 120


_STATUS_TEXT = re.compile(r"(^|\s)(ملغ[يى]|ملغاة?|ألغي|أُلغي|الغي|إلغاء|الغاء|يلغى|مراجعة)(\s|$)|(^|\s)VAR(\s|$)", re.I)


def is_status_text(s):
    """«الهدف الغي» / «هدف ملغي» / «مراجعة الفيديو» / VAR in a name field -
    whole words, so «الغامدي» is a name. worker.js STATUS_TEXT."""
    return isinstance(s, str) and bool(_STATUS_TEXT.search(s.strip()))


def _goal_rows(game, fallback_home_id):
    """game detail -> (goals list, health) — tolerant of field-name drift."""
    members = {m.get("id"): m.get("name") for m in (game.get("members") or [])}
    home = game.get("homeCompetitor") or {}
    home_id = home.get("id") or fallback_home_id
    goals = []
    for ev in (game.get("events") or []):
        et = ev.get("eventType") or ev.get("type") or {}
        nm = (et.get("name") or "") if isinstance(et, dict) else str(et)
        if "هدف" not in nm:
            continue
        # a goal DISALLOWED by VAR is still named "هدف ..." — it must not be
        # listed (it inflated counts vs the scoreboard in 3 games on 18-08)
        if "ملغ" in nm or "ألغي" in nm or "الغي" in nm:
            continue
        # a penalty SHOOT-OUT kick is a «هدف» event too (stageId 11, statusId
        # 11, gameTime past 120, hideFromLineup). 2026-10-24: El Merrikh 1-0
        # Horoya carried nine of them, the per-side count no longer matched
        # the scoreboard and the whole match was dropped - its one real
        # scorer with it. The shoot-out is the result's footnote, not goals.
        if _is_shootout(ev):
            continue
        cid = ev.get("competitorId")
        if cid is None:                     # some payloads carry num 1/2 instead
            cid = home_id if ev.get("num") == 1 else -1
        side = "h" if cid == home_id else "a"
        player = members.get(ev.get("playerId"))
        if not player and isinstance(ev.get("player"), dict):
            player = ev["player"].get("name")
        if not player:
            player = ev.get("playerName")
        if not player:
            continue
        # a STATUS where the name goes («الهدف الغي», 2026-12-06 طرابزون سبور
        # 90+1) is not a scorer - worker.js isStatusText, the same words
        if is_status_text(player) or is_status_text(ev.get("subTypeName")):
            continue
        minute = ""
        try:
            gt = int(float(ev.get("gameTime")))
            if gt > 0:
                add = ev.get("addedTime")
                minute = f"{gt}+{int(add)}" if add and int(add) > 0 else str(gt)
        except (TypeError, ValueError):
            pass
        # the goal's kind (2026-12-09, the owner: «هدف عكسي» / «ض.ج» by the
        # goal): 365scores names it INSIDE eventType - subTypeName «ركلة جزاء»
        # (subTypeId 3) or «هدف ذاتي» (2) - and every tag had come out empty
        # because only the event's own subTypeName was read
        tag = ""
        _st = et if isinstance(et, dict) else {}
        _sid = _st.get("subTypeId") if _st.get("id") == 1 else None
        sub = f'{nm} {ev.get("subTypeName") or ""} {_st.get("subTypeName") or ""}'
        if _sid == 2 or "عكس" in sub or "ذاتي" in sub:
            tag = "عكسية"
        elif _sid == 3 or "جزاء" in sub:
            tag = "ج"
        # the assister (2026-11-06, for the boot on the lineup pitch): 365scores
        # names him in extraPlayers when it knows one; an own goal has none
        assist = ""
        xp = ev.get("extraPlayers")
        if tag != "عكسية" and isinstance(xp, list) and xp:
            assist = members.get(xp[0]) or ""
        goals.append({"side": side, "player": player, "minute": minute, "tag": tag,
                      **({"assist": assist} if assist else {})})
    # sanity: per-side counts must match the scoreboard. A mismatch that own
    # goals explain means 365scores credited them to the scorer's own team —
    # flip those to the benefiting side. Still wrong after that -> drop the
    # match entirely rather than publish miscredited scorers.
    hs = int(home.get("score") or 0)
    as_ = int((game.get("awayCompetitor") or {}).get("score") or 0)
    # the scoreboard WITHOUT a shoot-out's kicks (2026-12-07): مالي × السنغال
    # arrived 7-8 with four real goals, and the match lost its scorers
    _p = pens_from_stages(game)
    if _p:
        hs, as_ = regular_score(hs, as_, _p["home_pens"], _p["away_pens"])
    def counts():
        return (sum(1 for g in goals if g["side"] == "h"),
                sum(1 for g in goals if g["side"] == "a"))
    if counts() != (hs, as_):
        for g in goals:
            if g["tag"] == "عكسية":
                g["side"] = "a" if g["side"] == "h" else "h"
        if counts() != (hs, as_):
            # name every counted event so the next mismatch diagnoses itself
            evs = "/".join(f'{g["side"]}:{g.get("tag") or "g"}@{g.get("minute")}'
                           for g in goals)
            return [], f"count-mismatch {counts()} vs {hs}-{as_} [{evs}]"
    return goals, "ok"

def _ev_minute(ev):
    try:
        gt = int(float(ev.get("gameTime")))
        if gt > 0:
            add = ev.get("addedTime")
            return f"{gt}+{int(add)}" if add and int(add) > 0 else str(gt)
    except (TypeError, ValueError):
        pass
    return ""

# The player card on the lineup pitch (2026-11-06): the stats 365scores leads
# with, by its stat type id. Only these are kept - the feed carries ~40 per
# player and match_details.json holds 45 days of matches.
PLAYER_STATS = (30, 27, 26, 76, 3, 4, 46, 19, 45, 54, 39, 41, 86, 55, 56, 23, 35)


def _player_stats(mm):
    """{type id (str): value} of PLAYER_STATS for one lineup member, or None."""
    out = {}
    for s in (mm.get("stats") or []):
        if isinstance(s, dict) and s.get("type") in PLAYER_STATS and s.get("value") not in (None, ""):
            out[str(s["type"])] = str(s["value"])
    return out or None


def _detail_rows(game, fallback_home_id):
    """game detail -> {cards, subs, lineups} for the /m/ match pages.
    Field shapes confirmed via fetch_debug sample_details (2026-08-25):
    events carry cards (eventType id 2 = صفراء, 3 = حمراء) and substitutions
    (ENGLISH eventType name "Substitution"); each competitor has .lineups =
    {formation, members:[{id, status: 1=Starting, position:{name: ar}}]},
    player names/jerseys resolved through the game.members lookup."""
    members, jersey, minfo = {}, {}, {}
    for m in (game.get("members") or []):
        members[m.get("id")] = (m.get("name") or "").strip() or None
        jersey[m.get("id")] = m.get("jerseyNumber")
        minfo[m.get("id")] = m
    home = game.get("homeCompetitor") or {}
    away = game.get("awayCompetitor") or {}
    home_id = home.get("id") or fallback_home_id

    def side_of(ev):
        cid = ev.get("competitorId")
        if cid is None:
            return "h" if ev.get("num") == 1 else "a"
        return "h" if cid == home_id else "a"

    cards, subs = [], []
    for ev in (game.get("events") or []):
        et = ev.get("eventType") or ev.get("type") or {}
        nm = (et.get("name") or "") if isinstance(et, dict) else str(et)
        eid = et.get("id") if isinstance(et, dict) else None
        low = nm.lower()
        player = members.get(ev.get("playerId"))
        if eid in (2, 3) or "بطاقة" in nm or "card" in low:
            if not player:
                continue
            red = (eid == 3 or "حمراء" in nm or "red" in low or "ثانية" in nm)
            cards.append({"side": side_of(ev), "player": player,
                          "minute": _ev_minute(ev),
                          "color": "r" if red else "y"})
        elif "تبديل" in nm or "substitution" in low:
            extra = ev.get("extraPlayers") or []
            other = members.get(extra[0]) if extra else None
            if not (player and other):
                continue
            subs.append({"side": side_of(ev), "in": player, "out": other,
                         "minute": _ev_minute(ev)})

    lineups = {}
    for side, comp in (("h", home), ("a", away)):
        lu = comp.get("lineups")
        # a PROBABLE eleven is not a line-up (2026-12-05: the feed shows its own
        # guess, isProbable, hours before the clubs announce - one was posted
        # as «التشكيل الرسمي» with a starter who began on the bench)
        if not isinstance(lu, dict) or lu.get("isProbable"):
            continue
        xi = []
        for mm in (lu.get("members") or []):
            if mm.get("status") != 1:          # 1 = Starting
                continue
            pid = mm.get("id") or mm.get("playerId") or mm.get("athleteId")
            name = members.get(pid)
            if not name:
                continue
            pos = mm.get("position") or {}
            yf = mm.get("yardFormation") or {}
            mi = minfo.get(pid) or {}
            p = {"name": name, "num": jersey.get(pid),
                 "pos": pos.get("name") if isinstance(pos, dict) else None,
                 # pitch-view fields: formation line + side, athlete photo
                 # id/version, match rating (365scores "ranking")
                 "ln": yf.get("line"), "sd": yf.get("fieldSide"),
                 "aid": mi.get("athleteId"), "iv": mi.get("imageVersion"),
                 "rt": mm.get("ranking")}
            if mm.get("isCaptain"):
                p["cap"] = 1
            st = _player_stats(mm)
            if st:
                p["st"] = st
            xi.append(p)
        # the bench (2026-12-07, the owner: «عايز يجبلى فى البوب اب اول حاجة
        # التشكيل والبدلاء»): the members the feed marks 2 = Substitute, in
        # its order. Management (4) and the missing are not on the bench.
        bench = []
        for mm in (lu.get("members") or []):
            if mm.get("status") != 2:
                continue
            pid = mm.get("id") or mm.get("playerId") or mm.get("athleteId")
            name = members.get(pid)
            if not name:
                continue
            pos = mm.get("position") or {}
            mi = minfo.get(pid) or {}
            bench.append({"name": name, "num": jersey.get(pid),
                          "pos": pos.get("name") if isinstance(pos, dict) else None,
                          "aid": mi.get("athleteId"), "iv": mi.get("imageVersion")})
        if len(xi) == 11:                      # anything else = broken feed
            f = lu.get("formation")
            lineups[side] = {"formation": (f if isinstance(f, str) else
                                           (f.get("name") if isinstance(f, dict)
                                            else None)),
                             "xi": xi}
            if bench:
                lineups[side]["bench"] = bench
    # substitution orientation guard: the entering player can never be in the
    # starting XI. If the parsed subs mostly violate that, the feed's
    # playerId/extraPlayers convention is the reverse of our guess - swap all.
    starter_names = {p["name"] for s in lineups.values() for p in s["xi"]}
    if subs and starter_names:
        wrong = sum(1 for s in subs
                    if s["in"] in starter_names and s["out"] not in starter_names)
        right = sum(1 for s in subs
                    if s["out"] in starter_names and s["in"] not in starter_names)
        if wrong > right:
            for s in subs:
                s["in"], s["out"] = s["out"], s["in"]
    return {"cards": cards, "subs": subs, "lineups": lineups, "venue": _venue_of(game)}


def _venue_of(game):
    """The ground THIS game is played on, as its own page in the feed names it
    (2026-12-03): {"n": name, "cc": "EG"} - `cc` only when the feed gives the
    country - or None. Never a club's usual stadium."""
    v = (game or {}).get("venue") or {}
    n = (v.get("name") or "").strip()
    if not n:
        return None
    cc = (v.get("countryCode") or "").strip().upper()
    return {"n": n, "cc": cc} if len(cc) == 2 else {"n": n}


MISSING_DAYS = 2        # the coming matches whose missing players are asked for
MISSING_CAP = 10        # game-page calls a run
MISSING_REFRESH_H = 6   # a stored list is asked again after this


def _missing_of(game):
    """The players the feed lists as out of THIS game (2026-12-03, item 65):
    {"h": [...], "a": [...]}, each {n, k, why, ret, sus, doubt} -
    k "inj" (why = the injury as the feed words it, ret = its expected
    return, raw), "sus" (sus = 1 red card / 2 yellow cards) or "out" (listed
    with no reason); doubt = the feed's «doubtful». Coaches and the players
    in the eleven or on the bench are not part of it."""
    names = {m.get("id"): " ".join(str(m.get("name") or "").split()) for m in (game or {}).get("members") or []}
    out = {}
    for key, side in (("h", "homeCompetitor"), ("a", "awayCompetitor")):
        rows = []
        for m in (((game or {}).get(side) or {}).get("lineups") or {}).get("members") or []:
            if m.get("status") not in (3, 5):
                continue
            n = names.get(m.get("id"))
            if not n:
                continue
            inj, sus = m.get("injury") or {}, m.get("suspension") or {}
            row = {"n": n, "doubt": bool(m.get("status") == 5 or m.get("isDoubtful"))}
            if sus:
                row.update(k="sus", sus=sus.get("id"))
            elif inj.get("categoryId") == 1:
                row.update(k="inj", why=(inj.get("reason") or "").strip(), ret=(inj.get("expectedReturn") or "").strip())
            else:
                row.update(k="out")
            rows.append(row)
        out[key] = rows
    return out


def fetch_upcoming_missing(prev, fetch=None, now=None):
    """The missing players of the matches of the next MISSING_DAYS days ->
    ([items], debug). Only a game the feed's list flags (hasMissingPlayers) is
    asked: MISSING_CAP game pages a run, the soonest match first, a match
    asked again after MISSING_REFRESH_H hours. Items: {match_id, home, away,
    date, at (ISO time of the read), missing: {h, a}}. Never raises."""
    fetch = fetch or _s365
    now = now or datetime.now(CAIRO)
    today = now.date()
    keep_from = (today - timedelta(days=3)).isoformat()
    old = {str(e.get("match_id")): e for e in prev or [] if (e.get("date") or "") >= keep_from}
    dbg = {"flagged": 0, "fetched": 0, "kept": 0, "fails": 0}
    q = f"appTypeId=5&competitions={S365_ALL_COMPS}&langId=27&timezoneName=Africa/Cairo"
    try:
        games = (fetch(f"games/current/?{q}&showOdds=false").get("games") or [])
    except Exception as e:
        dbg["error"] = repr(e)
        return list(old.values()), dbg
    cands = []
    for g in games:
        if g.get("statusGroup") != 2 or not g.get("hasMissingPlayers"):
            continue
        try:
            ko = datetime.fromisoformat(g.get("startTime") or "").astimezone(CAIRO)
        except Exception:
            continue
        if 0 <= (ko.date() - today).days <= MISSING_DAYS and ko > now:
            cands.append((ko, g))
    dbg["flagged"] = len(cands)
    cands.sort(key=lambda x: x[0])
    for ko, g in cands:
        gid = str(g.get("id"))
        h = (g.get("homeCompetitor") or {}).get("name")
        a = (g.get("awayCompetitor") or {}).get("name")
        if not h or not a:
            continue
        had = old.get(gid)
        if had and had.get("date") == ko.strftime("%Y-%m-%d"):
            try:
                if now - datetime.fromisoformat(had["at"]) < timedelta(hours=MISSING_REFRESH_H):
                    dbg["kept"] += 1
                    continue
            except Exception:
                pass
        if dbg["fetched"] + dbg["fails"] >= MISSING_CAP:
            continue
        try:
            time.sleep(0.6)
            ms = _missing_of((fetch(f"game/?appTypeId=5&langId=27&gameId={gid}") or {}).get("game"))
        except Exception:
            dbg["fails"] += 1
            continue
        dbg["fetched"] += 1
        old[gid] = {"match_id": g.get("id"), "home": h, "away": a, "date": ko.strftime("%Y-%m-%d"),
                    "at": now.isoformat(timespec="seconds"), "missing": ms}
    out = sorted(old.values(), key=lambda e: (e.get("date") or "", str(e.get("match_id"))))
    return out, dbg


VENUE_DAYS = 4          # the coming matches whose ground is asked for
VENUE_CAP = 12          # game-page calls a run, on top of the others
VENUE_REFRESH_D = 2     # a stored ground is asked again after this (grounds do move)


def fetch_upcoming_venues(prev, fetch=None, now=None):
    """The grounds of the matches of the next VENUE_DAYS days -> ([items], debug).

    The feed's LIST names a ground for some competitions only; the game's own
    page always does when the ground is known. So: the list's ground when it
    carries its country, else one game-page call - VENUE_CAP a run, the
    soonest match first, a match asked again after VENUE_REFRESH_D days.
    Items: {match_id, home, away, date, venue: {n, cc}, at}. Never raises."""
    fetch = fetch or _s365
    now = now or datetime.now(CAIRO)
    today = now.date()
    keep_from = (today - timedelta(days=DETAILS_KEEP_DAYS)).isoformat()
    old = {str(e.get("match_id")): e for e in prev or [] if (e.get("date") or "") >= keep_from}
    dbg = {"in_window": 0, "from_list": 0, "fetched": 0, "kept": 0, "fails": 0}
    q = f"appTypeId=5&competitions={S365_ALL_COMPS}&langId=27&timezoneName=Africa/Cairo"
    try:
        games = (fetch(f"games/current/?{q}&showOdds=false").get("games") or [])
    except Exception as e:
        dbg["error"] = repr(e)
        return list(old.values()), dbg
    cands = []
    for g in games:
        if g.get("statusGroup") != 2:
            continue
        try:
            ko = datetime.fromisoformat(g.get("startTime") or "").astimezone(CAIRO)
        except Exception:
            continue
        if not (0 <= (ko.date() - today).days <= VENUE_DAYS):
            continue
        cands.append((ko, g))
    dbg["in_window"] = len(cands)
    cands.sort(key=lambda x: x[0])
    stamp = now.strftime("%Y-%m-%d")
    for ko, g in cands:
        gid = str(g.get("id"))
        h = (g.get("homeCompetitor") or {}).get("name")
        a = (g.get("awayCompetitor") or {}).get("name")
        if not h or not a:
            continue
        row = {"match_id": g.get("id"), "home": h, "away": a, "date": ko.strftime("%Y-%m-%d"), "at": stamp}
        v = _venue_of(g)
        if v and v.get("cc"):
            dbg["from_list"] += 1
            old[gid] = dict(row, venue=v)
            continue
        had = old.get(gid)
        fresh = False
        if had and had.get("at"):
            try:
                fresh = (today - datetime.fromisoformat(had["at"]).date()).days < VENUE_REFRESH_D
            except Exception:
                fresh = False
        if had and fresh and had.get("date") == row["date"]:
            dbg["kept"] += 1
            continue
        if dbg["fetched"] + dbg["fails"] >= VENUE_CAP:
            continue
        try:
            time.sleep(0.6)
            v = _venue_of((fetch(f"game/?appTypeId=5&langId=27&gameId={gid}") or {}).get("game")) or v
        except Exception:
            dbg["fails"] += 1
            continue
        dbg["fetched"] += 1
        if v:
            old[gid] = dict(row, venue=v)
        elif had:
            old[gid] = dict(had, date=row["date"], at=stamp)
        else:
            # the feed names no ground yet: remembered, so it is not asked every run
            old[gid] = dict(row, venue=None)
    out = sorted(old.values(), key=lambda e: (e.get("date") or "", str(e.get("match_id"))))
    return out, dbg

# persistent per-match details (lineups/cards/subs) for the /m/ pages —
# goal_events.json is a rolling window, this file accumulates so a match
# page keeps its details after the match leaves the window
DETAILS_KEEP_DAYS = 45

def update_match_details(entries):
    cutoff = (datetime.now(CAIRO).date()
              - timedelta(days=DETAILS_KEEP_DAYS)).isoformat()
    merged = {}
    for e in read_items("match_details.json"):
        merged[f'{e.get("date")}|{e.get("home")}|{e.get("away")}'] = e
    for e in entries:
        merged[f'{e.get("date")}|{e.get("home")}|{e.get("away")}'] = e
    out = [e for e in merged.values() if (e.get("date") or "") >= cutoff]
    out.sort(key=lambda e: e.get("date") or "")
    write_items("match_details.json", out)
    return len(out)

def _frozen_match_ids():
    """Ids of matches the results archive has FROZEN (results_archive.py - it
    took over from Oracle's archive on 2026-09-24), so we never ask 365scores
    about them again. Missing file = empty set = fetch everything, which is
    what makes this an optimisation and not a dependency."""
    try:
        import results_archive
        return {mid for mid, r in results_archive.load().items() if r.get("frozen")}
    except Exception:                                       # noqa: BLE001
        return set()

# football-data competitions the live layer reads from 365scores. LIVE_JS,
# the scorer lines and the cards find a game by its Arabic NAME PAIR, so an
# AR_TEAM spelling one letter off 365scores leaves that club on «- - -» all
# match (2026-11-04: Shakhtar, Feyenoord, Slovan, Galatasaray, Porto, AEK,
# Slavia, Sporting - user screenshot of the Champions League night).
FD_S365 = {"Premier League": 7, "Primera Division": 11, "Serie A": 17,
           "Bundesliga": 25, "Ligue 1": 35, "UEFA Champions League": 572}


def _name_key(s):
    """The same normalisation as norm() in LIVE_JS (live_js.html)."""
    s = re.sub("[أإآ]", "ا", s or "").replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"[.'’\s]", "", s)


def check_name_alignment(matches):
    """[(competition, football-data name, our Arabic name)] for every club in
    the day window whose Arabic name 365scores does not use - a WARNING on the
    run, never a failure. One fixtures+results call per competition that has
    a match in the window."""
    from site_lib.names import ar_team
    want = {}
    for m in matches or []:
        comp = m.get("competition")
        if comp in FD_S365:
            for k in ("home", "away"):
                if m.get(k):
                    want.setdefault(comp, set()).add(m[k])
    bad = []
    for comp, teams in sorted(want.items()):
        q = (f"appTypeId=5&langId=27&timezoneName=Africa/Cairo"
             f"&competitions={FD_S365[comp]}&showOdds=false")
        names = set()
        for path in (f"games/fixtures/?{q}", f"games/results/?{q}"):
            time.sleep(1)
            for g in (_s365(path).get("games") or []):
                for side in ("homeCompetitor", "awayCompetitor"):
                    names.add(_name_key((g.get(side) or {}).get("name")))
        if not names:          # nothing to compare against - say nothing
            continue
        bad += [(comp, t, ar_team(t)) for t in sorted(teams)
                if _name_key(ar_team(t)) not in names]
    return bad


def fetch_goal_events():
    """[{home, away, date, goals:[{side,player,minute,tag}]}] + a debug dict."""
    today = datetime.now(CAIRO).date()
    cutoff = (today - timedelta(days=GOAL_DAYS_BACK)).isoformat()
    q = f"appTypeId=5&competitions={S365_ALL_COMPS}&langId=27&timezoneName=Africa/Cairo"
    cands = {}
    for path in (f"games/current/?{q}&showOdds=false",
                 f"games/results/?{q}&showOdds=false"):
        try:
            time.sleep(1)
            for g in (_s365(path).get("games") or []):
                if g.get("statusGroup") not in (3, 4):
                    continue
                # goalless games stay in: no scorer line, but the /m/ page
                # still wants their lineups/cards/subs (match-details feature)
                try:
                    dt = datetime.fromisoformat(g.get("startTime") or "").astimezone(CAIRO)
                    date = dt.strftime("%Y-%m-%d")
                except Exception:
                    date = (g.get("startTime") or "")[:10]
                if g.get("statusGroup") == 4 and (not date or date < cutoff):
                    continue
                cands[g.get("id")] = (g, date)
        except Exception as e:
            print(f"  ! goal-events {path.split('?')[0]} failed: {e}")
    # A match already FROZEN in the Oracle archive is never asked about again:
    # its result and scorers are saved in the user's own tables and a finished
    # match does not change. This is the "ميروحش لـ365scores يجيبها" half of the
    # design - and it also frees room under GOAL_DETAIL_CAP for the matches we
    # genuinely still need details for.
    frozen = _frozen_match_ids()
    if frozen:
        before = len(cands)
        cands = {k: v for k, v in cands.items() if str(k) not in frozen}
        print(f"goal events: {before - len(cands)} match(es) already frozen in "
              f"Oracle - not re-fetched")
    out, dbg = [], {"candidates": len(cands), "detail_fails": 0, "skipped": [],
                    "frozen_skipped": len(frozen)}
    # cap order was feed-arrival order — a curated club could fall outside
    # the cap while a minor game made it in. Newest first, favourites first.
    ordered = sorted(cands.items(), key=lambda kv: kv[1][1] or "", reverse=True)
    ordered.sort(key=lambda kv: 0 if any(
        t in (((kv[1][0].get("homeCompetitor") or {}).get("name") or "") + "|"
              + ((kv[1][0].get("awayCompetitor") or {}).get("name") or ""))
        for t in GOAL_PRIORITY) else 1)
    for gid, (g0, date) in ordered[:GOAL_DETAIL_CAP]:
        try:
            time.sleep(0.6)
            j = _s365(f"game/?appTypeId=5&langId=27&gameId={gid}")
        except Exception as e:
            dbg["detail_fails"] += 1
            continue
        game = j.get("game") or {}
        if "sample" not in dbg:             # one raw sample for diagnosis
            dbg["sample"] = {
                "game_keys": list(game)[:24],
                "event0": json.dumps((game.get("events") or [None])[0],
                                     ensure_ascii=False, default=str)[:700],
                "member0": json.dumps((game.get("members") or [None])[0],
                                      ensure_ascii=False, default=str)[:250]}
        # probe for the match-details feature (lineups/subs/cards): dump one
        # real card event, one substitution event and the lineups structure
        # so the extractor is written against confirmed field names
        if "sample_details" not in dbg:
            evs = game.get("events") or []
            def _evname(e):
                et = e.get("eventType") or e.get("type") or {}
                return (et.get("name") or "") if isinstance(et, dict) else str(et)
            card0 = next((e for e in evs if "بطاقة" in _evname(e)), None)
            sub0 = next((e for e in evs
                         if "تبديل" in _evname(e)
                         or "substitution" in _evname(e).lower()), None)
            hc = game.get("homeCompetitor") or {}
            lu = hc.get("lineups")
            if card0 or sub0 or lu:
                sd = {"event_names": sorted({_evname(e) for e in evs})[:12],
                      "card0": json.dumps(card0, ensure_ascii=False, default=str)[:400],
                      "sub0": json.dumps(sub0, ensure_ascii=False, default=str)[:400],
                      "hc_keys": [k for k in hc if k not in ("name", "score")][:20]}
                if isinstance(lu, dict):
                    sd["lineups_keys"] = list(lu)[:12]
                    mem = (lu.get("members") or [None])[0]
                    sd["lineup_member0"] = json.dumps(
                        mem, ensure_ascii=False, default=str)[:400]
                else:
                    sd["lineups_type"] = type(lu).__name__
                dbg["sample_details"] = sd
        fb_home = (g0.get("homeCompetitor") or {}).get("id")
        goals, health = _goal_rows(game, fb_home)
        if not goals and health != "ok":
            dbg["skipped"].append(f"{gid}:{health}")
        details = _detail_rows(game, fb_home)
        if not (goals or details["cards"] or details["subs"]
                or details["lineups"]):
            continue
        h = game.get("homeCompetitor") or g0.get("homeCompetitor") or {}
        a = game.get("awayCompetitor") or g0.get("awayCompetitor") or {}
        # match_id (the 365scores game id) is what makes the D1 warehouse able
        # to join these details to `matches` exactly, instead of guessing from
        # (home, away, date) - which is ambiguous when the source keeps a stale
        # fixture row for a match it has already played
        out.append({"match_id": gid,
                    "home": h.get("name"), "away": a.get("name"),
                    "date": date, "goals": goals, **details})
    dbg["skipped"] = dbg["skipped"][:6]
    return out, dbg

PREMATCH_WINDOW_MIN = 160   # start looking this many minutes before kick-off
PREMATCH_CAP = 14           # detail calls per run, on top of the goal-events ones

def fetch_prematch_lineups():
    """Confirmed starting XIs for matches about to kick off.

    365scores publishes a game's lineups roughly an hour before kick-off; the
    site rebuilds every ~15 min, so fetching scheduled games inside a ~2.5h
    window catches the XI within minutes of it being announced. Until now
    lineups were only ever stored AFTER the match (fetch_goal_events only looks
    at statusGroup 3/4), so the site could never say who was missing while it
    still mattered to the reader.

    Entries are shaped exactly like the post-match ones (so update_match_details
    merges them on the same key) but carry `pre: True` and empty goals/cards/
    subs. When the match finishes, that run's post-match entry overwrites this
    one — read_items() seeds the merge and fresh entries win.

    Returns ([entries], debug dict). Never raises: a failure here must not cost
    the run its goal events.
    """
    now = datetime.now(CAIRO)
    q = f"appTypeId=5&competitions={S365_ALL_COMPS}&langId=27&timezoneName=Africa/Cairo"
    cands, dbg = {}, {"in_window": 0, "fetched": 0, "with_xi": 0, "fails": 0}
    try:
        time.sleep(1)
        games = (_s365(f"games/current/?{q}&showOdds=false").get("games") or [])
    except Exception as e:
        dbg["error"] = repr(e)
        return [], dbg
    for g in games:
        if g.get("statusGroup") != 2:          # scheduled only
            continue
        try:
            ko = datetime.fromisoformat(g.get("startTime") or "").astimezone(CAIRO)
        except Exception:
            continue
        mins = (ko - now).total_seconds() / 60.0
        if not (0 <= mins <= PREMATCH_WINDOW_MIN):
            continue
        cands[g.get("id")] = (g, ko.strftime("%Y-%m-%d"), mins)
    dbg["in_window"] = len(cands)
    # closest to kick-off first (most likely to have the XI out), curated clubs ahead
    ordered = sorted(cands.items(), key=lambda kv: kv[1][2])
    ordered.sort(key=lambda kv: 0 if any(
        t in (((kv[1][0].get("homeCompetitor") or {}).get("name") or "") + "|"
              + ((kv[1][0].get("awayCompetitor") or {}).get("name") or ""))
        for t in GOAL_PRIORITY) else 1)
    out = []
    for gid, (g0, date, _mins) in ordered[:PREMATCH_CAP]:
        try:
            time.sleep(0.6)
            j = _s365(f"game/?appTypeId=5&langId=27&gameId={gid}")
        except Exception:
            dbg["fails"] += 1
            continue
        dbg["fetched"] += 1
        game = j.get("game") or {}
        details = _detail_rows(game, (g0.get("homeCompetitor") or {}).get("id"))
        lu = details.get("lineups") or {}
        # store ONLY when an XI is actually out - an empty pre-match entry would
        # add nothing and would sit in the file until the match is played
        if not ((lu.get("h") or {}).get("xi") or (lu.get("a") or {}).get("xi")):
            continue
        dbg["with_xi"] += 1
        h = game.get("homeCompetitor") or g0.get("homeCompetitor") or {}
        a = game.get("awayCompetitor") or g0.get("awayCompetitor") or {}
        out.append({"match_id": gid,
                    "home": h.get("name"), "away": a.get("name"), "date": date,
                    "goals": [], "pre": True, **details})
    return out, dbg

# ---------------------------------------------------------------- top scorers
# 365scores is the source: Arabic player names for EVERY league, including the
# Egyptian/Turkish/Saudi ones football-data's free tier doesn't carry.
# Endpoint (found by probing on the runner - the host is DNS-blocked on the
# office network): stats/?appTypeId=5&langId=27&competitions=<ids>
#   {"stats":{"athletesStats":[{"id":1,"name":"الأهداف","competitionId":552,
#      "rows":[{"entity":{"id":,"name":,"competitorId":,"imageVersion":},
#               "stats":[{"typeId":1,"value":"13"},{"typeId":10,...}]}]}]},
#    "competitors":[...]}   <- lookup array for the club names
# Category id 1 = goals; typeId 1 = the goal count; typeId 10 = penalties.
# NOTE the feed carries LAST season's list until a new season produces goals,
# so build_site sanity-checks the totals before rendering anything.
# top 10 of each chart under every league table (user, 2026-10-31: «اعلى 10
# هدافين واعلى 10 اسيستات»); 5 before
SCORERS_TOP = 10

# competition id -> the name matches/standings/fixtures already use, so
# build_site can key scorers by competition like every other section
S365_SCORER_COMPS = [
    (552, "Egyptian Premier League"), (78, "Turkish Super Lig"),
    (649, "Saudi Pro League"), (7, "Premier League"),
    (11, "Primera Division"), (17, "Serie A"), (25, "Bundesliga"),
    (35, "Ligue 1"), (572, "UEFA Champions League"),
    (624, "CAF Champions League"), (573, "UEFA Europa League"),
    (627, "CAF Confederation Cup"),
    (557, "Moroccan Botola Pro"), (560, "Algerian Ligue 1"),
    (554, "Tunisian Ligue 1"), (559, "Libyan Premier League"),
    (7685, "UEFA Conference League"),
    (553, "Egypt Cup"), (7808, "Egyptian League Cup"),
    (6994, "Egyptian Second Division"), (5582, "FIFA U-17 World Cup"),   # 2026-11-11
    (6822, "Iraq Stars League"),          # 2026-11-19; the Syrian chart is empty in the feed
    (623, "AFC Champions League Elite"), (5501, "Saudi King Cup"),   # 2026-12-28
]

# the response carries several athlete charts per competition; these are the
# two we render. cat_id is 365scores' category id (1 = goals, confirmed by the
# probe), names = the Arabic titles to fall back on when the id differs.
# ids are stable across leagues (verified on all 9 via fetch_debug):
#   1 الأهداف · 2 أهداف متوقعة · 3 صناعة · 4 صناعة أهداف متوقعة
#   5 أهداف + صناعة · 11/12 بطاقات · 13 شباك نظيفة …
# Titles are matched EXACTLY, never as a substring: "صناعة" appears inside
# "صناعة أهداف متوقعة" (expected assists) too, and a later match would win.
S365_CHARTS = [
    ("goals",   1, ("الأهداف",)),
    ("assists", 3, ("صناعة",)),
]

def _athlete_tables(j):
    """The chart list of a stats response, in either shape. Since late October
    2026 most leagues answer {"athletesStats": {"tables": [...], "filters":
    ...}} instead of the bare list (Ligue 1 still sends the list); iterating
    the dict crashed on its keys and left only Ligue 1 with scorers. The
    combined multi-league call now also answers for the FIRST id only, so the
    per-league fallback in fetch_player_charts carries the rest."""
    ath = (j.get("stats") or {}).get("athletesStats") or []
    if isinstance(ath, dict):
        ath = ath.get("tables") or []
    return [c for c in ath if isinstance(c, dict)]

def s365_chart_names(j):
    """The available charts as "id:title" - reported in data/fetch_debug.json so
    a renamed or missing chart is visible instead of failing silently. The list
    is identical for every league, so one competition's copy is enough."""
    tables = _athlete_tables(j)
    for cat in tables:
        cid = cat.get("competitionId")
        return {cid: [f'{c.get("id")}:{c.get("name")}'
                      for c in tables if c.get("competitionId") == cid]}
    return {}

def _s365_stat_rows(j, want, cat_id=1, cat_names=("الأهداف",)):
    """Parse one athlete chart -> {competition_id: [row, ...]}."""
    clubs = {c.get("id"): c for c in (j.get("competitors") or [])}
    out = {}
    for cat in _athlete_tables(j):
        cid = cat.get("competitionId")
        if cid not in want:
            continue
        nm = (cat.get("name") or "").strip()
        if not ((cat_id is not None and cat.get("id") == cat_id)
                or nm in cat_names):
            continue                      # not the chart we want
        rows = []
        for r in (cat.get("rows") or []):
            e = r.get("entity") or {}
            val = next((st.get("value") for st in (r.get("stats") or [])
                        if st.get("typeId") == 1), None)
            if val is None and r.get("stats"):
                val = (r["stats"][0] or {}).get("value")
            try:
                goals = int(float(val))
            except (TypeError, ValueError):
                continue
            if goals <= 0 or not e.get("name"):
                continue
            club = clubs.get(e.get("competitorId")) or {}
            rows.append({"name": e["name"], "team": club.get("name") or "",
                         "crest": _s365_badge(club) if club.get("id") else "",
                         "photo": _s365_face(e), "value": goals, "goals": goals,
                         "played": 0})    # the feed carries no matches-played
            if len(rows) >= SCORERS_TOP:
                break
        if rows:
            out[cid] = rows
    return out

def fetch_player_charts():
    """Top scorers + top assisters per league, from ONE response per request.
    Returns ({chart_key: [{competition, scorers|assists}]}, chart_names)."""
    want = {lid: name for lid, name in S365_SCORER_COMPS}
    charts = {key: {} for key, _, _ in S365_CHARTS}
    names = {}

    def harvest(j, subset):
        names.update(s365_chart_names(j))
        for key, cid, titles in S365_CHARTS:
            charts[key].update(_s365_stat_rows(j, subset, cid, titles))

    try:
        ids = ",".join(str(i) for i in want)
        harvest(_s365(f"stats/?appTypeId=5&langId=27&competitions={ids}"), want)
    except Exception as e:
        print(f"  ! player charts combined call failed ({e}) - per league")
    # goals decides coverage: a league missing from it got no usable response
    missing = [i for i in want if i not in charts["goals"]]
    if missing and len(missing) < len(want):
        print(f"  · player charts: combined call covered "
              f"{len(want) - len(missing)}/{len(want)} leagues")
    for lid in missing:
        try:
            harvest(_s365(f"stats/?appTypeId=5&langId=27&competitions={lid}"),
                    {lid: want[lid]})
        except Exception as e:
            print(f"  ! player charts {want[lid]} failed: {e}")
    field = {"goals": "scorers", "assists": "assists"}
    out = {key: [{"competition": want[lid], field[key]: rows}
                 for lid, rows in got.items() if rows]
           for key, got in charts.items()}
    return out, names

TRANSFER_CLUBS = "131,132,105,110,104,106,108,8200,8201,950"

def _s365_face(a):
    return ("https://imagecache.365scores.com/image/upload/"
            "f_png,w_64,h_64,c_limit,q_auto:eco,dpr_2,d_Athletes:default.png/"
            f"v{a.get('imageVersion', 1)}/Athletes/{a.get('id')}")

def fetch_transfers():
    d = _s365(f"transfers/?langId=27&appTypeId=5&competitors={TRANSFER_CLUBS}")
    comps = {c["id"]: c for c in d.get("competitors") or []}
    aths = {a["id"]: a for a in d.get("athletes") or []}
    out = []
    for t in d.get("transfers") or []:
        if t.get("statusName") != "انتقالات تمت":   # confirmed only - no rumors
            continue
        if t.get("type") == 8:                      # contract extension, not a move
            continue
        a = aths.get(t.get("athleteId"))
        o = comps.get(t.get("origin")) or {}
        g = comps.get(t.get("target")) or {}
        if not a or not o.get("id") or not g.get("id"):
            continue
        if g.get("name") == "بدون نادي":
            continue    # released into the void - not a signing
        # (origin "بدون نادي" is KEPT: a free-agent ARRIVAL is a real deal -
        #  e.g. Salah -> Trabzonspor after terminating his Liverpool contract)
        out.append({
            "player": a.get("name"),
            "img": _s365_face(a),
            "from": o.get("name"),
            "from_crest": _s365_badge(o),
            "to": g.get("name"),
            "to_crest": _s365_badge(g),
            "price": "" if (t.get("price") or "").strip() in ("", "-")
                     else t["price"].strip(),
            # free-agent signing INTO one of our curated clubs = notable even
            # with no fee (ranked like a mid-size transfer below)
            "free_in": (t.get("price") or "").strip() == "انتقال حر"
                       and str(g.get("id")) in TRANSFER_CLUBS.split(","),
            "time": (t.get("time") or "")[:10],
        })
    def _fee(t):
        m = re.match(r"€([\d.]+)([MK])", t.get("price") or "")
        if m:
            return float(m.group(1)) * (1_000_000 if m.group(2) == "M" else 1_000)
        return 10_000_000.0 if t.get("free_in") else 0.0

    # "أبرز" = hybrid: the last 14 days' deals sorted by fee (big money on
    # top) so the list stays both fresh and notable; when the window is
    # quiet (<4 deals) fall back to plain newest-first so it never empties.
    out.sort(key=lambda x: x["time"] or "", reverse=True)
    cutoff = (datetime.now(CAIRO) - timedelta(days=14)).strftime("%Y-%m-%d")
    recent = [t for t in out if (t["time"] or "") >= cutoff]
    if len(recent) >= 4:
        recent.sort(key=lambda x: (_fee(x), x["time"] or ""), reverse=True)
        return recent[:12]
    return out[:12]

# ------------------------------------------------------------ fetch cadence
# The lighter fetch (2026-09-13, user). Matches, live details, goal events and
# lineups are fetched EVERY run - they are what changes minute to minute. The
# standings tables and the player charts (scorers / assists) move only when a
# match ends, so outside a match window they are refreshed once an hour: the
# last committed files stay in place (the same keep-last path a failed fetch
# takes). A window is "active" when any match in the fetched list is LIVE or
# finished within the last SLOW_ACTIVE_H hours (kickoff + 2 h ~ full time).
SLOW_EVERY_MIN = 60      # standings + charts at least this often
SLOW_ACTIVE_H = 4        # kickoff within this many hours = a match may just have ended


def _kickoff_dt(m):
    try:
        return datetime.fromisoformat(f"{m['kickoff']}T{m.get('koff_time') or '00:00'}:00").replace(tzinfo=CAIRO)
    except (KeyError, TypeError, ValueError):
        return None


def match_window_active(matches, now=None):
    """True when a match is live, or kicked off within SLOW_ACTIVE_H hours (so a
    result - and with it a table or a scorer tally - may have just changed)."""
    now = now or datetime.now(CAIRO)
    for m in matches or []:
        st = (m.get("status") or "").upper()
        if st == "LIVE":
            return True
        ko = _kickoff_dt(m)
        if ko is not None and st == "FINISHED" and timedelta(0) <= now - ko <= timedelta(hours=SLOW_ACTIVE_H):
            return True
    return False


def slow_fetch_due(matches, prev_debug, now=None):
    """Fetch standings + charts this run? Yes when the window is active, when we
    never fetched them (or the record is unreadable), when the last fetch is
    older than SLOW_EVERY_MIN, or when the match list itself failed (then we
    know nothing and fetch everything, as before)."""
    now = now or datetime.now(timezone.utc)
    if matches is None or match_window_active(matches):
        return True, "active window"
    last = (prev_debug or {}).get("slow_fetched_at")
    try:
        last_dt = datetime.fromisoformat(last)
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return True, "no previous slow fetch"
    age = (now - last_dt).total_seconds() / 60
    if age >= SLOW_EVERY_MIN:
        return True, f"last slow fetch {age:.0f} min ago"
    return False, f"quiet window, last slow fetch {age:.0f} min ago"


if __name__ == "__main__":
    # WHERE THE TIME GOES (2026-11-27): this step takes about five of a
    # publish run's eight minutes and nothing recorded which part. Each phase
    # below stamps its seconds into fetch_debug.json ("timing"), which the
    # data bundle carries - readable without the job's log.
    _T = [time.time()]
    _TIMING = {}

    def _phase(name):
        now = time.time()
        _TIMING[name] = round(now - _T[0], 1)
        _T[0] = now

    os.makedirs(DATA, exist_ok=True)
    # the previous run's record: it carries when standings/charts were last
    # fetched, which decides the lighter fetch below
    try:
        with open(os.path.join(DATA, "fetch_debug.json"), encoding="utf-8") as _f:
            _PREV_DBG = json.load(_f)
    except Exception:                                   # noqa: BLE001
        _PREV_DBG = {}
    # a transient upstream failure must NOT kill the whole deploy -
    # keep the last committed data file and continue.
    # _DBG lands in data/fetch_debug.json and is committed back by the Action,
    # so runner-side failures are visible without access to the job logs.
    _DBG = {}
    # Headlines fetch OFF (2026-08-30, user decision — display is already off
    # via SHOW_HEADLINES in build_site.py; this saves the RSS + link-decode +
    # og:image external requests every run). Flip to True to resume; the last
    # committed headlines.json stays in the repo untouched meanwhile.
    FETCH_HEADLINES = False
    if FETCH_HEADLINES:
        try:
            news = fetch_news()
            _DBG["news"] = f"ok ({len(news)})"
        except Exception as e:
            print(f"  ! news fetch failed ({e}) - keeping existing headlines.json")
            _DBG["news"] = f"FAIL: {e!r}"
            news = None
        if news:
            write_items("headlines.json", news)
            print(f"headlines: {len(news)}")
    else:
        _DBG["news"] = "skipped (FETCH_HEADLINES off)"
    try:
        matches = fetch_matches()
        _DBG["matches"] = f"ok ({len(matches)})"
    except Exception as e:
        print(f"  ! matches fetch failed ({e}) - keeping existing matches.json")
        _DBG["matches"] = f"FAIL: {e!r}"
        matches = None
    _phase("matches_football_data")
    s365_standings = []
    if matches is not None and EGY_ENABLED:
        for _lid, _lname in S365_LEAGUES:
            try:
                _st = fetch_s365_league(matches, _lid, _lname)
                _DBG[_lname] = (f"ok (table {len(_st['table'])} teams)" if _st and _st.get("table")
                                else f"ok ({len(_st['groups'])} groups)" if _st and _st.get("groups")
                                else "ok (no table)")
                if _st:
                    s365_standings.append(_st)
            except Exception as e:
                print(f"  ! {_lname} fetch failed ({e})")
                _DBG[_lname] = f"FAIL: {e!r}"
        _phase("s365_leagues")
        try:
            reconcile_with_live(matches, _DBG)
        except Exception as e:
            print(f"  ! reconcile failed ({e}) - keeping football-data scores")
            _DBG["reconcile"] = f"FAIL: {e!r}"
        matches.sort(key=lambda x: (x["kickoff"], x["koff_time"] or ""))
        # no row cap: the [today-5 .. today+UPCOMING_DAYS] horizon inside the
        # fetchers bounds the size (an old [:90] here kept cutting the future
        # end off the day view even after the fetch-side cap was removed)
        write_items("matches.json", matches)
        print(f"matches: {len(matches)}")
        try:
            _bad = check_name_alignment(matches)
            _DBG["name_alignment"] = ("ok" if not _bad else "WARN: " + "; ".join(
                f"{c}: {t} -> {a}" for c, t, a in _bad))
            for c, t, a in _bad:
                print(f"::warning::live layer cannot find {t} ({c}): AR_TEAM says "
                      f"«{a}», 365scores spells it differently - fix site_lib/clubs.py")
        except Exception as e:
            print(f"  ! name alignment check failed ({e})")
            _DBG["name_alignment"] = f"skipped: {e!r}"
        try:
            n_arch = update_matches_archive(matches)
            _DBG["matches_archive"] = f"ok ({n_arch})"
            print(f"matches archive: {n_arch}")
        except Exception as e:
            print(f"  ! matches archive failed ({e}) - keeping existing file")
            _DBG["matches_archive"] = f"FAIL: {e!r}"
    _DBG["fixtures_merge"] = _FIX_MERGE_NOTE or "none (every league complete)"
    _DBG["matches_merge"] = _WIN_MERGE_NOTE or "none (every league complete)"
    if _FIXTURES is not None:
        write_items("fixtures.json", _FIXTURES)
        print(f"fixtures: {len(_FIXTURES)} leagues, "
              f"{sum(len(l['rounds']) for l in _FIXTURES)} rounds")
    try:
        reels_auto = fetch_reels_auto()
    except Exception as e:
        print(f"  ! reels fetch failed ({e}) - keeping existing reels_auto.json")
        reels_auto = None
    if reels_auto is not None:
        write_items("reels_auto.json", reels_auto)
        print(f"reels (auto): {len(reels_auto)}")
    _phase("reconcile_archive_merge")
    _FD_STARTED.update({k: v for k, v in (_PREV_DBG.get("fd_main_stage_started") or {}).items()
                        if isinstance(k, str) and isinstance(v, str)})
    _slow, _why = slow_fetch_due(matches, _PREV_DBG)
    _DBG["slow_fetch"] = ("full - " if _slow else "skipped - ") + _why
    _DBG["slow_fetched_at"] = (datetime.now(timezone.utc).isoformat(timespec="seconds") if _slow
                               else _PREV_DBG.get("slow_fetched_at"))
    print(f"standings + charts: {_DBG['slow_fetch']}")
    standings = None
    if _slow:
        try:
            standings = fetch_standings()
            _DBG["standings"] = f"ok ({len(standings)})"
        except Exception as e:
            print(f"  ! standings fetch failed ({e}) - keeping existing standings.json")
            _DBG["standings"] = f"FAIL: {e!r}"
            standings = None
    else:
        _DBG["standings"] = "skipped (quiet window) - keeping existing standings.json"
    if standings is not None:   # empty list is valid -> clears last-season tables
        standings.extend(s365_standings)
        keep_pre(standings, read_items("standings.json"))
        write_items("standings.json", standings)
        print(f"standings: {len(standings)} leagues")
    # transfers feature removed 2026-09-01 (user decision — the home widget
    # is gone, FotMob-style news blocks took its place). fetch_transfers()
    # stays defined below for an easy return; nothing writes transfers.json.
    _DBG["fd_main_stage_started"] = dict(_FD_STARTED)
    _phase("standings")
    if _slow:
        try:
            charts, chart_names = fetch_player_charts()
            for key, field, fname in (("goals", "scorers", "scorers.json"),
                                      ("assists", "assists", "assists.json")):
                rows = charts[key]
                _DBG[key] = "ok (" + ", ".join(
                    f"{r['competition']}:{len(r[field])}" for r in rows) + ")"
                if rows:
                    write_items(fname, rows)
                    print(f"{key}: {len(rows)} leagues")
            _DBG["s365_charts"] = chart_names
        except Exception as e:
            print(f"  ! player charts failed ({e}) - keeping existing files")
            _DBG["goals"] = _DBG["assists"] = f"FAIL: {e!r}"
    else:
        _DBG["goals"] = _DBG["assists"] = "skipped (quiet window) - keeping existing files"
    _phase("scorer_charts")
    try:
        goal_events, ge_dbg = fetch_goal_events()
        _DBG["goal_events"] = f"ok ({len(goal_events)} games)"
        _DBG["goal_events_dbg"] = ge_dbg
        write_items("goal_events.json", goal_events)
        print(f"goal events: {len(goal_events)} games")
        try:
            # pre-match XIs (published ~1h before kick-off) ride the same store,
            # so /m/ pages can name the absentees while it still matters
            pre, pre_dbg = fetch_prematch_lineups()
            _DBG["prematch_lineups"] = f"ok ({len(pre)} with XI)"
            _DBG["prematch_dbg"] = pre_dbg
            print(f"pre-match lineups: {len(pre)} games")
        except Exception as e:
            pre = []
            print(f"  ! pre-match lineups failed ({e})")
            _DBG["prematch_lineups"] = f"FAIL: {e!r}"
        try:
            # the coming matches' grounds (2026-12-03): the «الملعب» line and
            # the SportsEvent markup of a match page
            ven, ven_dbg = fetch_upcoming_venues(read_items("venues.json"))
            write_items("venues.json", ven)
            _DBG["venues"] = f"ok ({len(ven)})"
            _DBG["venues_dbg"] = ven_dbg
            print(f"venues: {len(ven)} matches")
        except Exception as e:
            print(f"  ! venues failed ({e}) - keeping existing file")
            _DBG["venues"] = f"FAIL: {e!r}"
        try:
            # the coming matches' missing players (2026-12-03, item 65)
            mis, mis_dbg = fetch_upcoming_missing(read_items("missing.json"))
            write_items("missing.json", mis)
            _DBG["missing"] = f"ok ({len(mis)})"
            _DBG["missing_dbg"] = mis_dbg
            print(f"missing players: {len(mis)} matches")
        except Exception as e:
            print(f"  ! missing players failed ({e}) - keeping existing file")
            _DBG["missing"] = f"FAIL: {e!r}"
        try:
            n_det = update_match_details(goal_events + pre)
            _DBG["match_details"] = f"ok ({n_det})"
            print(f"match details: {n_det} games")
        except Exception as e:
            print(f"  ! match details failed ({e}) - keeping existing file")
            _DBG["match_details"] = f"FAIL: {e!r}"
    except Exception as e:
        print(f"  ! goal events failed ({e}) - keeping existing goal_events.json")
        _DBG["goal_events"] = f"FAIL: {e!r}"
    _phase("goal_events_lineups_details")
    try:
        # per-match team stats, xG first (match_stats.py, 2026-10-07): one
        # bounded batch per run, newest first, so the season backfill spreads
        # over a few runs; a failure keeps the existing file
        import match_stats as _MS
        from site_lib.names import ar_team as _ar
        _DBG["match_stats"] = _MS.collect(_MS.finished_pool(), _s365, _ar)
        print(f"match stats: {_DBG['match_stats']}")
    except Exception as e:
        print(f"  ! match stats failed ({e}) - keeping existing file")
        _DBG["match_stats"] = f"FAIL: {e!r}"
    _phase("match_stats")
    try:
        # «أهداف المباريات» (2026-11-02): highlight links from beIN SPORTS /
        # ON Sport's YouTube channels, tied to our finished matches
        import highlights as _HL
        _DBG["highlights"] = _HL.run()
    except Exception as e:
        print(f"  ! highlights failed ({e}) - keeping existing file")
        _DBG["highlights"] = f"FAIL: {e!r}"
    _phase("highlights")
    _TIMING["total"] = round(sum(_TIMING.values()), 1)
    _DBG["timing"] = _TIMING
    print("fetch timing (s): " + ", ".join(f"{k} {v}" for k, v in _TIMING.items()))
    _DBG["utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(os.path.join(DATA, "fetch_debug.json"), "w", encoding="utf-8") as f:
        json.dump(_DBG, f, ensure_ascii=False, indent=1)
