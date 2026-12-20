# -*- coding: utf-8 -*-
"""Publish or rewrite an article. THE way an article enters the site.

D1 is the writer as of 2026-09-10; data/articles.json is the export. Hand-
editing that file is no longer how an article is published, because doing so
re-opens two races we have already been bitten by:

  * "new article_id = max(existing) + 1", computed in Python from a file, gives
    two runs publishing in the same minute the SAME id;
  * two runs each rewriting the whole file means whoever pushes second wins and
    the other article is gone (this is exactly how the duplicate/lost Facebook
    posts happened, one layer down).

Here the id is allocated inside the INSERT and a unique index refuses a second
preview/report for the same match. Then the file is regenerated from D1, so the
commit still carries it and the build keeps its offline fallback.

Usage
    python article_put.py --new draft.json
    python article_put.py --update 54 draft.json     # the upgrade path
    python article_put.py --export                   # rewrite the json from D1
    python article_put.py --check draft.json         # validate, write nothing
    python article_put.py --retry-pending            # publish a rescued draft
    python article_put.py --new --data-brief brief.json draft.json
                                                     # a data article (round_brief.py)
    python article_put.py --new --match-brief brief.json draft.json
                                                     # a match preview (match_brief.py) - required

draft.json is one article object with the same field names the json uses:
title, summary, body, author, pub_date, pub_ts, image_url, image_credit,
sources, faq, fb_post, and match_id + kind on a match piece.
"""
import glob
import hashlib
import json
import os
import sys
import urllib.parse
import datetime

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_site as b     # noqa: E402  - words/thin and the club matcher
import store               # noqa: E402

# A draft that passed every check and then lost to the database.
#
# D1's free tier has a daily row-READ limit as well as a write one, and it has
# now run out twice (2026-09-16, 2026-09-19). The second time a run had already
# found the story, written 545 words, cleared `--check` with 3 sources and 3
# FAQ, and vetted an image - and `store.article_add` raised
# «exceeded D1's free tier daily row read limit» on the INSERT. The article was
# thrown away and the next slot started researching from scratch. Checked
# afterwards: nothing partial landed either, so it was simply gone.
#
# Hand-editing data/articles.json is NOT the fallback (that is the race this
# whole file exists to close). Instead the finished draft is parked here, the
# workflow commits it, and the next run publishes it before it goes looking
# for anything new. An outage then costs a DELAY, not an article.
PENDING_DIR = os.path.join(HERE, "drafts")
PENDING_MAX_H = 18      # news, not an archive: a draft older than this is
                        # dropped rather than published stale. The read quota
                        # resets at 00:00 UTC, so a draft parked at the worst
                        # possible moment waits at most a few hours.

REQUIRED = ("title", "summary", "body", "author", "pub_date")
ALLOWED = set(store.ARTICLE_FIELDS) - {"article_id"}


# the old names stay "ours": links inside older articles still carry them
# (the Worker 301s them) - rebrand 2026-11-04, yallascore.site -> elgoon.com
OUR_HOSTS = {"elgoon.com", "yallascore.site", "old-credit-e926.workers.dev"}


def source_keys(rec):
    """Distinct source identities in a draft.

    The domain when the entry has a url, else the normalised name: two links
    from the same outlet are ONE source, because what /editorial promises is
    two INDEPENDENT ones. Our own pages never count - linking our match page
    is a citation of ourselves.
    """
    keys = set()
    for s in rec.get("sources") or []:
        if not isinstance(s, dict):
            continue
        key = ""
        url = (s.get("url") or "").strip()
        if url:
            host = urllib.parse.urlparse(url).netloc.lower()
            key = host[4:] if host.startswith("www.") else host
        if not key:
            key = " ".join((s.get("name") or "").split()).casefold()
        if key and key not in OUR_HOSTS:
            keys.add(key)
    return keys


