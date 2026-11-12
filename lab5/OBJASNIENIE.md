# Laboratorium 5 — przewodnik po rozwiązaniu

Dokument prowadzi przez zadania 5.1–5.5 w kolejności z `zadania.md`. Dla każdego
podpunktu: co było do zrobienia, jak to rozwiązano, i objaśnienie kodu linijka po linijce
(numery linii dotyczą plików w repozytorium). Na końcu: pytania, które można dostać na
obronie.

---

## Idea całości (żeby kod miał sens)

W lab4 równoległość była **wewnątrz jednej maszyny** (wątki, procesy). Tutaj komunikacja
odbywa się przez **wiadomości** wysyłane do brokera:

```
producent (client) ──wiadomość──► BROKER (RabbitMQ) ──► konsument (worker Celery)
                                      │                        │
                                  kolejki                  wynik ──► Redis (backend)
```

- **Producent** (skrypt kliencki) nie wykonuje pracy; wysyła do brokera wiadomość
  „wykonaj task X z argumentami Y" i dostaje z powrotem „uchwyt" (`AsyncResult`).
- **Broker** (RabbitMQ) trzyma wiadomości w **kolejkach** i rozdaje je konsumentom.
- **Worker** (konsument) pobiera wiadomość z kolejki, wykonuje funkcję i zapisuje wynik.
- **Backend wyników** (Redis) przechowuje wyniki, żeby producent mógł je później odebrać.
- **Celery** to warstwa abstrakcji nad tym wszystkim: `@app.task` zamienia zwykłą funkcję
  w task, `.delay()` / `.apply_async()` wysyła wiadomość, `celery worker` uruchamia konsumenta.

Kluczowa konsekwencja: **workery mogą być na innych maszynach/kontenerach**, a skalowanie
to po prostu uruchomienie kolejnych konsumentów tej samej kolejki. Broker sam rozdzieli
pracę. To dokładnie wykorzystujemy w zad. 5.4.

Potok z zadania wygląda tak:

```
random_number ──► scrape_nth_word(n) ──► write_word(słowo)
  kolejka random     kolejka scrape         kolejka write
  2 procesy          1 proces × 3 kontenery 1 proces × 1 kontener
```

Struktura projektu:

| Plik | Rola |
|---|---|
| `app/celery_app.py` | obiekt Celery: broker, backend, routing, ustawienia |
| `app/tasks.py` | trzy taski (cienkie opakowania) |
| `app/scraper.py` | pobieranie i parsowanie Wikipedii — zwykłe funkcje, bez Celery |
| `app/writer.py` | dopisywanie do poematu — zwykłe funkcje, bez Celery |
| `scripts/task_5_1.py`, `scripts/task_5_4.py` | skrypty klienckie |
| `docker-compose.yml`, `Dockerfile` | całe środowisko |
| `tests/` | testy jednostkowe (bez brokera) |

Logika jest celowo **oddzielona** od tasków (`scraper.py`, `writer.py`), żeby dało się ją
testować zwykłym `pytest` bez uruchamiania RabbitMQ i Redisa.

---

## Zadanie 5.1 — środowisko i task `random_number`

**Wymaganie:** przygotować Celery + RabbitMQ w Dockerze, stworzyć task zwracający losową
liczbę z [0; 200] i uruchomić skrypt wysyłający asynchronicznie 100 takich zadań.

### Konfiguracja Celery (`app/celery_app.py`)

```python
app = Celery(
    "lab5",
    broker=os.environ.get("CELERY_BROKER_URL", "amqp://guest:guest@localhost:5672//"),   # 7
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/0"),         # 8
    include=["app.tasks"],                                                               # 9
)
```

- Linie 7–8: adresy brokera (AMQP do RabbitMQ) i backendu (Redis) pochodzą ze **zmiennych
  środowiskowych** — w Dockerze ustawia je `docker-compose.yml`, lokalnie działają
  wartości domyślne (`localhost`). Dzięki temu ten sam kod działa wszędzie.
- Linia 9: `include` mówi workerowi, który moduł zaimportować, żeby zarejestrować taski.

