"""Clubs: the curated scope, the ticker, the club pages, the Arabic spellings, legends.

Moved verbatim out of build_site.py (slice 2, 2026-09-25) - the source
text and its comments are exactly what they were there. Edit here;
build_site imports these back under the same names."""

# a scope is None (any competition), one competition name, or a tuple of
# names — the Egyptian clubs must count in Africa too (CAF CL, 2026-09-02),
# while bare "الأهلي" must still never match Saudi Al-Ahli
EGY_SCOPE = ("Egyptian Premier League", "CAF Champions League",
             "CAF Confederation Cup",      # 2026-10-17: الزمالك / بيراميدز play in it
             "Egypt Cup", "Egyptian League Cup")   # the Egyptian cups (2026-11-03)

# The Egyptian NATIONAL team (user ask 2026-09-27: its matches in the ticker
# and its live match on the home card). A tuple scope of the national-team
# competitions we actually fetch - add AFCON finals / World Cup qualifiers here
# the day fetch_data.py fetches them. The scope is what keeps the token safe:
# "مصر" is a SUBSTRING of "المصري" (Al Masry), and a club never plays in these.
NT_SCOPE = ("Africa Cup of Nations Qualification",)

# Al Hilal of Omdurman (user, 2026-11-13: «جمهوري اللي بيزيد على الفيس بيكون من
# السودان، عايز اهتم بالكرة السودانية» → «ضيف الهلال»). 365scores names it
# «الهلال السوداني» (competitor 12778), which no other club carries - the
# Saudi club is the bare «الهلال», هلال الساحل / هلال الفاشر are other clubs -
# and every matcher compares an Arabic token EXACTLY. The scope is the
# competitions we fetch it in: the CAF Champions League group stage (with
# بيراميدز, from 27 Nov 2026). Add the Sudanese league here the day
# fetch_data.py fetches it (365scores 5481; its 2026-27 season had no
# fixtures in the feed on 2026-11-13).
#
# 2026-12-05: the league is OUT of the club's scope again. The feed gives the
# side Al Hilal fields in the Sudanese league the first team's own name and id
# (12778), but that side is the reserves while the first team plays the
# Champions League abroad: on 5 Dec the feed had «الهلال السوداني» at 15:00 in
# the league AND at 21:00 in Morocco, and the form post mixed the two (a 4-0
# league win in the first team's run, a reserve match as its next match).
# The league keeps its own pages and table; the club's own lines (page, form,
# next match, cards, notifications, reels) are the first team only.
SUDAN_SCOPE = ("CAF Champions League",)

# The two Saudi clubs (user, 2026-12-28: «ضفلى الهلال السعودى والنصر السعودى
# للفرق المميزة»). The feed names them with the bare «الهلال» / «النصر»
# (competitors 5457 and 7549); the scope is what keeps the names theirs: the
# Libyan league has a «الهلال» and an «النصر» of its own, the Sudanese club is
# «الهلال السوداني» in the CAF Champions League.
KSA_SCOPE = ("Saudi Pro League", "Saudi King Cup", "AFC Champions League Elite")

TICKER_TEAMS = [
    ("Real Madrid", None), ("FC Barcelona", None), ("Manchester United", None),
    ("Manchester City", None), ("Arsenal FC", None), ("Liverpool FC", None),
    ("Chelsea FC", None),
    ("الأهلي", EGY_SCOPE),
    ("الزمالك", EGY_SCOPE),
    ("بيراميدز", EGY_SCOPE),
    ("مصر", NT_SCOPE),
    ("طرابزون سبور", "Turkish Super Lig"),
    # «الهلال السوداني» left the curated clubs on 2027-01-01 (user: «عايزك تشيل
    # الهلال السودانى من الفرق المميزة»): its page, «ركن السودان», the national
    # team and the Sudanese news stay; nothing a curated club gets does.
    ("الهلال", KSA_SCOPE),
    ("النصر", KSA_SCOPE),
]

