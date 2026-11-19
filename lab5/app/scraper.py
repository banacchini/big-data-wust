"""Pobieranie i parsowanie artykułów - czyste funkcje, bez zależności od Celery."""
import os
import re

import requests
from bs4 import BeautifulSoup

RANDOM_URL = "https://pl.wikipedia.org/wiki/Special:Random"
USER_AGENT = "BigDataLab5/1.0 (university lab assignment; python-requests)" # wikipedia odrzuca żądania bez sensownego User-Agent
TIMEOUT = 10 # bez timeoutu requests.get() może wisieć w nieskończoność, gdy serwer nie odpowiada
WORD_RE = re.compile(r"\w+")  # w Pythonie 3 \w obejmuje polskie znaki, 1921 to też jedno słowo
FOOTNOTE_RE = re.compile(r"\[[^\]]{1,40}\]")  # [1], [23], [a], [potrzebne źródło]


class ArticleTooShortError(Exception):
    """Żaden z wylosowanych artykułów nie miał wystarczająco dużo słów."""


def max_attempts() -> int:
    return int(os.environ.get("MAX_ATTEMPTS", "10"))


def fetch_html(url: str = RANDOM_URL) -> str:
    """Pobiera stronę. Rzuca requests.RequestException (w tym HTTPError dla non-2xx)."""
    response = requests.get(
        url,
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT,
        allow_redirects=True, # Special:Random przekierowuje do wylosowanego artykułu, więc trzeba pozwolić na przekierowania
    )
    response.raise_for_status() # errory HTTP są rzutowane na HTTPError, więc nie trzeba sprawdzać response.status_code
    return response.text


def extract_words(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one("div#mw-content-text") # bierzemy tylko treść artykułu 
    if content is None:
        return []
    text = " ".join(p.get_text(" ") for p in content.find_all("p")) # tylko <p> - pomijamy tabele itp
    text = FOOTNOTE_RE.sub(" ", text) # usuń przypisy [1], [2], [a] itp
    return WORD_RE.findall(text) 


def get_nth_word(n: int, attempts: int | None = None) -> str:
    """Zwraca n-te słowo (indeksowanie OD 0) losowego artykułu.

    Gdy artykuł ma <= n słów, losuje nowy - maksymalnie `attempts` razy.
    """
    attempts = attempts if attempts is not None else max_attempts()
    for _ in range(attempts):
        words = extract_words(fetch_html())
        if len(words) > n:
            return words[n]
    raise ArticleTooShortError(
        f"Po {attempts} próbach nie znaleziono artykułu z co najmniej {n + 1} słowami"
    )
