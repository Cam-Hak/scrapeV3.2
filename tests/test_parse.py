from datetime import date, datetime, timedelta

from bs4 import BeautifulSoup

from scraper.parse import (_article_text, _date, _dateline, _is_blob, _page_paragraphs,
                           _parse_date, _relative, _site, find_items, find_links, first_pdf)
from scraper.keywords import load
from scraper.recipe import Recipe

NOW = datetime(2026, 9, 4, 12, 0)


def test_a_slash_date_reads_month_first_by_default():
    assert _parse_date("03/09/2026") == date(2026, 3, 9)


def test_a_slash_date_reads_day_first_on_a_day_first_site():
    assert _parse_date("03/09/2026", dayfirst=True) == date(2026, 9, 3)


def test_a_month_name_is_unaffected_by_the_flag():
    assert _parse_date("September 2, 2026", dayfirst=True) == date(2026, 9, 2)
    assert _parse_date("2 September 2026", dayfirst=True) == date(2026, 9, 2)


def test_an_iso_date_is_unaffected_by_the_flag():
    assert _parse_date("2026-09-02", dayfirst=True) == date(2026, 9, 2)


def test_a_dateline_honours_the_flag():
    assert _dateline("MELBOURNE, 03/09/2026 -- opening line", dayfirst=True) == date(2026, 9, 3)


def test_a_date_element_honours_the_flag():
    soup = BeautifulSoup("<time>03/09/2026</time>", "html.parser")
    assert _date(soup, "time", dayfirst=True) == date(2026, 9, 3)


LISTING = """
<div class="row"><time>03/09/2026</time><a href="/read/one">One</a></div>
"""


def test_a_listing_row_date_honours_the_flag():
    r = Recipe(link_selector="a", url_filter="", headline_selector="", date_selector="time",
               item_selector=".row", date_on_listing=True, dayfirst=True)
    assert find_items(LISTING, "https://site.test/n", r)[0]["date"] == date(2026, 9, 3)


def test_a_recipe_saved_before_the_flag_existed_still_loads():
    old = ('{"link_selector": "a", "url_filter": "", "headline_selector": "h1",'
           ' "date_selector": "time"}')
    assert Recipe.from_json(old).dayfirst is False


def test_the_flag_survives_a_save_and_load():
    r = Recipe("a", "", "h1", "time", dayfirst=True)
    assert Recipe.from_json(r.to_json()).dayfirst is True


def test_hours_ago_is_the_day_it_was_read():
    assert _relative("2 hours ago", NOW) == date(2026, 9, 4)
    assert _relative("45 minutes ago", NOW) == date(2026, 9, 4)


def test_hours_are_counted_from_now_not_from_midnight():
    assert _relative("10 hours ago", datetime(2026, 9, 4, 9, 0)) == date(2026, 9, 3)
    assert _relative("10 hours ago", datetime(2026, 9, 4, 23, 0)) == date(2026, 9, 4)


def test_days_and_weeks_ago_count_backwards():
    assert _relative("3 days ago", NOW) == date(2026, 9, 1)
    assert _relative("2 weeks ago", NOW) == date(2026, 8, 21)


def test_today_and_yesterday_are_understood():
    assert _relative("Today", NOW) == date(2026, 9, 4)
    assert _relative("Yesterday", NOW) == date(2026, 9, 3)
    assert _relative("just now", NOW) == date(2026, 9, 4)


def test_a_bare_article_counts_as_one():
    assert _relative("an hour ago", NOW) == date(2026, 9, 4)
    assert _relative("a day ago", NOW) == date(2026, 9, 3)


def test_abbreviated_units_are_understood():
    assert _relative("5 mins ago", NOW) == date(2026, 9, 4)
    assert _relative("1 hr ago", NOW) == date(2026, 9, 4)
    assert _relative("45 seconds ago", NOW) == date(2026, 9, 4)
    assert _relative("2 years ago", NOW) == date(2024, 9, 4)