# Evergreen club pages (/team/<slug>) — one per curated club, targeting
# "أخبار الأهلي اليوم" / "مباريات الزمالك القادمة" query families.
# match_tokens follow the TICKER_TEAMS convention: (substring token,
# competition-scope-or-None) — FD English tokens for European clubs
# ("FC Barcelona" not "Barcelona": Espanyol collision), Arabic clubs scoped
# to their league (bare "الأهلي" also matches Saudi Al-Ahli). news_tokens
# are searched in article title+summary; news_excl names OTHER clubs that
# share the token (cut out before matching - not a veto of the whole story);
# news_ctx is a foreign league's context that, without any news_anchor,
# means the bare token is the foreign club. A match piece also obeys the
# match_tokens scope: Saudi Pro League -> never the Egyptian club
# (names._team_news, 2026-10-07).
TEAM_PAGES = [
    {"slug": "al-ahly", "name": "الأهلي", "league": "Egyptian Premier League",
     "match_tokens": [("الأهلي", EGY_SCOPE)],
     "news_tokens": ["الأهلي"],
     "news_excl": ["الأهلي السعودي", "الأهلي السعودى", "أهلي جدة",
                   "شباب الأهلي دبي", "شباب أهلي دبي", "شباب الأهلي",
                   "الأهلي القطري", "الأهلي الليبي", "أهلي طرابلس",
                   "الأهلي البحريني", "الأهلي الإماراتي", "الأهلي السوداني",
                   "بنك الأهلي", "البنك الأهلي", "البنك الاهلي"],
     "news_ctx": ["دوري روشن", "الدوري السعودي", "دوري المحترفين السعودي",
                  "كأس خادم الحرمين", "جدة"],
     "news_anchor": ["مصر", "الزمالك", "بيراميدز", "القلعة الحمراء",
                     "أفريقيا", "إفريقيا", "كاف", "القاهرة", "التتش"]},
    {"slug": "zamalek", "name": "الزمالك", "league": "Egyptian Premier League",
     "match_tokens": [("الزمالك", EGY_SCOPE)],
     "news_tokens": ["الزمالك"]},
    {"slug": "pyramids", "name": "بيراميدز", "league": "Egyptian Premier League",
     "match_tokens": [("بيراميدز", EGY_SCOPE)],
     "news_tokens": ["بيراميدز"]},
    # The Egyptian national team (SEO review 2026-11-12: 11 of the week's 49
    # stories were about it, /team/egypt answered 404, and its qualifier pages
    # stayed noindex because no preview was ever written - match_brief only
    # writes for TEAM_PAGES). Its own hub, its matches in the article pipeline,
    # its stories under its own crumb. The league is the competition we fetch
    # (NT_SCOPE); «مصر» stays scoped to it - it is a substring of «المصري».
    {"slug": "egypt", "name": "منتخب مصر", "league": NT_SCOPE[0],
     "match_tokens": [("مصر", NT_SCOPE)],
     "news_tokens": ["منتخب مصر", "الفراعنة", "المنتخب المصري"],
     "news_excl": ["منتخب مصر للشباب", "منتخب مصر الأولمبي", "منتخب مصر تحت"]},
    {"slug": "real-madrid", "name": "ريال مدريد", "league": "Primera Division",
     "match_tokens": [("Real Madrid", None)], "news_tokens": ["ريال مدريد"]},
    {"slug": "barcelona", "name": "برشلونة", "league": "Primera Division",
     "match_tokens": [("FC Barcelona", None)], "news_tokens": ["برشلونة"]},
    {"slug": "man-united", "name": "مانشستر يونايتد", "league": "Premier League",
     "match_tokens": [("Manchester United", None)],
     "news_tokens": ["مانشستر يونايتد"]},
    {"slug": "man-city", "name": "مانشستر سيتي", "league": "Premier League",
     "match_tokens": [("Manchester City", None)],
     "news_tokens": ["مانشستر سيتي"]},
    {"slug": "arsenal", "name": "أرسنال", "league": "Premier League",
     "match_tokens": [("Arsenal FC", None)], "news_tokens": ["أرسنال", "آرسنال"]},
    {"slug": "liverpool", "name": "ليفربول", "league": "Premier League",
     "match_tokens": [("Liverpool FC", None)], "news_tokens": ["ليفربول"]},
    {"slug": "chelsea", "name": "تشيلسي", "league": "Premier League",
     "match_tokens": [("Chelsea FC", None)], "news_tokens": ["تشيلسي"]},
    # news: only the full name or the Omdurman forms - the bare «الهلال» in a
    # headline is the Saudi club far more often
    # page_only since 2027-01-01 (user: out of the curated clubs, the page stays)
    {"slug": "al-hilal-sudan", "name": "الهلال السوداني", "league": "CAF Champions League", "page_only": True,
     "match_tokens": [("الهلال السوداني", SUDAN_SCOPE)],
     "news_tokens": ["الهلال السوداني", "هلال أم درمان", "الهلال الأمدرماني", "هلال السودان"]},
    {"slug": "trabzonspor", "name": "طرابزون سبور", "league": "Turkish Super Lig",
     # the Conference League too (SEO review 2026-11-13: its 26 Nov match was
     # missing from the club page and the match page had no club chip)
     "match_tokens": [("طرابزون سبور", ("Turkish Super Lig", "UEFA Conference League"))],
     "news_tokens": ["طرابزون", "محمد صلاح"],
     # a PERSON standing in for the club: his stories list on the club page,
     # but he never makes the club the story's entity when the title names
     # another curated side (article 1146: Salah + «منتخب مصر» got the
     # «طرابزون سبور» crumb and keywords - SEO review 2026-11-12)
     "proxy_tokens": ["محمد صلاح"]},
    # the two Saudi clubs, curated since 2026-12-28. Their pages existed as
    # league pages (2026-12-01) under these same slugs - SLUGS ARE NEVER
    # RENAMED. news: the full name only - a bare «الهلال» is also the Sudanese
    # and the Libyan club, a bare «النصر» is an everyday word («يحقق النصر»)
    {"slug": "al-hilal-saudi", "name": "الهلال السعودي", "league": "Saudi Pro League",
     "match_tokens": [("الهلال", KSA_SCOPE)],
     "news_tokens": ["الهلال السعودي", "نادي الهلال", "فريق الهلال"],
     "news_excl": ["الهلال السوداني", "هلال أم درمان", "الهلال الأمدرماني", "هلال السودان"]},
    {"slug": "al-nassr", "name": "النصر السعودي", "league": "Saudi Pro League",
     "match_tokens": [("النصر", KSA_SCOPE)],
     "news_tokens": ["النصر السعودي", "نادي النصر", "فريق النصر"]},
    # ---- PAGE-ONLY entries (user, 2026-11-19: «أيوه، الأربعة»). Search shows
    # the site near position 10 for the Turkish league in Syria, Iraq and
    # Turkey, with one Turkish club page (Trabzonspor); Sudan is where the
    # Facebook audience grows. These four get a /team page, the «تابع فريقك»
    # picker, club chips and the sitemap - and NOTHING a curated club gets:
    # no ticker, no live Facebook cards, no match previews / reports
    # (match_brief), no club-form posts (story_events), no reserved push
    # slot. `page_only` is that line; CURATED_PAGES below is the list without
    # them. Names are the feed's own, matched EXACTLY («السودان» is not
    # «جنوب السودان»); the Champions League is football-data's Latin name.
    {"slug": "galatasaray", "name": "جلطة سراي", "league": "Turkish Super Lig", "page_only": True,
     "match_tokens": [("جلطة سراي", ("Turkish Super Lig", "UEFA Champions League")),
                      ("Galatasaray SK", "UEFA Champions League")],
     "news_tokens": ["جلطة سراي", "غلطة سراي", "جالطة سراي", "غلطه سراي", "جالاتا سراي"]},
    {"slug": "fenerbahce", "name": "فنربخشة", "league": "Turkish Super Lig", "page_only": True,
     "match_tokens": [("فنربخشة", ("Turkish Super Lig", "UEFA Champions League")),
                      ("Fenerbahçe SK", "UEFA Champions League")],
     "news_tokens": ["فنربخشة", "فنربخشه", "فناربخشة", "فنار بخشة"]},
    {"slug": "besiktas", "name": "بشكتاش", "league": "Turkish Super Lig", "page_only": True,
     "match_tokens": [("بشكتاش", ("Turkish Super Lig", "UEFA Europa League"))],
     "news_tokens": ["بشكتاش", "بيشكتاش", "بشيكتاش"]},
    # match_pieces (writer review 2026-11-19): the one page-only side whose
    # matches DO get a preview and a report - السودان 2-4 السنغال passed with
    # neither, and a data piece needs no outlets, which is exactly what the
    # Sudanese news wire lacks. Everything else about it stays page-only.
    # المريخ (2026-12-03, item 66 of the rival-sites review): a page the day
    # the Sudanese league reached the feed. The name is the feed's own and is
    # matched EXACTLY - the league also has «المريخ الأبيض», «المريخ
    # بورتسودان», «المريخ خشم القربة» and «مريخ كوستي». News: never the bare
    # «المريخ» (the planet, and the four namesakes).
    {"slug": "al-merrikh", "name": "المريخ", "league": "Sudan Premier League", "page_only": True,
     "match_tokens": [("المريخ", ("Sudan Premier League", "CAF Champions League", "CAF Confederation Cup"))],
     "news_tokens": ["المريخ السوداني", "مريخ أم درمان", "المريخ الأمدرماني", "نادي المريخ"],
     "news_excl": ["المريخ الأبيض", "المريخ بورتسودان", "المريخ خشم القربة", "مريخ كوستي", "مريخ الفاشر"]},
    {"slug": "sudan", "name": "منتخب السودان", "league": NT_SCOPE[0], "page_only": True, "match_pieces": True,
     "match_tokens": [("السودان", NT_SCOPE)],
     "news_tokens": ["منتخب السودان", "المنتخب السوداني", "صقور الجديان"],
     "news_excl": ["منتخب السودان للشباب", "منتخب السودان الأولمبي", "منتخب السودان تحت", "منتخب جنوب السودان"]},
]

