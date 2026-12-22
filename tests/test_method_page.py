"""«كيف نحسب» (/method), 2026-12-22.

The match pages carried the same explanatory sentences under every section;
an AdSense-style read found ~10 of them word for word on 24-30 of 30 pages.
They live once on /method now and a section keeps a short link.

    python tests/test_method_page.py
"""
import glob, io, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.stdout.reconfigure(encoding="utf-8")
from site_lib import method, shell          # noqa: E402

bad = []


def ck(name, ok, info=""):
    print(("ok   " if ok else "FAIL ") + name + (f"  {info}" if not ok and info else ""))
    if not ok:
        bad.append(name)


def read(p):
    return io.open(p, encoding="utf-8").read()


tpl = read("site_src/templates/method.html")
ids = set(re.findall(r'<h2 id="([^"]+)"', tpl))
ck("1 every link the match pages show has its section on /method",
   set(method.LINKS) <= ids, sorted(set(method.LINKS) - ids))
ck("2 how() points at the page and the section",
   method.how("xg") == f'<a class="how" href="/method.html#xg">{method.LINKS["xg"]}</a>')

# the sentences that were repeated: none of them is written by the page code any more
OLD = ("تقيس جودة الفرص", "يُحسب من التشكيلات السابقة", "لا نخمّن السبب",
       "توضع عند نهاية الشوط", "الأرقام محسوبة من نتائج الموسم",
       "مقارنة بين التشكيلين الأساسيين فقط", "من إحصائيات المباراة وأحداثها")
left = [(os.path.basename(f), s) for f in glob.glob("site_lib/*.py") + glob.glob("site_pages/*.py")
        for s in OLD if s in read(f)]
ck("3 no page module writes one of the old fixed notes", not left, left)
ck("4 /method itself says each of them once",
   all(tpl.count(s) == 1 for s in ("جودة الفرص", "نهاية الشوط", "نخمّن السبب", "60%", "التشكيلين الأساسيين فقط")))
ck("5 the old name is off the page, and no prediction is promised",
   "يلا سكور" not in tpl and "التوقع" not in tpl)
ck("6 the footer links it", '/method.html' in shell.foot())

if os.path.exists("dist/method.html"):
    page = read("dist/method.html")
    ck("7 built: indexable, with its own canonical",
       "noindex" not in page and 'rel="canonical" href="https://elgoon.com/method' in page)
    ms = sorted(glob.glob("dist/m/*.html"))[-200:]
    hit = [os.path.basename(f) for f in ms if any(s in read(f) for s in OLD)]
    ck("8 built: none of the last 200 match pages carries an old note", not hit, hit[:5])
    ck("9 built: match pages link the page", sum('class="how"' in read(f) for f in ms) > 20)
    sm = "".join(read(f) for f in glob.glob("dist/sitemap*.xml"))
    ck("10 built: /method is in the sitemap", "/method" in sm)

print(f"\n{'FAILED: ' + str(bad) if bad else 'all passed'}")
sys.exit(1 if bad else 0)