def test_a_prefix_in_front_of_the_ago_phrase_is_ignored():
    assert _relative("Posted 2 hours ago", NOW) == date(2026, 9, 4)
    assert _relative("Updated: 3 days ago", NOW) == date(2026, 9, 1)
    assert _relative("· 3 days ago", NOW) == date(2026, 9, 1)


def test_ago_must_be_a_whole_word():
    assert _relative("3 days agony", NOW) is None


def test_an_absurd_count_is_refused_rather_than_raising():
    assert _relative("1000000000 days ago", NOW) is None
    assert _relative("9999999999 minutes ago", NOW) is None


def test_a_real_date_is_not_relative():
    assert _relative("September 2, 2026", NOW) is None
    assert _relative("03/09/2026", NOW) is None


def test_prose_that_merely_opens_with_a_day_word_is_not_a_date():
    assert _relative("Todays Business News", NOW) is None
    assert _relative("Today's Business News", NOW) is None
    assert _relative("Today in Energy", NOW) is None
    assert _relative("Yesterdays Papers", NOW) is None


def test_a_day_word_followed_by_a_time_still_counts():
    assert _relative("Today, 3:45 PM", NOW) == date(2026, 9, 4)
    assert _relative("Yesterday 18:00", NOW) == date(2026, 9, 3)


def test_a_date_element_falls_back_to_relative_text():
    soup = BeautifulSoup("<span>2 days ago</span>", "html.parser")
    assert _date(soup, "span") == date.today() - timedelta(days=2)


def test_a_datetime_attribute_beats_the_relative_text():
    soup = BeautifulSoup('<time datetime="2026-09-02">2 days ago</time>', "html.parser")
    assert _date(soup, "time") == date(2026, 9, 2)


def test_a_later_tag_holding_a_real_date_beats_an_earlier_relative_one():
    soup = BeautifulSoup(
        '<div class="meta"><span>2 days ago</span><time>2019-08-14</time></div>',
        "html.parser")
    assert _date(soup, ".meta *") == date(2019, 8, 14)


def test_a_prefix_in_front_of_a_day_word_is_ignored():
    assert _relative("Posted today", NOW) == date(2026, 9, 4)
    assert _relative("Updated: Yesterday", NOW) == date(2026, 9, 3)
    assert _relative("Published Today", NOW) == date(2026, 9, 4)


def test_a_day_word_with_a_trailing_time_or_separator_still_counts():
    assert _relative("Yesterday at 5:00 PM", NOW) == date(2026, 9, 3)
    assert _relative("Today, 3:45 PM EST", NOW) == date(2026, 9, 4)
    assert _relative("Today |", NOW) == date(2026, 9, 4)
    assert _relative("yesterday.", NOW) == date(2026, 9, 3)


def test_prose_that_happens_to_contain_an_ago_phrase_is_not_a_date():
    assert _relative("The plant opened 5 years ago and employs 200.", NOW) is None


def test_an_ago_phrase_may_not_start_inside_another_word():
    assert _relative("China hours ago", NOW) is None
    assert _relative("COVID-19 days ago", NOW) is None


def test_months_and_years_use_calendar_arithmetic():
    assert _relative("6 months ago", NOW) == date(2026, 3, 4)
    assert _relative("1 month ago", NOW) == date(2026, 8, 4)
    assert _relative("2 years ago", NOW) == date(2024, 9, 4)


def test_a_pruned_class_is_kept_out_of_the_body():
    html = ("<html><body><article><p>The agency announced a new rule on Tuesday morning.</p>"
            "<ul class='node--view-mode-card__list'><li>Another release entirely</li></ul>"
            "</article></body></html>")
    assert "Another release" in (_article_text(html) or "")
    assert "Another release" not in (_article_text(html, ["node--view-mode-card__list"]) or "")


def test_a_date_survives_a_phone_number_beside_it():
    byline = "ARL Events | 202-296-2296 | events@arl.org |  August 25, 2026"
    assert _parse_date(byline) == date(2026, 8, 25)