# ---- LEAGUE PAGES (user 2026-11-20, «اعمل 13»; SEO review of the same day):
# a page for EVERY club of the Egyptian and the Saudi league. /standings/egypt
# linked 3 of its 20 clubs and /standings/saudi none, while the one page of
# this kind we had (Trabzonspor) is the site's only non-brand ranking. Each is
# page_only - a /team page, its table row's link, the sitemap - and
# league_page on top: NOT in the «اختر فريقك» picker and not in every other
# club page's «أندية أخرى» list (fifty chips), only beside its own league.
#   feed  = the feed's own name, matched EXACTLY inside the scope
#   name  = the page's name. A Saudi namesake of another club we cover says
#           so («الأهلي السعودي», «الهلال السعودي») - on this site the bare
#           name is the Egyptian club / the Sudanese side.
#   news  = phrases that can only mean THIS club. A bare «المصري» is in
#           «الدوري المصري» and a bare «الاتحاد» is four clubs, so a club with
#           no safe phrase simply gets fewer stories on its page.
# Five Egyptian names are the feed's spelling as it stands («الشرقية إنبي»,
# «منتخب السويس بتروجت», «البنك الاهلي», «بترول اسيوط», «ابو قير للاسمدة»):
# every table on the site shows them so, and a rename is the owner's call.
# SLUGS ARE NEVER RENAMED.
_EGY_LEAGUE = ("Egyptian Premier League", "Egypt Cup", "Egyptian League Cup",
               "CAF Champions League", "CAF Confederation Cup")
_KSA_LEAGUE = KSA_SCOPE        # + the King's Cup and the AFC Champions League (2026-12-28)


def _lp(slug, feed, league, scope, news, name=None):
    return {"slug": slug, "name": name or feed, "league": league, "page_only": True, "league_page": True,
            "match_tokens": [(feed, scope)], "news_tokens": list(news)}


