"""Competitions: 365scores ids, slugs, TV, logos, Arabic labels, page order.

Moved verbatim out of build_site.py (slice 2, 2026-09-25) - the source
text and its comments are exactly what they were there. Edit here;
build_site imports these back under the same names."""

# The competitions whose match data comes from 365scores; everything else
# we cover gets its table and season numbers from football-data.org (match
# details and goals come from 365scores for all of them). This mirrors
# fetch_data.S365_LEAGUES, which cannot be imported here - fetch_data imports
# THIS module.
S365_COMPETITIONS = ("Egyptian Premier League", "Turkish Super Lig",
                     "Saudi Pro League", "CAF Champions League",
                     "Africa Cup of Nations Qualification",
                     "UEFA Nations League", "UEFA Europa League",
                     "CAF Confederation Cup",
                     # 2026-11-02 (user ask)
                     "Moroccan Botola Pro", "Algerian Ligue 1", "Tunisian Ligue 1",
                     "Libyan Premier League", "UEFA Conference League",
                     # 2026-11-03 (user ask)
                     "Egypt Cup", "Egyptian League Cup",
                     # 2026-11-11 (user ask)
                     "Egyptian Second Division", "FIFA U-17 World Cup",
                     # 2026-11-19 (user ask)
                     "Iraq Stars League", "Syrian Premier League",
                     # 2026-12-03 (item 66)
                     "Sudan Premier League",
                     # 2026-12-28 (user ask)
                     "AFC Champions League Elite", "Saudi King Cup")

# The header ticker shows ONLY these clubs' matches (user pick 2026-08-08).
# Tokens are substring-matched against football-data team names, so keep them
# unambiguous — "FC Barcelona", NOT "Barcelona" (that would also match
# "RCD Espanyol de Barcelona").
# (token, competition-or-None): 365scores leagues use native Arabic names,
# and "الأهلي" alone is AMBIGUOUS since the Saudi league joined (Saudi
# Al-Ahli is also "الأهلي") - so Arabic tokens are scoped to their league.
# URL slugs for the per-league standings/scorers landing pages
# (/standings/<slug>.html, /scorers/<slug>.html). Keys must match the
# competition names as they appear in standings.json / scorers.json.
COMP_SLUG = {
    "Egyptian Premier League": "egypt",
    "Premier League": "england",
    "Primera Division": "spain",
    "Serie A": "italy",
    "Bundesliga": "germany",
    "Ligue 1": "france",
    "Turkish Super Lig": "turkey",
    "Saudi Pro League": "saudi",
    "UEFA Champions League": "champions-league",
    "CAF Champions League": "caf-champions-league",
    "Africa Cup of Nations Qualification": "afcon-qualifiers",
    "UEFA Nations League": "nations-league",
    "UEFA Europa League": "europa-league",
    "CAF Confederation Cup": "caf-confederation-cup",
    "Moroccan Botola Pro": "morocco",
    "Algerian Ligue 1": "algeria",
    "Tunisian Ligue 1": "tunisia",
    "Libyan Premier League": "libya",
    "UEFA Conference League": "conference-league",
    "Egypt Cup": "egypt-cup",
    "Egyptian League Cup": "egypt-capital-cup",
    "Egyptian Second Division": "egypt-second-division",   # 2026-11-11
    "FIFA U-17 World Cup": "u17-world-cup",                 # 2026-11-11
    "Iraq Stars League": "iraq",                            # 2026-11-19
    "Syrian Premier League": "syria",                       # 2026-11-19
    "Sudan Premier League": "sudan-league",                 # 2026-12-03 (/team/sudan is the national team)
    "AFC Champions League Elite": "afc-champions-league",   # 2026-12-28
    "Saudi King Cup": "saudi-king-cup",                     # 2026-12-28
}

