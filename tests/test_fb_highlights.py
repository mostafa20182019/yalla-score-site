# -*- coding: utf-8 -*-
r"""«ملخص المباراة» on Facebook (story_events.match_highlights, 2026-12-12).

    python tests/test_fb_highlights.py     (from the repo root)

The user: a post for a match whose video plays on OUR page - never a beIN
one, which opens on YouTube. These checks hold that line, the one-post-a-match
rule, the age window that keeps the first armed run from posting old videos,
and the switch (FB_HIGHLIGHTS) with its daily cap.
"""
import datetime
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
fails = []


def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)


import story_events as SE                                  # noqa: E402

NOW = datetime.datetime(2026, 12, 11, 23, 0)               # Cairo
EG, SA, PL = "Egyptian Premier League", "Saudi Pro League", "Premier League"


def M(mid, h, a, hs, as_, comp=EG, kick="2026-12-11", status="FINISHED"):
    return {"match_id": mid, "home": h, "away": a, "home_score": hs, "away_score": as_,
            "competition": comp, "kickoff": kick, "status": status}


def V(mid, ch, title, found="2026-12-11T18:00:00+00:00", embed=True, vid=None):
    return {"vid": vid or f"v{mid}{ch}{len(title)}", "ch": ch, "title": title, "match_id": str(mid),
            "found": found, "embed": embed}


MATCHES = [
    M(1, "غزل المحلة", "الأهلي", 1, 2),
    M(2, "الخلود", "الهلال", 2, 2, SA),
    M(3, "ارسنال", "تشيلسي", 1, 0, PL),
    M(4, "سموحة", "زد", 1, 0),
    M(5, "الاتحاد", "الأهلي", 1, 1, SA),
    M(6, "انبي", "المصري", None, None, status="LIVE"),
    M(7, "الجونة", "فاركو", 2, 0, kick="2026-12-01"),
]
ROWS = [
    V(1, "on", "أهداف مباراة | غزل المحلة - الأهلي"),
    V(1, "on", "ملخص مباراة | غزل المحلة - الأهلي", found="2026-12-11T20:00:00+00:00", vid="SUMMARY"),
    V(2, "thm", "ملخص المباراة: الخلود ضد الهلال 2-2", found="2026-12-11T19:00:00+00:00"),
    V(3, "bein", "ملخص مباراة آرسنال وتشيلسي"),                       # beIN: opens on YouTube
    V(4, "on", "أهداف مباراة | سموحة - زد", embed=False),             # the holder forbids embedding
    V(5, "thm", "ملخص المباراة: الاتحاد ضد الأهلي 1-1", found="2026-12-10T10:00:00+00:00"),   # found 37 h ago
    V(6, "on", "ملخص مباراة | إنبي - المصري"),                        # not finished
    V(7, "on", "ملخص مباراة | الجونة - فاركو"),                       # a ten-day-old match
    V(99, "on", "ملخص مباراة | فريق - فريق"),                         # no match of ours
]
evs = SE.match_highlights(ROWS, MATCHES, [], NOW)
refs = [e["ref"] for e in evs]
ck("1 only a video that plays on our page: no beIN, no embed-forbidden upload", "3" not in refs and "4" not in refs, refs)
ck("2 an old video, an unfinished match, an old match and an unknown match are left out",
   not {"5", "6", "7", "99"} & set(refs), refs)
ck("3 one post a match, a club of ours first", refs == ["1", "2"], refs)
e1 = evs[0]
ck("4 the summary upload wins over the goals-only one", e1["video"] == "SUMMARY" and e1["title"] == "ملخص مباراة غزل المحلة والأهلي", e1["title"])
ck("5 the post: what it is, the score with spaces, the competition, the page at its player, the tags",
   e1["text"] == "▶️ ملخص مباراة غزل المحلة والأهلي\n"
                 "النتيجة: غزل المحلة 1 - 2 الأهلي\n"
                 "الدوري المصري.\n"
                 "شاهد الملخص على الجون: https://elgoon.com/m/1#mp-video\n"
                 "#الجون #غزل_المحلة #الأهلي #الدوري_المصري", e1["text"])
ck("6 the kind and the ref (the match id) are what the store dedups on", (e1["kind"], e1["ref"]) == ("match-highlight", "1"))

goals_only = SE.match_highlights([ROWS[0]], MATCHES, [], NOW)
ck("7 a goals-only upload is called «أهداف», never «ملخص»",
   goals_only[0]["text"].startswith("▶️ أهداف مباراة غزل المحلة والأهلي") and "شاهد الأهداف على الجون" in goals_only[0]["text"])
