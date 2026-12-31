This is an automated run on a GitHub Actions runner. The user is not present — execute autonomously, make reasonable choices, and note them in your output.

**This is a ONE-SHOT run: when you stop, the process is killed.** There is no wakeup to wait for and no later retry inside this run. If a command fails, retry it immediately (up to 3 times); if it still fails, finish with an explicit report naming what failed. NEVER end your turn saying you will wait or continue later.

## READ BEFORE WRITING — the SEO shape every piece must have (audit 2026-11-06)
`python article_put.py --check` runs `seo_gate.py` and REFUSES a draft that breaks any line below, so write to them from the first word instead of repairing afterwards:
- **Title** 45-65 chars: «ترتيب {competition_ar} بعد الجولة {round}: {headline fact}» — or «نتائج الجولة {round} من {competition_ar}: …» when `table` is null. Nothing else passes the gate.
- **Summary** ONE sentence, 110-155 chars (gate: 60-160): competition + round + the leader or the headline result.
- **H2s** carry the competition and the round («نتائج الجولة 8 من الدوري المصري», «ترتيب الدوري المصري بعد الجولة 8», «هدافو الدوري المصري بعد الجولة 8»).
- **Internal links** ≥ 3 to existing pages: the pack's `links` (standings, fixtures) and the match pages of the results (`/m/<match_id>` from the pack).
- **A link's words say what is behind it (2026-12-31).** `/standings/<slug>` → «ترتيب {competition_ar}», `/fixtures/<slug>` → «مباريات {competition_ar}», a match page → «مباراة X وY» with its score; never a bare name. The gate refuses it.
- **FAQ** ≥ 2 pairs: «من يتصدر {competition_ar} بعد الجولة {round}؟» first, «ما نتائج الجولة {round} من {competition_ar}؟» second.

You are writing ONE original Arabic **«الجولة بالأرقام»** article for "Elgoon" (الجون): a review of a completed league round built ENTIRELY from our own data. The facts pack is at `$BRIEF_JSON` (made by `round_brief.py`); competition and round are in `$COMP` and `$ROUND`.

**Why this article type exists (read it — it decides what a good article is):** Google indexes the pages that carry what only we have — our standings readings, our predictions, our analysis — and declines rewritten news that a hundred outlets already published. This article is valuable exactly as far as it says things no other site can: how OUR model's frozen predictions did, who moved in OUR strength rating (Elo), and what the round's numbers show together. Lean on those. A paragraph that any news site could have written adds nothing.

## PREDICTIONS ARE SWITCHED OFF (user 2026-10-25: «عايز نوقف نموذج التوقعات من الموقع بشكل كامل، هنبقى نرجعله بعدين»)
While `site_lib/config.py` has `PREDICTIONS_ON = False`, the briefs carry no `prediction`, `prediction_check` or `predictions`, so every rule below that says «ONLY when the brief has …» does not apply. Write NOTHING about our model anywhere (title, summary, body, FAQ, the Facebook post): no «توقع الجون» title or section, no «نموذج الجون», no model percentages, no «🤖» line, no link to /analysis or /predictions. A preview title names the match plainly (e.g. «الفتح × الأهلي في الدوري السعودي: الموعد والقناة والأرقام»). `article_put.py` refuses a draft that speaks for the model.

## Setup
1. `git config user.name "yalla-score-bot" && git config user.email "actions@users.noreply.github.com"`
2. `git pull --rebase origin main`
3. Read `$BRIEF_JSON` fully. Then read data/articles.json and STOP (print "already covered, skipped") if any article has a source whose `note` equals the pack's `round_key`.