# The competition's OWN site, shown under «المصادر» of a data article as a
# reference the reader can check our numbers against (AdSense-style read,
# 2026-12-21: 24 of the 30 newest articles named «بيانات الجون» alone). It is
# a reference, not where the numbers were read from - the note says so. Only
# an address we are sure of belongs here; a competition without one gets no
# line (never a guessed link).
OFFICIAL_SITE = {
    "Egyptian Premier League": ("الاتحاد المصري لكرة القدم", "https://www.efa.com.eg/"),
    "Egypt Cup": ("الاتحاد المصري لكرة القدم", "https://www.efa.com.eg/"),
    "Premier League": ("الموقع الرسمي للدوري الإنجليزي", "https://www.premierleague.com/en/tables/premier-league"),
    "Primera Division": ("الموقع الرسمي للدوري الإسباني", "https://www.laliga.com/en-GB/laliga-easports/standing"),
    "Serie A": ("الموقع الرسمي للدوري الإيطالي", "https://en.legaseriea.it/serie-a/standings"),
    "Bundesliga": ("الموقع الرسمي للدوري الألماني", "https://www.bundesliga.com/en/bundesliga/table"),
    "Ligue 1": ("الموقع الرسمي للدوري الفرنسي", "https://ligue1.com/en"),
    "Turkish Super Lig": ("الاتحاد التركي لكرة القدم", "https://www.tff.org/"),
    "Saudi Pro League": ("الموقع الرسمي لدوري روشن السعودي", "https://www.spl.com.sa/en"),
    "UEFA Champions League": ("موقع الاتحاد الأوروبي (يويفا)", "https://www.uefa.com/uefachampionsleague/standings/"),
    "UEFA Europa League": ("موقع الاتحاد الأوروبي (يويفا)", "https://www.uefa.com/uefaeuropaleague/standings/"),
    "UEFA Conference League": ("موقع الاتحاد الأوروبي (يويفا)", "https://www.uefa.com/uefaconferenceleague/standings/"),
    "CAF Champions League": ("موقع الاتحاد الأفريقي (كاف)", "https://www.cafonline.com/caf-champions-league/"),
    "CAF Confederation Cup": ("موقع الاتحاد الأفريقي (كاف)", "https://www.cafonline.com/"),
    "Africa Cup of Nations Qualification": ("موقع الاتحاد الأفريقي (كاف)", "https://www.cafonline.com/"),
}
OFFICIAL_NOTE = "مرجع رسمي للمسابقة يمكن مراجعة الأرقام عليه"

# the Arab leagues outside Egypt, in the order the GSC read of 2026-12-10
# ranks them (Syria / Libya / Iraq fixtures at 8-11, low competition): the
# home rail and the Arab fixtures pages link one another through this list
ARAB_LEAGUES = ("Syrian Premier League", "Libyan Premier League", "Iraq Stars League",
                "Saudi Pro League", "Tunisian Ligue 1", "Moroccan Botola Pro",
                "Algerian Ligue 1", "Sudan Premier League")

# MENA broadcast rights per competition — feeds the «القنوات الناقلة» block
# on /m/ pages. ONLY entries verified for the current season belong here
# (firm site rule: never show possibly-wrong data). A missing league gets an
# honest "لم تتوفر معلومات القناة" line instead. Per-match m["channel"]
# (if a data source ever provides it) overrides this map.
COMP_TV = {
    "Egyptian Premier League": "أون سبورت (OnTime Sports)",
    "Premier League": "beIN Sports",
    "Primera Division": "beIN Sports",
    "Ligue 1": "beIN Sports",
    "UEFA Champions League": "beIN Sports",
    "CAF Champions League": "beIN Sports",     # confirmed by the user 2026-09-02
    # Verified 2026-10-08 (growth plan, week 0) - MENA rights for 2026/27, one
    # dated source each; the match page says «في المنطقة العربية»:
    "Serie A": "STARZPLAY وقنوات أبوظبي الرياضية",   # dzsport-live 2026-08-05 (STARZPLAY exclusive, AD Sports partner)
    "Bundesliga": "MBC Action وشاهد",              # offsideeg 2025-08-21: MBC, seasons 2025/26-2027/28
    "Saudi Pro League": "ثمانية",                    # Ahram Gate 2026-08-13: Thmanyah exclusive to 2030/31
    "Turkish Super Lig": "beIN Sports",             # Masrawy 2026-08-05: beIN to the end of 2026/27
    "Africa Cup of Nations Qualification": "beIN Sports",   # Annahar/Alkhaleej Sep 2026 (Egypt home games also terrestrial)
    "UEFA Nations League": "beIN Sports",           # Raya 2026-09-24
    "UEFA Europa League": "beIN Sports",            # same UEFA club package as the UCL in MENA (2024/25-2026/27)
    "CAF Confederation Cup": "beIN Sports",         # the CAF club package, like the CAF CL (user-confirmed 2026-09-02)
    # Qatar 2026: beIN holds the MENA rights (Elwatan / Btolat / 365Scores,
    # 2026-11-19). Alkass also shows the five Arab teams' matches free-to-air,
    # but not every match - so it is NOT written here for the whole competition.
    "FIFA U-17 World Cup": "beIN Sports",
}

