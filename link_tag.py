# -*- coding: utf-8 -*-
"""Which post brought the visit? (2026-12-03, item 24 of the review; open
since 11-20 as «visits by post kind»).

The page posted about 280 times in a week and Facebook sent about 1,040 visits
in two - and nobody could say which KIND of post they came from: Graph returns
no per-post number here (growth_kpi: «no data returned»), and every caption
carried a bare link.

So every link to the site in a caption carries `?f=<kind>`. The Worker counts
the visit under that name (worker.js visitKind -> /e/stats.json as `f:<kind>`)
and serves the page as it is; the page's canonical never carries the mark, so
search engines see one address.

    tag_url("https://elgoon.com/m/12", "goal")          -> .../m/12?f=goal
    tag_url("https://elgoon.com/calc/egypt#r=10", "x")  -> .../calc/egypt?f=x#r=10
    tag_text(caption, "match-facts")                    -> every site link in it

A link that already carries a mark keeps it, and a file (an image, /media/,
/assets/, /og/) is never marked. The kind is short, lower-case and plain
(KIND_RE) - the Worker counts only the names in its own list.
"""
import re

SITE_HOST = "elgoon.com"
KIND_RE = re.compile(r"^[a-z0-9-]{1,24}$")
_URL = re.compile(r"https://elgoon\.com(?:/[^\s<>\"'«»،؛]*)?")
_FILE = re.compile(r"^/(?:media|assets|og|sq|pi|e)/|\.(?:jpg|jpeg|png|webp|svg|mp4|json|xml|txt)(?:[?#]|$)", re.I)


def tag_url(url, kind):
    if not url or not KIND_RE.match(kind or ""):
        return url
    m = re.match(r"^(https://elgoon\.com)(/[^?#]*)?(\?[^#]*)?(#.*)?$", url)
    if not m:
        return url
    base, path, query, frag = m.group(1), m.group(2) or "/", m.group(3) or "", m.group(4) or ""
    if _FILE.search(path) or re.search(r"(?:^\?|&)f=", query):
        return url
    return f"{base}{path}{query + '&' if query else '?'}f={kind}{frag}"


def tag_text(text, kind):
    """Every link to the site inside a caption, marked. Trailing punctuation
    that is not part of the address («.» at a sentence's end) stays outside."""
    if not text or not KIND_RE.match(kind or ""):
        return text

    def sub(m):
        url = m.group(0)
        tail = ""
        while url and url[-1] in ".,:;!?)":
            tail, url = url[-1] + tail, url[:-1]
        return tag_url(url, kind) + tail
    return _URL.sub(sub, text)
