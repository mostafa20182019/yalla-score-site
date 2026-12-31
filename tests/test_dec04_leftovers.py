"""2026-12-04: the leftovers of the 1-28 list.

  - Al Ahly's page shares its own identity card
  - a league with no emblem puts its flag in the shared image's head
  - the new-style result reel closes with the site's address
  - the round scenario can go out as a card, behind FB_SCENARIO_CARD

    python tests/test_dec04_leftovers.py
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

fails = []


def ck(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)
        if detail:
            print("     ", detail)


def src(rel):
    return io.open(os.path.join(HERE, rel), encoding="utf-8").read()


# ---- Al Ahly's card
from PIL import Image  # noqa: E402

card = os.path.join(HERE, "media", "al-ahly-identity-card.jpg")
ck("1 Al Ahly has an identity card in media/", os.path.exists(card))
if os.path.exists(card):
    ck("2 it is the family's size (1600x680)", Image.open(card).size == (1600, 680), str(Image.open(card).size))
page = os.path.join(HERE, "dist", "team", "al-ahly.html")
if os.path.exists(page):
    m = re.search(r'<meta property="og:image" content="([^"]+)"', io.open(page, encoding="utf-8").read())
    # since 2026-12-31 (item 19) the page shares its own card - the club's
    # strip and its next match; the identity card stays the ARTICLES' image
    ck("3 the club page's preview image is the club's own card",
       bool(m) and m.group(1).split("?")[0].endswith("/og/team/al-ahly.jpg"), m.group(1) if m else "none")
else:
    print("skip 3: no dist/team/al-ahly.html (build first)")

# ---- the flag in the shared image
js = src("site_src/snippets/shot_js.html")
ck("4 a job with no emblem asks for the league's flag", "var ico=job.icon?'':flagOf(btn);" in js)
ck("5 the flag reaches the drawing", "ico:ico" in js and "else if(pics.ico){" in js)
ck("6 a device that writes letters for a flag gets no disc", "return s&&drawsFlag(s)?s:'';" in js)
ck("7 a page of several leagues gives no flag by guess", "if(all.length===1) s=all[0];" in js)

# ---- the reel's last frame
rs = src("reel_style.py")
ck("8 the result reel holds the address", 'self.addr = text_img("elgoon.com"' in rs)
q = rs[rs.index("def _question"):]
ck("9 and draws it on the question scene, the last one",
   "paste_c(img, self.addr" in q[:q.index("return img")])

# ---- the scenario card
import fb_post as FP  # noqa: E402
import social_card as SC  # noqa: E402

ev = {"kind": "round-scenario", "ref": "x", "competition": "Egyptian Premier League", "round": 15,
      "link": "https://elgoon.com/calc/egypt#r=15",
      "table": [{"pos": 1, "team": "الأهلي", "pts": 31}, {"pos": 2, "team": "بيراميدز", "pts": 2},
                {"pos": 3, "team": "سيراميكا كليوباترا", "pts": 1}]}
img = SC.render_scenario(ev)
ck("10 the scenario card is drawn at the family's size", img.size == (SC.W, SC.H), str(img.size))
ck("11 its bytes are a JPEG", SC.render_scenario_bytes(ev)[:3] == b"\xff\xd8\xff")
old = os.environ.pop("FB_SCENARIO_CARD", None)
ck("12 the card is OFF until the owner turns it on", FP.scenario_card_on() is False)
os.environ["FB_SCENARIO_CARD"] = "on"
ck("13 FB_SCENARIO_CARD = on turns it on", FP.scenario_card_on() is True)
os.environ.pop("FB_SCENARIO_CARD", None)
if old is not None:
    os.environ["FB_SCENARIO_CARD"] = old
fp = src("fb_post.py")
ck("14 the card carries the post's own text as its caption, the text alone if it cannot be drawn",
   "SCard.render_scenario_bytes(ev), event_text(ev)" in fp)
ck("15 the card adds no word of its own about predicting",
   "توقّع" not in src("social_card.py")[src("social_card.py").index("def render_scenario"):])
for wf in (".github/workflows/fb-post.yml", ".github/workflows/publish.yml"):
    ck(f"16 {wf} hands the switch to the job", "FB_SCENARIO_CARD: ${{ vars.FB_SCENARIO_CARD }}" in src(wf))

print()
if fails:
    print(f"{len(fails)} FAILED:", fails)
    sys.exit(1)
print("all passed")
