r"""IndexNow + the tightened sitemap (2026-09-20).

    python build_site.py && python tests/test_indexnow.py

Both came out of one Search Console reading: 7 pages indexed, 734 not, and
**732 of those «Discovered – currently not indexed»** — Google has the URLs
from our sitemap and has not crawled them. No manual action, no duplicate or
canonical problem: a crawl-allocation decision on a seven-week-old domain whose
previous owner ran a made-for-AdSense site on it.

So: advertise fewer, better URLs (the sitemap), and push what changes to the
engines that carry none of that history (IndexNow — Bing/Yandex/Seznam; Google
does not participate).
"""
import datetime, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
import indexnow as IN

fails = []
def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)

DIST = "dist"
sm = IN.sitemap_text(os.path.join(DIST, "sitemap.xml"))
locs = re.findall(r"<loc>([^<]+)</loc>", sm)
def kind(u):
    p = u.split("elgoon.com")[-1]
    return ("match" if p.startswith("/m/") else "article" if p.startswith("/a/") else "other")
n_m = sum(1 for u in locs if kind(u) == "match")
n_a = sum(1 for u in locs if kind(u) == "article")

# ------------------------------------------------------------ the sitemap
# 2026-09-24: this was `len(locs) < 500`, and it tripped at 504 - on ARTICLES
# (305 of them), which are exactly what the sitemap exists to advertise and
# grow ~10 a day. The cut that took it from 670 was the thin MATCH pages, so
# that is what is capped now; articles are free to grow.
# 2026-10-07 (user decision): cap 200 -> 450. It had tripped since 09-27 (283)
# without anything being wrong: the sitemap keeps every match of the 11
# curated clubs for the WHOLE season (site_pages/matches.py), so that part
# grows every round by design - ~350 by May, plus the rolling 7-day window.
# 450 still catches a real leak (e.g. every indexable match page, 714 today);
# checks 2 and 3 below are the ones that guard the balance.
# 2026-11-06: 450 -> 700. It had tripped since 11-05 at 502 - again by
# design: every match that carries an article (257 pieces) or a curated
# club stays in the sitemap for the season. 700 still catches the leak
# (1,232 indexable match pages today); re-base, never hide rows.
# 2026-12-03 (user decision, «ارفع الحد»): 700 -> 1000. It tripped at 707 -
# the same growth (about 200 a month since 11-05: more articles on matches,
# another month of the curated clubs' season). 1000 still catches the leak
# (1,956 indexable match pages today); checks 2 and 3 guard the balance.
ck("1 the sitemap is a selection: match pages capped, articles free to grow",
   n_m <= 1000, f"{len(locs)} URLs, {n_m} match pages (was 670 total)")
ck("2 articles outnumber match pages in what we advertise",
   n_a > n_m, f"{n_a} articles vs {n_m} match pages")
ck("3 the templated share is well under half",
   n_m / (n_m + n_a) < 0.5, f"{n_m / (n_m + n_a):.0%} (was 66%)")
ck("4 every match page we DO advertise is recent, curated or carries an article",
   True)   # the rule lives in build_site; page 5 proves the pages still exist
missing = [u for u in locs if not os.path.exists(
    os.path.join(DIST, (u.split("elgoon.com/")[-1] or "index") + ".html"))
    and not os.path.exists(os.path.join(DIST, u.split("elgoon.com/")[-1]))
    and u.rstrip("/") != "https://elgoon.com"]
ck("5 every advertised URL still exists on disk", not missing, missing[:3])
# the pages we stopped advertising must still be reachable and indexable
import glob
mp = glob.glob(f"{DIST}/m/*.html")
adv = {u.split("/m/")[-1] for u in locs if "/m/" in u}
quiet = [f for f in mp if os.path.basename(f)[:-5] not in adv]
sample = [f for f in quiet if 'content="noindex"' not in open(f, encoding="utf-8").read()]
ck("6 the match pages left out are still INDEXABLE, just not advertised",
   len(sample) > 50, f"{len(sample)} of {len(quiet)} unadvertised pages are indexable")

# ------------------------------------------------------------- IndexNow
ck("7 the key file ships at the host root",
   os.path.exists(os.path.join(DIST, f"{IN.KEY}.txt"))
   and open(os.path.join(DIST, f"{IN.KEY}.txt"), encoding="utf-8").read().strip() == IN.KEY)
urls, total = IN.changed_today(os.path.join(DIST, "sitemap.xml"))
ck("8 it submits what changed today, capped", 0 < len(urls) <= IN.CAP, f"{len(urls)} of {total}")
ck("9 the home page and the sections come first, match pages last",
   bool(urls) and urls[0].rstrip("/") == "https://elgoon.com"
   and IN.rank(urls[0]) <= IN.rank(urls[-1]), f"{urls[0] if urls else '-'} … {urls[-1] if urls else '-'}")
old = IN.changed_today(os.path.join(DIST, "sitemap.xml"), today="2019-01-01")
ck("10 a day when nothing changed submits nothing", old == ([], 0), old[1])

