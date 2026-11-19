# Laboratorium 5 – komendy (Celery + RabbitMQ + Redis + Flower)

Wszystkie komendy uruchamiamy z katalogu `lab5/`.




```bash
cd ~/projects/wust/sem2/big-data/lab5
docker compose up -d --build --scale worker_scraper=3
docker compose run --rm client python scripts/task_5_1.py     # 5.1
docker compose run --rm client                                 # 5.4 (domyślna komenda)
docker compose run --rm client pytest -q                       # testy
docker compose down -v                                         # sprzątanie (z woluminem)
docker compose run --rm client python -c "from app.tasks import scrape_nth_word as s; r = s.delay(100000); print('task id:', r.id)"
```

---

## 0. Przygotowanie (zadanie 5.1 – środowisko)

Zbudowanie obrazu (jeden obraz `lab5-celery` używany przez wszystkie usługi Pythona):

```bash
docker compose build
```

Podniesienie brokera, Redisa, workerów i Flowera w tle:

```bash
docker compose up -d --build
```

Sprawdzenie, czy wszystko działa:

```bash
docker compose ps
docker compose logs -f worker_random worker_scraper worker_writer   # Ctrl+C aby wyjść
```

Czy RabbitMQ i Redis są „healthy” (usługi zależne czekają na nie):

```bash
docker compose ps rabbitmq redis
```

---

## 1. Zadanie 5.1 – 100 losowych liczb

```bash
docker compose run --rm client python scripts/task_5_1.py
```

Skrypt wysyła 100 zadań `random_number` (kolejka `random`, `worker_random` z `-c 2`),
zbiera wyniki i wypisuje je wraz z min/max i czasem.

---

## 2. Zadanie 5.2 – n-te słowo artykułu (test ręczny)

Zadanie 5.2 nie ma osobnego skryptu – task `scrape_nth_word` testujemy z kontenera `client`:

```bash
docker compose run --rm client python -c "from app.tasks import scrape_nth_word; r = scrape_nth_word.delay(3); print('task id:', r.id); print('wynik:', r.get(timeout=120))"
```

Indeksowanie od 0 (`n=0` → pierwsze słowo). Przy zbyt krótkim artykule losowany jest nowy (maks. `MAX_ATTEMPTS`, domyślnie 10).

---

## 3. Zadanie 5.3 – zapis do poematu (test ręczny)

```bash
docker compose run --rm client python -c "from app.tasks import write_word; r = write_word.delay('test'); r.get(timeout=60); print('OK')"
```

Podgląd pliku (wolumen `poem_data` jest w kliencie zamontowany tylko do odczytu):

```bash
docker compose run --rm client cat /data/poem.txt
```

Wyczyszczenie poematu przed kolejnym uruchomieniem (usunięcie pliku z wnętrza workera zapisującego):

```bash
docker compose exec worker_writer rm -f /data/poem.txt
```

---

## 4. Zadanie 5.4 – potok `random → scrape → write` + skalowanie scrapera do 3 instancji

Najpierw skalowanie workera scrapującego (ważne: `up -d` bez `--scale` przywraca 1 instancję):

```bash
docker compose up -d --scale worker_scraper=3
docker compose ps worker_scraper          # powinny być 3 kontenery
```

Uruchomienie potoku (100 łańcuchów, domyślnie `task_5_4.py`):

```bash
docker compose run --rm client
# równoważnie:
docker compose run --rm client python scripts/task_5_4.py
```

Opcjonalnie z innym limitem czasu (domyślnie 900 s):

```bash
docker compose run --rm -e PIPELINE_TIMEOUT=1200 client
```

Skrypt na końcu wypisuje: czas, liczbę udanych/nieudanych (z typami wyjątków), liczbę niezakończonych i zawartość `poem.txt`.

Sprawdzenie, że zadania rozkładają się na 3 scrapery:

```bash
docker compose logs worker_scraper | grep -c "succeeded"
docker compose logs worker_scraper | grep "Task app.tasks.scrape_nth_word" | head
```

Powrót do 1 instancji scrapera:

```bash
docker compose up -d --scale worker_scraper=1
```

> **Nie skaluj `worker_writer` i nie zmieniaj jego `-c`** – jedna instancja z `-c 1` to mechanizm synchronizacji zapisu.

---

## 5. Zadanie 5.5 – monitoring

Flower (monitoring workerów, kolejek, zadań):

- http://localhost:5555 – zakładki **Workers**, **Tasks**, **Queues**
- API (dostępne dzięki `FLOWER_UNAUTHENTICATED_API=true`):

```bash
curl -s localhost:5555/api/workers | python3 -m json.tool | head -50
curl -s "localhost:5555/api/tasks?limit=5" | python3 -m json.tool | head -50
```

RabbitMQ (stan kolejek: `random`, `scrape`, `write`):

- http://localhost:15672 (login `guest` / hasło `guest`)

Stan kolejek z linii komend:

```bash
docker compose exec rabbitmq rabbitmqctl list_queues name messages consumers
```

Liczba aktywnych workerów:

```bash
docker compose exec rabbitmq rabbitmqctl list_consumers
```

Zrzut ekranu do sprawozdania: `screens/workers.png` (już jest w repo).

---

## 6. Testy (pytest)

W kontenerze:

```bash
docker compose run --rm client pytest -q
```

Lokalnie (w venv):

```bash
pip install -r requirements.txt && pytest
```

---

## 7. Logi i diagnostyka

```bash
docker compose logs -f --tail=100 worker_scraper
docker compose logs --tail=50 worker_writer
docker compose top                                  # procesy w kontenerach
docker compose exec worker_scraper celery -A app inspect active   # aktywne zadania
docker compose exec worker_scraper celery -A app inspect stats    # statystyki workerów
```

---

## 8. Zatrzymywanie i sprzątanie

Zatrzymanie usług (kontenery zostają, dane zostają):

```bash
docker compose stop
```

Zatrzymanie i usunięcie kontenerów (wolumen `poem_data` zostaje):

```bash
docker compose down
```

Pełne wyczyszczenie, łącznie z poematem (usuwa wolumen `poem_data`):

```bash
docker compose down -v
```

Przebudowa od zera (bez cache):

```bash
docker compose build --no-cache && docker compose up -d
```

---

## Kolejność w skrócie (checklista do oddania)

```bash
cd ~/projects/wust/sem2/big-data/lab5
docker compose up -d --build                                   # 5.1 środowisko
docker compose run --rm client python scripts/task_5_1.py      # 5.1 losowe liczby
docker compose run --rm client python -c "from app.tasks import scrape_nth_word as s; print(s.delay(3).get(timeout=120))"   # 5.2
docker compose run --rm client python -c "from app.tasks import write_word as w; w.delay('test').get(timeout=60)"          # 5.3
docker compose exec worker_writer rm -f /data/poem.txt         # czysty poemat przed 5.4
docker compose up -d --scale worker_scraper=3                  # 5.4 skalowanie
docker compose run --rm client python scripts/task_5_4.py      # 5.4 potok
# 5.5: http://localhost:5555 (Flower) oraz http://localhost:15672 (RabbitMQ)
```
