# -*- coding: utf-8 -*-
"""A link in an article to a match page that does not exist is not a link
(SEO review 2026-12-03).

Article 1274 (indexed) links «مباراة أنجولا ومصر يوم 24 مارس 2027» to
/m/4899527 - a match four months away, outside the day window, with no page
yet: a 404 from our own article. The writer links what the brief names, and a
match page exists only for the archive and the window, so this will happen
again with every far fixture.

The build's last step reads the article pages it wrote and UNWRAPS any
`<a href="/m/<id>">` whose page is not in dist/m/: the words stay, the link
goes. When the match enters the window its page is built and the same link
is left alone again - nothing is stored, nothing is edited in the article.
"""
import os
import re

_A = re.compile(r'<a\b[^>]*\bhref="/m/(\d+)(?:\.html)?(?:[#?][^"]*)?"[^>]*>(.*?)</a>', re.S)


def unwrap(html, has_page):
    """(html with the dead match links unwrapped, how many)."""
    n = 0

    def sub(m):
        nonlocal n
        if has_page(m.group(1)):
            return m.group(0)
        n += 1
        return m.group(2)
    return _A.sub(sub, html), n


def fix_articles(dist):
    """Unwrap dead /m/ links in every dist/a/*.html. Returns (links, pages)."""
    folder, mdir = os.path.join(dist, "a"), os.path.join(dist, "m")
    if not os.path.isdir(folder):
        return 0, 0
    pages = {f[:-5] for f in os.listdir(mdir) if f.endswith(".html")} if os.path.isdir(mdir) else set()
    links = touched = 0
    for f in os.listdir(folder):
        if not f.endswith(".html"):
            continue
        p = os.path.join(folder, f)
        with open(p, encoding="utf-8", newline="") as fh:
            html = fh.read()
        if 'href="/m/' not in html:
            continue
        out, n = unwrap(html, lambda i: i in pages)
        if n:
            with open(p, "w", encoding="utf-8", newline="") as fh:
                fh.write(out)
            links += n
            touched += 1
    return links, touched