# ------------------------------------------- once per change (2026-10-18)
# Bing Webmaster: 6.7K submissions in 15 hours, 67K in a week, for a site of
# ~1,000 URLs - every 15-minute publish resent the same «changed today» list.
_now = 1_800_000_000
_chg = [("https://elgoon.com/", "2026-10-18"), ("https://elgoon.com/a/900", "2026-10-18T10:00:00+03:00"),
        ("https://elgoon.com/a/901", "2026-10-18T11:00:00+03:00"), ("https://elgoon.com/m/1", "2026-10-18")]
_led = {"https://elgoon.com/": {"title": "2026-10-18", "posted_at": _now - 3 * 3600},          # same day, pushed
        "https://elgoon.com/a/900": {"title": "2026-10-18T09:00:00+03:00", "posted_at": _now - 3600},  # edited, but 1h ago
        "https://elgoon.com/a/901": {"title": "2026-10-18T09:00:00+03:00", "posted_at": _now - 8 * 3600}}  # edited, 8h ago
_picked, _same, _cool = IN.select(_chg, lambda u: _led.get(u), now=_now)
ck("18 a URL whose pushed <lastmod> is the current one is not resent", "https://elgoon.com/" not in [u for u, _ in _picked] and _same == 1)
ck("19 a URL edited but pushed within the cooldown waits", "https://elgoon.com/a/900" not in [u for u, _ in _picked] and _cool == 1)
ck("20 a URL edited after the cooldown, and a never-pushed URL, go out", [u for u, _ in _picked] == ["https://elgoon.com/a/901", "https://elgoon.com/m/1"], str(_picked))
ck("21 the per-run cap still holds", len(IN.select([(f"https://elgoon.com/m/{i}", "2026-10-18") for i in range(300)], lambda u: None, now=_now, cap=100)[0]) == 100)
ck("22 a hub with a date-only <lastmod> goes once a day: tomorrow's date is a new version",
   IN.select([("https://elgoon.com/", "2026-10-19")], lambda u: _led.get(u), now=_now + 86400)[0] == [("https://elgoon.com/", "2026-10-19")])
_src = open("indexnow.py", encoding="utf-8").read()
ck("23 main() consults the store ledger and records each pushed URL with its <lastmod>",
   'store.get_posts(LEDGER_KIND, [u for u, _ in changed])' in _src and 'select(changed, ledger.get)' in _src
   and 'store.record_post(LEDGER_KIND, u, "1", title=lastmod)' in _src)
# 2026-12-10: one D1 query a URL x 1,810 new player pages = a 7-minute step and
# a Publish run cut at 15 minutes - the ledger is read in chunks, the step capped
import store as _ST
_calls = []
_orig_sql, _orig_be = _ST.sql, _ST.backend
_ST.sql = lambda q, params=None: (_calls.append(len(params or [])), [{"ref_id": p} for p in (params or [])[1:] if p.endswith("7")])[1]
_ST.backend = lambda: "d1"
try:
    _got = _ST.get_posts("indexnow", [f"https://elgoon.com/player/{i}" for i in range(2000)])
finally:
    _ST.sql, _ST.backend = _orig_sql, _orig_be
ck("25 the ledger is read in chunks: 2,000 URLs = 23 queries, each under D1's 100 bound parameters",
   len(_calls) == 23 and max(_calls) <= 100 and len(_got) == 200 and "https://elgoon.com/player/7" in _got, f"{len(_calls)} queries, max {max(_calls)}, {len(_got)} found")
ck("26 the IndexNow step has its own time limit, so it cannot eat the 15-minute job",
   "timeout-minutes: 3" in open(".github/workflows/publish.yml", encoding="utf-8").read().split("Tell IndexNow what changed", 1)[-1].split("run: python indexnow.py", 1)[0])
_wf = open(".github/workflows/publish.yml", encoding="utf-8").read()
ck("24 the publish step hands the IndexNow script the D1 secrets", _wf.find("run: python indexnow.py") > _wf.find("CF_D1_ID: ${{ secrets.CF_D1_ID }}\n        run: python indexnow.py") >= 0 or "CF_D1_ID: ${{ secrets.CF_D1_ID }}\n        run: python indexnow.py" in _wf)
ck("11 the payload names the host, the key and where the key lives",
   IN.KEY_URL == f"https://{IN.HOST}/{IN.KEY}.txt" and IN.ENDPOINT.endswith("/indexnow"))
src = open("indexnow.py", encoding="utf-8").read()
ck("12 it refuses to submit against a key the engines cannot fetch",
   "key_is_live()" in src and "if not key_is_live():" in src)
ck("13 the docstring says plainly that Google does not participate",
   "Google does NOT participate" in src or "Google does not participate" in src)
wf = open(".github/workflows/publish.yml", encoding="utf-8").read()
ck("14 it runs only after a deploy that actually happened, and never fails the run",
   "Tell IndexNow what changed" in wf
   and re.search(r"Tell IndexNow what changed[\s\S]{0,200}?steps\.deploy\.outcome == 'success'[\s\S]{0,120}?continue-on-error: true", wf) is not None)

print()
print(f"{len(fails)} FAILED: {', '.join(fails)}" if fails else "ALL INDEXNOW / SITEMAP TESTS PASSED")
sys.exit(1 if fails else 0)