# Qatar 2026 (user 2026-11-19): Alkass shows the matches of the five Arab
# teams free-to-air, next to beIN (Elwatan / Btolat / Tahia Masr, 2026-11-19).
# Only THEIR matches - any other match of the tournament stays on beIN alone.
# The Arab national teams, as the feed names them - on a night of thirty
# qualifiers the results card leads with theirs (fb_post.daycard_matches).
ARAB_NATIONS = frozenset((
    "مصر", "الجزائر", "تونس", "المغرب", "ليبيا", "السودان", "موريتانيا", "جزر القمر",
    "الصومال", "جيبوتي", "السعودية", "قطر", "الإمارات", "العراق", "الأردن", "سوريا",
    "لبنان", "فلسطين", "الكويت", "البحرين", "عمان", "اليمن"))


def is_arab_nation_match(m):
    return any(str(m.get(k) or "").split(" تحت")[0].strip() in ARAB_NATIONS for k in ("home", "away"))


U17_ARAB_TEAMS = ("مصر", "الجزائر", "السعودية", "المغرب", "قطر")
U17_ARAB_TV = "beIN Sports وقنوات الكأس (مفتوحة)"


def match_tv(m):
    """The verified channel of ONE match: the competition's entry in COMP_TV,
    widened where a broadcaster carries only some matches of a competition.
    "" when nothing is verified. A channel named by the feed (m["channel"])
    stays the caller's first choice, as before."""
    comp = m.get("competition") or ""
    if comp == "FIFA U-17 World Cup":
        _teams = {str(m.get(k) or "").split(" تحت")[0].strip() for k in ("home", "away")}
        if _teams & set(U17_ARAB_TEAMS):
            return U17_ARAB_TV
    return COMP_TV.get(comp) or ""

# official competition emblems (same host as the team crests already used)
COMP_LOGO = {
    "Premier League":   "https://crests.football-data.org/PL.png",
    "Primera Division": "https://crests.football-data.org/PD.png",
    "Serie A":          "https://crests.football-data.org/SA.png",
    "Bundesliga":       "https://crests.football-data.org/BL1.png",
    "Ligue 1":          "https://crests.football-data.org/FL1.png",
    "UEFA Champions League": "https://crests.football-data.org/CL.png",
    # 365scores competition emblems (self-hosted through local_crest at build)
    "CAF Champions League": "https://imagecache.365scores.com/image/upload/"
                            "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
                            "d_Competitions:default1.png/v4/Competitions/624",
    "Africa Cup of Nations Qualification":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/588",
    "UEFA Nations League":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/7016",
    "UEFA Europa League":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/573",
    "CAF Confederation Cup":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/627",
    # 2026-11-02: the four North African leagues + the Conference League
    "Moroccan Botola Pro":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/557",
    "Algerian Ligue 1":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/560",
    "Tunisian Ligue 1":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/554",
    "Libyan Premier League":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/559",
    "UEFA Conference League":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/7685",
    # 2026-11-19: the Iraqi and the Syrian leagues
    "Iraq Stars League":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/6822",
    "Syrian Premier League":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/564",
    "Sudan Premier League":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/5481",
    "Egypt Cup":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/553",
    "AFC Champions League Elite":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/623",
    "Saudi King Cup":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/5501",
    "Egyptian League Cup":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/7808",
    # 2026-11-11
    "Egyptian Second Division":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/6994",
    "FIFA U-17 World Cup":
        "https://imagecache.365scores.com/image/upload/"
        "f_png,w_68,h_68,c_limit,q_auto:eco,dpr_2,"
        "d_Competitions:default1.png/v4/Competitions/5582",
}

