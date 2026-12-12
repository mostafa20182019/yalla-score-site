"""Site settings: name, domain, contact, editor, ad ids, feature switches, the
paths of data/ dist/ site_src/ and the build's reference date.

IMPORTANT: SITE_BASE is the public URL every canonical / Open Graph /
sitemap link is built from.

Moved verbatim out of build_site.py (2026-09-26, tools/move_names.py):
source and comments exactly as they were there. Edit here; build_site
imports these back under the same names."""
import datetime
import io
import json
import os


# ---------------------------------------------------------------- config
SITE_BASE = "https://elgoon.com"  # custom domain on the Cloudflare Worker (elgoon.com since 2026-11-04, yallascore.site 2026-08-03 -> 11-04)
# our former hosts: an absolute link to one of them inside stored content
# (article bodies, image URLs) is rewritten to SITE_BASE at the output choke
# point (shell.write), so no page sends a reader through the 301
OLD_SITE_BASES = ("https://yallascore.site", "https://old-credit-e926.mustafa-abdelsalam95.workers.dev")
SITE_NAME = "الجون"
SITE_TAGLINE = "أخبار ونتائج كرة القدم"
SITE_DESC = "الجون — أخبار كرة القدم ونتائج المباريات ومواعيد البطولات بالعربية."
LOCALE = "ar_AR"
BUILD_DATE = os.environ.get("BUILD_DATE", "")  # pass a date; else today isn't used in content
# --- Google AdSense (fill these AFTER AdSense approves your site, then rebuild) ---
# 1) ADSENSE_CLIENT: your publisher id, e.g. "ca-pub-1234567890123456"
# 2) ADSENSE_SLOT:   the ad-unit slot id from AdSense, e.g. "1234567890"
# While either is empty, a tidy "مساحة إعلانية" placeholder is shown instead.
# NOTE: AdSense usually requires your OWN domain (a *.workers.dev subdomain is
# typically not approved) + a Privacy Policy page.
ADSENSE_CLIENT = "ca-pub-3080285229612776"
ADSENSE_SLOT = ""
ADSENSE_SLOT_TOP = ""   # mobile top-banner unit id (leave empty for placeholder)
# Optional contact email shown on the Privacy Policy page (leave "" to omit).
CONTACT_EMAIL = "yallascore.eg@gmail.com"
# Facebook page «الجون» — numeric id URL always resolves; swap for the
# vanity URL (facebook.com/<username>) once the page has one.
FB_PAGE_URL = "https://www.facebook.com/104238901487012"
# the owned Telegram channel (created by the user 2026-09-22; tg_post.py
# posts every new article to it after deploy, same machinery as Facebook)
TG_CHANNEL_URL = "https://t.me/yallascore"
# the WhatsApp channel (item 59 of the rival-sites review, 2026-12-03). Empty =
# no link anywhere. The owner opens the channel and writes its address here
# (https://whatsapp.com/channel/...); posting to it is by hand.
WA_CHANNEL_URL = ""
# Every profile that IS «الجون» elsewhere - the `sameAs` of the Organization
# in the home page's and every article's JSON-LD (SEO review 2026-11-19: one
# entity under one name). A new account (YouTube, TikTok, ...) = its URL added
# to EXTRA_PROFILES, nothing else. Only accounts that exist and carry the
# site's name and link: a dead or wrong URL here misleads the search engine.
EXTRA_PROFILES = []
# The Telegram channel is OUT of this list while it is paused (the owner,
# 2026-11-13: tg_post.CHANNEL_PAUSED) - it posts nothing and still carries
# the old name (SEO review 2026-12-12). When he resumes it, it comes back
# here. The footer's link to it is a separate thing and is not touched.
SAME_AS = [FB_PAGE_URL] + EXTRA_PROFILES
# Web push (2026-09-27): the PUBLIC half of the VAPID key pair (base64url, 87
# characters, starts with "B"). Public by design - every browser that
# subscribes is handed it. The PRIVATE half is the GitHub secret
# VAPID_PRIVATE_KEY and is read only by push_send.py. Empty = the feature is
# DARK: no bell, no manifest link, no script, no article line, no privacy
# paragraph (the CSS, the icons, sw.js and the manifest file still ship - inert
# without the markup that uses them). Generate the pair with
# `python push_send.py --keygen`.
VAPID_PUBLIC_KEY = "BLYSfMfwaTluBFQF5Pp5dzHOKQrTqIapzK8MX8aMKIKG5G388F9462J2NRI7SBo-KUA6MWm74IioPmsOcHZ9RB4"
# Editorial identity shown on /editors.html and in every article byline.
EDITOR_NAME = "مصطفى عبدالسلام"
EDITOR_ROLE = "مدير التحرير"
EDITOR_EMAIL = CONTACT_EMAIL
# The bylines Google reads as a faceless publisher. An article carrying one of
# these is signed by the named editor instead (2026-09-15): a person who can be
# looked up, mailed and held responsible is the E-E-A-T signal a generic «فريق
# التحرير» never gives, and it was one of the two decisions left open after the
# content rejection. Rendering-level on purpose — the 466 stored rows are not
# rewritten, so this is one constant away from being undone.
# the old name too: articles signed before the rebrand (2026-11-04) say it
GENERIC_BYLINES = (SITE_NAME, "فريق التحرير", "فريق الجون", "يلا سكور", "فريق يلا سكور", "")
# 2026-10-07, user decision (reverses the 2026-09-15 one above): EVERY article
# is signed «فريق التحرير» - the generic bylines AND the editor's own name,
# which the AI prompts store in `author`. Still rendering-level: no row is
# rewritten; set BYLINE_TEAM = "" to go back to signing with EDITOR_NAME. The
# schema author becomes the site's editorial team (an Organization) - a
# Person entity named «فريق التحرير» would be a false statement. /editors and
# /about still name the editor; only the article signature changed.
BYLINE_TEAM = "فريق التحرير"
# «منذ X» after the byline (2026-10-07, user: «احذف التوقيت اللي هنا منذ 15
# ساعة»): off on cards, the FotMob blocks, the archives, /insights and the
# article header (which keeps its date). True brings it back everywhere.
# The related-articles and club-news lists keep their «(منذ X)».
# Same day, «وشيل التاريخ»: the article header shows the byline only - no
# publish date, no «آخر تحديث» (site_src/templates/article.html). The dates
# stay in the NewsArticle schema (datePublished / dateModified) for Google.
BYLINE_RELTIME = False
# The home page's lead story, pinned (2026-10-07, user: «ثبّت المقال ده في
# المكان ده حتى لو نزل أخبار جديدة»): the article stays the big card of
# «الأكثر تداولًا» until `until` (Cairo time), then the newest story takes the
# place again by itself - a match preview must not outlive its match.
# None = no pin. Only a listed (non-thin) article can be pinned.
HOME_PIN = {"article_id": "687", "until": "2026-10-12T00:00:00+03:00"}
# Cloudflare Web Analytics (cookie-less page views / referrers / top pages).
# Paste the 32-char token from Cloudflare -> Analytics & Logs -> Web Analytics
# -> Add a site (manual install). Empty = no beacon in the pages.
CF_ANALYTICS_TOKEN = ""
# Feature switches. Flip to True to bring a section back (nav tab, footer link,
# home teaser, its page, and sitemap entry all follow this flag automatically).
SHOW_VIDEOS = False
SHOW_REELS = False
# aggregated press headlines OFF for the AdSense review (2026-08-30, user
# decision): copied titles + outbound links are the site's weakest
# originality signal. The home slot shows a deeper grid of OUR articles
# instead. fetch_data.py still refreshes headlines.json (editorial tasks
# read the RSS separately) — this flag only gates the DISPLAY.
SHOW_HEADLINES = False
# stats live inside the /matches league view now (2026-08-19, user request);
# the standalone page still builds (old links don't 404) but is unlinked,
# out of the sitemap, and noindexed. Flip to True to bring it back.
SHOW_STATS_PAGE = False
# THE PREDICTIONS SWITCH (user, 2026-10-25: «عايز نوقف نموذج التوقعات من الموقع
# بشكل كامل، هنبقى نرجعله بعدين. مش عايز أي حاجة تخص التوقعات على الموقع ولا في
# بوستات الفيس القادمة»). False = nothing about predictions is SHOWN or POSTED:
# no nav tab, no /analysis or /predictions pages (302 to /matches, temporary on
# purpose), no prediction block on match pages or the home, the prediction parts
# of existing articles hidden at render time (the stored text is untouched),
# match_brief gives previews no prediction, article_put refuses prediction
# wording, fb_post/tg_post never carry it. The MODEL STILL RUNS in the build and
# keeps freezing its log, so the record stays continuous for the day this comes
# back. True brings every surface back at once - see site_lib/pred_off.py.
PREDICTIONS_ON = False
# Generic fallback thumbnails (our own SVGs in media/, no licensing worries)
# for headline cards whose source page offers no og:image.
PLACEHOLDER_IMGS = ["/media/ph-pitch.svg", "/media/ph-ball.svg"]
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root (this file is site_lib/config.py)
DATA = os.path.join(HERE, "data")
DIST = os.path.join(HERE, "dist")
# The page CSS and the <script>/<div> snippets live in site_src/ as real
# files (2026-09-25, slice 1 of the build_site split) - edit them there,
# not here. Read once at import; universal newlines, so a Windows checkout
# (CRLF) builds byte-for-byte the same site as the Linux runner.
SITE_SRC = os.path.join(HERE, "site_src")
def _src(rel):
    with io.open(os.path.join(SITE_SRC, rel), encoding="utf-8") as f:
        return f.read()