```python
app.conf.update(
    broker_connection_retry_on_startup=True,    # 13
    task_routes={ ... },                        # 14–18
    worker_prefetch_multiplier=1,               # 21
    task_acks_late=True,                        # 22
    task_default_queue="random",                # 23
    result_expires=3600,                        # 24
)
```

- 13: worker nie zginie, jeśli RabbitMQ jeszcze się uruchamia — będzie ponawiał próby
  połączenia przy starcie. (Bez tego Celery 5.3+ wypisuje ostrzeżenie o przyszłej zmianie.)
- 14–18: **routing** — słownik „nazwa taska → kolejka". Wiadomość o `random_number` trafia
  do kolejki `random`, o `scrape_nth_word` do `scrape`, o `write_word` do `write`. Każdy
  worker słucha tylko swojej kolejki (`-Q`), więc to routing decyduje, kto co wykonuje.
- 21: `prefetch_multiplier=1` — domyślnie worker „zagarnia" z kolejki kilka wiadomości na
  zapas (4 × liczba procesów). Przy 3 scraperach jeden mógłby wziąć zadania, które
  stałyby w jego buforze, gdy inny się nudzi. Z wartością 1 worker bierze nowe zadanie
  dopiero, gdy ma wolny proces → praca rozkłada się równomiernie.
- 22: `acks_late` — potwierdzenie (ACK) dla brokera wysyłane **po** wykonaniu zadania, a nie
  przy pobraniu. Jeśli worker padnie w trakcie, RabbitMQ odda wiadomość innemu.
- 23: kolejka domyślna dla tasków bez routingu.
- 24: wyniki w Redisie wygasają po godzinie (żeby się nie kumulowały).

### Task (`app/tasks.py`, linie 10–12)

```python
@app.task
def random_number() -> int:
    return random.randint(0, 200)
```

`random.randint(0, 200)` zwraca liczbę całkowitą z przedziału **domkniętego** [0, 200]
(w przeciwieństwie do `range`). `@app.task` rejestruje funkcję jako task o nazwie
`app.tasks.random_number` — dokładnie ta nazwa jest kluczem w `task_routes`.

### Skrypt (`scripts/task_5_1.py`)

```python
result = group(random_number.s() for _ in range(N)).apply_async()   # wyślij 100 zadań
numbers = result.get(timeout=120)                                    # poczekaj na wszystkie
```

- `random_number.s()` tworzy **sygnaturę** — „opis wywołania" bez wykonania go.
- `group(...)` łączy sygnatury w grupę, która wykonuje się **równolegle**;
  `apply_async()` wysyła 100 wiadomości do brokera naraz i od razu wraca.
- `result.get(timeout=120)` blokuje, aż wszystkie 100 wyników będzie w Redisie, i zwraca
  listę. To jedyny moment, w którym klient czeka. Czas mierzymy `time.perf_counter()`.

W teście: 100 liczb w 0,70 s.

### Docker (`Dockerfile`, `docker-compose.yml`)

**Jeden obraz** dla wszystkich usług Pythona (Dockerfile):
- `python:3.12-slim` + `pip install -r requirements.txt` (celery, redis, requests,
  beautifulsoup4, flower, pytest);
- `PYTHONPATH=/srv` — żeby `import app` działał także z `scripts/` (skrypt uruchomiony
  jako `python scripts/x.py` ma w ścieżce katalog `scripts/`, nie `/srv`);
- użytkownik `celery` zamiast roota; katalog `/data` należy do niego, więc nazwany wolumen
  zamontowany w `/data` dziedziczy poprawne uprawnienia.

W `docker-compose.yml` wspólna część usług jest zapisana raz jako **kotwica YAML**
`&python-service` i wstawiana przez `<<: *python-service`. Zawiera: budowanie obrazu,
zmienne środowiskowe (adresy brokera/backendu, `MAX_ATTEMPTS`) oraz `depends_on` z
`condition: service_healthy`.