def test_a_byline_date_element_is_read_through_the_contact_details():
    soup = BeautifulSoup(
        '<span class="post-date">Kaylyn Groves | 202-296-2296 | k@arl.org | August 20, 2026</span>',
        "html.parser")
    assert _date(soup, "span.post-date") == date(2026, 8, 20)


def test_text_with_no_date_is_still_rejected():
    assert _parse_date("Kaylyn Groves | 202-296-2296 | kaylyn@arl.org") is None


DOCS = """
<div class="row"><a href="/read/one">One</a></div>
<div class="row"><a href="/files/report.PDF">Report</a></div>
<div class="row"><a href="/files/sheet.xlsx?v=2">Sheet</a></div>
"""


def doc_recipe():
    return Recipe(link_selector="a", url_filter="", headline_selector="", date_selector="")


def test_document_links_are_never_returned_as_articles():
    assert find_links(DOCS, "https://site.test/n", doc_recipe()) == [
        "https://site.test/read/one"]


def test_document_rows_are_never_returned_as_articles():
    r = doc_recipe()
    r.item_selector = ".row"
    assert [i["url"] for i in find_items(DOCS, "https://site.test/n", r)] == [
        "https://site.test/read/one"]

REDIRECTS = """
<div class="row"><a href="https://search.test/s/redirect?collection=news&url=https%3A%2F%2Fsite.test%2Fnews%2Fone&rank=1">One</a></div>
<div class="row"><a href="https://search.test/s/redirect?url=https%3A%2F%2Fsite.test%2Fevents%2Ftwo">Two</a></div>
<div class="row"><a href="/news/three?url=about">Three</a></div>
"""


def test_a_search_redirect_link_is_kept_as_the_article_it_points_to():
    r = doc_recipe()
    r.url_filter = "/news/"
    assert find_links(REDIRECTS, "https://site.test/n", r) == [
        "https://site.test/news/one", "https://site.test/news/three?url=about"]
    r.item_selector = ".row"
    assert [i["url"] for i in find_items(REDIRECTS, "https://site.test/n", r)] == [
        "https://site.test/news/one", "https://site.test/news/three?url=about"]


CONSENT_PAGE = """<html><body><article>
<p>%s</p>
<div id="cookiescript_injected_wrapper"><div id="cookiescript_injected">
<table class="cookiescript_fullreport"><caption>Cookie report</caption>
<tr><td>IDE.doubleclick.net 1 year This cookie is set by Doubleclick and carries information.</td></tr>
</table></div></div>
</article></body></html>""" % (" ".join(["The wastewater treatment plant runs a digital twin."] * 12))


def test_a_consent_widget_is_dropped_before_the_body_is_read():
    # the vendor injects its whole cookie table into the page, and it can outweigh the article
    text = _article_text(CONSENT_PAGE)
    assert "digital twin" in text
    assert "Cookie report" not in text
    assert "doubleclick" not in text


def test_a_civic_cookie_control_panel_is_dropped_too():
    page = CONSENT_PAGE.replace('<div id="cookiescript_injected_wrapper">',
                                '<div id="ccc"><p>This site uses cookies and similar technologies.</p>')
    assert "similar technologies" not in _article_text(page)


SENTENCE = "The base hosted a holiday meal for Airmen and Guardians stationed far from home this year."


def test_one_long_paragraph_holding_most_of_the_words_is_a_blob():
    assert _is_blob("Short kicker\n\n" + " ".join([SENTENCE] * 12))
    assert not _is_blob("\n\n".join([SENTENCE] * 12))
    # a short release of one real paragraph is not long enough to count
    assert not _is_blob(SENTENCE)


# wpafb.af.mil: a bold dateline before the lead, bold subheads, and an image box between paragraphs
BASE_PAGE = """<html><body><section class="article-detail-content">
<div class="meta"><ul><li>Published Dec. 1, 2026</li></ul></div>
<strong class="article-detail-dateline">WRIGHT-PATTERSON AIR FORCE BASE, Oh. -- </strong><p>%s</p>
<div class="media-inline"><p>A photo caption about the meal service.</p></div>
<b>Serving the meal</b>
<p>%s</p><p>%s</p></section></body></html>""" % (SENTENCE, SENTENCE, SENTENCE)


