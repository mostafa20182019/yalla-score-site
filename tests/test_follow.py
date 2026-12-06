# -*- coding: utf-8 -*-
r"""«تابع فريقك» (2026-11-19).

    python tests/test_follow.py      (from the repo root)

What it guards: the club page's button and the home page's picker and block
are [hidden] in the HTML (a crawler and a browser without storage see the
page as it was); the picker lists every club page; the block is built from
the club page's own rows and links its page; the fragment files are kept out
of the index; the script ships in app.js, keeps the choice in the browser and
hands its rows to the live layer.
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

from site_lib import follow as F            # noqa: E402
from site_lib.clubs import TEAM_PAGES       # noqa: E402
import site_lib.shell as SH                 # noqa: E402

fails = 0


def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails += 1


# 2026-11-29 (user: «احط نجمة ولما اضغط عليها يظهرلى بعض الدوريات popup واختار
# منهم الفرق المميزة لى واستغنى عن الجزء اللى تحت»): the header's star opens
# the dialog on EVERY page; the page carries its frame only, the leagues and
# clubs ride in app.js (window.__pick), once
pick = F.pick_dialog_html()
data = json.loads(F.pick_data_js()[len("window.__pick="):-1])
ck("1 the dialog is hidden in the HTML and holds no club; every club page is in the data once, inside its league",
   'id="myDlg"' in pick and " hidden>" in pick.split(">")[0] + ">" and "data-slug" not in pick
   and sorted(c[0] for g in data for c in g[2]) == sorted(tp["slug"] for tp in TEAM_PAGES), pick[:120])
ck("2 the star: in the header, drawn as the bell is, hidden until the script finds storage",
   'class="my-star head-bell" hidden' in F.STAR and 'aria-haspopup="dialog"' in F.STAR and 'aria-label="فرقك المفضلة"' in F.STAR)

blk = F.my_block_html("الأهلي", "al-ahly", "/assets/crests/x.png", "المركز 2 · 20 نقطة",
                      '<div class="mrow" data-lv>UP</div>',
                      [{"href": "/a/1.html", "title": "خبر <أول>"}, {"href": "/a/2.html", "title": "ثان"}])
# the block is SMALL (site review 2026-11-19: the first one was 433 px tall and
# pushed the day's matches off the first screen)
ck("3 the block: the club's name linked to its page, where it stands, ONE match row, ONE news line",
   'class="my-name" href="/team/al-ahly.html"' in blk and "<b>الأهلي</b>" in blk
   and '<span class="my-chip">المركز 2 · 20 نقطة</span>' in blk and blk.count('class="mrow"') == 1
   and blk.count('class="my-n"') == 1 and "ثان" not in blk)
ck("4 a news title is escaped", "خبر &lt;أول&gt;" in blk and "<أول>" not in blk)
ck("5 each block carries its own «إلغاء» control, named with its club for a screen reader",
   'data-my-x aria-label="إلغاء متابعة ' in blk and ">إلغاء</button>" in blk)
empty = F.my_block_html("مصر", "egypt", "", "", "", [])
ck("6 a club with no row, no chip and no news still gives a valid block, with nothing empty in it",
   "<b>مصر</b>" in empty and 'class="mlist"' not in empty and 'class="my-n"' not in empty
   and 'class="my-chip"' not in empty and "<img" not in empty)
ck("7 the fragment is JSON: the block, and when the club plays next", json.loads(F.my_json(blk)) == {"html": blk, "ko": ""})

js = SH.FOLLOW_JS
ck("8 the script ships in app.js", "elgoonTeam" in SH.app_js())
ck("9 the choice stays in the browser: localStorage only, and the script asks the server for nothing",
   "localStorage" in js and "fetch(" not in js
   and "XMLHttpRequest" not in js and "sendBeacon" not in js and "cookie" not in js)
ck("10 a slug is checked before it is kept or drawn", "/^[a-z0-9-]{2,40}$/" in js and "if(!ok(s)) return;" in js
   and "if(ok(s)&&out.indexOf(s)<0&&out.length<MAX) out.push(s);" in js)
ck("11 a name is written with textContent, never as HTML", "c.textContent=nameOf(s);" in js and "noteT.innerHTML" not in js
   and "b.textContent=g[1];" in js)
ck("12 a browser without storage shows nothing - and loses the «فريقي» tab too (2026-11-20)",
   js.index("t0.hidden=true; return; }") < js.index("querySelectorAll('.follow-btn')"))

club = io.open("site_src/templates/club.html", encoding="utf-8").read()
home = io.open("site_src/templates/home.html", encoding="utf-8").read()
ck("13 the club page's button and note are hidden in the HTML",
   'id="followBtn"' in club and 'data-slug="{{ slug }}"' in club
   and club.split('id="followBtn"')[1].split(">")[0].rstrip().endswith("hidden")
   and club.split('id="followNote"')[1].split(">")[0].rstrip().endswith("hidden"))
# site review 2026-11-19
ck("13b the push button sits OUTSIDE the sentence (inline it cut the link beside it in two)",
   club.index('id="followNote"') < club.index("</p>", club.index('id="followNote"')) < club.index('class="push-btn follow-push"'))
ck("13c no answer from the server can drop a followed club any more: only the reader's own tap does",
   "'gone'" not in js and js.count("drop(") == 4)       # + window.elgoonFollow.toggle (the team card's button, 2026-12-03)       # its definition, the follow button, a chip in the dialog       # its definition, the follow button, a chip on the row
ck("13d nothing of the picker is left on the home page: no row, no reserved room, no pre-paint script",
   not hasattr(F, "MY_BOOT") and not hasattr(F, "my_pick_html") and "my_boot" not in home and "my_pick" not in home
   and "myPick" not in home and "myTeam" not in home)
_shs = io.open("site_lib/shell.py", encoding="utf-8").read()
ck("14 the star sits in every page's header before the bell, and the dialog's frame in every page's foot",
   _shs.index("{_FOLLOW.STAR}{push_bell}") < _shs.index("</header>") and "{_FOLLOW.pick_dialog_html(" in _shs
   and 'class="my-star head-bell"' in SH.head("t", "d", "https://elgoon.com/") and 'id="myDlg"' in SH.foot())
hd = io.open("root-extras/_headers", encoding="utf-8").read()
ck("15 the fragments are kept out of the index", "/my/*\n  X-Robots-Tag: noindex" in hd.replace("\r\n", "\n"))
css = io.open("site_src/style.css", encoding="utf-8").read()
ck("16 [hidden] wins over the dialog's and its lists' display:flex",
   ".pick-box[hidden]{display:none}" in css and ".pick-mine[hidden]{display:none}" in css and ".mp-grp[hidden]{display:none}" in css)
ck("16b finger-sized targets: the follow button, the club chips, the league tabs, «تغيير», the push button",
   all(x in css for x in (".follow-btn{", ".mp-c{", ".pick-tab{", ".my-x{", ".follow-push{"))
   and all("min-height:44px" in css.split(sel, 1)[1].split("}", 1)[0]
           for sel in (".follow-btn{", ".mp-c{", ".pick-tab{", ".my-x{", ".follow-push{")))
ck("16c the old row's styles are gone with it", ".my-pick{" not in css and ".mp-list{" not in css and ".mp-lg{" not in css
   and "my-ask" not in css)

# the built files, when a build is at hand
dist = os.path.join(os.getcwd(), "dist")
if os.path.exists(os.path.join(dist, "my")):
    miss = [tp["slug"] for tp in TEAM_PAGES if not os.path.exists(os.path.join(dist, "my", tp["slug"] + ".json"))]
    ck("17 every club page has its fragment", not miss, str(miss))
    d = json.load(io.open(os.path.join(dist, "my", TEAM_PAGES[0]["slug"] + ".json"), encoding="utf-8"))
    ck("18 ...with clean URLs (no .html) like every page", ".html" not in d["html"] and 'class="my-lbl">فريقك<' in d["html"])
    import indexnow as _IN
    sm = _IN.sitemap_text(os.path.join(dist, "sitemap.xml"))
    ck("19 no fragment in the sitemap", "/my/" not in sm)

# user 2026-11-20: the picker's x hid it for ever («مش راضى يظهرلى تانى»)
import site_lib.follow as _F        # noqa: E402
ck("20 nothing is remembered about closing the dialog: it opens on every tap of the star",
   "sessionStorage" not in js and "elgoonPickOff" not in js and "star.addEventListener('click',function(){ open(star); });" in js)
ck("21 an old 'none' left by the first version is cleared on sight, and is no choice",
   "if(LS.getItem(KEY)==='none') LS.removeItem(KEY)" in js and "v.split(',').forEach(function(s){ if(ok(s)" in js)
ck("22 the star is revealed by the script, and filled while a club is followed",
   "star.hidden=false; star.classList.toggle('is-on',!!list().length);" in js
   and "star.classList.toggle('is-on',!!a.length)" in js)

# several clubs (user, 2026-11-26: four), chosen in the star's dialog (2026-11-29);
# ANY number since 2026-12-06 (user: «عايز اضيف اى عدد من الفرق»)
pk = F.pick_dialog_html()
css_now = io.open("site_src/style.css", encoding="utf-8").read()
ck("23 the same key holds the slugs joined by commas - any number the reader picks (the guard is above every club page): valid ones only, no club twice, a browser with one club unchanged",
   "var MAX=200;" in js and len(__import__("site_lib.clubs", fromlist=["TEAM_PAGES"]).TEAM_PAGES) < 200 and "if(ok(s)&&out.indexOf(s)<0&&out.length<MAX) out.push(s);" in js
   and "LS.setItem(KEY,a.join(','))" in js)
ck("24 no limit is ever shown: no «four», no «at most», the dialog counts his clubs without a ceiling",
   "على الأكثر" not in js and "ألغِ متابعة فريق أولًا" not in js and "'+MAX+'" not in js
   and "اختر ما تريد من الفرق من كل الدوريات." in js and "'عدد فرقك: '+a.length" in js
   and "{0,3}" not in js and "{0,199}" in js)
ck("25 a tap follows a club or drops it; the followed clubs are marked in the lists and sit on top of the dialog",
   "if(list().indexOf(s)>=0){ full=false; drop(s); }" in js
   and "c.classList.toggle('on',on); c.setAttribute('aria-pressed',on?'true':'false');" in js
   and "var c=chip(s,'mp-c on');" in js and "mine.appendChild(c);" in js
   and ".mp-c.on,.mp-c.on:hover{background:var(--green-d)" in css_now and "⭐ فرقك المفضلة" in pk)
ck("26 no block of coming matches on the home page, and the script asks for no fragment",
   "/my/" not in js and "my-add" not in js and "myTeam" not in js)
ck("27 one line in the dialog says what following gives - and never promises what this browser will not do",
   'id="myNote" class="mp-note" hidden' in pk and 'class="push-btn follow-push mp-push" hidden' in pk
   and "note.hidden=!a.length;" in js and "ستصلك إشعارات مباريات هذه الفرق." in js
   and "فعّل الإشعارات لتصلك مباريات هذه الفرق:" in js and "bell.getAttribute('aria-pressed')==='true'" in js
   and "observe(bell,{attributes:true" in js and ".mp-note[hidden]{display:none}" in css_now)
ck("27b the notifications button is in the PAGE (push_js wires every .push-btn before the dialog is filled), and only with a key",
   'class="push-btn' in F.pick_dialog_html(push=True) and "push-btn" not in F.pick_dialog_html(push=False)
   and 'id="myNote"' in F.pick_dialog_html(push=False))
ck("28 a followed club is named as its league's list named it, or as its own page did",
   "LS.setItem(KEY+'Names',JSON.stringify(m))" in js and "function nameOf(s){ return NAME[s]||names()[s]||s; }" in js)

# five leagues as the dialog's tabs, the tapped league's clubs under them
G = F.pick_groups()
ck("29 the tabs are the five leagues and «منتخبات وأندية أخرى», in that order",
   [g[0] for g in G] == ["egypt", "saudi", "england", "spain", "turkey", "other"] == [g[0] for g in data]
   and [g[1] for g in data][-1] == "منتخبات وأندية أخرى" and 'class="pick-tabs" role="tablist"' in pk)
ck("30 every club page can be followed, each in exactly one league's list",
   sorted(tp["slug"] for g in G for tp in g[2]) == sorted(tp["slug"] for tp in TEAM_PAGES)
   and [[c[0] for c in g[2]] for g in data] == [[tp["slug"] for tp in g[2]] for g in G])
ck("31 the national teams and a club of another league sit under the last button",
   {"egypt", "sudan"} <= {tp["slug"] for tp in G[-1][2]} and all(tp["league"] != "Egyptian Premier League" for tp in G[-1][2]))
ck("32 one dialog, the tapped league's list shown in it; it closes by ×, «تم», the backdrop and Escape",
   'id="myDlg" class="pick-box" role="dialog" aria-modal="true" aria-labelledby="myDlgT" hidden' in pk
   and "g.hidden=g.getAttribute('data-lg')!==k;" in js and "show('');" in js and "hint.hidden=!!k;" in js and "show(HOME[get()]" not in js
   and "if(e.target===dlg) shut();" in js and "if(e.key==='Escape'&&!dlg.hidden) shut();" in js
   and pk.count("data-dlg-x") == 2 and ".mp-grp[hidden]{display:none}" in css_now)
ck("33 the leagues and clubs ride in app.js once, before the script that reads them - no page carries the list",
   SH.app_js().count("window.__pick=") == 1 and SH.app_js().index("window.__pick=") < SH.app_js().index("G=window.__pick||[];")
   and "data-slug" not in SH.foot() and "window.__pick" not in SH.foot())
ck("34 the «فريقي» tab with no club, and an old /#pick link, open the dialog on the page he is on",
   "if(n>1) goOpen(mt); else open(mt);" in js and "if(!ok(get()) && location.hash==='#pick') open(star);" in js)
# 2026-12-03 (user: «لما بضغط على التاب دى بيجبلى اول فريق انا متابعه. انا عايز
# يفتحلى بوب اب فيها الفرق اللى انا متابعها عشان اختار افتح صفحة مين فيهم»)
ck("34b the «فريقي» tab with several clubs opens a list of them, each a link to its page; one club still opens its page at once",
   "if(n===1) return;" in js and "a.href='/team/'+s;" in js and "list().forEach(function(s){" in js.split("function goOpen(from){")[1])
ck("34c the list is its own popup, not the star's dialog (there a tap on a club drops it), with a way to that dialog",
   "go.className='lt-pop my-go'" in js and "tap(s)" not in js.split("function goOpen(from){")[1].split("if(mt) mt.addEventListener")[0]
   and "var f=goFrom; goShut(); open(f);" in js)
ck("34d the list closes on ×, the backdrop and Escape, and gives the page its scroll back",
   "if(e.target===go||e.target.closest('.lt-pop-x')) goShut();" in js and "e.key==='Escape'&&go&&!go.hidden" in js
   and "document.documentElement.classList.remove('lt-lock')" in js.split("function goShut(){")[1].split("}")[0] + "}")

# with a mouse the leagues row cannot be swiped (its scrollbar is hidden): there it
# wraps, or the leagues on the left are out of reach (user, 2026-11-30)
_css = io.open("site_src/style.css", encoding="utf-8").read()
ck("35 the leagues row wraps for a mouse, and still scrolls under a finger",
   "@media (hover:hover) and (pointer:fine){.pick-tabs{flex-wrap:wrap;overflow-x:visible}}" in _css
   and ".pick-tabs{display:flex;gap:8px;overflow-x:auto" in _css)
ck("36 a club in the «فريقي» list is a 52px row - a finger's target",
   ".my-go-a{display:flex;align-items:center;justify-content:space-between;gap:10px;min-height:52px" in _css)
print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
