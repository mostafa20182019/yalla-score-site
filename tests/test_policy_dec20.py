#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-20 (an AdSense-style read of the live site): the sources line printed
a data piece's dedup key to the reader («بيانات الجون — data:number:england:15»),
and the policy pages described a headlines section that is switched off and a
Telegram channel that is paused."""
import io
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding="utf-8")
from site_lib.articles import shown_note                     # noqa: E402

fails = []


def ck(name, ok, got=None):
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok or got is None else f"  [{got}]"))
    if not ok:
        fails.append(name)


ck("a data piece's key is not shown", shown_note("data:number:england:15") == "" and shown_note("data:minutes:zamalek:11") == "")
ck("a round piece's key is not shown", shown_note("round:france:14") == "")
ck("a real note is shown as written", shown_note("النتائج والترتيب") == "النتائج والترتيب" and shown_note(None) == "")


def src(name):
    return io.open(os.path.join(HERE, "site_src", "templates", name), encoding="utf-8").read()


for page, phrase in (("about.html", "عناوين من المصادر"), ("editorial.html", "عناوين الصحف")):
    t = src(page)
    i = t.find(phrase)
    ck(f"{page}: the headlines line is written only while the section is on",
       i > 0 and "{% if show_headlines %}" in t[:i] and "{% endif %}" in t[i:])
ck("terms.html no longer speaks of the headlines section", "عناوين الصحف" not in src("terms.html"))
ck("editors.html links Telegram only when it is handed an address", "{% if tg_channel_url %}" in src("editors.html"))
st = io.open(os.path.join(HERE, "site_pages", "static.py"), encoding="utf-8").read()
ck("the contact and editors pages get the channel only while it posts",
   st.count("tg_live()") == 2 and "tg_url=TG_CHANNEL_URL" not in st and "tg_channel_url=TG_CHANNEL_URL" not in st)
ck("the policy pages are told whether the headlines section is on", st.count("show_headlines=SHOW_HEADLINES") == 2)

print("\n" + (f"{len(fails)} FAILED" if fails else "ALL OK"))
sys.exit(1 if fails else 0)