def test_a_blob_is_rebuilt_from_the_page_s_own_paragraphs():
    assert _page_paragraphs(BASE_PAGE) == [
        "WRIGHT-PATTERSON AIR FORCE BASE, Oh. -- " + SENTENCE,
        "Serving the meal", SENTENCE, SENTENCE]


def test_relative_links_follow_the_page_s_base_tag():
    # rcgp.org.uk: the listing address redirects to /news, and the browser marks where it landed
    page = ('<html><head><base href="https://www.rcgp.org.uk/news"></head><body>'
            '<div class="card-news"><a class="card-link" href="News/RCGP-comments">RCGP comments</a></div>'
            '</body></html>')
    recipe = Recipe("a.card-link", "/News/", "a.card-link", "", item_selector="div.card-news")
    url = "https://www.rcgp.org.uk/about-us/news/"
    assert [i["url"] for i in find_items(page, url, recipe)] == ["https://www.rcgp.org.uk/News/RCGP-comments"]
    assert find_links(page, url, recipe) == ["https://www.rcgp.org.uk/News/RCGP-comments"]


def test_a_site_menu_s_blurbs_stay_out_of_the_body():
    # eisneramper.com: dropdown blurbs in the header <nav> outweighed a short release
    blurbs = "".join("<li><div class='cta'><p>%s</p></div></li>" % SENTENCE for _ in range(12))
    page = ("<html><body><header><nav><ul>%s</ul></nav></header><div class='content'>"
            "<h1>Named a top workplace</h1><ul><li>Published</li><li>Dec 1, 2026</li></ul>"
            "<p>The firm was named one of the best places to work in San Diego this year.</p>"
            "</div></body></html>" % blurbs)
    text = _article_text(page)
    assert "best places to work" in text
    assert SENTENCE not in text


def lines_of(text):
    return [line.strip() for line in text.split("\n") if line.strip()]


def test_blank_lines_trafilatura_keeps_split_a_blob(monkeypatch):
    # nrl.navy.mil: <br> breaks come out of trafilatura as blank lines inside one div
    inner = ('<html><body><h1>Holiday meal</h1><div class="body">Washington – <span>%s</span>\n\n'
             '<span>%s %s</span>\n\nContact <a href="mailto:pao@x.mil">pao@x.mil</a>.</div>'
             '<p>Jane Doe<br/>Public Affairs</p></body></html>'
             % (" ".join([SENTENCE] * 9), SENTENCE, SENTENCE))
    monkeypatch.setattr("scraper.parse._main_html", lambda html, prune=(): inner)
    assert lines_of(_article_text("<html></html>")) == [
        "# Holiday meal", "Washington – " + " ".join([SENTENCE] * 9), SENTENCE + " " + SENTENCE,
        "Contact pao@x.mil.", "Jane Doe", "Public Affairs"]


def test_hard_wrapped_text_is_not_split_mid_sentence(monkeypatch):
    # single line breaks are only the page's wrapping, so they must not become paragraphs
    words = " ".join([SENTENCE] * 12).split()
    wrapped = "\n".join(" ".join(words[i:i + 9]) for i in range(0, len(words), 9))
    monkeypatch.setattr("scraper.parse._main_html",
                        lambda html, prune=(): "<html><body><div>%s</div></body></html>" % wrapped)
    assert len(lines_of(_article_text("<html></html>"))) == 1


def test_a_page_comment_does_not_split_a_dateline_from_its_lead():
    page = ("<html><body><div><strong>WASHINGTON --</strong><!-- wp:paragraph --><p>%s</p>"
            "<ul><li>Lead item<ul><li>nested</li></ul></li></ul></div></body></html>" % SENTENCE)
    assert _page_paragraphs(page) == ["WASHINGTON -- " + SENTENCE, "Lead item nested"]


