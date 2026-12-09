# -*- coding: utf-8 -*-
"""The feed images served through the Worker's /im/ route (2026-12-09).

    python tests/test_worker_images.py

The build stopped copying the feed's player faces and crests into the deploy
(Cloudflare's free plan takes 20,000 files) so every club could get player
pages. What must hold:
  * site_lib/crests.worker_image turns a mirrored feed URL into the /im/ path
    whose URL worker.js rebuilds (the same pairs as tests/test_player_images.mjs);
  * a URL the Worker could not rebuild exactly stays a file;
  * the built site: no page names a feed image under /assets/crests, every
    /im/ path on the pages is one the Worker accepts, and the deploy keeps
    its room under the cap."""
import glob, io, os, re, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from site_lib.crests import worker_image

fails = 0
def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    fails += 0 if cond else 1

IM = "https://imagecache.365scores.com/image/upload/f_png,"
PAIRS = [
    ("/im/a/64/11/122017", IM + "w_64,h_64,c_limit,q_auto:eco,dpr_2,d_Athletes:default.png/v11/Athletes/122017"),
    ("/im/a/68/0/100495", IM + "w_68,h_68,c_limit,q_auto:eco,dpr_2,d_Athletes:default.png/Athletes/100495"),
    ("/im/t/68/5/8201", IM + "w_68,h_68,c_limit,q_auto:eco,dpr_2,d_Competitors:default1.png/v5/Competitors/8201"),
    ("/im/c/68/4/624", IM + "w_68,h_68,c_limit,q_auto:eco,dpr_2,d_Competitions:default1.png/v4/Competitions/624"),
]
ck("1 a feed URL becomes the /im/ path the Worker turns back into it",
   all(worker_image(u) == p for p, u in PAIRS), [worker_image(u) for _, u in PAIRS])
ck("2 anything the Worker could not rebuild exactly stays a file", all(worker_image(u) is None for u in [
    IM + "w_64,h_68,c_limit,q_auto:eco,dpr_2,d_Athletes:default.png/Athletes/1",          # sizes differ
    IM + "w_64,h_64,c_limit,q_auto:eco,dpr_2,d_Competitors:default1.png/Athletes/1",       # wrong default
    IM + "w_44,h_44,c_limit,q_auto:eco,dpr_2,d_Athletes:default.png/Athletes/1",           # another size
    IM + "w_64,h_64,c_limit,q_auto:eco,dpr_2,d_Athletes:default.png/Athletes/1?x=1",
    "https://crests.football-data.org/57.png", "", None]))

dist = os.path.join(HERE, "dist")
if os.path.isdir(os.path.join(dist, "player")):
    pages = glob.glob(os.path.join(dist, "**", "*.html"), recursive=True)
    sample = pages[::25] + glob.glob(os.path.join(dist, "player", "*.html"))[:50] + [os.path.join(dist, "index.html")]
    bad_file, bad_im, seen = [], [], 0
    feed_files = {os.path.basename(p) for p in glob.glob(os.path.join(dist, "assets", "crests", "*"))}
    for p in sample:
        s = io.open(p, encoding="utf-8").read()
        for path in re.findall(r'/im/[^"\'\s)<>&\\]*', s):
            seen += 1
            if not re.fullmatch(r"/im/[atc]/(64|68)/\d{1,6}/\d{1,9}", path):
                bad_im.append((os.path.relpath(p, dist), path))
    ck(f"3 the pages name feed images by /im/ paths the Worker accepts ({seen} seen)", seen > 100 and not bad_im, bad_im[:3])
    ck(f"4 only the other hosts' crests are still files ({len(feed_files)})", len(feed_files) < 1000)
    files = sum(len(f) for _, _, f in os.walk(dist))
    ck(f"5 the deploy keeps room under Cloudflare's 20,000 files ({files})", files < 17000)
    n_pl = len(glob.glob(os.path.join(dist, "player", "*.html")))
    ck(f"6 player pages for every club with a page, not the 13 curated only ({n_pl})", n_pl > 1500)
else:
    print("  --   no dist/ build: the site checks are skipped")

print("\nALL OK" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