LEAGUE_PAGES = [_lp(s, f, "Egyptian Premier League", _EGY_LEAGUE, n) for s, f, n in (
    ("ceramica-cleopatra", "سيراميكا كليوباترا", ["سيراميكا كليوباترا"]),
    ("al-ittihad-alexandria", "الاتحاد السكندري", ["الاتحاد السكندري"]),
    ("modern-sport", "مودرن سبورت", ["مودرن سبورت"]),
    ("al-mokawloon", "المقاولون العرب", ["المقاولون العرب"]),
    ("national-bank-egypt", "البنك الاهلي", ["البنك الأهلي", "البنك الاهلي"]),
    ("smouha", "سموحة", ["سموحة"]),
    ("zed", "زد", ["نادي زد", "زد إف سي"]),
    ("petrojet", "منتخب السويس بتروجت", ["بتروجت"]),
    ("al-masry", "المصري", ["المصري البورسعيدي", "النادي المصري"]),
    ("el-qanah", "القناة", ["نادي القناة"]),
    ("tala-ea-el-gaish", "طلائع الجيش", ["طلائع الجيش"]),
    ("wadi-degla", "وادي دجلة", ["وادي دجلة"]),
    ("enppi", "الشرقية إنبي", ["إنبي"]),
    ("ghazl-el-mahalla", "غزل المحلة", ["غزل المحلة"]),
    ("petrol-asyut", "بترول اسيوط", ["بترول أسيوط", "بترول اسيوط"]),
    ("abu-qir-fertilizers", "ابو قير للاسمدة", ["أبو قير للأسمدة", "ابو قير للاسمدة"]),
    ("el-gouna", "الجونة", ["نادي الجونة", "فريق الجونة"]),
)] + [_lp(s, f, "Saudi Pro League", _KSA_LEAGUE, n, name=nm) for s, f, nm, n in (
    ("al-qadsiah", "القادسية", "القادسية السعودي", ["القادسية السعودي", "نادي القادسية"]),
    ("al-ittihad-saudi", "الاتحاد", "الاتحاد السعودي", ["الاتحاد السعودي", "اتحاد جدة"]),
    ("neom", "نيوم", None, ["نادي نيوم", "فريق نيوم"]),
    ("al-ahli-saudi", "الأهلي", "الأهلي السعودي", ["الأهلي السعودي", "أهلي جدة"]),
    ("al-ettifaq", "الاتفاق", None, ["نادي الاتفاق", "الاتفاق السعودي"]),
    ("al-diriyah", "الدرعية", None, ["نادي الدرعية"]),
    ("al-khaleej", "الخليج", None, ["نادي الخليج", "الخليج السعودي"]),
    ("al-shabab-saudi", "الشباب", "الشباب السعودي", ["الشباب السعودي"]),
    ("al-kholood", "الخلود", None, ["نادي الخلود"]),
    ("al-riyadh", "الرياض", "نادي الرياض", ["نادي الرياض"]),
    ("al-fayha", "الفيحاء", None, ["نادي الفيحاء", "الفيحاء السعودي"]),
    ("al-hazem", "الحزم", None, ["نادي الحزم"]),
    ("al-faisaly-saudi", "الفيصلي", "الفيصلي السعودي", ["الفيصلي السعودي"]),
    ("al-fateh", "الفتح", None, ["نادي الفتح", "الفتح السعودي"]),
    ("al-taawoun", "التعاون", None, ["نادي التعاون", "التعاون السعودي"]),
    ("abha", "أبها", "نادي أبها", ["نادي أبها"]),
)]

# ---- THE PREMIER LEAGUE (user 2026-12-01: «اعمل صفحات لكل فرق الدوري
# الإنجليزي»): the fifteen clubs of the 2026-27 table beside the five curated
# ones, the same kind of page as above. Two feeds name an English club:
# football-data (Latin, the league and the Champions League) and 365scores
# (Arabic, the Europa and the Conference League) - so two tokens, each inside
# its own competitions. A Latin token is a substring of the two sides, so it is
# the FULL football-data name. `name` = AR_TEAM's spelling, the one every table
# shows. A relegated club keeps its page and its slug.
_ENG_FD = ("Premier League", "UEFA Champions League")
_ENG_365 = ("UEFA Europa League", "UEFA Conference League")


def _lp_eng(slug, fd, name, news, excl=(), league="Premier League"):
    return {"slug": slug, "name": name, "league": league, "page_only": True, "league_page": True,
            "match_tokens": [(fd, (league, "UEFA Champions League")), (name, _ENG_365)], "news_tokens": list(news),
            "news_excl": list(excl)}


