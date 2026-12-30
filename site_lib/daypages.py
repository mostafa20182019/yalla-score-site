# -*- coding: utf-8 -*-
"""/day/<date> - the data side (2026-12-03, item 42 of the rival-sites review:
«نتائج مباريات أمس» and «مباريات يوم السبت» are searched by DATE, and the day
list lived only inside the home page, behind an arrow).

The pool is the feed's days plus the archive's:
  * a day the feed holds is shown as the feed has it;
  * an older day comes from the archive, and only its FINISHED matches - an
    archived row that never got its final score is not printed as a fixture
    of a day that has passed;
  * today has a page too (2026-12-25: /day/<today> was a 404 on the very day
    people search «مباريات اليوم <date>» - the page had ranked as «a day to
    come», then vanished for a day). The home page stays the live one.
A day's page never goes away once the archive holds it, so a link to it keeps
working after the day leaves the feed."""

# fewer matches: the page is written, not indexed. 3 until 2026-12-21: the
# AdSense-style read of that day found the days of three to five matches at
# 90-150 words, the thinnest pages the sitemap named
MIN_INDEX = 6
# a day to come is indexed only this near: further out the page is a list of
# kick-off times that will still change (the sitemap named 1-4 January on 21
# December, at 79-124 words)
AHEAD_INDEX_D = 7


def indexed(day, today, n):
    """True when the day's page is worth a place in the index: enough matches,
    and not further ahead than AHEAD_INDEX_D days."""
    from datetime import date
    if n < MIN_INDEX:
        return False
    try:
        return (date.fromisoformat(day[:10]) - date.fromisoformat(today[:10])).days <= AHEAD_INDEX_D
    except ValueError:
        return False


def pool(matches, archive, today, finished, with_today=False):
    """{day: [match]} for every day but `today` (with_today: today as the feed has it)."""
    feed_days = {str(m.get("kickoff") or "")[:10] for m in matches or []}
    out, seen = {}, set()
    for m in matches or []:
        d = str(m.get("kickoff") or "")[:10]
        if d and (with_today or d != today):
            out.setdefault(d, []).append(m)
            seen.add(m.get("match_id"))
    for m in archive or []:
        d = str(m.get("kickoff") or "")[:10]
        if not d or d == today or d in feed_days or m.get("match_id") in seen:
            continue
        if d < today and finished(m):
            out.setdefault(d, []).append(m)
            seen.add(m.get("match_id"))
    return out


def n_matches(n):
    return ("مباراة واحدة" if n == 1 else "مباراتان" if n == 2 else f"{n} مباريات" if n <= 10 else f"{n} مباراة")


def n_comps(n):
    return ("بطولة واحدة" if n == 1 else "بطولتين" if n == 2 else f"{n} بطولات" if n <= 10 else f"{n} بطولة")


def tv_rows(matches, label_of, tv_of):
    """[(competition label, channels)] of a day's matches, in the order the
    matches come, only where a channel is known (the feed's own for a match,
    else the competition's verified one). 2026-12-25: a day page named no
    channel anywhere, and «القنوات الناقلة» is half of what the day is searched for."""
    out = {}
    for m in matches:
        ch = str(m.get("channel") or "").strip() or tv_of(m)
        if not ch:
            continue
        got = out.setdefault(label_of(m.get("competition") or ""), [])
        if ch not in got:
            got.append(ch)
    return [(k, "، ".join(v)) for k, v in out.items() if k]


def faq(day_txt, n, labels, first, tv, is_today=False):
    """[(question, answer)] of a day that has not passed - computed, nothing
    written by hand. `first` = (home, away, competition label, time) or None."""
    when = f"اليوم {day_txt}" if is_today else f"يوم {day_txt}"
    qa = [(f"كم مباراة تقام {when}؟",
           f"تقام {n_matches(n)} في {n_comps(len(labels))} {when}.")]
    if first and first[3]:
        qa.append((f"ما أول مباراة {when}؟",
                   f"أول مباراة {first[0]} و{first[1]}" + (f" في {first[2]}" if first[2] else "")
                   + f" الساعة {first[3]} بتوقيت القاهرة."))
    if tv:
        qa.append((f"ما القنوات الناقلة لمباريات {when}؟", " ".join(f"{k}: {v}." for k, v in tv)))
    return qa


def _rel_day(day, today):
    """-1 = yesterday, 1 = tomorrow, else None."""
    from datetime import date
    try:
        d = (date.fromisoformat(day[:10]) - date.fromisoformat(today[:10])).days
    except ValueError:
        return None
    return d if d in (-1, 1) else None


def week_strip(order, i, span=3):
    """The days around day `i` of `order` that have a page: up to `span` each
    side, oldest first, without the day itself (2026-12-30: 112 day pages
    were a previous/next chain, up to 112 clicks from the home page)."""
    return order[max(0, i - span):i] + order[i + 1:i + 1 + span]


def texts(day, day_txt, today, n, labels, tv=False):
    """(h1, title, description) of a day's page. `tv`: the page names channels,
    so the title may promise them."""
    past = day < today
    if day == today:
        lead = "، ".join(labels[:4])
        h1 = f"مباريات اليوم {day_txt}"
        return (h1, f"{h1}: المواعيد والقنوات الناقلة" if tv else f"{h1}: المواعيد والنتائج",
                f"{n_matches(n)} في {n_comps(len(labels))} اليوم {day_txt}" + (f": {lead}" if lead else "")
                + ". المواعيد بتوقيت القاهرة والنتائج بعد نهاية كل مباراة.")
    # the day before and the day after are searched by those words
    # (2026-12-30): «نتائج مباريات أمس», «مباريات الغد»
    rel = _rel_day(day, today)
    h1 = (f"نتائج مباريات أمس {day_txt}" if rel == -1 else f"مباريات الغد {day_txt}" if rel == 1
          else f"{'نتائج' if past else 'مواعيد'} مباريات {day_txt}")
    lead = "، ".join(labels[:4])
    desc = (f"{n_matches(n)} في {n_comps(len(labels))} يوم {day_txt}"
            + (f": {lead}" if lead else "")
            + (". نتائج المباريات ومسجلو الأهداف." if past else ". المواعيد بتوقيت القاهرة."))
    return h1, (f"{h1} والقنوات الناقلة" if tv and not past else h1), desc