def test_a_page_with_no_paragraphs_has_nothing_to_rebuild_from():
    assert _page_paragraphs("<html><body><div>%s</div></body></html>" % SENTENCE) == []


TEXT =" ".join(["The agency released its annual report on water quality today."] * 10)
REPORT_PAGE = """<html><body>
<nav><a href="/nav/menu.pdf">Menu</a> <a href="/about">About</a></nav>
<main><article><h1>Annual report released</h1><p>%s</p>
<p>Read the full report: %s.</p><p>%s</p></article></main>
<footer><a href="/footer/privacy.pdf">Privacy</a></footer></body></html>"""
NEWS = "https://example.gov/news/annual-report"


def test_the_first_pdf_in_the_article_text_comes_back_absolute():
    page = REPORT_PAGE % (TEXT, '<a href="/files/Annual-Report.PDF#page=2">report</a>', TEXT)
    assert first_pdf(page, NEWS) == "https://example.gov/files/Annual-Report.PDF"


def test_a_pdf_only_in_the_menu_or_footer_is_not_the_report():
    assert first_pdf(REPORT_PAGE % (TEXT, "see the agency site", TEXT), NEWS) is None


def test_a_word_document_is_not_taken_for_the_pdf():
    page = REPORT_PAGE % (TEXT, '<a href="/files/annual-report.docx">report</a>', TEXT)
    assert first_pdf(page, NEWS) is None


def test_a_page_with_no_links_has_no_pdf():
    assert first_pdf("<html><body><p>%s</p></body></html>" % TEXT, NEWS) is None


def test_a_pdf_on_another_site_is_a_cited_source_not_the_report():
    page = REPORT_PAGE % (TEXT, '<a href="https://supremecourt.uk/summary.pdf">ruling</a>', TEXT)
    assert first_pdf(page, NEWS) is None


def test_the_agencys_own_pdf_is_taken_after_a_cited_one():
    links = ('<a href="https://supremecourt.uk/summary.pdf">ruling</a> and '
             '<a href="https://docs.example.gov/annual.pdf">our report</a>')
    assert first_pdf(REPORT_PAGE % (TEXT, links, TEXT), NEWS) == "https://docs.example.gov/annual.pdf"


def test_a_site_is_its_registered_domain():
    assert _site("https://documents1.worldbank.org/x.pdf") == _site("https://www.worldbank.org/news")
    assert _site("https://www.kcl.ac.uk/news") == "kcl.ac.uk"
    assert _site("https://www.ox.ac.uk/news") != _site("https://www.kcl.ac.uk/news")


def report_rules(tmp_path):
    path = tmp_path / "keywords.csv"
    path.write_text("body,report,E,Shows report,TNSmrp,y,journal~journals,y\n", encoding="utf-8")
    return load(str(path))


def test_a_pdf_named_a_report_beside_its_link_is_attached(tmp_path):
    page = REPORT_PAGE % (TEXT, 'the annual report <a href="/files/a.pdf">is here</a>', TEXT)
    assert first_pdf(page, NEWS, (), report_rules(tmp_path)) == "https://example.gov/files/a.pdf"


def test_a_pdf_that_is_not_called_a_report_is_left_off(tmp_path):
    # the amicus brief case: "report" is elsewhere in the article, not at the link
    page = REPORT_PAGE % ("The coroner's report was not released. " + TEXT,
                          'CHD filed an <a href="/files/Amicus-Brief.pdf">amicus brief</a> on behalf of the plaintiffs',
                          TEXT)
    assert first_pdf(page, NEWS, (), report_rules(tmp_path)) is None


def test_a_later_report_link_wins_over_an_earlier_unnamed_pdf(tmp_path):
    page = ("<html><body><article><p>%s</p><p>Read <a href='/files/brief.pdf'>the brief</a> "
            "filed last week and, separately, our new <a href='/files/report.pdf'>report</a>.</p>"
            "<p>%s</p></article></body></html>" % (TEXT, TEXT))
    assert first_pdf(page, NEWS, (), report_rules(tmp_path)) == "https://example.gov/files/report.pdf"