LEAGUE_PAGES += [_lp_eng(*x) for x in (
    ("tottenham", "Tottenham Hotspur FC", "توتنهام هوتسبر", ["توتنهام"]),
    ("newcastle", "Newcastle United FC", "نيوكاسل يونايتد", ["نيوكاسل"]),
    ("aston-villa", "Aston Villa FC", "أستون فيلا", ["أستون فيلا", "استون فيلا"]),
    ("brighton", "Brighton & Hove Albion FC", "برايتون", ["برايتون"]),
    ("everton", "Everton FC", "إيفرتون", ["إيفرتون", "ايفرتون"]),
    ("bournemouth", "AFC Bournemouth", "بورنموث", ["بورنموث"]),
    ("brentford", "Brentford FC", "برينتفورد", ["برينتفورد", "برنتفورد"]),
    ("leeds-united", "Leeds United FC", "ليدز يونايتد", ["ليدز يونايتد"]),
    ("hull-city", "Hull City AFC", "هال سيتي", ["هال سيتي"]),
    ("ipswich-town", "Ipswich Town FC", "إبسويتش تاون", ["إبسويتش", "ابسويتش"]),
    ("fulham", "Fulham FC", "فولهام", ["فولهام"]),
    ("nottingham-forest", "Nottingham Forest FC", "نوتنجهام فورست",
     ["نوتنجهام فورست", "نوتنغهام فورست", "نوتينجهام فورست", "نوتينغهام فورست"]),
    ("coventry-city", "Coventry City FC", "كوفنتري سيتي", ["كوفنتري"]),
    ("sunderland", "Sunderland AFC", "سندرلاند", ["سندرلاند"]),
    ("crystal-palace", "Crystal Palace FC", "كريستال بالاس", ["كريستال بالاس"]),
)]
# ---- LA LIGA (user 2026-12-01: «اعمل نفس الحاجة للدوري الإسباني»): the
# eighteen clubs beside ريال مدريد and برشلونة, the same two feeds and the same
# two tokens. News phrases are the club's full name and its other common
# spelling - never a bare word another club or a city shares («أتلتيكو» is
# also مينيرو, «سانتاندير» a bank, «ديبورتيفو» half of Spain).
LEAGUE_PAGES += [_lp_eng(*x, league="Primera Division") for x in (
    ("atletico-madrid", "Club Atlético de Madrid", "أتلتيكو مدريد", ["أتلتيكو مدريد", "اتلتيكو مدريد"]),
    ("real-betis", "Real Betis Balompié", "ريال بيتيس", ["ريال بيتيس"]),
    ("sevilla", "Sevilla FC", "إشبيلية", ["إشبيلية", "اشبيلية"]),
    ("real-sociedad", "Real Sociedad de Fútbol", "ريال سوسيداد", ["ريال سوسيداد"]),
    ("racing-santander", "Real Racing Club de Santander", "راسينج سانتاندير",
     ["راسينج سانتاندير", "راسينغ سانتاندير", "ريسينج سانتاندير"]),
    ("athletic-bilbao", "Athletic Club", "أتلتيك بلباو", ["أتلتيك بلباو", "أتلتيك بيلباو", "أتليتك بلباو", "أتلتيكو بلباو"]),
    ("alaves", "Deportivo Alavés", "ألافيس", ["ألافيس", "ديبورتيفو الافيس"]),
    ("villarreal", "Villarreal CF", "فياريال", ["فياريال", "فيا ريال"]),
    ("espanyol", "RCD Espanyol de Barcelona", "إسبانيول", ["إسبانيول", "اسبانيول"]),
    ("osasuna", "CA Osasuna", "أوساسونا", ["أوساسونا", "اوساسونا"]),
    ("deportivo-la-coruna", "RC Deportivo La Coruña", "ديبورتيفو لاكورونيا",
     ["ديبورتيفو لاكورونيا", "ديبورتيفو لاكورونا", "ديبورتيفو لا كورونيا"]),
    ("rayo-vallecano", "Rayo Vallecano de Madrid", "رايو فاييكانو", ["رايو فاييكانو", "رايو فايكانو"]),
    ("celta-vigo", "RC Celta de Vigo", "سيلتا فيجو", ["سيلتا فيجو", "سيلتا فيغو"]),
    ("valencia", "Valencia CF", "فالنسيا", ["فالنسيا"]),
    ("getafe", "Getafe CF", "خيتافي", ["خيتافي"]),
    ("levante", "Levante UD", "ليفانتي", ["ليفانتي"]),
    ("elche", "Elche CF", "إلتشي", ["إلتشي", "التشي"]),
    ("malaga", "Málaga CF", "مالقا", ["مالقا", "ملقا"]),
)]
# ---- SERIE A (user 2026-12-01: «اعمل نفس الحاجة للدوري الإيطالي»): all
# twenty - no Italian club was a page before. The names here are the hard
# part: «ميلان» is inside «إنتر ميلان» (cut out before matching), «روما» is
# inside «رومانيا» and «فابريزيو رومانو», «تورينو» is the city every يوفنتوس
# story names, «بولونيا» is Poland in half the Arab press, «إنتر» is also
# ميامي - so those four answer only to a phrase that says «the club».
LEAGUE_PAGES += [_lp_eng(*x, league="Serie A") for x in (
    ("inter-milan", "FC Internazionale Milano", "إنتر ميلان", ["إنتر ميلان", "انتر ميلان", "إنتر ميلانو"]),
    ("ac-milan", "AC Milan", "ميلان", ["ميلان"], ["إنتر ميلانو", "إنتر ميلان", "انتر ميلان", "ميلانو"]),
    ("juventus", "Juventus FC", "يوفنتوس", ["يوفنتوس"]),
    ("napoli", "SSC Napoli", "نابولي", ["نابولي"]),
    ("roma", "AS Roma", "روما", ["نادي روما", "فريق روما", "روما الإيطالي", "ذئاب روما"]),
    ("lazio", "SS Lazio", "لاتسيو", ["لاتسيو"]),
    ("atalanta", "Atalanta BC", "أتالانتا", ["أتالانتا", "اتالانتا"]),
    ("fiorentina", "ACF Fiorentina", "فيورنتينا", ["فيورنتينا"]),
    ("bologna", "Bologna FC 1909", "بولونيا", ["نادي بولونيا", "فريق بولونيا", "بولونيا الإيطالي"]),
    ("como", "Como 1907", "كومو", ["نادي كومو", "فريق كومو", "كومو الإيطالي"]),
    ("torino", "Torino FC", "تورينو", ["نادي تورينو", "فريق تورينو"]),
    ("genoa", "Genoa CFC", "جنوى", ["نادي جنوى", "فريق جنوى", "جنوى الإيطالي"]),
    ("cagliari", "Cagliari Calcio", "كالياري", ["كالياري"]),
    ("udinese", "Udinese Calcio", "أودينيزي", ["أودينيزي", "اودينيزي"]),
    ("sassuolo", "US Sassuolo Calcio", "ساسولو", ["ساسولو"]),
    ("parma", "Parma Calcio 1913", "بارما", ["نادي بارما", "فريق بارما", "بارما الإيطالي"]),
    ("lecce", "US Lecce", "ليتشي", ["ليتشي"]),
    ("monza", "AC Monza", "مونزا", ["نادي مونزا", "فريق مونزا"]),
    ("frosinone", "Frosinone Calcio", "فروزينوني", ["فروزينوني"]),
    ("venezia", "Venezia FC", "فينيزيا", ["فينيزيا"]),
)]
TEAM_PAGES += LEAGUE_PAGES

