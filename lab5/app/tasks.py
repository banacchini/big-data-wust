import random

import requests

from app import scraper, writer
from app.celery_app import app
from app.scraper import ArticleTooShortError  # noqa: F401  (re-eksport)


@app.task
def random_number() -> int:
    return random.randint(0, 200)


@app.task(
    autoretry_for=(requests.RequestException,),
    retry_backoff=True, # odstępy 1, 2, 4, ... s
    retry_backoff_max=60,
    retry_jitter=True, # dodaje losową wartość do odstępu
    retry_kwargs={"max_retries": 5}, # maksymalnie 5 prób (łącznie 6)
)
def scrape_nth_word(n: int) -> str:
    return scraper.get_nth_word(n)


@app.task
def write_word(word: str) -> None:
    # Kolejka `write` ma dokładnie jednego konsumenta z -c 1 => zapisy są szeregowe.
    writer.append_word(word)