def source_problems(rec):
    """The two-source rule, enforced where an article enters the site.

    /editorial says, in Arabic, on a page a reviewer can read: «لا ننشر خبرًا
    إلا بعد تطابقه لدى مصدرين مستقلين على الأقل». 37 news articles published
    on 1-2 September carry no sources at all, and an outside audit of the live
    site (2026-09-16) found the gap by simply comparing the policy page with an
    article. A promise the pipeline cannot keep is worse than no promise, so
    the pipeline keeps it.

    Applies to NEWS only, and only when creating. A match preview/report is not
    a news claim - it is built from our own match data, and one data credit is
    the honest answer there (build_site.match_data_sources guarantees it). On
    --update the draft carries only the changed fields, so `kind` is usually
    absent and we cannot tell news from a match piece without a lookup; the
    upgrade prompt adds sources anyway, and blocking a fix to an image over a
    missing field would be the wrong trade.

    The escape hatch is real editorial practice, not a loophole: a club's or
    federation's OWN announcement is sufficient on its own. Mark it
    {"official": true} and one source is enough.
    """
    out = []
    for s in rec.get("sources") or []:
        if not isinstance(s, dict) or not (s.get("name") or "").strip():
            out.append(f"a source with no name is dropped silently when rendering: {s!r}")
    if any(isinstance(s, dict) and s.get("official") for s in rec.get("sources") or []):
        if not source_keys(rec):
            out.append("a source marked official still needs a name or a url")
        return out
    n = len(source_keys(rec))
    if n < 2:
        out.append(
            f"news with {n} independent source(s). /editorial promises the reader "
            "«لا ننشر خبرًا إلا بعد تطابقه لدى مصدرين مستقلين على الأقل» - add a "
            "second outlet (a different domain), or, when the story IS the club's "
            "or federation's own announcement, mark that source {\"official\": true} "
            "and one is enough."
        )
    return out


def data_problems(rec, brief):
    """A DATA article (round_brief.py, 2026-09-27) instead of the two-source rule.

    Its story is our own numbers, so there is no second outlet to find - and the
    promise it has to keep is a different one: every number in it came out of
    the facts pack, none was written by the model. So: it must carry the pack's
    data source (our URL, with the round key the dedup reads), and every number
    in title/summary/body/faq must be in the pack's allowed_numbers."""
    import round_brief as RB
    out = []
    want = brief.get("data_source") or {}
    if not any(isinstance(s, dict) and s.get("note") == want.get("note")
               and urllib.parse.urlsplit(s.get("url") or "").hostname in OUR_HOSTS
               for s in rec.get("sources") or []):
        out.append(f"a data article must carry the facts pack's source: {want}")
    # a full head-to-head record was put together from outside lists
    # (2026-12-20): the article names them, all of them, with their links
    have = {(s.get("url") or "").strip() for s in rec.get("sources") or [] if isinstance(s, dict)}
    missing = [s["name"] for s in brief.get("outside_sources") or [] if s.get("url") not in have]
    if missing:
        out.append("the record's outside sources must be listed in sources (name + url, as the pack gives them): "
                   + "، ".join(missing))
    bad = RB.unknown_numbers(rec, brief)
    if bad:
        out.append("numbers that are NOT in the facts pack (computed, never written): "
                   + ", ".join(bad[:15]) + (" ..." if len(bad) > 15 else "")
                   + " - use the pack's figures or drop the sentence")
    return out


def is_match_brief(brief):
    return isinstance(brief, dict) and isinstance(brief.get("match"), dict) and "kind" in brief


def match_brief_problems(rec, brief):
    """A match PREVIEW with our prediction in it (2026-10-07).

    The model's numbers are computed (match_brief.prediction_block), so a
    percentage the writer produced is wrong by definition - a 60% that should
    have been 62% is exactly the kind of error nobody would catch by reading.
    Every percentage in the draft must be one the brief states, and a preview
    that carries our prediction carries the disclaimer with it."""
    import match_brief as MB
    out = []
    if str(rec.get("match_id")) != str(brief["match"].get("match_id")) or rec.get("kind") != brief.get("kind"):
        out.append(f"the brief is for match {brief['match'].get('match_id')} ({brief.get('kind')}), "
                   f"the draft for {rec.get('match_id')} ({rec.get('kind')})")
    bad = MB.unknown_percents(rec, brief)
    if bad:
        out.append("percentages that are NOT in the brief (the model's numbers are computed, "
                   "never written): " + ", ".join(f"{x}%" for x in bad[:15])
                   + " - copy the brief's figure or drop the sentence")
    if (brief.get("prediction") or brief.get("prediction_check")) \
            and "ليست نصيحة للمراهنة" not in b.strip_tags(rec.get("body") or ""):
        out.append("a preview with our prediction must carry the disclaimer «ليست نصيحة للمراهنة» "
                   "(brief.prediction.disclaimer) in the body")
    return out