# the clubs the site is curated around: every TEAM_PAGES entry that is more
# than a page. Whatever means «a curated club's match / story» reads THIS.
CURATED_PAGES = [tp for tp in TEAM_PAGES if not tp.get("page_only")]
# whose matches the match-article pipeline writes about (match_brief): the
# curated clubs + a page-only side marked match_pieces
MATCH_PIECE_PAGES = [tp for tp in TEAM_PAGES if not tp.get("page_only") or tp.get("match_pieces")]

# One club, several spellings over a season: 365scores wrote «غلطة سراي» until
# mid-October 2026 and «جلطة سراي» since, so the standings' «لعب / ف / ت / خ»
# lists (tables.team_results) found 4 of Galatasaray's 10 matches. ONLY for
# counting a team's results - not display, and not the live layer, which
# matches the feed's current spelling exactly.
# Ethiopia: the match feed wrote «أثيوبيا» for AFCON 2027 qualifying rounds 1-3
# and «إثيوبيا» (the standings' and the correct spelling) from round 4
# (2026-11-17) - its «لعب / ف / ت / خ» list showed 1 match of 4 (user 2026-11-18).
TEAM_SPELLINGS = {"غلطة سراي": "جلطة سراي", "جالطة سراي": "جلطة سراي", "أثيوبيا": "إثيوبيا"}

# WHAT THE READER SEES, when it is not what the feed writes (user, 2026-12-03,
# item 14 of the review; open since 11-13). The feed spells the club «جلطة
# سراي»; people type «غلطة سراي» - Google's own suggestions for «جلطة سراي»
# are all «غلطة سراي …» - and the site said «جلطة» in 405 pages, 25 of them in
# the <title>, in the one league where it ranks near the first page.
# This is a DISPLAY layer only (shell.show_names, applied to every page as it
# is written): the data, the match keys, the club's tokens, the articles'
# name gate and the live layer all keep the feed's spelling, and a row's
# data-h / data-a - what the live layer pairs with the feed - keep it too.
DISPLAY_SPELLINGS = {"جلطة سراي": "غلطة سراي"}


def shown(text):
    """A text that LEAVES the site (a Facebook post, a comment, the words drawn
    on a card or a reel - user 2026-12-03: «صلّح جلطة سراي في بوستات فيسبوك»)
    with the reader's spelling, the hashtag form («#جلطة_سراي») too. The last
    step before the text goes out; nothing that matches or stores a name
    calls it. liveposts.js `shown` is the same table for the Worker's posts."""
    text = str(text or "") if not isinstance(text, str) else text
    for feed, disp in DISPLAY_SPELLINGS.items():
        if feed.split()[0] in text:
            text = text.replace(feed, disp).replace(feed.replace(" ", "_"), disp.replace(" ", "_"))
    return text

