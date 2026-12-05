# -*- coding: utf-8 -*-
r"""The line-up card: the official XI (2026-10-17), since 2026-12-05 drawn as
a team sheet - two halves in the clubs' own colours, eleven rows each.

    python tests/test_lineup_card.py     (from the repo root)

Offline: the fixture is the real game/ detail of Man City x Ipswich
(2026-10-17, 4742043) as 365scores served it. The rules under test: eleven
positioned starters per side or nothing, the keeper first and the striker
last, names from the members table with the feed's stray tabs stripped,
colours from our kit table first and two halves that never read as one
colour, every name drawn whole, both columns on one grid above the foot
band, and a rendered card at the Facebook portrait size.
"""
import io, json, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
from PIL import Image
import lineup_card as LC

# offline photos (2026-10-20): the feed's default silhouette for everyone
# except Donnarumma (14478), who gets a solid magenta square
def _png(colour):
    b = io.BytesIO(); Image.new("RGB", (120, 120), colour).save(b, "PNG"); return b.getvalue()
DEFAULT_PNG, DONNA_PNG = _png((90, 90, 90)), _png((255, 0, 255))
fetched = []
FAIL_IDS = set()                                        # athletes whose photo fetch blows up
def fake_fetch(url, timeout=10):
    fetched.append(url)
    if url.endswith("/Athletes/14478"):
        return DONNA_PNG
    if any(url.endswith(f"/Athletes/{a}") for a in FAIL_IDS):
        raise OSError("network down")
    return DEFAULT_PNG
LC.fetch_bytes = fake_fetch

fails = []
def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)

game = json.load(open("tests/fixtures/game_4742043_lineups.json", encoding="utf-8"))["game"]
data = LC.parse(game)
ck("1a both sides parse with eleven positioned starters", data and len(data["home"]["players"]) == 11 and len(data["away"]["players"]) == 11)
ck("1b names and formations come from the feed", data["home"]["name"] == "مانشستر سيتي" and data["home"]["formation"] == "4-2-3-1" and data["away"]["formation"] == "4-2-3-1")
gk = data["home"]["players"][0]
ck("1c the keeper is on his goal line, number 1, tab stripped", gk["y"] == 0 and gk["no"] == 1 and gk["name"] == "دوناروما", str(gk))
ck("1d the striker is the line nearest halfway", max(p["y"] for p in data["home"]["players"]) == 100)
ck("1e competition label and kick-off carried", data["comp"] == "الدوري الإنجليزي" and data["start"].startswith("2026-10-17"))

# geometry (2026-12-05, the team sheet): home in the right half, away in the
# left, the keeper on the first row, both columns on ONE grid of eleven rows
lay = LC.layout(data)
top, bot = lay["home"], lay["away"]
ck("2a eleven rows a side, the keeper first, the line nearest halfway last",
   len(top) == 11 and len(bot) == 11 and top[0][2]["y"] == 0 and bot[0][2]["y"] == 0
   and top[-1][2]["y"] == 100 and bot[-1][2]["y"] == 100)
ck("2b home discs in the right half, away discs in the left",
   all(x > LC.W / 2 for x, _, _, _ in top) and all(x < LC.W / 2 for x, _, _, _ in bot))
ck("2c the two columns share their rows: photo beside photo", [round(y, 3) for _, y, _, _ in top] == [round(y, 3) for _, y, _, _ in bot])
ck("2d five lines (4-2-3-1) fit above the foot band, clear of the head rule",
   len(LC.lines_of(data["home"])) == 5
   and all(LC.HEAD_RULE < y - LC.R and y + LC.R < LC.FOOT_Y for _, y, _, _ in top + bot),
   f"{top[0][1]} {top[-1][1]} {LC.FOOT_Y}")
ck("2e no disc nearer the card's edge than the margin",
   all(LC.EDGE <= x - LC.R and x + LC.R <= LC.W - LC.EDGE for x, _, _, _ in top + bot))
ck("2f a rule starts every line of the team but the keeper's (4-2-3-1 -> four rules)",
   sum(1 for r in top if r[3]) == 4 and not top[0][3])

# eleven on one side without positions (2026-10-20): the layout is derived
# from the announced formation, in the feed's order, and the side is flagged
nopos = json.loads(json.dumps(game))
nopos["awayCompetitor"]["lineups"]["hasFieldPositions"] = False
for m in nopos["awayCompetitor"]["lineups"]["members"]:
    m.pop("yardFormation", None)
dd = LC.parse(nopos)
ck("3a no field positions on one side -> derived from the formation, flagged", dd and dd["away"]["derived"] and not dd["home"]["derived"])
rows = {}
for p in dd["away"]["players"]:
    rows.setdefault(p["y"], []).append(p["x"])