def prediction_off_problems(rec):
    """The predictions switch (site_lib/config.py PREDICTIONS_ON, user 2026-10-25:
    «مش عايز أي حاجة تخص التوقعات على الموقع ولا في بوستات الفيس»). While it is
    off a draft that speaks for our model is refused - the briefs no longer
    carry `prediction` / `prediction_check`, so the writer has nothing true to
    say about it anyway. Only the model's own words count (MARKS), never a
    plain «احتمال» or the xG «الأهداف المتوقعة»."""
    from site_lib.config import PREDICTIONS_ON
    if PREDICTIONS_ON:
        return []
    from site_lib.pred_off import MARKS
    out = []
    faq = " ".join(f'{q.get("q") or ""} {q.get("a") or ""}' for q in (rec.get("faq") or []) if isinstance(q, dict))
    for field, text in (("title", rec.get("title")), ("summary", rec.get("summary")),
                        ("body", rec.get("body")), ("fb_post", rec.get("fb_post")), ("faq", faq)):
        hit = [k for k in MARKS if k in (text or "")]
        if hit:
            out.append(f"{field} speaks for the prediction model ({', '.join(hit[:3])}) - predictions are "
                       f"switched OFF (site_lib/config.py PREDICTIONS_ON, user 2026-10-25): drop it")
    return out


NAME_GUARD = os.path.join(HERE, "data", "name_guard.json")


def name_guard_problems(rec):
    """Names that keep sneaking into CURRENT stories although the person is
    retired or gone (2026-10-15: article 767 wrote a retired player's name
    where every one of its sources had the current player's). A guarded name
    in the summary / body / fb_post / faq is refused unless the TITLE names
    him - a story ABOUT the man is of course allowed."""
    if not os.path.exists(NAME_GUARD):
        return []
    with open(NAME_GUARD, encoding="utf-8") as fh:
        names = (json.load(fh) or {}).get("names") or []
    title = rec.get("title") or ""
    text = " ".join([rec.get("summary") or "", b.strip_tags(rec.get("body") or ""),
                     rec.get("fb_post") or ""] +
                    [f"{q.get('q', '')} {q.get('a', '')}" for q in (rec.get("faq") or []) if isinstance(q, dict)])
    out = []
    for n in names:
        name = (n.get("name") or "").strip()
        if name and name in text and name not in title:
            out.append(f"«{name}» appears in the text but not in the title - {n.get('note') or 'guarded name'}; "
                       f"copy the player's name from the sources verbatim, never a better-known lookalike")
    return out


