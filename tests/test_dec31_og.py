# -*- coding: utf-8 -*-
r"""The design items of 2026-12-31 that draw a picture (16-20):

    python tests/test_dec31_og.py     (from the repo root)

  16  «مباريات اليوم» and a competition's «المباريات القادمة» as link previews
      (og_card.day / og_card.upcoming) - three fixtures, the file named by
      the date;
  17  the list picture of a match piece (thumb_card.py): two crests and the
      hour or the score; the article's own image is never swapped;
  18  the wordmark on a white pill, the address at 34;
  19  a club page's card in the club's OWN colour (og_card.team);
  20  «تحدّى صاحبك» with its three calls, and its shaddas drawn.

Nothing here reads dist/ or the network: no crest is asked for (None draws
the club's letter).
"""
import io
import os
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
fails = []


def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)


import og_card as OG                                       # noqa: E402
import thumb_card as TC                                    # noqa: E402
import fb_cards as FC                                      # noqa: E402
from PIL import Image, ImageDraw                           # noqa: E402

tmp = tempfile.mkdtemp(prefix="og31-")
rd = lambda *p: io.open(os.path.join(*p), encoding="utf-8").read()


def near(px, col, tol=14):
    return all(abs(a - b) <= tol for a, b in zip(px[:3], col))


def M(i, home, away, comp, day, t, st="UPCOMING", hs=None, as_=None, rnd=None):
    return {"match_id": i, "home": home, "away": away, "competition": comp, "kickoff": day, "koff_time": t,
            "status": st, "home_score": hs, "away_score": as_, "round": rnd, "home_badge": None, "away_badge": None}


DAY = "2026-12-31"
ms = [M(1, "Fulham FC", "Everton FC", "Premier League", DAY, "17:00"),
      M(2, "الزمالك", "سموحة", "Egyptian Premier League", DAY, "20:00"),
      M(3, "إنبي", "الأهلي", "Egyptian Premier League", DAY, "15:00", st="POSTPONED"),
      M(4, "الأهلي", "المصري", "Egyptian Premier League", DAY, "21:00"),
      M(5, "حطين", "الطليعة", "Syrian Premier League", DAY, "13:00"),
      M(6, "بيراميدز", "فاركو", "Egyptian Premier League", "2027-01-01", "18:00")]

# ---- 16: the day ------------------------------------------------------------
picked, n = OG.day_pick(ms, DAY)
ck("16.1 three matches of the day, our clubs first, a postponed one last of all",
   [m["match_id"] for m in picked] == [2, 4, 1] and n == 5, str([m["match_id"] for m in picked]))
ck("16.2 the file is named by the date", OG.day_name(DAY) == "day-2026-12-31.jpg")
OG._DAY_DONE.clear()
r = OG.day(ms, DAY, tmp, today=DAY)
ck("16.3 the day's card is drawn, 1200x630, under 300 KB",
   bool(r) and r[0] == "day-2026-12-31.jpg" and Image.open(os.path.join(tmp, r[0])).size == (1200, 630)
   and os.path.getsize(os.path.join(tmp, r[0])) < 300_000)
ck("16.4 a day without a match draws nothing (the page keeps the banner)",
   OG.day(ms, "2026-12-25", tmp, today=DAY) is None and not os.path.exists(os.path.join(tmp, "day-2026-12-25.jpg")))
ms2 = [dict(m) for m in ms]
ms2[1].update(status="FINISHED", home_score=2, home_score_x=0, away_score=1)
OG._DAY_DONE.clear()
ck("16.5 the address moves when a score enters the card", OG.day(ms2, DAY, tmp, today=DAY)[1] != r[1])
row = OG.row_of(ms2[1])
ck("16.6 a finished match is its score (home first), no hour; a postponed one is neither",
   row["score"] == (2, 1) and row["time"] is None
   and OG.row_of(ms[2])["time"] is None and OG.row_of(ms[2])["score"] is None and OG.row_of(ms[2])["note"] == "مؤجلة")
ck("16.7 a match without an hour gets none", OG.row_of(M(9, "a", "b", "x", DAY, None))["time"] is None
   and bool(OG.fixture_list("المباريات القادمة", "x", [OG.row_of(M(9, "الأهلي", "الزمالك", "x", DAY, None), "السبت 2 يناير")],
                            os.path.join(tmp, "nohour.jpg"))))