saudi = SE.match_highlights([V(5, "thm", "ملخص المباراة: الاتحاد ضد الأهلي 1-1")], MATCHES, [], NOW)
ck("8 the Saudi «الأهلي» is named as the Saudi club", "الأهلي السعودي" in saudi[0]["text"], saudi[0]["text"] if saudi else "")
ck("9 a match only the archive holds still posts",
   [e["ref"] for e in SE.match_highlights([ROWS[2]], [], [MATCHES[1]], NOW)] == ["2"])
ck("10 a video dated after the clock (a wrong stamp) is not posted",
   SE.match_highlights([V(1, "on", "ملخص", found="2026-12-12T09:00:00+00:00")], MATCHES, [], NOW) == [])
ck("11 the kind is in the registry, once", [k for k, _ in SE.DETECTORS].count(SE.KIND_HL) == 1)

import fb_post as FP                                       # noqa: E402

posted = {"n": 0}
FP.store.get_post = lambda kind, ref: None
FP.store.posted_since = lambda kind, since: [{"ref_id": i} for i in range(posted["n"])] if kind == "match-highlight" else []
os.environ.pop("FB_HIGHLIGHTS", None)
ck("12 off until the switch: not pending, so no run is dispatched for it", FP.would_post(e1) is False)
os.environ["FB_HIGHLIGHTS"] = "on"
ck("13 on: the post is pending", FP.would_post(e1) is True)
posted["n"] = FP.HL_DAILY_MAX
ck("14 the day's cap stops it", FP.would_post(e1) is False)
FP.store.get_post = lambda kind, ref: {"post_id": "x"}
posted["n"] = 0
ck("15 a match already posted is never pending again", FP.would_post(e1) is False)
os.environ.pop("FB_HIGHLIGHTS", None)

# one a run: two pending videos, one posted, the other waits for the next refresh
import story_events as _SE                                 # noqa: E402
_rec, _sent = {}, []
FP.store.get_post = lambda kind, ref: _rec.get((kind, ref))
FP.store.posted_since = lambda kind, since: []
FP.store.claim = lambda kind, ref, title="": True
FP.store.record_post = lambda kind, ref, pid, title="": _rec.__setitem__((kind, ref), {"post_id": pid})
FP.store.release = lambda kind, ref: None
FP.post_event = lambda token, ev: _sent.append(ev["ref"]) or f"p{len(_sent)}"
FP.event_reel = lambda ev, token: None
_SE.detect = lambda today=None: evs
os.environ["FB_EVENTS"] = "on"
ck("17 the events run prints, posts nothing, while the switch is off", FP.events_post("t") == 0 and _sent == [])
os.environ["FB_HIGHLIGHTS"] = "on"
FP.events_post("t")
ck("18 on: ONE post a run, the club of ours first", _sent == ["1"], _sent)
FP.events_post("t")
ck("19 the next run posts the next one, never the same match twice", _sent == ["1", "2"], _sent)
FP.events_post("t")
ck("20 and then nothing is left", _sent == ["1", "2"], _sent)
os.environ.pop("FB_HIGHLIGHTS", None)
os.environ.pop("FB_EVENTS", None)

# the post is a PICTURE post: our result card, the text as its caption
import importlib                                           # noqa: E402
FP2 = importlib.reload(FP)
_ph = []
FP2.post_photo = lambda token, img, caption: _ph.append((img[:3], caption)) or "ph1"
FP2.post_text = lambda token, message: "txt1"
pid = FP2.post_event("t", e1)
ck("21 it goes out as a photo (a JPEG of ours) with the post text as the caption",
   pid == "ph1" and _ph and _ph[0][0] == b"\xff\xd8\xff" and _ph[0][1] == e1["text"], pid)
ck("22 the card is drawn from the event alone: clubs, score, what it is",
   e1["card"]["home"] == "غزل المحلة" and e1["card"]["score"] == [1, 2] and e1["card"]["what"] == "ملخص")
FP2.highlight_image = lambda ev: (_ for _ in ()).throw(RuntimeError("no font"))
ck("23 a card that cannot be drawn falls back to the text post", FP2.post_event("t", e1) == "txt1")

for wf in ("fb-post.yml", "publish.yml"):
    y = io.open(os.path.join(".github", "workflows", wf), encoding="utf-8").read()
    ck(f"16 {wf} hands the switch to the run", "FB_HIGHLIGHTS: ${{ vars.FB_HIGHLIGHTS }}" in y)

print()
if fails:
    print(f"{len(fails)} FAILED: " + "; ".join(fails))
    sys.exit(1)
print("all good")
