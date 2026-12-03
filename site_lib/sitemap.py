# -*- coding: utf-8 -*-
"""Which sitemap file a page belongs to (site_pages/files.py writes them)."""
# the sitemap's files: (name, the path prefixes it takes). The first that
# matches wins; "pages" takes what is left. «news» is taken by the Google-News
# sitemap (sitemap-news.xml), so the articles' file is «articles».
SITEMAP_PARTS = (
    ("matches", ("/m/",)),
    ("articles", ("/a/", "/news", "/insights", "/headlines")),
    ("clubs", ("/team/", "/h2h/")),
    ("leagues", ("/standings/", "/scorers/", "/fixtures/", "/calc/", "/numbers/", "/analysis", "/leagues", "/stats")),
    ("pages", ()),
)


def sitemap_part(u):
    for k, pre in SITEMAP_PARTS:
        if any(u.startswith(p) for p in pre):
            return k
    return "pages"
