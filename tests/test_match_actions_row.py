# -*- coding: utf-8 -*-
"""The match page's own buttons stand in ONE short row (user, 2027-01-01:
follow, share, picture and the club's notifications line took a third of a
phone's screen): «✓ فريقك», a bell, a camera with «صورة», «مشاركة».

    python tests/test_match_actions_row.py     (from the repo root)
"""
import io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
fails = 0
def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    fails += not cond
def src(p):
    return io.open(p, encoding="utf-8").read()

from site_lib import shell as S
S.VAPID_PUBLIC_KEY = S.VAPID_PUBLIC_KEY or "k"
club = {"slug": "zamalek", "name": "الزمالك", "live": True}
chip, line = S.push_cta(club, chip=True), S.push_cta(club)
ck("the bell is the club's own button, with its words kept for a screen reader",
   'class="push-cta push-chip" hidden data-slug="zamalek"' in chip and "<svg" in chip
   and '<span class="push-lbl sr-only">فعّل إشعارات الزمالك</span>' in chip and "تصلك أولًا بأول" not in chip)
ck("an article keeps its full line", "تصلك أولًا بأول" in line and "push-chip" not in line)
t = src("site_src/templates/match.html")
row = t[t.index('<div class="a-act mp-act">'):]
row = row[:row.index("</div>")]
ck("the bell stands inside the row, and the page has it once", "{{ push_cta }}" in row and t.count("{{ push_cta }}") == 1)
ck("the picture button is a camera and «صورة», its full name kept as its label",
   '{{ shot_cam }}<span>صورة</span>' in row and 'aria-label="{{ shot_label }}"' in row)
f = src("site_src/snippets/follow_js.html")
ck("«✓ فريقك» on the match page only, and what a tap does is in the button's name",
   "b.closest('.mp-act')" in f and "brief?'✓ فريقك':'✓ فريقك · إلغاء المتابعة'" in f and "'إلغاء متابعة '+nm" in f)
css = src("site_src/style.css")
ck("the bell is a full tap target", ".push-chip .push-cta-btn{display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px" in css)
ck("a hidden bell takes no room", ".push-cta.push-chip[hidden]{display:none}" in css)
ck("inside an app the bell is a sentence on its own line", "c0.classList.add('push-inapp')" in src("site_src/snippets/push_js.html")
   and ".push-chip.push-inapp{flex-basis:100%" in css)
pj = src("site_src/snippets/push_js.html")
ck("the bell shows only while it adds something: club followed, no notifications yet, state known",
   "if(chip)cta.hidden=!(known&&!isOn&&aim());" in pj and "if(!two)return !!ctaSlug&&F().has(ctaSlug);" in pj
   and "isOn=on;known=true;chipShow();" in pj and "if(cta&&!chip){var pv=1;" in pj)
# two clubs with pages (user, 2027-01-01: النصر - الهلال offered الهلال alone)
ck("a follow button for each club with a page", "{% for c in follows %}" in row and "{% if lead %}" not in t)
ck("with two, each button carries its own short name, followed or not",
   'data-short="{{ c.short }}"' in row and "sh ? (on?'✓ ':'⭐ ')+sh" in f)
both = S.push_cta(club, chip=True, other={"slug": "al-ahly", "name": "الأهلي"})
ck("still one bell, which knows both clubs",
   both.count("<button") == 1 and 'data-slug2="al-ahly" data-name2="الأهلي"' in both and "data-slug2" not in chip)
ck("the placeholder rule is still the stylesheet's last", css.rstrip().endswith('img[src*="/media/ph-"]{object-fit:contain;object-position:50% 50%;background:#1f94d3}'))
print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