fx = [M(11, "الزمالك", "سموحة", "Egyptian Premier League", "2027-01-04", "17:00", rnd=14),
      M(12, "الأهلي", "المصري", "Egyptian Premier League", "2027-01-03", "20:00", rnd=14),
      M(13, "إنبي", "فاركو", "Egyptian Premier League", "2027-01-10", "17:00", rnd=15),
      M(14, "إنبي", "سموحة", "Egyptian Premier League", "2026-12-20", "17:00", st="FINISHED", hs=1, as_=0, rnd=13)]
pk, rnd = OG.next_pick(fx, DAY)
ck("16.8 the next matches are one round, by the clock", [m["match_id"] for m in pk] == [12, 11] and rnd == 14)
up = OG.upcoming("الدوري المصري", fx, DAY, os.path.join(tmp, "fx.jpg"))
ck("16.9 the competition's card is drawn; a finished season draws nothing",
   bool(up) and Image.open(up[0]).size == (1200, 630)
   and OG.upcoming("x", [fx[3]], DAY, os.path.join(tmp, "none.jpg")) is None)
ck("16.10 the fixtures page, the day pages and the home page hand their card to the head",
   "_OGF.upcoming(label," in rd("site_pages", "leagues.py") and "og_card.day(by_day[day], day," in rd("site_pages", "days.py")
   and "og_card.day(matches, REF_TODAY," in rd("site_pages", "home.py"))

# ---- 18: the brand row ------------------------------------------------------
p = OG.title("عنوان", os.path.join(tmp, "t.jpg"))
im = Image.open(p).convert("RGB")
ck("18.1 the wordmark sits on a white pill", near(im.getpixel((OG.X1 - 12, OG.H - 58)), (255, 255, 255))
   and not near(im.getpixel((OG.X1 - 150, OG.H - 112)), (255, 255, 255)))
src = rd("og_card.py")
ck("18.2 the address is drawn at 34, in white", '"elgoon.com", font=FC.font("Bold", 34), fill=WHITE' in src)
ck("18.3 the wordmark is the brand file, never redrawn", "FC.wordmark_at(img, X1 - px, cy, h" in src)

# ---- 19: a club page --------------------------------------------------------
import matchup_card as MC                                  # noqa: E402

band, trim, two = OG.team_colours("zamalek")
ck("19.1 الزمالك: a white band with its two red lines - never a red card",
   band == (255, 255, 255) and trim == (200, 16, 46) and two)
ck("19.2 الأهلي: its own red", OG.team_colours("al-ahly")[0] == tuple(MC.KITS["الأهلي"][1][0]))
ck("19.3 a page outside the list gets the card's navy, never a namesake's colour",
   OG.team_colours("al-hilal-libya")[0] == OG.NAVY_BAND and OG.team_colours("egypt")[0] == OG.NAVY_BAND)
ck("19.4 every listed slug names a line of the kits table", all(v in MC.KITS for v in OG.TEAM_KIT.values()))
tp = {"slug": "zamalek", "name": "الزمالك", "match_tokens": [("الزمالك", None)]}
tc = OG.team_page(tp, [ms[1]], [], tmp)
zim = Image.open(os.path.join(tmp, "zamalek.jpg")).convert("RGB")
ck("19.5 الزمالك's card: the band is white where the name sits",
   bool(tc) and tc[0] == "zamalek.jpg" and near(zim.getpixel((80, 40)), (255, 255, 255)))
tp2 = {"slug": "al-ahly", "name": "الأهلي", "match_tokens": [("الأهلي", None)]}
OG.team_page(tp2, [], [dict(ms[3], status="FINISHED", home_score=3, away_score=0)], tmp)
aim = Image.open(os.path.join(tmp, "al-ahly.jpg")).convert("RGB")
ck("19.6 الأهلي's card: the band is its red; no match at all draws nothing",
   near(aim.getpixel((80, 40)), MC.KITS["الأهلي"][1][0]) and OG.team_page(tp2, [], [], tmp) is None)
ck("19.7 every club's page asks for it (curated only until 2027-01-01)", 'if not tp.get("page_only"):' not in rd("site_pages", "clubs.py")
   and "og_card.team_page(tp, up_next, last_res," in rd("site_pages", "clubs.py"))

# ---- 20: the challenge ------------------------------------------------------
p = OG.challenge(os.path.join(tmp, "ch.jpg"))
cim = Image.open(p).convert("RGB")
ck("20.1 the card is drawn, 1200x630", cim.size == (1200, 630))
ck("20.2 the call that was made is the white one, on the RIGHT (the home side's «1»)",
   near(cim.getpixel((600 + 226 + 70, 290)), (255, 255, 255)) and not near(cim.getpixel((600 - 226 - 70, 290)), (255, 255, 255)))