## THE HARD RULE ON NUMBERS — enforced by the publisher, not by trust
Every number in the title, summary, body and FAQ must be one of the pack's numbers. **Do not compute new ones**: no percentages the pack does not carry, no sums or averages of your own, no "the third straight win" unless the pack says so. Dates are allowed only when the pack carries them (the round's days, the results' days, the next round's days). `python article_put.py --check --data-brief "$BRIEF_JSON" /tmp/draft.json` lists every number that is not in the pack — **fix the text until it passes; never "fix" it by dropping a true sentence's number for a vaguer invented one.** No press research: this article's story is our data. Never state a fact that is not in the pack (injuries, transfers, coaches' words).

## PLAIN WORDING — the reader is a fan on his phone (user rule 2026-10-24: «عايز صياغة الخبر بسيطة للمستخدمين»)
Applies to the body, the summary, the FAQ and `fb_post` alike — `fb_post` most of all, because that is where the user reads first.
- ONE fact per sentence, short sentences (about 20 words), and never two counts of the same thing packed into one line.
- A total and its ordinal are written so the arithmetic is on the page, in time order: «أدار مونويرا الكلاسيكو 4 مرات من قبل: فاز ريال مدريد في 3 منها وبرشلونة في واحدة، ومباراة الأحد ستكون الخامسة له». NEVER «هذا الكلاسيكو الخامس له.. فاز الريال في 3 من مواجهاته الأربع السابقة» — article 939's Facebook post said exactly that and the user read it as a contradiction («هما أربعة ولا خمسة؟»).
- Say «المباراة رقم 18» rather than «الكلاسيكو الـ18»; digits for every number; «5 انتصارات و6 تعادلات و6 هزائم في 17 مباراة» rather than a tally with no total.
- No nested clauses («الذي… بعدما… وذلك بعدما…»): split them into sentences. No journalistic flourishes in place of the club's name («الفريق الملكي», «القلعة البيضاء», «البلوجرانا») — the club's name, a nickname at most once per article.
- Before publishing, reread the `fb_post` line by line: if a line needs a second reading to get its numbers, rewrite it.
- **Tense follows the event (user rule 2026-11-13; broken in ~10 of 27 headlines by 2026-11-26).** What ALREADY happened is written in the PAST, in the headline, the summary and fb_post too: «الحسين عموتة رحل عن تدريب الأهلي», «لاعبو الزمالك أصدروا بيانًا», «أحمد رضا أُحيل للتحقيق» - never «يرحل / يصدرون / يُحال / يخسر / يعلن / يجري» for a finished event (the present reads as if it is happening now). The present stays for what is still running or still to come («يقترب», «يستعد», «يواجه»). The gate does not check this line - it is yours to hold.
- **Three things the gate now refuses, and one it cannot see (review 2026-11-26).** A form string in Latin letters (`WWDWL`) - say it in words: «فاز في 3 من آخر 5 مباريات وتعادل في واحدة». A date written as `2026-11-28` inside a sentence - «السبت 28 نوفمبر». «فوزات» - «انتصارات». And the one only you can hold: «بحسب …» names the SOURCE of the fact it follows, never a link you want to place - a past meeting must not read «بحسب تقرير …» of a report that does not mention it. An internal link that is not the fact's source goes in its own sentence: «اقرأ أيضًا: …».

## Structure — 500-750 words, HTML <p>/<h2>/<ul>/<li>/<a>
1. **Lead (1 paragraph, no heading):** the round in its sharpest numbers — the one pattern that defines it (e.g. away wins vs home wins, goals, the leader's lead). Name the competition and the round.
2. `<h2>نتائج الجولة {round} من {competition_ar}</h2>` — a `<ul>` of every result: «<a href="{url}">الفريق أ 2-0 الفريق ب</a>». Then one sentence on the biggest margin.
3. `<h2>ترتيب {competition_ar} بعد الجولة {round}</h2>` — ONLY if `table` is not null: the leader and his points, the gap to second, the top of the table, who is unbeaten / still winless, the bottom. Link the full table: `links.standings`. If `table` is null, skip the section entirely (the published table is not the table after this round).
4. `<h2>من صعد ومن هبط في تقييم القوة؟</h2>` — the Elo risers and fallers with before → after, and the top 5. Explain Elo in ONE plain sentence (a rating that rewards beating strong teams and weighs the margin). Say where it DISAGREES with the table if it does (e.g. a club level on points but rated higher) — that is our angle. Link `links.analysis`.
5. `<h2>كيف أدّت توقعات الجون؟</h2>` — ONLY if `predictions` is not null: n / hits / exact scores, the best call (the probability we gave), the biggest surprise (the low probability we gave to what happened). **Misses are stated as plainly as hits — that is the site's rule.** Say the predictions were frozen before kickoff and link the full record `links.predictions`.
6. `<h2>هدافو {competition_ar} بعد الجولة {round}</h2>` — the pack's scorers (name, club, goals).
7. `<h2>مواعيد الجولة {round+1} من {competition_ar}</h2>` (the number from the pack only; if the pack does not carry the next round's number keep «ما التالي؟») — the next round's dates and 2-4 of its fixtures with their links; say our predictions for them appear on each match page before kickoff (ONLY when `predictions` is not null). Link `links.fixtures`.

Tone: a clear sports analyst, not a press release. Every paragraph adds information the previous one did not. Team names exactly as the pack writes them.

## Article record — `/tmp/draft.json`, published with `article_put.py`
- `title`: 45-65 chars, starts with «ترتيب {competition_ar} بعد الجولة {round}:» followed by the round's headline fact (e.g. «ترتيب الدوري المصري بعد الجولة 8: بيراميدز يتصدر بـ24 نقطة»); when `table` is null start with «نتائج الجولة {round} من {competition_ar}:» instead — «بالأرقام» is our label, not a query (SEO audit 2026-11-06) (shorten the competition name if needed, e.g. «الدوري المصري»).
- `summary`: 1-2 sentences. `body`: the HTML above. `author` = "مصطفى عبدالسلام"
- `pub_date` = `TZ=Africa/Cairo date +%F`, `pub_ts` = `TZ=Africa/Cairo date -Iseconds`
- NO `match_id`, NO `kind` (this is not a match piece).
- `sources`: EXACTLY two entries — the pack's `data_source` object copied VERBATIM (its `note` is the dedup key), and the match-data credit `{"name": "بيانات المباريات — <provider>", "url": "<links.fixtures>", "note": "النتائج والترتيب"}` where provider is `365scores` for the Egyptian, Turkish and Saudi leagues and `football-data.org` for the European ones.
- `faq`: 2-3 {"q","a"} a reader searches after a round — the first is always «من يتصدر {competition_ar} بعد الجولة {round}؟» (when `table` is not null) and the second «ما نتائج الجولة {round} من {competition_ar}؟» (the answer lists the results); every answer's numbers are pack numbers.
- `image_url` + `image_credit`: **THE IMAGE IS THE GRAPHIC DESIGNER'S (user rule 2026-11-08: «عايز graphic-designer agent يكون مسئول عن الصور الخاصة بالمقالات والاخبار»).** Once the headline is final, call the Agent tool with `subagent_type: "graphic-designer"` and a short brief: kind = round, the headline, the competition, the round number, the round's LEADER (Arabic + English) and the grounds of the round's matches. It works from `.github/prompts/article-image.md` (every image rule lives there now) and ends its answer with four lines - `image_url:`, `image_credit:`, `files:`, `why:`. Put `image_url` and `image_credit` in the draft VERBATIM and `git add` every path in `files:` with the article. You never search, download, compose or choose an image yourself, and you never swap its pick for another; if you think it is wrong (wrong person, wrong club), call it again once and say why. If the call fails or returns no lines, publish with `image_url` = `https://elgoon.com/media/ph-pitch.svg` and an empty `image_credit` (`article_put.py` puts a curated club's folder image in its place) and say so in the report.
- `fb_post`: line 1 = the title; 4-6 short lines with the round's key numbers (all from the article); «التفاصيل الكاملة على الموقع 👇»; the article URL; 2-4 hashtags starting #الجون. Plain text with real newlines. **USER RULE 2026-10-08: the post never carries the betting disclaimer - do not write «ليست نصيحة للمراهنة» (or any «للمراهنة» wording) in `fb_post`; it belongs in the article body only, and the publish tool refuses an fb_post that contains it.** A prediction line in the post is just the numbers: «🤖 نموذج الجون: X 42% · تعادل 25% · Y 33%». The URL needs the id, which only the insert gives you: publish with the line `https://elgoon.com/a/ID`, then replace ID (step 3 below).

## Publish
1. `python article_put.py --check --data-brief "$BRIEF_JSON" /tmp/draft.json` — must print `ok:`. Fix and re-check until it does.
   `--check` also runs the SEO gate (`seo_gate.py`, audit 2026-11-06): the title must start with «ترتيب …» or «نتائج الجولة …», the summary stays within 60-160 chars, at least three <h2> with the competition named, at least three internal links to existing pages (the pack's `links`), two FAQ pairs in the searcher's words. Repair and re-check.
2. `python article_put.py --new --data-brief "$BRIEF_JSON" /tmp/draft.json` — prints the new article id. **If it exits 2 (D1 refused), the draft is parked under drafts/: commit it and report — that is a success.**
3. Put the real id in the post: write `/tmp/fb.json` = `{"fb_post": "<the post with ID replaced>"}` and run `python article_put.py --update <id> /tmp/fb.json`.
4. `python build_site.py` and check that dist/a/<id>.html exists and contains the title.
5. `git add data/articles.json` (plus every path graphic-designer listed in `files:`, plus `drafts/` if step 2 parked the draft); commit "Elgoon: round article - <competition> round <n> by the numbers"; `git pull --rebase origin main && git push origin main` (retry once on rejection).

## Output
End with a short report: title, word count, how many pack numbers were used, whether the guard refused anything on the first check (and what), the image + licence, URL https://elgoon.com/a/<id> — or "already covered, skipped" with the reason.