# Arabic display names for football-data's Latin team names (365scores
# leagues arrive Arabic-native). Unmapped names fall through unchanged.
AR_TEAM = {
    # the feed's older spelling, shown as the current one (TEAM_SPELLINGS)
    "أثيوبيا": "إثيوبيا",
    # 2026-11-04: Champions League clubs the live layer could not find - it
    # matches 365scores' Arabic spelling exactly, so these are copied from
    # its feed (Galatasaray, Slavia and Sporting were realigned the same day;
    # the other five fell through in Latin). fetch_data.check_name_alignment
    # reports the next one.
    "FC Porto": "بورتو", "FK Shakhtar Donetsk": "شاختار دونيتسك",
    "Feyenoord Rotterdam": "فاينورد", "PAE AEK": "أيك أثينا",
    "ŠK Slovan Bratislava": "سلوفان براتيسلافا",
    "1. FC Köln": "كولن", "1. FC Union Berlin": "يونيون برلين",
    "1. FSV Mainz 05": "ماينز 05", "AC Milan": "ميلان", "AC Monza": "مونزا",
    "ACF Fiorentina": "فيورنتينا", "AFC Ajax": "أياكس",
    "AFC Bournemouth": "بورنموث", "AJ Auxerre": "أوكسير",
    "AS Monaco FC": "موناكو", "AS Roma": "روما", "Angers SCO": "أنجيه",
    "Arsenal FC": "أرسنال", "Aston Villa FC": "أستون فيلا",
    "Atalanta BC": "أتالانتا", "Athletic Club": "أتلتيك بلباو",
    "Bayer 04 Leverkusen": "باير ليفركوزن", "Bologna FC 1909": "بولونيا",
    "Borussia Dortmund": "بوروسيا دورتموند",
    "Borussia Mönchengladbach": "بوروسيا مونشنجلادباخ",
    "Brentford FC": "برينتفورد", "Brighton & Hove Albion FC": "برايتون",
    "CA Osasuna": "أوساسونا", "Cagliari Calcio": "كالياري",
    "Chelsea FC": "تشيلسي", "Club Atlético de Madrid": "أتلتيكو مدريد",
    "Club Brugge KV": "كلوب بروج", "Como 1907": "كومو",
    "Coventry City FC": "كوفنتري سيتي", "Crystal Palace FC": "كريستال بالاس",
    "Deportivo Alavés": "ألافيس", "ES Troyes AC": "تروا",
    "Eintracht Frankfurt": "آينتراخت فرانكفورت", "Elche CF": "إلتشي",
    "Everton FC": "إيفرتون", "FC Augsburg": "أوغسبورغ",
    "FC Barcelona": "برشلونة", "FC Bayern München": "بايرن ميونخ",
    "FC Internazionale Milano": "إنتر ميلان", "FC København": "كوبنهاجن",
    "FC Lorient": "لوريان", "FC Schalke 04": "شالكه",
    "FK Bodø/Glimt": "بودو جليمت", "FK Kairat": "كايرات",
    "Fenerbahçe SK": "فنربخشة",   # user 2026-10-07; the 365scores spelling the Turkish league uses
    "Frosinone Calcio": "فروزينوني", "Fulham FC": "فولهام",
    "Galatasaray SK": "جلطة سراي", "Genoa CFC": "جنوى",
    "Getafe CF": "خيتافي", "Hamburger SV": "هامبورج",
    "Hull City AFC": "هال سيتي", "Ipswich Town FC": "إبسويتش تاون",
    "Juventus FC": "يوفنتوس", "Le Havre AC": "لو آفر",
    "Le Mans FC": "لومان", "Leeds United FC": "ليدز يونايتد",
    "LASK Linz": "لاسك لينز", "LASK": "لاسك لينز",
    "Sabah FK": "صباح", "Viking FK": "فايكينج",
    "Levante UD": "ليفانتي", "Lille OSC": "ليل", "Liverpool FC": "ليفربول",
    "Manchester City FC": "مانشستر سيتي",
    "Manchester United FC": "مانشستر يونايتد", "Málaga CF": "مالقا",
    "Newcastle United FC": "نيوكاسل يونايتد",
    "Nottingham Forest FC": "نوتنجهام فورست", "OGC Nice": "نيس",
    "Olympique Lyonnais": "أولمبيك ليون", "Olympique de Marseille": "أولمبيك مارسيليا",
    "PAE Olympiakos SFP": "أولمبياكوس", "PSV": "آيندهوفن",
    "Paphos FC": "بافوس", "Paris FC": "باريس أف.سي.",
    "Paris Saint-Germain FC": "باريس سان جيرمان",
    "Parma Calcio 1913": "بارما", "Qarabağ Ağdam FK": "قره باغ",
    "RB Leipzig": "لايبزيج", "RC Celta de Vigo": "سيلتا فيجو",
    "RC Deportivo La Coruña": "ديبورتيفو لاكورونيا",
    "RC Strasbourg Alsace": "ستراسبورج",
    "RCD Espanyol de Barcelona": "إسبانيول",
    "Racing Club de Lens": "لانس",
    "Rayo Vallecano de Madrid": "رايو فاييكانو",
    "Real Betis Balompié": "ريال بيتيس", "Real Madrid CF": "ريال مدريد",
    "Real Racing Club de Santander": "راسينج سانتاندير",
    "Real Sociedad de Fútbol": "ريال سوسيداد",
    "Royale Union Saint-Gilloise": "يونيون سان جيلواز",
    "SC Freiburg": "فرايبورج", "SC Paderborn 07": "بادربورن",
    "SK Slavia Praha": "سلافيا براغ", "SS Lazio": "لاتسيو",
    "SSC Napoli": "نابولي", "SV 07 Elversberg": "إلفيرسبيرغ",
    "SV Werder Bremen": "فيردر بريمن", "Sevilla FC": "إشبيلية",
    "Sport Lisboa e Benfica": "بنفيكا",
    "Sporting Clube de Portugal": "سبورتنج لشبونة",
    "Stade Brestois 29": "بريست", "Stade Rennais FC 1901": "ستاد رين",
    "Sunderland AFC": "سندرلاند", "TSG 1899 Hoffenheim": "هوفنهايم",
    "Torino FC": "تورينو", "Tottenham Hotspur FC": "توتنهام هوتسبر",
    "Toulouse FC": "تولوز", "US Lecce": "ليتشي",
    "US Sassuolo Calcio": "ساسولو", "Udinese Calcio": "أودينيزي",
    "Valencia CF": "فالنسيا", "Venezia FC": "فينيزيا",
    "VfB Stuttgart": "شتوتجارت", "Villarreal CF": "فياريال",
}

# home block 2 filter: Egyptian-football stories (clubs, league, NT)
_EGY_TOKENS = ["الأهلي", "الزمالك", "بيراميدز", "الدوري المصري",
               "منتخب مصر", "كأس مصر"]

# home block 3 filter: European-football stories (big clubs + leagues).
# Runs AFTER the Egyptian block, so a story naming both (بيراميدز يفاوض
# لاعب برشلونة) lands in the Egyptian block and never duplicates here.
_EUR_TOKENS = ["ريال مدريد", "برشلونة", "مانشستر يونايتد", "مانشستر سيتي",
               "أرسنال", "آرسنال", "ليفربول", "تشيلسي", "توتنهام",
               "نيوكاسل", "بايرن ميونخ", "بوروسيا دورتموند",
               "باريس سان جيرمان", "يوفنتوس", "إنتر ميلان", "ميلان",
               "نابولي", "أتلتيكو مدريد", "الدوري الإنجليزي",
               "الدوري الإسباني", "الدوري الإيطالي", "الدوري الألماني",
               "الدوري الفرنسي", "دوري أبطال أوروبا", "الدوري الأوروبي",
               "طرابزون سبور"]