**Healthchecki** (`rabbitmq`, `redis`): `depends_on` bez `service_healthy` czeka tylko, aż
kontener *wystartuje*, a nie aż usługa będzie *gotowa*. RabbitMQ potrzebuje kilkunastu
sekund; healthcheck (`rabbitmq-diagnostics ping`, `redis-cli ping`) sprawia, że workery
startują dopiero po realnej gotowości.

Usługi różnią się tylko **komendą**:

| Usługa | Komenda | Po co |
|---|---|---|
| `worker_random` | `celery -A app worker -Q random -c 2` | konsument kolejki `random`, 2 procesy |
| `worker_scraper` | `... -Q scrape -c 1` | konsument `scrape`, skalowalny |
| `worker_writer` | `... -Q write -c 1` | konsument `write`, **jedna** instancja |
| `flower` | `celery -A app flower --port=5555` | monitoring |
| `client` | `python scripts/task_5_4.py` | jednorazowy klient (profil `client`) |

`-A app` — „aplikacja Celery jest w pakiecie `app`" (`app/__init__.py` eksportuje obiekt
`app`). `-Q` — z których kolejek worker pobiera zadania. `-c` — liczba procesów roboczych
(concurrency). `-n scraper@%h` — nazwa workera (`%h` = hostname kontenera), dzięki
czemu w Flowerze widać `scraper@<id kontenera>`.

---

## Zadanie 5.2 — task `scrape_nth_word`

**Wymaganie:** task przyjmuje `n`, pobiera losowy artykuł z polskiej Wikipedii i zwraca
n-te słowo; trzeba ustalić numerowanie (0 czy 1) oraz obsłużyć zbyt krótki artykuł i błędy
HTTP.

### Decyzja: numerowanie od 0

`n = 0` oznacza pierwsze słowo. Powody: zgodne z indeksowaniem w Pythonie
(`words[n]`), a `random_number` zwraca liczby z [0; 200], więc 0 jest poprawnym wejściem —
numerowanie od 1 wymagałoby specjalnego traktowania zera. Konsekwencja: artykuł musi mieć
**co najmniej n+1 słów** (warunek `len(words) > n`).

### Pobieranie (`app/scraper.py`, linie 23–32)

```python
response = requests.get(
    url,
    headers={"User-Agent": USER_AGENT},   # 27
    timeout=TIMEOUT,                      # 28 — 10 s
    allow_redirects=True,                 # 29
)
response.raise_for_status()               # 31
return response.text
```

- 27: Wikipedia odrzuca (HTTP 403) żądania bez sensownego `User-Agent`, więc podajemy własny.
- 28: **timeout** — bez niego `requests` może czekać w nieskończoność i zablokować worker.
- 29: `Special:Random` odpowiada **przekierowaniem** (302) na losowy artykuł; `requests`
  domyślnie podąża za nimi dla GET, ale jawnie to zapisujemy.
- 31: `raise_for_status()` zamienia odpowiedzi 4xx/5xx na wyjątek `HTTPError` (podklasa
  `RequestException`). Bez tego błąd 500 byłby „po cichu" sparsowany jako pusta strona.

### Parsowanie (linie 35–42)

```python
soup = BeautifulSoup(html, "html.parser")                  # 36
content = soup.select_one("div#mw-content-text")           # 37 — kontener z treścią artykułu
if content is None: return []                              # 38–39
text = " ".join(p.get_text(" ") for p in content.find_all("p"))   # 40 — tylko akapity
text = FOOTNOTE_RE.sub(" ", text)                          # 41 — usuń przypisy
return WORD_RE.findall(text)                               # 42 — tokenizacja
```

- 37: bierzemy tylko `div#mw-content-text`, więc nagłówek, menu i stopka strony nie trafiają
  do wyniku.
- 40: tylko `<p>` — pomijamy tabele, infoboksy, listy. `get_text(" ")` łączy fragmenty
  spacją, żeby tekst z sąsiednich tagów (np. `<b>`, `<a>`) się nie skleił.
- `FOOTNOTE_RE = \[[^\]]{1,40}\]` (linia 12) — nawias kwadratowy, w środku do 40 znaków
  niebędących `]`, nawias zamykający. Łapie `[1]`, `[23]`, `[a]` i `[potrzebne źródło]`.