# friendlier display names (data-comp keeps the raw API name for filtering)
COMP_LABEL = {
    "Egyptian Premier League": "الدوري المصري",
    "CAF Champions League": "دوري أبطال أفريقيا",
    "Premier League": "الدوري الإنجليزي",
    "Primera Division": "الدوري الإسباني",
    "Turkish Super Lig": "الدوري التركي",
    "Saudi Pro League": "الدوري السعودي",
    "Ligue 1": "الدوري الفرنسي",
    "Bundesliga": "الدوري الألماني",
    "Serie A": "الدوري الإيطالي",
    "UEFA Champions League": "دوري أبطال أوروبا",
    "Africa Cup of Nations Qualification": "تصفيات كأس أمم إفريقيا",
    "UEFA Nations League": "دوري الأمم الأوروبية",
    "UEFA Europa League": "الدوري الأوروبي",
    "CAF Confederation Cup": "كأس الكونفدرالية الأفريقية",
    "Moroccan Botola Pro": "الدوري المغربي",
    "Algerian Ligue 1": "الدوري الجزائري",
    "Tunisian Ligue 1": "الدوري التونسي",
    "Libyan Premier League": "الدوري الليبي",
    "Iraq Stars League": "الدوري العراقي",        # 2026-11-19
    "Syrian Premier League": "الدوري السوري",     # 365scores: «الدوري السوري الممتاز»
    "Sudan Premier League": "الدوري السوداني",    # 2026-12-03
    "UEFA Conference League": "دوري المؤتمر الأوروبي",
    "Egypt Cup": "كأس مصر",
    # 2026-12-28: the user's own words for both (365scores: «دوري أبطال آسيا للنخبة», «كأس الملك»)
    "AFC Champions League Elite": "دوري أبطال آسيا",
    "Saudi King Cup": "كأس الملك السعودي",
    "Egyptian League Cup": "كأس عاصمة مصر",   # 365scores: «كأس الرابطة المصرية»
    # 2026-11-11: the user's own words for both
    "Egyptian Second Division": "دوري المحترفين المصري",   # 365scores: «… - ممتاز أ»
    "FIFA U-17 World Cup": "كأس العالم تحت 17 سنة",
}

# the league's official name, when readers search by it and not by our
# short label (2026-12-09: «ترتيب دوري نجوم العراق» - the Iraqi table page
# never said «نجوم» and did not show in Google). The standings page puts it
# in the title, the heading and the description.
COMP_ALT = {
    "Iraq Stars League": "دوري نجوم العراق",
}

# tournaments played inside ONE calendar year: their pages say «2026», not
# the league season «2026-2027» (2026-11-11: the U-17 World Cup, November)
SINGLE_YEAR_COMPS = ("FIFA U-17 World Cup",)


# competitions whose /standings/<slug> is the GROUPS page (2026-11-20): filled
# by build() from the standings data before any page is written, so a match
# page, the fixtures page and /leagues all link the same thing
GROUP_PAGES = set()


def comp_season(comp, season, rounds=None):
    """The season text a competition's pages print: the league season, or -
    for a single-year tournament - the year of its first match (this year
    when no fixtures are known)."""
    if comp not in SINGLE_YEAR_COMPS:
        return season
    import datetime
    days = [m.get("kickoff") or "" for r in (rounds or []) for m in (r.get("matches") or [])]
    days = [d for d in days if d[:4].isdigit()]
    return min(days)[:4] if days else str(datetime.date.today().year)


# the league chips at the top of the home page (user, 2026-10-22: «عايز دول
# بس، شيل الباقى»): these nine, in this order, nothing else
LEAGUE_BAR = ("Egyptian Premier League", "Premier League", "Primera Division",
              "Turkish Super Lig", "Saudi Pro League", "Ligue 1",
              "Bundesliga", "Serie A", "UEFA Champions League")