# ---- legends header strip (free CC / public-domain photos, same as the app) ----
# 8 hand-picked legends (name for tooltip/alt, 200px Wikimedia thumb).
# Every photo was visually reviewed 2026-07-25 — face-centered, good quality.
# (name, url, face position "x% y%", zoom) — the July-2026 NT photos are
# half-body shots, so each avatar is hand-cropped to a tight face close-up:
# object-position centres the face, transform:scale zooms in on it.
LEGENDS = [
  # uniform crops: every face ~same size in the circle, eyes on one line
  # (head + a hint of shoulders; was a mix of tight/loose zooms)
  ("محمد صلاح",         "https://commons.wikimedia.org/wiki/Special:FilePath/Mohamed_Salah_Argentina_v_Egypt_7_July_2026-161.jpg?width=200", "50% 18%", 1.7),
  ("إمام عاشور",        "https://commons.wikimedia.org/wiki/Special:FilePath/Emam_Ashour_Argentina_v_Egypt_7_July_2026-099.jpg?width=200", "48% 16%", 1.8),
  ("شيكابالا",          "https://commons.wikimedia.org/wiki/Special:FilePath/Shikabala_2024_(cropped).jpg?width=200", "42% 14%", 1.9),
  ("عمر مرموش",         "https://commons.wikimedia.org/wiki/Special:FilePath/Omar_Marmoush_Argentina_v_Egypt_7_July_2026-102.jpg?width=200", "52% 17%", 1.6),
  ("محمد الشناوي",      "https://commons.wikimedia.org/wiki/Special:FilePath/Mohamed_El_Shenawy_Argentina_v_Egypt_7_July_2026-015.jpg?width=200", "50% 17%", 1.7),
  ("تريزيجيه",          "https://commons.wikimedia.org/wiki/Special:FilePath/Trezeguet_Argentina_v_Egypt_7_July_2026-267.jpg?width=200", "50% 15%", 1.7),
]


# The big clubs the home page spotlights (user, 2026-10-22: «عايزك تهتم
# بالفرق العالمية اكتر من كده فى الأخبار والنتائج والترتيب»). The same
# token shapes as TEAM_PAGES so names._team_match / _team_news work on them;
# `slug` links the tile to the club page when the club is curated, else the
# tile opens its next (or last) match page. The Saudi pair plays under its
# 365scores Arabic name, scoped to its league.
def _gc(name, token, league, slug=None, news=None, scope=None, excl=None):
    return {"name": name, "slug": slug, "league": league,
            "match_tokens": [(token, scope)], "news_tokens": news or [name],
            "news_excl": excl or [], "news_ctx": [], "news_anchor": []}


GLOBAL_CLUBS = [
    _gc("ريال مدريد", "Real Madrid", "Primera Division", "real-madrid"),
    _gc("برشلونة", "FC Barcelona", "Primera Division", "barcelona"),
    _gc("أتلتيكو مدريد", "Atlético de Madrid", "Primera Division", "atletico-madrid", news=["أتلتيكو مدريد", "أتلتيكو"]),
    _gc("مانشستر سيتي", "Manchester City", "Premier League", "man-city"),
    _gc("مانشستر يونايتد", "Manchester United", "Premier League", "man-united"),
    _gc("ليفربول", "Liverpool FC", "Premier League", "liverpool"),
    _gc("أرسنال", "Arsenal FC", "Premier League", "arsenal"),
    _gc("تشيلسي", "Chelsea FC", "Premier League", "chelsea"),
    _gc("توتنهام", "Tottenham Hotspur", "Premier League", "tottenham", news=["توتنهام"]),
    _gc("بايرن ميونخ", "Bayern München", "Bundesliga", news=["بايرن ميونخ", "بايرن"]),
    _gc("بوروسيا دورتموند", "Borussia Dortmund", "Bundesliga", news=["دورتموند"]),
    _gc("باريس سان جيرمان", "Paris Saint-Germain", "Ligue 1", news=["باريس سان جيرمان", "سان جيرمان"]),
    _gc("يوفنتوس", "Juventus FC", "Serie A", "juventus", news=["يوفنتوس"]),
    _gc("إنتر ميلان", "Internazionale Milano", "Serie A", "inter-milan", news=["إنتر ميلان", "إنتر "]),
    _gc("ميلان", "AC Milan", "Serie A", "ac-milan", news=["ميلان"]),
    _gc("نابولي", "SSC Napoli", "Serie A", "napoli", news=["نابولي"]),
    _gc("النصر", "النصر", "Saudi Pro League", news=["النصر السعودي", "النصر"], scope="Saudi Pro League"),
    _gc("الهلال", "الهلال", "Saudi Pro League", news=["الهلال السعودي", "الهلال"], scope="Saudi Pro League",
        # the Sudanese club's stories never land on the Saudi tile (2026-11-13)
        excl=["الهلال السوداني", "هلال أم درمان", "الهلال الأمدرماني", "هلال السودان"]),
]
# the mini tables under the tiles, in this order (the big leagues + the UCL + the Saudi league)
# the Egyptian league first (user, 2026-10-22: «زود هنا الدورى المصرى»)
GLOBAL_TABLES = ("Egyptian Premier League", "Premier League", "Primera Division", "Serie A", "Bundesliga", "Ligue 1",
                 "UEFA Champions League", "Saudi Pro League")