def validate(rec, updating=False, brief=None):
    """Problems worth refusing to publish over."""
    bad = []
    if not updating:
        for f in REQUIRED:
            v = rec.get(f)
            if v is None or (isinstance(v, str) and not v.strip()):
                bad.append(f"missing {f}")
    for k in rec:
        if k not in ALLOWED:
            bad.append(f"unknown field {k!r}")
    # kinds (2026-10-07): preview/report belong to a match (match_id
    # required); "analysis" is an editor/AI analysis for /insights
    # («التحليلات») and stands on its own.
    if rec.get("kind") in ("preview", "report") and not rec.get("match_id"):
        bad.append("a preview/report needs its match_id")
    if rec.get("match_id") and not rec.get("kind"):
        bad.append("a match_id needs a kind (preview or report)")
    if rec.get("kind") and rec["kind"] not in ("preview", "report", "analysis"):
        bad.append(f"kind must be preview, report or analysis, not {rec['kind']!r}")
    if rec.get("image_url") and not rec.get("image_credit") \
            and "ph-pitch" not in rec["image_url"] and "ph-ball" not in rec["image_url"]:
        # the standing rule: no credit, no use. Only our own placeholders are
        # exempt, and they are the last resort anyway.
        bad.append("image_url without image_credit (only our placeholders are exempt)")
    if not updating:
        bad += image_repeat_problems(rec)
    for u in rec.get("embeds") or []:
        # an embed must be an https post URL on X / Instagram / Facebook - the
        # club's own announcement, not a guess (the prompts say official only)
        if not isinstance(u, str) or not store.embed_platform(u):
            bad.append(f"embed is not an X/Instagram/Facebook post URL: {u!r}")
    if "نصيحة للمراهنة" in (rec.get("fb_post") or ""):
        # user rule 2026-10-08 («بلاش تكتب الجملة دى فى البوستات»): the
        # article body keeps the disclaimer, the Facebook post does not.
        bad.append("fb_post must not carry the betting disclaimer «ليست نصيحة للمراهنة» "
                   "(user rule 2026-10-08 - it stays in the article body only)")
    bad += name_guard_problems(rec)
    bad += prediction_off_problems(rec)
    if is_match_brief(brief):
        bad += match_brief_problems(rec, brief)
    elif brief is not None:
        bad += data_problems(rec, brief)
    elif not updating and not rec.get("kind"):
        bad += source_problems(rec)
    if not updating and rec.get("kind") in ("preview", "report") and not is_match_brief(brief):
        # reports too since 2026-10-07: they now quote our pre-match prediction
        bad.append(f"a {rec.get('kind')} is published with its brief: "
                   "python article_put.py --new --match-brief \"$BRIEF_JSON\" draft.json "
                   "(the percentage guard needs it)")
    if not updating:
        # the SEO gate (seo_gate.py, audit 2026-11-06): title form, summary
        # length, entity-bearing H2s, real internal links, searcher-form FAQ
        import seo_gate
        bad += seo_gate.seo_problems(rec, brief)
    words = len(b.strip_tags(rec.get("body") or "").split())
    if not updating and words < 300:
        bad.append(f"body is {words} words - under the {b.ARTICLE_MIN_WORDS}-word bar, "
                   f"so it would publish UNLISTED")
    return bad, words


def enrich(rec, words):
    """Add what the DB stores but the json does not: the editorial counters.

    Only for what the draft actually carries. A partial update (the
    sources-only pass) has no body, and writing `words = 0, thin = 1` for it
    would mark a 550-word article as thin in the warehouse - true of the draft,
    false of the article.
    """
    out = dict(rec)
    if "body" in rec:
        out["words"] = words
        out["thin"] = 1 if words < b.ARTICLE_MIN_WORDS else 0
    if "sources" in rec:
        out["has_sources"] = 1 if rec.get("sources") else 0
    if "faq" in rec:
        out["has_faq"] = 1 if rec.get("faq") else 0
    if out.get("match_id") is not None:
        out["match_id"] = str(out["match_id"])
    return out


PLACEHOLDER_MARKS = ("ph-pitch", "ph-ball")
TEAM_PHOTOS_JSON = os.path.join(HERE, "data", "team_photos.json")


CARD_REPEAT_N = 10      # the last non-match articles an identity card is checked against


def _is_card(e):
    return str((e or {}).get("subject") or "").startswith("شعار")


def _recent_images(articles, n=CARD_REPEAT_N):
    rows = [a for a in articles or [] if not a.get("match_id") and a.get("kind") not in ("preview", "report")]
    rows.sort(key=lambda a: int(a.get("article_id") or a.get("id") or 0))
    return {str(a.get("image_url") or "").rsplit("/", 1)[-1] for a in rows[-n:]}


