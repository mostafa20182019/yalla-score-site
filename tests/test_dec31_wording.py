# -*- coding: utf-8 -*-
"""The wording rules of the five-agent review of 2026-12-31 (list items 26 to
30), each held by the gate and by a line in the writer's instructions.

    python tests/test_dec31_wording.py     (from the repo root)
"""
import io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())
import seo_gate as SG
import data_brief as DB

fails = 0
def ck(msg, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + msg + (f"  [{extra}]" if extra and not cond else ""))
    fails += not cond

def src(p):
    return io.open(p, encoding="utf-8").read()

def has(probs, word):
    return any(word in p for p in probs)

MATCH = {"kind": "report", "match": {"home": "مانشستر يونايتد", "away": "سندرلاند", "score": "2-0", "match_id": 1}}
def report(title):
    return SG.seo_problems({"kind": "report", "match_id": 1, "title": title, "summary": "", "body": "", "faq": []}, MATCH)

print("26. the title of a number piece")
PACK = {"kind": "data-number"}
def data(title, pack=PACK):
    return SG.seo_problems({"title": title, "summary": "", "body": "", "faq": []}, pack)
ck("«يحقق» / «يحتل» / «يسجل» at the head of the title is refused",
   has(data("الهلال السعودي يحقق أكثر انتصارات في الدوري السعودي بعد 16 جولة"), "number piece")
   and has(data("الأهلي يحتل المركز الثاني في الدوري المصري برصيد 27 نقطة"), "number piece")
   and has(data("الأهلي يسجل أغلب أهدافه بين الدقيقة 61 و75 في الدوري المصري"), "number piece"))
ck("the number in the past passes",
   not has(data("الهلال السعودي فاز في 14 من 16 مباراة قبل مواجهة النصر"), "number piece")
   and not has(data("بيراميدز لم يخسر في 13 جولة قبل مواجهة المقاولون العرب"), "number piece"))
ck("a head-to-head piece may say «يلتقي»: the match is still to come",
   not has(data("الزمالك يلتقي بيراميدز في الدوري المصري بعد سجل 26 مواجهة", {"kind": "data-h2h"}), "number piece"))
ck("a news piece (no pack) is not held to it",
   not has(SG.seo_problems({"title": "الأهلي يحتل المركز الثاني في الدوري المصري برصيد 27 نقطة", "summary": "", "body": "", "faq": []}), "number piece"))
ck("«قبل مواجهة» comes from the pack: a side's next match inside NEXT_OPP_D days",
   DB.NEXT_OPP_D == 7 and DB._soon({"kickoff": "2027-01-07", "status": "UPCOMING"}, "2026-12-31", 7)
   and not DB._soon({"kickoff": "2027-01-08", "status": "UPCOMING"}, "2026-12-31", 7)
   and not DB._soon({"kickoff": "2027-01-02", "status": "FINISHED"}, "2026-12-31", 7)
   and not DB._soon({"kickoff": "", "status": "UPCOMING"}, "2026-12-31", 7))

print("27. the story after the score")
ck("«أهداف وملخص المباراة» is refused", has(report("مانشستر يونايتد فاز على سندرلاند 2-0.. أهداف وملخص المباراة"), "ملخص"))
ck("«تعادل سلبي» after 0-0 is refused",
   has(report("نتيجة مباراة مانشستر يونايتد وسندرلاند 0-0: تعادل سلبي في الدوري الإنجليزي"), "says the score twice"))
ck("the story passes both",
   not has(report("نتيجة مباراة مانشستر يونايتد وسندرلاند 2-0: راشفورد سجل في الدقيقة 2"), "ملخص")
   and not has(report("نتيجة مباراة مانشستر يونايتد وسندرلاند 0-0: طرد شرقية في الدقيقة 81"), "says the score twice"))
ck("a preview is not touched by the report rule",
   not has(SG.seo_problems({"kind": "preview", "match_id": 1, "title": "موعد مباراة مانشستر يونايتد وسندرلاند والقناة الناقلة",
                            "summary": "", "body": "", "faq": []}, dict(MATCH, kind="preview")), "ملخص"))

print("28. the channel section last")
def preview(h2s):
    body = "".join(f"<h2>{h}</h2><p>نص.</p>" for h in h2s)
    return SG.seo_problems({"kind": "preview", "match_id": 1, "title": "موعد مباراة مانشستر يونايتد وسندرلاند والقناة الناقلة",
                            "summary": "", "body": body, "faq": []}, dict(MATCH, kind="preview"))
ck("in the middle it is refused",
   has(preview(["شكل الفريقين: مانشستر يونايتد وسندرلاند", "القناة الناقلة لمباراة مانشستر يونايتد وسندرلاند", "الأرقام"]), "LAST one"))
