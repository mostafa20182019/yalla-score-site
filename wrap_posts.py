#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""«حصاد <year>» on Facebook: one hand-posted text a club (review of
2026-12-31, item 35).

    python wrap_posts.py              # write drafts/fb/wrap-<year>-<slug>.txt
    python wrap_posts.py --dry        # print them, write nothing
    python wrap_posts.py --only al-ahly

Run it AFTER `python year_wrap.py` (the year's last matches are played on 31
December). Every sentence is one of the page's own (site_lib/yearwrap.facts),
so a post says nothing /wrap/<year>/<slug> does not; the link carries ?f=wrap
so its visits are counted apart.

Nothing here posts. The owner reads each file and posts it himself with the
fb-post workflow, input `text` = the file's name without .txt - a file posts
once (the store key "text" / <name>).
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SITE = "https://elgoon.com"
OUT = os.path.join(HERE, "drafts", "fb")
# the page's opening four sentences are the year in numbers; of the rest a
# post takes this many, the ones a supporter repeats
EXTRA = 3
# posting order for 1-4 January, the clubs with most readers first
ORDER = ("al-ahly", "zamalek", "pyramids", "al-hilal-saudi", "al-nassr", "real-madrid", "barcelona",
         "liverpool", "arsenal", "man-city", "man-united", "chelsea", "al-hilal-sudan", "trabzonspor")


def post_text(name, slug, year, w, tag=None):
    from site_lib import yearwrap as YW
    f = YW.facts(name, year, w, over=YW.year_over(year))
    lines = [f"🗓️ حصاد {year}: {name}", ""] + f[:4] + f[4:4 + EXTRA]
    to = ("لل" + name[2:]) if name.startswith("ال") else ("ل" + name)
    lines += ["", f"ما أفضل مباراة {to} في {year}؟ اكتبها في التعليقات.", "",
              f"حصاد {name} كاملًا مباراة بمباراة: {SITE}/wrap/{year}/{slug}?f=wrap",
              " ".join(x for x in ("#الجون", f"#حصاد_{year}", tag) if x)]
    return "\n".join(lines) + "\n"


def drafts(only=None):
    """[(file name, text)] for every club whose year can be computed."""
    from site_lib import yearwrap as YW
    from site_lib.clubs import TEAM_PAGES
    year, clubs, goals = YW.load()
    names = {tp["slug"]: tp["name"] for tp in TEAM_PAGES}
    out = []
    for slug in sorted(clubs, key=lambda s: (ORDER.index(s) if s in ORDER else len(ORDER), s)):
        if only and slug != only or slug not in names:
            continue
        w = YW.compute(clubs[slug].get("games"), clubs[slug].get("id"), goals)
        if not w:
            continue
        tag = "#" + names[slug].replace(" ", "_")
        out.append((f"wrap-{year}-{slug}", post_text(names[slug], slug, year, w, tag)))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    got = drafts(a.only)
    if not got:
        print("no club's year on file - run year_wrap.py first"); return 1
    for name, text in got:
        if a.dry:
            print(f"----- {name}.txt\n{text}")
            continue
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, name + ".txt"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print(f"wrote drafts/fb/{name}.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
