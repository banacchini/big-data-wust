# Laboratorium 5 – Celery + RabbitMQ (message passing)

## Architektura

```
client ──► RabbitMQ ──► kolejka random ──► worker_random  (-c 2)
                   ├──► kolejka scrape ──► worker_scraper (-c 1, skalowalny x3)
                   └──► kolejka write  ──► worker_writer  (-c 1, DOKŁADNIE 1 instancja)
Redis = result backend        Flower (:5555) = monitoring
```

Jeden obraz (`Dockerfile`) jest używany przez wszystkie usługi Pythona; różnią się tylko komendą.
Adresy brokera i backendu pochodzą ze zmiennych `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND`.
Routing zadań: `task_routes` w `app/celery_app.py`.

| Plik | Rola |
|---|---|
| `app/tasks.py` | taski Celery (cienkie opakowania) |
| `app/scraper.py` | pobieranie i parsowanie – zwykłe funkcje, testowalne bez brokera |
| `app/writer.py` | dopisywanie do poematu |
| `scripts/task_5_1.py`, `scripts/task_5_4.py` | skrypty klienta |
| `tests/` | testy jednostkowe (pytest) |

## Uruchomienie

```bash
docker compose up -d --build              # 5.1–5.3: broker, redis, workery, flower
docker compose run --rm client python scripts/task_5_1.py    # zadanie 5.1
docker compose run --rm client python scripts/task_5_4.py    # zadanie 5.4
docker compose run --rm client pytest -q                     # testy (w kontenerze)
```

Testy lokalnie: `pip install -r requirements.txt && pytest`.

### 5.1 – losowe liczby
`task_5_1.py` wysyła 100 zadań `random_number` (`group`), zbiera wyniki i wypisuje je wraz z czasem.

### 5.2 – n-te słowo artykułu
`scrape_nth_word(n)` pobiera `Special:Random` (`requests`, timeout 10 s, własny `User-Agent`, przekierowania),
bierze akapity z `div#mw-content-text`, usuwa przypisy (`[1]`, `[potrzebne źródło]`) i tokenizuje regexem `\w+`
(w Pythonie 3 obsługuje polskie znaki).

**Numerowanie jest od 0** (n=0 → pierwsze słowo) – zgodnie z konwencją Pythona, a `random_number` zwraca
liczby z [0; 200], więc 0 jest poprawnym indeksem i nie trzeba go specjalnie traktować.

- Artykuł zbyt krótki (< n+1 słów): losowany jest nowy, maks. `MAX_ATTEMPTS` (domyślnie 10) razy;
  potem `ArticleTooShortError`.
- Błędy HTTP/sieci: `raise_for_status()` + `autoretry_for=(requests.RequestException,)`,
  wykładniczy backoff z jitterem, `max_retries=5`.

### 5.3 – poemat
`write_word(word)` dopisuje słowo do `/data/poem.txt`, 5 słów w linii. Brak stanu w pamięci: przy każdym
wywołaniu czytana jest ostatnia linia pliku (jeśli ma < 5 słów, słowo jest do niej dopisywane, w przeciwnym
razie zaczyna się nowa linia), więc stan przetrwa restart workera. Wolumen `poem_data` jest podmontowany tylko
do `worker_writer` (i tylko do odczytu do `client`).

**Dlaczego pojedynczy writer z `-c 1` jest bezpieczny?** Kolejka `write` ma jednego konsumenta, który ma jeden
proces roboczy, więc wykonuje zadania ściśle jedno po drugim: cykl „odczyt ostatniej linii → dopisanie” nigdy
się nie przeplata z innym. Synchronizacją jest sama topologia (kolejka + jeden konsument), a nie blokada.
`threading.Lock` by nie zadziałał: żyje w pamięci jednego procesu – workery prefork to osobne procesy,
a kontenery mają osobne przestrzenie pamięci (i nawet osobne systemy plików poza wolumenem), więc żaden z nich
nie widzi blokady drugiego. Dlatego `worker_writer` **nie wolno skalować** ani zwiększać mu `-c`.

### 5.4 – potok i skalowanie
`task_5_4.py` buduje 100 łańcuchów `random_number.s() | scrape_nth_word.s() | write_word.s()`, czeka na
zakończenie i wypisuje podsumowanie: liczbę udanych, nieudanych (z typami wyjątków), czas oraz końcową zawartość
poematu. Nieudany łańcuch (np. `ArticleTooShortError`) nie przerywa skryptu.

```bash
docker compose up -d --scale worker_scraper=3
docker compose ps worker_scraper          # 3 kontenery
docker compose run --rm client            # domyślnie task_5_4.py
```

(`worker_scraper` nie ma `container_name` ani stałych portów hosta, dlatego da się go skalować.)

### 5.5 – Flower
Otwórz http://localhost:5555:
- zakładka **Workers** – powinny być 3 workery `scraper@<id>` (status Online) + `random@…` i `writer@…`;
- po kliknięciu w workera → **Queues** – widać, że konsumuje z kolejki `scrape`;
- zakładka **Tasks** – historia zadań i ich stany; liczniki Active/Processed rozkładają się na 3 scrapery.

Stan kolejek (liczba wiadomości) widać też w panelu RabbitMQ: http://localhost:15672 (guest/guest).

## Uwaga o współbieżności prefork
Domyślny pool Celery to `prefork`: worker uruchamia `-c N` procesów potomnych (nie wątków), więc omijany jest GIL,
a zadania w jednym workerze naprawdę działają równolegle. Skutek: zmienne globalne i locki nie są współdzielone
między zadaniami. `worker_prefetch_multiplier=1` i `task_acks_late=True` sprawiają, że worker pobiera tylko
tyle zadań, ile może wykonać, dzięki czemu praca jest równomiernie rozdzielana między 3 scrapery.