- `WORD_RE = \w+` (linia 11) — ciąg „znaków słowa". W Pythonie 3 wzorzec jest domyślnie
  Unicode, więc `\w` obejmuje `ą ć ę ł ń ó ś ź ż`. Dzięki temu „Zażółć" to **jedno** słowo.
  Uwaga: `\w` łapie też cyfry (`1921` to „słowo") i podkreślnik — to świadoma prostota.

### Pętla ponawiania artykułu (linie 45–57)

```python
for _ in range(attempts):
    words = extract_words(fetch_html())
    if len(words) > n:
        return words[n]
raise ArticleTooShortError(...)
```

Gdy artykuł jest za krótki, **losujemy nowy** (kolejne `fetch_html()` trafia na nowy
losowy artykuł), maksymalnie `MAX_ATTEMPTS` razy (domyślnie 10, z env — linie 19–20).
Po wyczerpaniu prób rzucamy własny wyjątek `ArticleTooShortError` (linia 15). Jest to
osobny wyjątek, bo to **inny rodzaj błędu** niż awaria sieci: powtarzanie tego samego
zadania nic nie da, więc nie podlega automatycznemu retry.

### Task i automatyczne ponawianie (`app/tasks.py`, linie 15–23)

```python
@app.task(
    autoretry_for=(requests.RequestException,),   # 16 — dla jakich wyjątków ponawiać
    retry_backoff=True,                           # 17 — odstępy 1,2,4,8,... s
    retry_backoff_max=60,                         # 18 — nie więcej niż 60 s
    retry_jitter=True,                            # 19 — losowe rozrzucenie odstępów
    retry_kwargs={"max_retries": 5},              # 20 — maks. 5 ponowień
)
def scrape_nth_word(n: int) -> str:
    return scraper.get_nth_word(n)
```

- `autoretry_for` — jeśli funkcja rzuci `RequestException` (timeout, brak sieci, `HTTPError`
  z `raise_for_status`), Celery sam ponowi task.
- **Wykładniczy backoff** (`retry_backoff`) — odstępy rosną (1, 2, 4, 8, 16 s…), żeby nie
  bombardować przeciążonego serwera.
- **Jitter** — losowe przesunięcie, żeby wiele workerów nie ponawiało w tej samej sekundzie
  (efekt „thundering herd").
- Po 5 nieudanych ponowieniach task kończy się stanem `FAILURE`.

Task jest tylko cienkim opakowaniem — cała logika w `scraper.get_nth_word`, którą testujemy
bez brokera.

---

## Zadanie 5.3 — task `write_word` i bezpieczna synchronizacja

**Wymaganie:** task przyjmuje słowo i dopisuje je do pliku jako „poemat" (5 słów w linii),
z bezpieczną synchronizacją zapisu.

### Problem

Zapis „odczytaj ostatnią linię → zdecyduj → dopisz" to klasyczny **wyścig**. Jeśli dwa
zadania wykonają się równocześnie, oba zobaczą np. linię z 4 słowami i oba dopiszą swoje
słowo do tej samej linii → linia z 6 słowami (albo pomieszane znaki).

`threading.Lock` tego **nie rozwiązuje**: blokada istnieje w pamięci jednego procesu.
Workery Celery (prefork) to osobne procesy, a w Dockerze to jeszcze osobne kontenery z
osobną pamięcią — jeden proces w ogóle nie widzi blokady drugiego.

### Rozwiązanie: jedyny pisarz (`worker_writer`)

Synchronizacją jest **topologia systemu**, a nie blokada:

- zadania `write_word` trafiają do osobnej kolejki `write`;
- tę kolejkę konsumuje **dokładnie jeden worker z `-c 1`** (jeden proces);
- skoro jest jeden konsument z jednym procesem, zadania wykonują się **ściśle po kolei** —
  następne rusza dopiero po zakończeniu poprzedniego.

Kolejka robi z równoległych żądań ciąg sekwencyjny (wzorzec „single writer"). Dlatego w
`docker-compose.yml` przy `worker_writer` jest komentarz: **nie skalować** i **nie
zwiększać `-c`**. Wolumen `poem_data` jest podmontowany tylko tam (klient dostaje go
`:ro`, tylko do odczytu).

### Logika zapisu (`app/writer.py`)

Brak stanu w pamięci — stanem jest **ostatnia linia pliku**. Dzięki temu po restarcie
workera poemat jest kontynuowany poprawnie.

`append_word` (linie 37–51):

```python
path = path or poem_path()                                 # 43 — domyślnie /data/poem.txt (env POEM_PATH)
prefix = ""                                                # 44 — dla pustego/nieistniejącego pliku
if os.path.exists(path) and os.path.getsize(path) > 0:     # 45
    _strip_trailing_newlines(path)                         # 46
    if os.path.getsize(path) > 0:                          # 47
        count = len(_read_last_line(path).split())         # 48 — ile słów ma ostatnia linia
        prefix = " " if count < WORDS_PER_LINE else "\n"   # 49 — dopisz do linii albo nowa linia
with open(path, "a", encoding="utf-8") as f:               # 50 — tryb "a" = append
    f.write(prefix + word)                                 # 51
```

Konwencja: plik **nie kończy się znakiem nowej linii**. Separator (spację lub `\n`)
dopisujemy *przed* słowem. Dzięki temu ostatnia linia zawsze jest „otwarta" i nie trzeba
rozstrzygać, czy plik kończy się `\n`.

`_read_last_line` (linie 11–25) — czyta ostatnią linię **od końca pliku**, porcjami po 256
bajtów (`seek` + `read`), aż trafi na `\n`. Nie wczytuje całego pliku, więc koszt nie rośnie
z rozmiarem poematu. Czyta w trybie binarnym (`"rb"`), bo `seek` względem końca w trybie
tekstowym jest ograniczony, a bajt `\n` w UTF-8 nigdy nie jest częścią znaku wielobajtowego.

`_strip_trailing_newlines` (linie 28–34) — obrona przed ręczną edycją pliku (edytory
często dodają końcowe `\n`); obcina je, żeby utrzymać konwencję.

Task (`tasks.py`, 26–29) po prostu woła `writer.append_word(word)`; komentarz w kodzie
przypomina, dlaczego jest to bezpieczne.

---

## Zadanie 5.4 — potok i skalowanie scrapera

**Wymaganie:** połączyć trzy taski w jeden potok, uruchomić go i przeskalować scrapera
do 3 instancji.

### Łańcuch (`scripts/task_5_4.py`, linie 29–32)

```python
(random_number.s() | scrape_nth_word.s() | write_word.s()).apply_async()
```

Operator `|` buduje **chain**: wynik poprzedniego taska jest automatycznie wstawiany jako
pierwszy argument następnego. Czyli `random_number()` → liczba `n` → `scrape_nth_word(n)`
→ słowo → `write_word(słowo)`. Dlatego użyto `.s()` *bez* argumentów. Każdy krok jest
wysyłany do **własnej kolejki** zgodnie z `task_routes`; `apply_async()` zwraca wynik
**ostatniego** zadania łańcucha. Stu takich łańcuchów używamy równolegle.

### Czekanie i obsługa błędów (linie 13–44)

Przy łańcuchu błąd w środku (np. `ArticleTooShortError` w kroku 2) oznacza, że krok 3
**nigdy się nie wykona** — jego wynik zostaje w stanie PENDING. Dlatego samo
`last.get()` nie wystarcza. Skrypt:

```python
def lineage(res):            # 13–17 — przejdź od ostatniego zadania w górę po .parent
    while res is not None:
        yield res
        res = res.parent

def chain_state(last):       # 20–25
    for r in lineage(last):
        if r.failed():       # któryś z kroków się nie udał → cały łańcuch nieudany
            return "failed", r.result      # r.result to obiekt wyjątku
    return ("ok", None) if last.successful() else ("pending", None)
```

Pętla (36–43) co 0,5 s odpytuje nieukończone łańcuchy, aż wszystkie się zakończą albo
upłynie `PIPELINE_TIMEOUT` (900 s). Błędy **nie przerywają skryptu** — są liczone w
`Counter` po nazwie typu wyjątku (linia 47) i wypisywane w podsumowaniu razem z czasem i
zawartością `poem.txt` (z woluminu zamontowanego `:ro`).

### Skalowanie

```bash
docker compose up -d --scale worker_scraper=3
```

`--scale` uruchamia 3 kontenery z usługi `worker_scraper`. Działa tylko dlatego, że usługa
**nie ma** `container_name` (nazwy musiałyby być unikalne) ani **stałego portu hosta** (3
kontenery nie mogą zająć tego samego portu). Wszystkie 3 słuchają **tej samej kolejki**
`scrape`, więc RabbitMQ rozdziela wiadomości między nich (round-robin). Z
`prefetch_multiplier=1` rozkład jest równy — w teście: 32 / 30 / 38 zadań na kontener.

Wynik testowy: 100/100 łańcuchów udanych w ok. 41 s; `poem.txt` miał dokładnie 100 słów w
20 liniach po 5. Wąskim gardłem jest sieć (Wikipedia), a nie CPU — dlatego więcej
instancji scrapera realnie skraca czas.

Pojedyncza instancja `worker_writer` i `worker_random` się **nie skaluje**: pierwsza z
powodów synchronizacji, druga jest zbyt lekka, żeby miało to sens.

---

## Zadanie 5.5 — Flower

**Wymaganie:** monitorować system: workery, kolejki, stan zadań.

Flower (usługa `flower`, port 5555) łączy się z tym samym brokerem i nasłuchuje zdarzeń
Celery. Opcja `--broker-api=http://guest:guest@rabbitmq:15672/api/` pozwala mu dodatkowo
pytać API zarządzania RabbitMQ o długości kolejek. Co sprawdzić na http://localhost:5555:

- **Workers** — 3 workery `scraper@…`, plus `random@…` i `writer@…`, wszystkie *Online*.
- Wejście w workera → zakładka **Queues**: widać, z której kolejki konsumuje (`scrape`).
- **Tasks** — lista wszystkich zadań, ich stany (SUCCESS/FAILURE/RETRY), argumenty, czas.
- Panel RabbitMQ (http://localhost:15672, guest/guest) → **Queues**: liczba wiadomości w
  `random`, `scrape`, `write` w czasie rzeczywistym.

> Uwaga: nie sprawdzałem Flowera w przeglądarce — kontener działa bez błędów w logach, ale
> wygląd UI i metryki kolejek warto obejrzeć samemu przed oddaniem.

---

## Testy (`tests/`)

Uruchomienie: `pytest -q` (lokalnie albo `docker compose run --rm client pytest -q`).
**21 testów, bez brokera** — `requests.get` jest podmieniane przez `unittest.mock.patch`
na odpowiedzi budowane ręcznie jako prawdziwe obiekty `requests.Response` (dzięki temu
`raise_for_status()` działa naprawdę dla 403/500).

`tests/test_scraper.py`:
- indeksowanie od 0 oraz polskie znaki (`Zażółć gęślą jaźń`);
- usuwanie przypisów `[1]`, `[23]`, `[potrzebne źródło]`;
- nagłówki żądania (User-Agent, timeout=10, allow_redirects);
- za krótki artykuł → ponowne pobranie → sukces w kolejnej próbie (sprawdzamy liczbę wywołań);
- za krótki we wszystkich próbach → `ArticleTooShortError`; `MAX_ATTEMPTS` z env;
- HTTP 403/500, `Timeout`, `ConnectionError` → `RequestException` (czyli zadziała autoretry);
- konfiguracja retry taska (`autoretry_for`, `max_retries=5`, backoff, jitter).

`tests/test_writer.py`: pusty plik, brak pliku, 5 słów na linię, kontynuacja częściowej
ostatniej linii (symulacja restartu), pełna ostatnia linia → nowa, końcowy `\n`, UTF-8,
oraz sam task przez `write_word.run(...)`.

---

## Jak uruchomić (skrót)

```bash
docker compose up -d --build --scale worker_scraper=3
docker compose run --rm client python scripts/task_5_1.py     # 5.1
docker compose run --rm client                                 # 5.4 (domyślna komenda)
docker compose run --rm client pytest -q                       # testy
docker compose down -v                                         # sprzątanie (z woluminem)
```

---

## Możliwe pytania na obronie

- **Czemu jeden writer z `-c 1` zamiast locka?** Lock w pamięci (`threading.Lock`) działa
  tylko w obrębie jednego procesu. Workery to różne procesy/kontenery. Jedyny konsument
  kolejki `write` z jednym procesem wymusza kolejność wykonania — synchronizacja „za darmo".
  Alternatywy: blokada na wspólnym wolumenie (`filelock`) albo blokada w Redisie — wymagają
  dodatkowego mechanizmu i obsługi np. wygasania blokady przy awarii.
- **Wada takiego rozwiązania?** Writer jest wąskim gardłem i pojedynczym punktem awarii
  (przy dużym obciążeniu kolejka `write` rośnie). Tu zapis jest tak tani, że to bez znaczenia.
- **Co się stanie, gdy `worker_writer` padnie w trakcie?** Wiadomości czekają w kolejce w
  RabbitMQ (a dzięki `acks_late` przerwane zadanie wróci do kolejki). Stan poematu jest w
  pliku, więc po restarcie zapis idzie dalej od właściwego miejsca. Ryzyko: zadanie
  przerwane *po* dopisaniu słowa, a *przed* ACK, mogłoby zostać wykonane drugi raz →
  zduplikowane słowo (semantyka „at-least-once").
- **Czym różni się `.delay()` od `.apply_async()`?** `.delay(*args)` to skrót; `apply_async`
  przyjmuje dodatkowe opcje (kolejka, countdown, itd.). Oba zwracają `AsyncResult`.
- **Czemu `.s()` bez argumentów w chainie?** Argument (wynik poprzedniego taska) jest
  doklejany automatycznie jako pierwszy.
- **Skąd wiadomo, do której kolejki trafi zadanie?** Z `task_routes` po nazwie taska;
  worker pobiera tylko z kolejek podanych w `-Q`.
- **Po co backend wyników (Redis)?** Broker przekazuje wiadomości do workera, ale nie
  przechowuje wyniku dla producenta. Bez backendu `.get()` nie zadziała.
- **Czemu `ArticleTooShortError` nie jest w `autoretry_for`?** To nie błąd tymczasowy:
  pętla w `get_nth_word` już sama próbowała wielu artykułów. Retry całego taska tylko by to
  powtórzyło. `autoretry_for` obejmuje tylko błędy sieciowe/HTTP, które mogą ustąpić.
- **Po co timeout w `requests.get`?** Bez niego zawieszone połączenie blokuje proces
  workera bez końca (a scraper ma tylko 1 proces).
- **Po co `prefetch_multiplier=1`?** Żeby worker nie rezerwował zadań na zapas — inaczej
  praca mogłaby się nierówno rozłożyć na 3 scrapery, a zadania „utknąć" w buforze
  zajętego workera.
- **Co robi prefork?** Domyślny pool Celery: `-c N` to N procesów potomnych (nie wątków),
  więc GIL nie jest ograniczeniem, ale pamięć nie jest współdzielona — dlatego nie
  można synchronizować zapisu zmiennymi/lockami z pamięci.
- **Czemu scrapera skalujemy, a randoma nie?** Scraper spędza czas na oczekiwaniu na
  sieć (I/O), więc dodatkowe instancje dają realne przyspieszenie. `random_number` trwa
  mikrosekundy — narzut komunikacji przez broker przewyższa pracę (to ta „wada
  systemów kolejkowych" z treści zadania).
- **Czemu logika jest poza taskami?** Żeby testować ją bez brokera i workera; task to
  tylko cienka warstwa łącząca funkcję z Celery.