ck("3a2 4-2-3-1 -> keeper + rows of 4, 2, 3, 1, evenly spread", sorted((y, len(xs)) for y, xs in rows.items()) == [(0.0, 1), (25.0, 4), (50.0, 2), (75.0, 3), (100.0, 1)]
   and sorted(rows[25.0]) == [12.5, 37.5, 62.5, 87.5], str(sorted(rows.items())))
ck("3a3 the feed's positions are untouched on the other side", dd["home"]["players"][1]["x"] == 0.0 and dd["home"]["players"][1]["y"] == 25.0)
nofor = json.loads(json.dumps(nopos))
nofor["awayCompetitor"]["lineups"]["formation"] = ""
dd2 = LC.parse(nofor)
grp = {}
for p in dd2["away"]["players"]:
    grp.setdefault(p["y"], set()).add(p["pos"])
ck("3a4 no formation either -> rows from the position groups (DF / MF / FW), one group per row",
   dd2 and all(len(v) == 1 for v in grp.values()) and len(grp) == 4, str(grp))
ck("3a5 a formation that does not add up to ten falls back to the groups", LC.formation_rows("4-3-3-1", 10) is None and LC.formation_rows("4-3-3", 10) == [4, 3, 3])
broken = json.loads(json.dumps(game))
broken["homeCompetitor"]["lineups"]["members"] = [m for m in broken["homeCompetitor"]["lineups"]["members"] if m.get("status") == 1][:-1]
ck("3b ten starters -> None", LC.parse(broken) is None)

# colours: our kit table first (City sky blue), the feed's for a club we lack
ck("4a Man City takes the kit table's sky blue", LC.kit_colour(data["home"]) == (108, 171, 221))
ck("4b Ipswich takes the feed's colour", LC.kit_colour(data["away"]) == (0, 85, 170))

# two halves that never read as one colour (2026-12-05: مولودية الجزائر on the
# feed's red beside Zamalek's white read as الأهلي × الزمالك)
def sides(home, away, hcol=None, acol=None):
    return {"comp": "", "home": {"name": home, "colour": (hcol or (None, None))[0], "alt": (hcol or (None, None))[1]},
            "away": {"name": away, "colour": (acol or (None, None))[0], "alt": (acol or (None, None))[1]}}
def apart(d):
    hf, af = LC.half_fills(d)
    return LC._dist(hf, af) >= LC.CLOSE
mca = LC.half_fills(sides("مولودية الجزائر", "الزمالك", ("#FF0000", None), ("#FFFFFF", "#000099")))
ck("4c مولودية الجزائر stands on its green, Zamalek on its white", mca[0][1] > mca[0][0] + 60 and mca[1] == (255, 255, 255), str(mca))
ck("4d City and Ipswich each keep their own main colour", LC.half_fills(data) == ((108, 171, 221), (0, 85, 170)))
two_reds = sides("الأهلي", "ليفربول")
ck("4e two reds: the home side keeps its red, the away side moves to a colour of its OWN",
   apart(two_reds) and LC.half_fills(two_reds)[0] == (192, 12, 36) and LC.half_fills(two_reds)[1] in LC.own_colours(two_reds["away"])[0])
two_whites = sides("نادٍ من الفيد", "الزمالك", ("#FFFFFF", "#0A2A66"))
ck("4f two whites: the club outside our table moves, Zamalek keeps its white (never its red band)",
   LC.half_fills(two_whites) == ((10, 42, 102), (255, 255, 255)), str(LC.half_fills(two_whites)))
bare = sides("نادٍ أول", "نادٍ ثانٍ", ("#D00000", None), ("#D00000", None))
ck("4g the same colour and no second one: the neutral dark, never an invented club colour",
   apart(bare) and LC.half_fills(bare) == ((208, 0, 0), LC.NEUTRAL_DARK), str(LC.half_fills(bare)))
ck("4h a club outside our table owns only what the feed gives it", LC.own_colours(bare["away"]) == ([(208, 0, 0)], False))

# every name whole: the widest it may be is its column, and it is shrunk to
# fit - never cut, never ended in dots
name_w = LC.column_x("home")[4]
names = [p["name"] for k in ("home", "away") for p in data[k]["players"]]
ck("4i the 22 names fit their column at a size a phone reads",
   len(names) == 22 and all(LC.text_width(n, LC.name_font(n, name_w)) <= name_w and LC.name_font(n, name_w).size >= LC.NAME_MIN for n in names))
long_ = "عبد الرحمن بن عبد الله العبداللاوي الكبير"
ck("4j a very long name is shrunk until it fits", LC.text_width(long_, LC.name_font(long_, name_w)) <= name_w)
ck("4k both columns give a name the same width", LC.column_x("home")[4] == LC.column_x("away")[4])
club_w = 316
one, f1 = LC.club_lines("الزمالك", club_w)
two, f2 = LC.club_lines("النادي الرياضي القسنطيني", club_w)
ck("4l a short club name is one line at full size", one == ["الزمالك"] and f1.size == 46)
ck("4m a long club name goes to two lines before it shrinks under 34",
   len(two) == 2 and " ".join(two) == "النادي الرياضي القسنطيني" and f2.size >= 34
   and all(LC.text_width(x, f2) <= club_w for x in two), f"{two} {f2.size}")