# A side the feed names like another team, per competition. Al Hilal's side in
# the Sudanese league carries the first team's name and id, but it is the
# reserves while the first team plays the Champions League abroad (2026-12-05:
# both «played» on one day, 15:00 at home and 21:00 in Morocco). The user's
# word: «غيّر الاسم إلى الهلال (الرديف) في الدوري السوداني». Renamed where the
# data is READ, so every page and card built from it says the same; the day
# the first team returns to the league, delete the line.
FEED_NAMES = {"Sudan Premier League": {"الهلال السوداني": "الهلال (الرديف)"}}
_NAME_KEYS = ("home", "away", "team")
# players the feed gives in Latin letters only (youth tournaments have no
# Arabic names there) - exact feed spelling -> Arabic, any competition.
# User 2026-12-12: «صلح اسم اللاعب الإنجليزي في صفحة هدافي كأس العالم
# للناشئين» - the nine names on /scorers/u17-world-cup. Add a name here
# when it shows on a page; a name not listed stays as the feed gives it.
PLAYER_NAMES = {
    "Alan Alcaraz": "آلان ألكاراز",
    "Facundo Salinas": "فاكوندو ساليناس",
    "Jacopo Landi": "ياكوبو لاندي",
    "Juan Cruz Policella": "خوان كروز بوليسيلا",
    "Lucas Emanuel": "لوكاس إيمانويل",
    "Maki Kitahara": "ماكي كيتاهارا",
    "Pablo Barreiro": "بابلو باريرو",
    "Rodrigo Júnior": "رودريغو جونيور",
    "Zhao Songyuan": "تشاو سونغ يوان",
    "Songyuan Zhao": "تشاو سونغ يوان",
}
_PLAYER_KEYS = ("name", "player", "assist")