def image_repeat_problems(rec, articles=None, registry_path=TEAM_PHOTOS_JSON):
    """The club's identity card again (design review 2026-12-12: 34 of the
    last 60 news pieces carried a crest card, the same one four times in
    ten for الأهلي, while its folder held eleven photos of the ground and
    the stands). Refused when: the piece is not a match piece, its image
    is a «شعار» card of the registry, one of the last CARD_REPEAT_N
    non-match articles used the same file, and the club's folder has a
    photo with no person in it that none of them used. A photo of a person
    is never offered here: who may illustrate a story is the designer's call."""
    if rec.get("match_id") or rec.get("kind") in ("preview", "report"):
        return []
    name = str(rec.get("image_url") or "").rsplit("/", 1)[-1]
    try:
        with open(registry_path, encoding="utf-8") as f:
            photos = json.load(f).get("photos") or []
    except (OSError, ValueError):
        return []
    me = next((e for e in photos if e.get("file") == name), None)
    if not _is_card(me):
        return []
    used = _recent_images(b.load("articles.json") if articles is None else articles)
    if name not in used:
        return []
    free = sorted(e["file"] for e in photos if e.get("slug") == me.get("slug") and e.get("file")
                  and not e.get("is_person") and not _is_card(e) and e["file"] not in used)
    if not free:
        return []
    return [f"the image {name} is the club's identity card and one of the last {CARD_REPEAT_N} news pieces "
            f"already used it - take a photo of the club from its folder (data/team_photos.json, credit "
            f"verbatim): {', '.join(free[:6])}"]


def club_image_fallback(rec, clubs, registry_path=TEAM_PHOTOS_JSON):
    """A curated club's story never ships with the placeholder (2026-10-18:
    article 848, Barcelona's Kounde/Garcia announcement, went out on
    ph-pitch.svg although team-photos/barcelona held five of our own images
    - the writer found no free photo of the two players and stopped there).
    The prompt says «the folder first, the identity image when no photo of
    the player exists»; this makes that a property of the publish tool, not
    of the writer's mood: a record with no image or a placeholder, about a
    curated club (clubs_of), that is not a match piece, takes one of the
    club's «شعار» entries (our designs: identity card, poster, jersey...)
    chosen by a stable hash of the title so consecutive stories vary, with
    the entry's credit verbatim. Returns a new dict; untouched otherwise."""
    url = str(rec.get("image_url") or "")
    if url and not any(k in url for k in PLACEHOLDER_MARKS):
        return rec
    if rec.get("match_id") or not clubs:
        return rec
    try:
        with open(registry_path, encoding="utf-8") as f:
            photos = json.load(f).get("photos") or []
    except (OSError, ValueError):
        return rec
    try:
        used = _recent_images(b.load("articles.json"))
    except Exception:                                       # noqa: BLE001
        used = set()
    for slug in clubs:
        # a photo of the club with no person in it that the last pieces did
        # not use comes first (2026-12-13); the «شعار» card when there is none
        pool = sorted((e for e in photos if e.get("slug") == slug and e.get("file") and not e.get("is_person")
                       and not _is_card(e) and e["file"] not in used), key=lambda e: e["file"])
        if not pool:
            pool = sorted((e for e in photos if e.get("slug") == slug and e.get("file") and _is_card(e)),
                          key=lambda e: e["file"])
        if not pool:
            pool = sorted((e for e in photos if e.get("slug") == slug and e.get("file") and not e.get("is_person")),
                          key=lambda e: e["file"])
        if not pool:
            continue
        h = int(hashlib.md5((rec.get("title") or "").encode("utf-8")).hexdigest(), 16)
        e = pool[h % len(pool)]
        out = dict(rec)
        out["image_url"] = f"{b.SITE_BASE}/media/{e['file']}"
        out["image_credit"] = e.get("credit") or "الصورة: تصميم الجون"
        print(f"image: placeholder replaced by the {slug} folder's {e['file']} (the club's story never ships blank)")
        return out
    return rec


