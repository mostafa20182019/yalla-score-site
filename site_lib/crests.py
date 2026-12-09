"""Club crests mirrored into assets/crests (git-tracked cache under
assets-src/crests) and the competition icons.

Moved verbatim out of build_site.py (2026-09-26, tools/move_names.py):
source and comments exactly as they were there. Edit here; build_site
imports these back under the same names."""
import os
import re
from site_lib.competitions import COMP_LOGO
from site_lib.config import HERE
from site_lib.names import _crest_name, comp_emoji
from site_lib.text import esc


# ---- crest mirroring ---------------------------------------------------
# football-data's crest host has had TLS/outage problems (2026-07-27: broken
# certificate chain -> every badge vanished). Mirror each crest into
# assets/crests/ once and serve it from our own domain; keep a cache next to
# the sources so rebuilds don't re-download, and fall back to the remote URL
# if a download ever fails.
CRESTS_CACHE = os.path.join(HERE, "assets-src", "crests")
_CREST_MAP = {}          # remote url -> "/assets/crests/<file>"
_CREST_FAILS = [0]       # give up quickly when the crest host is unreachable
_CREST_FAIL_LIMIT = 3

# 2026-12-09: the feed's images (player faces and club / competition
# crests - 8,431 of the 8,549 mirrored files) are no longer copied into the
# deploy. Cloudflare's free plan takes 20,000 files and the site stood at
# 18,655, which left no room for player pages of every club (user: «عايز
# ازود عدد صفحات اللاعيبة» -> «الشعارات من الـ Worker»). The page names
# /im/<kind>/<size>/<version>/<id>; worker.js rebuilds the exact feed URL
# from it and the edge keeps the image a month, like /pi/. The build still
# downloads each image into CRESTS_CACHE: the card renderers draw from it.
# Crests from any other host stay files under /assets/crests/.
_IM_RE = re.compile(
    r"^https://imagecache\.365scores\.com/image/upload/f_png,w_(64|68),h_(64|68),c_limit,"
    r"q_auto:eco,dpr_2,d_(Athletes:default|Competitors:default1|Competitions:default1)\.png/"
    r"(?:v(\d{1,6})/)?(Athletes|Competitors|Competitions)/(\d{1,9})$")
_IM_KIND = {"Athletes": ("a", "Athletes:default"), "Competitors": ("t", "Competitors:default1"),
            "Competitions": ("c", "Competitions:default1")}


def worker_image(url):
    """The /im/ path of a feed image, or None when the URL is not one the
    Worker rebuilds byte for byte (worker.js feedImageUrl)."""
    m = _IM_RE.match(url or "")
    if not m or m.group(1) != m.group(2) or _IM_KIND[m.group(5)][1] != m.group(3):
        return None
    return f"/im/{_IM_KIND[m.group(5)][0]}/{m.group(1)}/{m.group(4) or 0}/{m.group(6)}"


def local_crest(url):
    """Return a site-local path for a remote crest (downloading it if needed).
    Falls back to the original URL when the download isn't possible."""
    if not url or not url.startswith("http"):
        return url
    if url in _CREST_MAP:
        return _CREST_MAP[url]
    im = worker_image(url)
    name = _crest_name(url)
    cached = os.path.join(CRESTS_CACHE, name)
    if not os.path.exists(cached):
        if _CREST_FAILS[0] >= _CREST_FAIL_LIMIT:
            _CREST_MAP[url] = im or url      # host looks down; stop hammering it
            return _CREST_MAP[url]
        try:
            import urllib.request, ssl
            os.makedirs(CRESTS_CACHE, exist_ok=True)
            req = urllib.request.Request(url, headers={"User-Agent": "yalla-score/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=8) as r:
                    data = r.read()
            except Exception:
                # some crest hosts ship a broken cert chain; we're only fetching
                # public logo images, so retry without verification rather than
                # leaving the site with no badges at all
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                with urllib.request.urlopen(req, timeout=8, context=ctx) as r:
                    data = r.read()
            if not data:
                raise ValueError("empty")
            with open(cached, "wb") as f:
                f.write(data)
        except Exception as e:
            _CREST_FAILS[0] += 1
            if _CREST_FAILS[0] <= _CREST_FAIL_LIMIT:
                print(f"  ! crest download failed ({url}): {e}")
                if _CREST_FAILS[0] == _CREST_FAIL_LIMIT:
                    print("  ! crest host unreachable - using remote URLs for the rest")
            _CREST_MAP[url] = im or url      # keep remote url as fallback
            return _CREST_MAP[url]
    _CREST_MAP[url] = im or "/assets/crests/" + name
    return _CREST_MAP[url]


def comp_icon(name):
    url = COMP_LOGO.get(name)
    if url:
        return f'<img class="lg-logo" src="{esc(local_crest(url))}" alt="" width="22" height="22" loading="lazy">'
    return f'<span class="lg-ico">{comp_emoji(name)}</span>'