img = Image.new("RGB", (900, 260), (0, 0, 0))
d = ImageDraw.Draw(img)
f = FC.font("ExtraBold", 128)
OG._text_shadda(FC, img, d, 450, 70, "تحدّى صاحبك", f, (255, 255, 255))
plain = Image.new("RGB", (900, 260), (0, 0, 0))
OG._text_shadda(FC, plain, ImageDraw.Draw(plain), 450, 70, "تحدى صاحبك", f, (255, 255, 255))
ck("20.3 the shadda is drawn (FC.ar() alone takes it off)", img.tobytes() != plain.tobytes()
   and FC.ar("تحدّى") == FC.ar("تحدى"))
ck("20.4 /challenge hands the card to the head under a new address",
   'og_card.challenge(os.path.join(DIST, "og", "challenge-1x2.jpg"))' in rd("site_pages", "duel.py"))

# ---- 17: the list picture ---------------------------------------------------
arts = [{"article_id": "1", "pub_ts": "2026-12-31T10:00:00+02:00", "kind": "preview", "match_id": "2",
         "image_url": "https://elgoon.com/media/matchup-2-preview.jpg"},
        {"article_id": "2", "pub_ts": "2026-12-31T23:00:00+02:00", "kind": "report", "match_id": "2",
         "image_url": "https://elgoon.com/media/matchup-2-result.jpg"},
        {"article_id": "3", "pub_ts": "2026-12-30T10:00:00+02:00", "kind": "report", "match_id": "777",
         "image_url": "https://elgoon.com/media/matchup-777-result.jpg"},
        {"article_id": "4", "pub_ts": "2026-12-29T10:00:00+02:00", "image_url": "https://elgoon.com/media/some-photo.jpg"}]
pool = {"2": ms2[1]}
pl = TC.plan(arts, pool)
ck("17.1 a preview keeps the hour after the whistle, a report shows the score",
   pl["matchup-2-preview.jpg"]["score"] is None and pl["matchup-2-preview.jpg"]["time"] == "20:00"
   and pl["matchup-2-result.jpg"]["score"] == (2, 1) and pl["matchup-2-result.jpg"]["time"] is None)
ck("17.2 a match the data does not hold, and a photo, get no list picture",
   "matchup-777-result.jpg" not in pl and "some-photo.jpg" not in pl)
_max = TC.MAX_DRAWN
TC.MAX_DRAWN = 1
ck("17.3 only the newest MAX_DRAWN match pieces (the deploy's file cap)",
   list(TC.plan(arts, pool)) == ["matchup-2-result.jpg"])
TC.MAX_DRAWN = _max
ck("17.4 the cap as shipped keeps the folder small", TC.MAX_DRAWN <= 200)
out = TC.draw("matchup-2-result.jpg", pl["matchup-2-result.jpg"], os.path.join(tmp, "th"))
tim = Image.open(out)
ck("17.5 the picture is 640x400 and light", tim.size == (640, 400) and os.path.getsize(out) < 60_000)
TC._PLAN, _plan = pl, TC._PLAN
TC._DONE.clear()
u = TC.url_for("matchup-2-result.jpg", dist=tmp)
ck("17.6 a list asks by the image's file name and gets the drawn picture's address",
   bool(u) and u.startswith("/og/th/matchup-2-result.jpg?v=") and os.path.exists(os.path.join(tmp, "og", "th", "matchup-2-result.jpg")))
ck("17.7 no picture: None, and the caller keeps the plain copy",
   TC.url_for("matchup-777-result.jpg", dist=tmp) is None and TC.url_for("some-photo.jpg", dist=tmp) is None)
TC._PLAN = _plan
TC._DONE.clear()
zi = TC.identity(None, "zamalek", os.path.join(tmp, "zi.jpg"), name="الزمالك")
ck("17.8 الزمالك's identity picture is white, not red", near(Image.open(zi).convert("RGB").getpixel((20, 20)), (255, 255, 255)))
sh = rd("site_lib", "shell.py")
ck("17.9 thumb_url asks thumb_card first, except for a slot that shows the article's own image",
   "def thumb_url(url, photo=False):" in sh and "thumb_card.url_for(name) if thumb_card.wants(name) else None" in sh)
ck("17.10 the article page and the two featured slots keep the article's image",
   "thumb_url(img, photo=True)" in rd("site_pages", "articles.py") and "thumb_url(full, photo=True)" in rd("site_lib", "cards.py")
   and 'thumb_url(feat["image_url"], photo=True)' in rd("site_lib", "today_strip.py"))

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED: " + "; ".join(fails)))
sys.exit(1 if fails else 0)