def clubs_of(rec, aid="new", brief=None):
    """Club slugs for a draft. A match brief names the match's competition,
    so a preview of a Saudi Pro League game can never land on the Egyptian
    Al Ahly page even before the match reaches matches_archive.json. The
    article_clubs cache is keyed by id and every draft here is "new" - drop
    the entry so one run's second draft never inherits the first one's clubs."""
    r = dict(rec, article_id=aid)
    if is_match_brief(brief) and brief["match"].get("competition_raw"):
        r["competition"] = brief["match"]["competition_raw"]
    b._ART_CLUBS.pop(aid, None)
    out = [tp["slug"] for tp in b.article_clubs(r)]
    b._ART_CLUBS.pop(aid, None)
    return out


def save_pending(rec):
    """Park a validated draft under drafts/. Returns the path.

    The name is derived from the title, so a run that retries the same draft
    overwrites its own file instead of leaving a second copy behind.
    """
    os.makedirs(PENDING_DIR, exist_ok=True)
    key = hashlib.md5((rec.get("title") or "").encode("utf-8")).hexdigest()[:8]
    path = os.path.join(PENDING_DIR,
                        f"{rec.get('pub_date') or 'undated'}-{key}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
        f.write("\n")
    try:
        return os.path.relpath(path, HERE).replace(os.sep, "/")
    except ValueError:
        # Windows: relpath raises across drives. PENDING_DIR is under HERE in
        # production, but a test pointing it at the temp dir must not crash
        # the rescue path that exists to stop things being lost.
        return path.replace(os.sep, "/")


def _too_old(rec):
    """A parked draft is news; past PENDING_MAX_H it is not."""
    ts = (rec.get("pub_ts") or "").strip()
    if not ts:
        return False
    try:
        when = datetime.datetime.fromisoformat(ts)
    except ValueError:
        return False
    now = datetime.datetime.now(when.tzinfo) if when.tzinfo else datetime.datetime.now()
    return (now - when).total_seconds() / 3600 > PENDING_MAX_H


def retry_pending():
    """Publish the oldest parked draft. 0 = nothing to do or done, 2 = D1 still down.

    Deliberately publishes AT MOST ONE: the site's rule is one article per
    run, and a queue that empties itself all at once would dump three pieces
    into the feed at the same minute.
    """
    files = sorted(glob.glob(os.path.join(PENDING_DIR, "*.json")))
    if not files:
        print("no parked draft")
        return 0
    for path in files:
        name = os.path.basename(path)
        try:
            with open(path, encoding="utf-8") as f:
                rec = json.load(f)
        except Exception as e:                               # noqa: BLE001
            print(f"{name}: unreadable ({e}) - removing")
            os.remove(path)
            continue
        rec.pop("article_id", None)
        brief = rec.pop("_data_brief", None)
        if _too_old(rec):
            print(f"{name}: older than {PENDING_MAX_H}h - dropping, "
                  "it is no longer news")
            os.remove(path)
            continue
        bad, words = validate(rec, brief=brief) if brief is not None else validate(rec)
        if bad:
            # it validated when it was parked; if it does not now, something
            # changed under it and a stuck file would block every future run
            print(f"{name}: no longer valid ({bad[0]}) - removing")
            os.remove(path)
            continue
        clubs = clubs_of(rec, brief=brief)
        rec = club_image_fallback(rec, clubs)          # a curated club's story never ships blank (2026-10-18)
        try:
            if rec.get("published_id"):
                # an earlier retry got the ROW in and died on the children
                # (PartialPublish below) - finish THAT article, never insert
                # a second one. This is the Shenawy-triple fix (2026-09-20).
                aid = rec["published_id"]
                store.article_update(aid, enrich(rec, words), clubs=clubs)
            else:
                aid = store.article_add(enrich(rec, words), clubs=clubs)
        except store.DuplicateArticle:
            print(f"{name}: the site already covers it - removing")
            os.remove(path)
            continue
        except store.PartialPublish as e:
            rec["published_id"] = e.aid
            save_pending(dict(rec, _data_brief=brief) if brief is not None else rec)
            print(f"{name}: article {e.aid} inserted but its children failed "
                  f"({e.cause}) - parked as an UPDATE for the next run")
            return 2
        except Exception as e:                               # noqa: BLE001
            print(f"{name}: D1 still refusing ({e}) - left parked")
            return 2
        os.remove(path)
        n = store.article_export()
        print(f"parked draft {name} published as article {aid} "
              f"(pub_ts {rec.get('pub_ts') or '?'}) - "
              f"data/articles.json rewritten, {n} articles")
        return 0
    return 0


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    mode = args[0]

    if store.backend() != "d1" and mode != "--check":
        print("!! D1 is not configured (CF_API_TOKEN / CF_ACCOUNT_ID / CF_D1_ID).")
        print("   Refusing to publish: writing to data/articles.json by hand is")
        print("   the racy path this script exists to replace.")
        return 1

    if mode == "--retry-pending":
        return retry_pending()

    if mode == "--export":
        n = store.article_export()
        print(f"data/articles.json rewritten from D1: {n} articles")
        return 0

    brief = None
    for flag in ("--data-brief", "--match-brief"):
        # one slot for both: validate() tells a match brief (match_brief.py)
        # from a facts pack (round_brief.py) by its shape, and a parked draft
        # carries whichever it had through _data_brief
        if flag in args:
            with open(args[args.index(flag) + 1], encoding="utf-8") as f:
                brief = json.load(f)
    path = args[-1]
    if not os.path.exists(path):
        print(f"no such draft file: {path}")
        return 1
    with open(path, encoding="utf-8") as f:
        rec = json.load(f)
    if isinstance(rec, dict) and "results" in rec:      # a one-item json export
        rec = rec["results"][0]["items"][0]
    rec.pop("article_id", None)

    updating = mode == "--update"
    bad, words = validate(rec, updating=updating, brief=brief)
    if bad:
        print("REFUSED:")
        for x in bad:
            print("  - " + x)
        return 1
    # the club links are derived from the title/summary/body; a draft without
    # them cannot recompute the list, and passing [] would DELETE it
    clubs = clubs_of(rec, brief=brief) if ("body" in rec or "title" in rec) else None
    print(f"ok: {words} words, clubs={clubs if clubs is not None else 'unchanged'}, "
          f"sources={len(rec.get('sources') or [])}, faq={len(rec.get('faq') or [])}")
    if mode == "--check":
        return 0

    def park(r):
        # a data article's brief rides with the parked draft: retry_pending
        # re-runs the SAME numbers guard before it publishes
        return dict(r, _data_brief=brief) if brief is not None else r
    if updating:
        aid = args[1]
        store.article_update(aid, enrich(rec, words), clubs=clubs)
        print(f"article {aid} updated in D1")
    else:
        try:
            aid = store.article_add(enrich(rec, words), clubs=clubs)
        except store.DuplicateArticle as e:
            print(f"REFUSED: {e}")
            print("  the site already covers that match with a piece of this kind")
            return 1
        except store.PartialPublish as e:
            # the ROW landed - park the draft WITH its id so the retry
            # finishes it as an update instead of inserting a duplicate
            rec["published_id"] = e.aid
            saved = save_pending(park(rec))
            print(f"ARTICLE {e.aid} INSERTED, its children failed: {e.cause}")
            print(f"  the draft is saved at {saved} carrying published_id")
            print("  COMMIT IT - the next run completes the article in place.")
            return 2
        except Exception as e:                               # noqa: BLE001
            # NOT a bad draft and NOT a duplicate - the database refused it.
            # The draft is good; park it instead of losing it.
            saved = save_pending(park(rec))
            print(f"D1 REFUSED THE INSERT: {e}")
            print(f"  the finished draft is saved at {saved}")
            print("  COMMIT IT (with any new media/ file) - the next run "
                  "publishes it before looking for a new story.")
            return 2
        print(f"article {aid} inserted in D1")

    n = store.article_export()
    print(f"data/articles.json rewritten from D1: {n} articles")
    print(f"now: git add data/articles.json <any media/ file> && commit && push")
    return 0


if __name__ == "__main__":
    sys.exit(main())