# fixed sidebar order (user's pick 2026-08-13); anything unlisted goes last
COMP_ORDER = ["Egyptian Premier League",
              "Egypt Cup", "Egyptian League Cup",   # right after the league (user ask 2026-11-03)
              "Premier League", "Primera Division",
              "Turkish Super Lig", "Saudi Pro League",
              "Saudi King Cup",         # the cup right after its league, as in Egypt (2026-12-28)
              "Ligue 1",
              "Bundesliga", "Serie A", "UEFA Champions League",
              "UEFA Europa League",     # right after the UCL (user ask 2026-10-15)
              "UEFA Conference League", # right after the UEL (user ask 2026-11-02)
              "CAF Champions League",   # after UCL (user pick 2026-09-02)
              "CAF Confederation Cup",  # right after the CAF CL (user ask 2026-10-17)
              "AFC Champions League Elite",   # with the continental club cups (2026-12-28)
              # the national teams before the Arab leagues (user, 2026-11-11:
              # «عايز بطولة تصفيات افريقيا وبطولة دورى الامم الاوروبية تظهر
              # فوق الدورى التونسى» - an international break's day showed
              # Tunisia's postponed rows above the matches being played)
              "Africa Cup of Nations Qualification",  # user ask 2026-09-20
              "UEFA Nations League",                  # user ask 2026-09-21
              "FIFA U-17 World Cup",                  # user ask 2026-11-11
              # the North African leagues (user ask 2026-11-02)
              "Moroccan Botola Pro", "Algerian Ligue 1", "Tunisian Ligue 1",
              "Libyan Premier League",
              # the Sudanese league (2026-12-03): where the audience grows
              "Sudan Premier League",
              # the Iraqi and the Syrian leagues (user ask 2026-11-19) - Arab first
              # divisions, so before the second division below
              "Iraq Stars League", "Syrian Premier League",
              # a second division comes after every Arab FIRST division (user,
              # 2026-11-11: «نزل الدورى التونسى تحت» when it sat after the cups)
              "Egyptian Second Division"]

# 365scores competition ids for the leagues TICKER_TEAMS scopes by name —
# must agree with LIVE_COMPS in worker.js
# (552,78,649,7,11,17,25,35,572,624,588,7016,573,627,557,560,554,559,7685,553,7808,6994,5582,6822,564,5481,623,5501).
# (LIVE_COMP_ID below adds the football-data leagues' 365scores ids)
S365_COMP_IDS = {
    "Egyptian Premier League": 552,
    "Turkish Super Lig": 78,
    "Saudi Pro League": 649,
    "CAF Champions League": 624,
    "Africa Cup of Nations Qualification": 588,
    "UEFA Nations League": 7016,
    "UEFA Europa League": 573,
    "CAF Confederation Cup": 627,
    "Moroccan Botola Pro": 557,
    "Algerian Ligue 1": 560,
    "Tunisian Ligue 1": 554,
    "Libyan Premier League": 559,
    "UEFA Conference League": 7685,
    "Egypt Cup": 553,
    "Egyptian League Cup": 7808,
    "Egyptian Second Division": 6994,   # 2026-11-11
    "FIFA U-17 World Cup": 5582,        # 2026-11-11
    "Iraq Stars League": 6822,          # 2026-11-19
    "Syrian Premier League": 564,       # 2026-11-19
    "Sudan Premier League": 5481,       # 2026-12-03
    "AFC Champions League Elite": 623,  # 2026-12-28
    "Saudi King Cup": 5501,             # 2026-12-28
}


# Every competition's id in the LIVE feed - /live.json games carry it as `c`.
# The football-data leagues are fetched by name from football-data, but the
# live layer reads them from 365scores (worker.js LIVE_COMPS: PL 7, PD 11,
# SA 17, BL1 25, FL1 35, UCL 572). The team card (2026-11-13) finds a
# team's live match only inside its table's own competition, so the Saudi
# «الأهلي» never lands on the Egyptian club's card.
LIVE_COMP_ID = {**S365_COMP_IDS,
                "Premier League": 7, "Primera Division": 11, "Serie A": 17,
                "Bundesliga": 25, "Ligue 1": 35, "UEFA Champions League": 572}
