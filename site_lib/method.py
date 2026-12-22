"""«كيف نحسب» (/method): the one page that explains the match numbers.

Until 2026-12-22 every match page carried the same explanatory sentences under
its sections (what xG measures, how the usual eleven is counted, where
stoppage minutes sit...). An AdSense-style read found ~10 of them word for
word on 24-30 of 30 match pages. The explanations live once, in
site_src/templates/method.html; a section keeps a short link to its part.

The ids here are the <h2 id> of that template - test_method_page.py holds
the two together."""

URL = "/method.html"

# anchor -> the link's words on a match page
LINKS = {
    "pre": "كيف نحسب هذه الأرقام؟",
    "post": "كيف نحسب هذه الأرقام؟",
    "five": "من أين هذه الأرقام؟",
    "xg": "ما هي الأهداف المتوقعة (xG)؟",
    "ribbon": "كيف يُقرأ خط الدقائق؟",
    "xi": "كيف نقارن التشكيلين؟",
    "usual": "كيف نحسب «التشكيل المعتاد»؟",
    "ratings": "من أين التقييمات؟",
}


def how(anchor):
    """The link a section shows in place of its old fixed note."""
    return f'<a class="how" href="{URL}#{anchor}">{LINKS[anchor]}</a>'