def _feed_names(o, comp=None):
    """Apply FEED_NAMES in place to rows (home/away/team) of a competition -
    a row's own `competition`, or the one of the entry that holds it."""
    if isinstance(o, dict):
        c = o.get("competition")
        comp = c if isinstance(c, str) else comp
        fix = FEED_NAMES.get(comp or "")
        for k, v in o.items():
            if fix and k in _NAME_KEYS and isinstance(v, str):
                o[k] = fix.get(v, v)
            elif k in _PLAYER_KEYS and isinstance(v, str) and v in PLAYER_NAMES:
                o[k] = PLAYER_NAMES[v]
            elif isinstance(v, (dict, list)):
                _feed_names(v, comp)
    elif isinstance(o, list):
        for v in o:
            _feed_names(v, comp)
    return o


def load(name):
    """Load a SQLcl `set sqlformat json` export -> list of row dicts (tolerant)."""
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return []
    try:
        with open(p, encoding="utf-8") as f:
            doc = json.load(f)
        return _feed_names(doc["results"][0]["items"])
    except Exception as e:
        print("  ! could not parse %s (%s) - skipping" % (name, e))
        return []


REF_TODAY = datetime.date.today().isoformat()  # machine clock (the sandbox is set to Jul 2026)
# Articles shorter than this are UNLISTED: the page stays online at the same
# URL, but it is noindexed, left out of the sitemap / news sitemap / RSS, and
# dropped from every listing on the site (home blocks, /news archives, club
# pages, match pages, related-article blocks).
#
# Raised 200 -> 300 on 2026-09-06 (user decision). He asked whether to DELETE
# the old archive instead; the numbers said no: 60 of these articles have a
# live Facebook post pointing at them and 35 are linked from another article,
# so deleting breaks our main traffic channel — while buying nothing back,
# since Search Console had 499/500 of them as "discovered, not indexed" anyway.
# Unlisting shows Google and a browsing reviewer exactly what deletion would,
# keeps the URL working for anyone arriving from an old post, and is reversible.
# 294 of 355 articles are under the new bar; upgrade-articles.yml rewrites 5/day
# to the 500-700-word standard and each one crosses back on its own.
ARTICLE_MIN_WORDS = 300

# <h2> headings the site no longer shows (2026-10-07, user decision: «شيل كلمة
# لماذا يهم الخبر بس، سيبلي المحتوى اللي تحتها»). Only the heading goes - its
# paragraphs stay and read as the end of the section before it. The bodies in D1
# keep the heading; the build drops it before anything reads the body (page,
# RSS, match-page embeds), so emptying this tuple brings it back without
# touching a single stored article. The two article prompts no longer write it.
# 446 of 625 bodies had it then.
DROP_HEADINGS = ("لماذا يهم الخبر؟",)
NEWLINE = chr(10)