ck("last, or absent, it passes",
   not has(preview(["شكل الفريقين: مانشستر يونايتد وسندرلاند", "الأرقام", "القناة الناقلة لمباراة مانشستر يونايتد وسندرلاند"]), "LAST one")
   and not has(preview(["شكل الفريقين: مانشستر يونايتد وسندرلاند", "الأرقام", "المواجهات"]), "LAST one"))

print("29. a link's words")
def links(html, **kw):
    return SG.link_problems(html, **kw)
ck("a bare name to a table, a club page or a fixtures page is refused",
   len(links('<a href="/standings/egypt">الدوري المصري</a> <a href="/team/arsenal">أرسنال</a> '
             '<a href="/fixtures/egypt-cup">كأس مصر</a>')) == 3)
ck("the same links saying what is behind them pass",
   not links('<a href="/standings/egypt">ترتيب الدوري المصري</a> <a href="/team/arsenal">مباريات أرسنال وترتيبه</a> '
             '<a href="/fixtures/egypt-cup.html">مباريات كأس مصر</a> <a href="https://elgoon.com/scorers/egypt">هدافو الدوري المصري</a>'))
ck("an article or a match behind two words is refused, behind its news it passes",
   len(links('<a href="/a/1447">الجولة 12</a>')) == 1
   and not links('<a href="/a/1447">تعادل بيراميدز مع سموحة 0-0 في الجولة 12</a> <a href="/m/4804923">مباراة بيراميدز والمقاولون العرب</a>'))
ck("an outside link is nobody's business here", not links('<a href="https://example.com/x">هنا</a>'))
SG._cache["articles.json"] = [{"article_id": 900001, "title": "ترتيب الدوري الإنجليزي بعد الجولة 17"},
                              {"article_id": 900002, "title": "نتيجة مباراة كريستال بالاس وأرسنال 1-1: تعادل متأخر"}]
ck("a match piece links an article about one of its two sides only",
   len(links('<a href="/a/900001">ترتيب الدوري الإنجليزي بعد الجولة 17</a>', is_match=True, clubs=("فولهام", "أرسنال"))) == 1
   and not links('<a href="/a/900002">تعادل أرسنال مع كريستال بالاس 1-1</a>', is_match=True, clubs=("فولهام", "أرسنال")))
SG._cache.pop("articles.json", None)
SG._cache.pop("targets", None)

print("30. the same subject, the same angle")
OLD, NEW = "الأهلي يسجل 6 من أهدافه في الدوري المصري بين الدقيقة 61 و75", "الأهلي يسجل أغلب أهدافه بين الدقيقة 61 و75 في الدوري المصري"
ck("the two Ahly headlines are one headline", SG.same_angle(NEW, OLD))
ck("another number of the same club is another headline",
   not SG.same_angle("الأهلي سجل 15 من أهدافه الـ26 في الشوط الثاني بالدوري المصري", OLD))
ck("the gate refuses the repeat when the pack names the earlier piece",
   has(data("الأهلي سجل 7 من أهدافه في الدوري المصري بين الدقيقة 61 و75",
            {"kind": "data-minutes", "previous_piece": {"article_id": 1406, "title": OLD}}), "repeats article 1406"))
_arts = [{"article_id": 1406, "title": OLD, "pub_date": "2026-12-16", "sources": [{"note": "data:minutes:al-ahly:11"}]}]
ck("the subject rests 21 days: the piece of 16 December still holds on the 30th, and lets go on 6 January",
   DB.SUBJECT_GAP_D == 21 and DB.subject_written(_arts, "minutes", "al-ahly", "2026-12-30") == (1406, 14)
   and DB.subject_written(_arts, "minutes", "al-ahly", "2027-01-06") is None)
ck("after the rest the pack names the earlier title, so the writer takes another angle",
   DB.last_piece(_arts, "minutes", "al-ahly", "2027-01-06") == {"article_id": 1406, "title": OLD, "days_ago": 21}
   and DB.last_piece(_arts, "minutes", "zamalek", "2027-01-06") is None
   and 'brief["previous_piece"] = prev' in src("data_brief.py"))

print("the writer is told all five")
m, d, r = (src(f".github/prompts/{n}-article.md") for n in ("match", "daily", "round"))
ck("match pieces: the story, the stake, the channel last, the links",
   "أهداف وملخص المباراة» / «أهداف وملخص»" in m and "SECOND sentence says what the match decides" in m
   and "The channel section is the LAST section, or absent" in m and "A link's words say what is behind it" in m)
ck("no title form in the instructions still ends on «أهداف وملخص المباراة»", ".. أهداف وملخص المباراة" not in m)
ck("data pieces: the number in the past, the opponent from the pack, another angle",
   "`next_opponent`" in d and "`previous_piece`" in d and "A link's words say what is behind it" in d)
ck("round pieces: the links", "A link's words say what is behind it" in r)
print("ALL OK" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
