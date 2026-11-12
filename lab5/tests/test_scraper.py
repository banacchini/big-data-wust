from unittest import mock

import pytest
import requests

from app import scraper
from app.scraper import ArticleTooShortError, get_nth_word


def page(*paragraphs: str) -> str:
    body = "".join(f"<p>{p}</p>" for p in paragraphs)
    return f'<html><body><div id="mw-content-text">{body}</div><p>poza treścią</p></body></html>'


def response(html: str = "", status: int = 200) -> requests.Response:
    r = requests.Response()
    r.status_code = status
    r._content = html.encode("utf-8")
    r.encoding = "utf-8"
    r.url = "https://pl.wikipedia.org/wiki/X"
    return r


def patch_get(*side_effect):
    return mock.patch("app.scraper.requests.get", side_effect=list(side_effect))


def test_nth_word_is_zero_based():
    with patch_get(response(page("Ala ma kota"))):
        assert get_nth_word(0) == "Ala"
    with patch_get(response(page("Ala ma kota"))):
        assert get_nth_word(2) == "kota"


def test_polish_diacritics_are_kept_whole():
    with patch_get(response(page("Zażółć gęślą jaźń"))):
        assert get_nth_word(0) == "Zażółć"
    with patch_get(response(page("Zażółć gęślą jaźń"))):
        assert get_nth_word(1) == "gęślą"
    with patch_get(response(page("Zażółć gęślą jaźń"))):
        assert get_nth_word(2) == "jaźń"


def test_words_across_paragraphs_and_outside_content_ignored():
    with patch_get(response(page("Jeden dwa", "trzy"))):
        assert get_nth_word(2) == "trzy"
    assert scraper.extract_words(page("a b")) == ["a", "b"]


def test_footnote_markers_are_stripped():
    html = page("Warszawa[1] jest stolicą[23] Polski[potrzebne źródło].")
    assert scraper.extract_words(html) == ["Warszawa", "jest", "stolicą", "Polski"]
    with patch_get(response(html)):
        assert get_nth_word(1) == "jest"


def test_request_has_user_agent_timeout_and_follows_redirects():
    with patch_get(response(page("a"))) as m:
        get_nth_word(0)
    _, kwargs = m.call_args
    assert kwargs["headers"]["User-Agent"]
    assert kwargs["timeout"] == 10
    assert kwargs["allow_redirects"] is True


def test_too_short_article_triggers_new_fetch_then_succeeds():
    with patch_get(response(page("krótki")), response(page("a b c d e f"))) as m:
        assert get_nth_word(4, attempts=5) == "e"
    assert m.call_count == 2


def test_too_short_on_all_attempts_raises():
    with patch_get(*[response(page("krótki"))] * 3) as m:
        with pytest.raises(ArticleTooShortError):
            get_nth_word(10, attempts=3)
    assert m.call_count == 3


def test_max_attempts_read_from_env(monkeypatch):
    monkeypatch.setenv("MAX_ATTEMPTS", "2")
    with patch_get(*[response(page("x"))] * 5) as m:
        with pytest.raises(ArticleTooShortError):
            get_nth_word(10)
    assert m.call_count == 2


@pytest.mark.parametrize("status", [403, 500])
def test_http_errors_raise_request_exception(status):
    with patch_get(response("", status)):
        with pytest.raises(requests.RequestException):
            get_nth_word(0)


@pytest.mark.parametrize("exc", [requests.Timeout, requests.ConnectionError])
def test_network_errors_propagate_as_request_exception(exc):
    with patch_get(exc("boom")):
        with pytest.raises(requests.RequestException):
            get_nth_word(0)


def test_task_is_configured_for_autoretry():
    from app.tasks import scrape_nth_word

    assert requests.RequestException in scrape_nth_word.autoretry_for
    assert scrape_nth_word.retry_kwargs["max_retries"] == 5
    assert scrape_nth_word.retry_backoff and scrape_nth_word.retry_jitter
