# -*- coding: utf-8 -*-
r"""The head-to-head page's title and description (2026-12-25, after the GSC
read of that day; user: «نفّذ الحالتين - عنوان بالأرقام، وعنوان الموعد لما
تكون فيه مباراة خلال 7 أيام»).

    python tests/test_h2h_titles.py      (from the repo root)
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

from site_lib import h2h as H        # noqa: E402

fails = 0


def check(cond, msg):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails += 1


Z, P = "الزمالك", "بيراميدز"
check(H.seo_title(Z, P, 26, 12, 3, True) == "مواجهات الزمالك وبيراميدز: 12 فوزًا مقابل 3 في 26 مباراة",
      "a full record: «تاريخ مواجهات» + the real numbers")
check(H.seo_title("ريال مدريد", "برشلونة", 13, 6, 7, False) == "مواجهات ريال مدريد وبرشلونة: 6 انتصارات مقابل 7 في آخر 13 مباراة",
      "the feed's window: «في آخر N مباراة», never «تاريخ»")
check("ولا فوز لسيراميكا" in H.seo_title("الأهلي", "سيراميكا", 16, 12, 0, False), "a side with no win is said so")
check(H.wins_word(1) == "فوز واحد" and H.wins_word(2) == "فوزان" and H.wins_word(5) == "5 انتصارات" and H.wins_word(11) == "11 فوزًا",
      "the count reads as Arabic")
long_a, long_b = "نادي الاتحاد السكندري الرياضي", "نادي سيراميكا كليوباترا لكرة القدم"
check(H.seo_title(long_a, long_b, 16, 5, 4, False) == f"مواجهات {long_a} و{long_b}: كل النتائج",
      "two long names: the same title with less in it, never a longer one")
check(H.seo_title("الأهلي", "الزمالك", 81, 42, 14, True) == "مواجهات الأهلي والزمالك: 42 فوزًا مقابل 14 في 81 مباراة",
      "the form the owner chose (2026-12-30)")
check(H.seo_title("نوتنجهام فورست", "وولفرهامبتون واندررز", 24, 11, 10, False) == "مواجهات نوتنجهام فورست ووولفرهامبتون واندررز: 11 فوزًا مقابل 10",
      "past TITLE_FIT the span is dropped first")
check(H.seo_title("ميلان", "كومو", 5, 3, 1, False).endswith("3 انتصارات مقابل فوز واحد في آخر 5 مباريات")
      and H.seo_title("ميلان", "كومو", 5, 3, 2, False).endswith("مقابل فوزين في آخر 5 مباريات"), "one win and two wins read as words")
check(all(len(H.seo_title(x, y, n, wa, wb, f)) <= H.TITLE_FIT for x, y, n, wa, wb, f in (
    ("الأهلي", "الزمالك", 81, 42, 14, True), ("ريال مدريد", "برشلونة", 13, 6, 7, False), ("الاتحاد المنستيري", "النجم الرياضي بالمتلوي", 12, 5, 3, False),
    ("نوتنجهام فورست", "وولفرهامبتون", 24, 11, 10, False))), "a title with wins on both sides fits TITLE_FIT")
check(H.seo_title(Z, P, 26, 12, 3, True, soon=True, tv=True) == "الزمالك وبيراميدز: موعد المباراة والقناة وتاريخ المواجهات (26 مباراة)",
      "a meeting within a week: the title opens with the match")
check("والقناة" not in H.seo_title(Z, P, 26, 12, 3, True, soon=True, tv=False), "no channel known: the title does not promise one")
check(H.seo_title("ريال مدريد", "برشلونة", 13, 6, 7, False, soon=True) == "ريال مدريد وبرشلونة: موعد المباراة ونتائج آخر 13 مباراة",
      "soon + the feed's window: «نتائج آخر N», not «تاريخ»")
check(H.days_to({"kickoff": "2026-12-27T18:00:00Z"}, "2026-12-25") == 2 and H.days_to({}, "2026-12-25") is None
      and H.SOON_DAYS == 7, "the window is seven days from the kick-off date")
d0 = H.seo_desc(Z, P, 26, 12, 3, 11, "الزمالك 1 - 0 بيراميدز.", "لعب الفريقان 26 مباراة.")
# since 2026-12-31 (item 13) it ends with what only the page holds, when that fits
check(d0 == "آخر مباراة بين الزمالك وبيراميدز: الزمالك 1 - 0 بيراميدز. لعب الفريقان 26 مباراة. كل النتائج بالتاريخ والبطولة.",
      "no coming match: the last result, the lead, then what only the page holds")
d1 = H.seo_desc(Z, P, 26, 12, 3, 11, "الزمالك 1 - 0 بيراميدز.", "x", "مباراة بيراميدز والزمالك يوم الأحد 27 ديسمبر.")
check(d1.startswith("مباراة بيراميدز والزمالك يوم الأحد 27 ديسمبر. آخر مباراة: الزمالك 1 - 0 بيراميدز.")
      and d1.endswith("في 26 مباراة فاز الزمالك 12 وبيراميدز 3 وتعادلا 11."), "a coming match: it leads, then the last result and the tally")
# a namesake pair in another country's league never joins (the Saudi page showed a Libyan match)
_sa = {"slug": "al-hilal-al-nassr", "a": "الهلال", "b": "النصر", "league": "Saudi Pro League"}
check(not H.is_pair(_sa, "النصر", "الهلال", "Libyan Premier League"), "the Libyan «النصر والهلال» is not the Saudi pair")
check(H.is_pair(_sa, "النصر", "الهلال", "Saudi Pro League"), "the Saudi league's match is")
check(H.is_pair(_sa, "النصر", "الهلال", "AFC Champions League Elite") == ({H.ar_team_in("النصر", "AFC Champions League Elite"), H.ar_team_in("الهلال", "AFC Champions League Elite")} == {"الهلال", "النصر"}),
      "a continental competition is judged by the names alone, as before")

src = open("site_pages/h2h.py", encoding="utf-8").read()
check("H.seo_title(" in src and "H.seo_desc(" in src and "0 <= _d <= H.SOON_DAYS" in src, "the page uses both")

print("\nall good" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