# the render (the away keeper's photo fetch fails)
FAIL_IDS.add(bot[0][2]["athlete"])
tmp = os.path.join(tempfile.mkdtemp(), "xi.jpg")
LC.render(data, tmp)
def near(px, c, tol=40):
    return all(abs(a - b) <= tol for a, b in zip(px, c))
with Image.open(tmp) as im:
    ck("5a the card is the Facebook portrait size", im.size == (1080, 1350), str(im.size))
    r_, l_ = im.getpixel((LC.W - 16, 700)), im.getpixel((16, 700))
    ck("5b each half is its own club's colour (City sky blue right, Ipswich blue left)",
       near(r_, (108, 171, 221), 45) and near(l_, (0, 85, 170), 45) and LC._dist(r_, l_) > 100, f"{r_} {l_}")
    ck("5b2 the foot band is the dark navy across both halves", near(im.getpixel((300, 1335)), LC.FOOT, 12) and near(im.getpixel((800, 1335)), LC.FOOT, 12))
b = LC.render_bytes(data)
ck("5c render_bytes gives a JPEG", b[:3] == b"\xff\xd8\xff" and len(b) > 50_000, str(len(b)))

# the photos (2026-10-20): the keeper's disc shows his photo, a player the feed
# has no photo of (the default silhouette) and a failed fetch keep the disc in
# the club colour with the number
with Image.open(tmp) as im:
    kx, ky = top[0][0], top[0][1]
    ck("6a Donnarumma's disc is his photo", im.getpixel((int(kx), int(ky)))[0] > 200 and im.getpixel((int(kx), int(ky)))[1] < 60, str(im.getpixel((int(kx), int(ky)))))
    # sampled under the number: the centre of a numbered disc is the number itself
    dx, dy, dp = top[1][0], top[1][1], top[1][2]
    px = im.getpixel((int(dx), int(dy) + 23))
    ck("6b a player on the default silhouette keeps the kit-coloured disc", px[2] > 180 and px[0] < 150, str(px) + " " + dp["name"])
    bx, by, bp = bot[0][0], bot[0][1], bot[0][2]
    px = im.getpixel((int(bx), int(by) + 23))
    ck("6c a failed photo fetch keeps the disc too (the away keeper)", bp["athlete"] in FAIL_IDS and px[2] > 100 and px[0] < 60, str(px))
ck("6d the default silhouette was fetched once, under athlete 0, and every starter once", sum(u.endswith("/Athletes/0") for u in fetched) == 1 and len(set(fetched)) == 23, str(len(set(fetched))))
ck("6e --no-photos / photos_on=False never fetches", (fetched.clear(), LC.render_bytes(data, photos_on=False), len(fetched))[2] == 0)
der = os.path.join(tempfile.mkdtemp(), "xi_derived.jpg")
LC.render(dd, der, photos_on=False)
ck("6f a derived card renders at the same size", Image.open(der).size == (1080, 1350))

# a side with NO photo at all (the image host out of reach): eleven number
# discs in the club colour, the card still goes out
def down(url, timeout=10):
    raise OSError("network down")
LC._HS.clear()
LC.fetch_bytes = down
allfail = os.path.join(tempfile.mkdtemp(), "xi_nophoto.jpg")
LC.render(data, allfail)
LC.fetch_bytes = fake_fetch
LC._HS.clear()
with Image.open(allfail) as im:
    ck("7a no photo loads at all: every disc is its side's colour with the number, the card still renders",
       im.size == (1080, 1350) and all(near(im.getpixel((int(x), int(y) + 23)), (108, 171, 221), 45) for x, y, _, _ in top),
       str([im.getpixel((int(x), int(y) + 23)) for x, y, _, _ in top][:3]))

# a derived 3-4-1-2 (five lines) and a 3-5-2 (a line of five) sit on the same
# grid, above the foot band
for form in ("3-4-1-2", "3-5-2"):
    g2 = json.loads(json.dumps(nopos))
    g2["awayCompetitor"]["lineups"]["formation"] = form
    d2 = LC.parse(g2)
    rows2 = LC.layout(d2)["away"]
    ck(f"7b {form} fits: eleven rows above the foot band", d2 is not None and len(rows2) == 11
       and [len(x) for x in LC.lines_of(d2["away"])] == [1] + [int(x) for x in form.split("-")]
       and all(y + LC.R < LC.FOOT_Y for _, y, _, _ in rows2), form)

print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
