# Laboratorium 4 — przewodnik po rozwiązaniu

Dokument prowadzi przez zadania 4.1–4.4 w kolejności z `zadania.md`. Dla każdego
podpunktu: co było do zrobienia, jak to rozwiązano, i objaśnienie kodu linijka po linijce
(numery linii dotyczą plików w repozytorium). Na końcu: pytania, które można dostać na
obronie.

---

## Idea całości (żeby kod miał sens)

Prosta regresja liniowa `y = b0 + b1·x` zależy od danych **tylko przez pięć liczb**:

```
n,  Σx,  Σy,  Σxy,  Σx²
```

Wzory (metoda najmniejszych kwadratów):

```
b1 (slope)     = (n·Σxy − Σx·Σy) / (n·Σx² − (Σx)²)
b0 (intercept) = (Σy − b1·Σx) / n
```

Kluczowa własność: **sumy są addytywne**. Jeśli podzielę dane na paczki (batche), to suma
po całości = suma sum częściowych. Dlatego da się je liczyć równolegle: każdy worker
(wątek lub proces) liczy pięć liczb dla swojej paczki, a proces główny je dodaje i
rozwiązuje wzór. To jest cały trik w `lr_thread.py` i `lr_proc.py`.

Struktura projektu:

| Plik | Rola |
|---|---|
| `scripts/generate_data.py` | zad. 4.1 — generator danych |
| `lr/base.py`, `lr/sums.py` | wspólna klasa bazowa i wspólne funkcje |
| `lr/lr_seq.py`, `lr_np.py`, `lr_thread.py`, `lr_proc.py` | zad. 4.2 — cztery implementacje |
| `scripts/run_experiments.py` | zad. 4.3 — pomiary i wykresy |
| `run_all.sh`, `Dockerfile` | zad. 4.4 — uruchomienie w kontenerach |
| `tests/test_lr.py` | testy poprawności (podane w zadaniu) |

---

## Zadanie 4.1 — generator danych (`scripts/generate_data.py`)

**Wymaganie:** funkcja `generate_data()` tworząca `num_samples` par `(x, y)` powiązanych
funkcją liniową oraz `main()` zapisujący plik `<num-samples>.pkl` w podanym katalogu.

### Stałe (linie 9–12)

```python
SLOPE = 2.0        # prawdziwy współczynnik kierunkowy
INTERCEPT = 5.0    # prawdziwy wyraz wolny
X_MAX = 100.0      # x losowane z przedziału [0, 100]
NOISE_STD = 1.0    # odchylenie standardowe szumu
```

Prawdziwa funkcja to `y = 2x + 5`. Dodany jest szum, żeby regresja miała co dopasowywać
(przy idealnie liniowych danych każda metoda dałaby dokładnie 2 i 5).

### Argumenty (linie 15–37)

`get_args()` używa `argparse`. `--num-samples` i `--out-dir` są wymagane (`required=True`),
`--seed` jest opcjonalny z domyślną wartością 42. `type=int` / `type=str` robi konwersję
z tekstu z linii poleceń. Seed to dodatek ponad treść zadania: gwarantuje powtarzalność
(te same dane przy każdym uruchomieniu).

### `generate_data` (linie 40–50)

```python
rng = random.Random(seed)                                   # 47
X = [rng.uniform(0.0, X_MAX) for _ in range(num_samples)]   # 48
y = [SLOPE * x + INTERCEPT + rng.gauss(0.0, NOISE_STD) for x in X]  # 49
return X, y                                                 # 50
```

- 47: własny generator `random.Random(seed)` zamiast globalnego `random.seed` — nie
  wpływa na resztę programu i jest deterministyczny.
- 48: `num_samples` liczb z rozkładu jednostajnego U(0, 100).
- 49: dla każdego `x` liczymy `2x + 5` i dodajemy szum gaussowski N(0, 1).
- Zwracane są **zwykłe listy Pythona**, nie tablice NumPy. To celowe: zadanie porównuje
  implementacje operujące na listach, a `lr_seq.py` ma nie używać NumPy.

### `main` (linie 53–66)

```python
if args.num_samples < 2:                      # 56 — regresja potrzebuje min. 2 punktów
    raise SystemExit("--num-samples must be >= 2")
out_dir = Path(args.out_dir)
out_dir.mkdir(parents=True, exist_ok=True)    # 60 — utwórz katalog, jeśli go nie ma
X, y = generate_data(args.num_samples, args.seed)
out_path = out_dir / f"{args.num_samples}.pkl"             # 63 — nazwa = liczba próbek
with open(out_path, "wb") as f:
    pickle.dump((X, y), f, protocol=pickle.HIGHEST_PROTOCOL)   # 65
```

Zapisujemy krotkę `(X, y)` w formacie pickle. `HIGHEST_PROTOCOL` daje najszybszy i
najbardziej zwarty zapis (ważne przy zbiorze 10⁷). Nazwa pliku jest liczbą, dzięki czemu
`run_experiments.py` może posortować zbiory po rozmiarze (`int(p.stem)`).

---

## Zadanie 4.2 — cztery implementacje regresji (`lr/`)

### Klasa bazowa (`lr/base.py`)

- Linie 9–16: `ScikitPredictor` — abstrakcyjny interfejs w stylu scikit-learn
  (`fit`, `predict`).
- Linie 19–31: `LinearRegression` trzyma wynik w `self._coef` (para
  `(intercept, slope)`), deklaruje abstrakcyjne `fit`, a `predict` jest wspólne:
  `_coef[0] + _coef[1] * np.array(X)`, czyli `b0 + b1·x`. Jeśli ktoś wywoła `predict`
  przed `fit`, dostaje `RuntimeError` (linia 29).

Dzięki temu wszystkie cztery klasy różnią się **wyłącznie** metodą `fit` — dokładnie to
chcemy porównywać.

### Wspólne bloki dla wątków i procesów (`lr/sums.py`)

Funkcje są na poziomie modułu (nie metody), bo procesy wymagają, żeby funkcja dała się
**zserializować (pickle)** i wysłać do workera. Funkcje metod i lambdy wprowadzają
kłopoty; funkcja modułowa działa zawsze.

`partial_sums` (linie 15–23) — serce obliczeń:

```python
sum_x = sum_y = sum_xy = sum_xx = 0.0        # 17 — cztery akumulatory
for xi, yi in zip(X, y):                     # 18 — jedna pętla po parach
    sum_x += xi                              # 19
    sum_y += yi                              # 20
    sum_xy += xi * yi                        # 21
    sum_xx += xi * xi                        # 22
return len(X), sum_x, sum_y, sum_xy, sum_xx  # 23 — (n, Σx, Σy, Σxy, Σx²)
```

Jeden przebieg po danych liczy wszystkie cztery sumy naraz. To jest kod, który wykonuje
się w workerach i który **trzyma GIL** — stąd wyniki pomiarów (patrz niżej).

`combine` (linie 26–36) — dodaje sumy częściowe wszystkich paczek: `n += pn`,
`sum_x += px` itd. Wynik to pięć sum dla całego zbioru.

`solve` (linie 39–49) — wzory z początku dokumentu:

```python
denom = n * sum_xx - sum_x * sum_x            # 44 — mianownik slope
if denom == 0: raise ValueError(...)          # 45 — wszystkie x równe → brak nachylenia
slope = (n * sum_xy - sum_x * sum_y) / denom  # 47
intercept = (sum_y - slope * sum_x) / n       # 48
return intercept, slope                       # 49
```

`split_bounds` (linie 52–58) — dzieli `range(n)` na paczki:

```python
num_batches = max(1, min(num_batches, n))     # 54 — nie więcej paczek niż elementów, min. 1
return [(i * n // num_batches, (i + 1) * n // num_batches) for i in range(num_batches)]  # 55–58
```

Zwraca listę par `(początek, koniec)`. Przykład: `n=10`, 3 paczki → `(0,3), (3,6), (6,10)`.
Dzielenie całkowite `i*n//k` gwarantuje paczki prawie równe i bez pustych (rozmiary
różnią się najwyżej o 1) oraz brak luk i nakładania.

### `lr_seq.py` — referencja, czysty Python

Linie 10–14: walidacja (równe długości, min. 2 próbki). Linie 16–21: ta sama pętla co w
`partial_sums`, ale bez paczek. Linie 23–28: wzory na `slope` i `intercept`. Linia 29:
`self._coef = (intercept, slope)`. Brak jakichkolwiek bibliotek zewnętrznych, zgodnie z
poleceniem. To punkt odniesienia dla pozostałych — wyniki innych metod powinny się z nim
zgadzać.

### `lr_np.py` — NumPy

```python
x = np.asarray(X, dtype=np.float64)                       # 12 — lista → tablica float64
y_arr = np.asarray(y, dtype=np.float64)                   # 13
...
A = np.column_stack((np.ones_like(x), x))                 # 19 — macierz [1, x], kształt (n, 2)
coef, _, rank, _ = np.linalg.lstsq(A, y_arr, rcond=None)  # 20 — rozwiązanie min ||A·b − y||²
if rank < 2: raise ValueError(...)                        # 21–22 — x stałe → rząd < 2
self._coef = (float(coef[0]), float(coef[1]))             # 24 — (intercept, slope)
```

Model zapisujemy jako `y = A·b`, gdzie kolumna jedynek odpowiada za wyraz wolny.
`lstsq` (LAPACK) znajduje `b` minimalizujące sumę kwadratów błędów. **Uwaga:** wejście to
listy, więc konwersja `list → ndarray` (linie 12–13) jest wliczona w czas `fit()`. To
dlatego NumPy tu prawie nie wygrywa z pętlą.

### `lr_thread.py` — wątki

```python
def __init__(self, n_workers=None):
    if n_workers is None: n_workers = os.cpu_count() or 1     # 15–16 — domyślnie tyle, ile rdzeni
    if n_workers < 1: raise ValueError(...)                   # 17–18
    self.n_workers = n_workers                                # 19
```

W `fit`:

```python
bounds = sums.split_bounds(n, self.n_workers)                       # 28 — podział na paczki
with ThreadPoolExecutor(max_workers=len(bounds)) as pool:           # 29 — pula wątków
    futures = [pool.submit(sums.partial_sums, X[lo:hi], y[lo:hi])   # 30–33 — zlecenie zadań
               for lo, hi in bounds]
    parts = [f.result() for f in futures]                           # 34 — zbierz wyniki
self._coef = sums.solve(sums.combine(parts))                        # 36 — zsumuj i rozwiąż
```

- `pool.submit(f, args...)` uruchamia `f` w wolnym wątku i zwraca `Future`.
- `X[lo:hi]` to **kopia** wycinka (slice listy kopiuje referencje) — drobny, ale mierzalny
  koszt.
- `f.result()` blokuje do zakończenia zadania i zwraca jego wynik.
- Wyjście z bloku `with` czeka na zamknięcie puli.

**Dlaczego wątki nie przyspieszają:** `partial_sums` to czysty bytecode Pythona, a GIL
dopuszcza wykonywanie go przez jeden wątek naraz. Wątki więc się „ścigają" o GIL zamiast
liczyć równolegle, a dochodzi narzut puli i kopii slice'ów.

### `lr_proc.py` — procesy

Identyczna logika, ale `ProcessPoolExecutor` zamiast `ThreadPoolExecutor`:

```python
def _get_context():                                          # 10–15
    if "fork" in multiprocessing.get_all_start_methods():
        return multiprocessing.get_context("fork")
    return multiprocessing.get_context()
```

Wymuszamy start procesów przez `fork`: zachowanie jest takie samo w każdej wersji Pythona
(od 3.14 domyślne zrobi się `forkserver`) i workery nie muszą od nowa importować modułów.

```python
with ProcessPoolExecutor(max_workers=len(bounds), mp_context=_get_context()) as pool:   # 37–39
    futures = [pool.submit(sums.partial_sums, X[lo:hi], y[lo:hi]) for lo, hi in bounds]
    parts = [f.result() for f in futures]
```

Różnica w działaniu: każda paczka jest **serializowana (pickle)**, wysyłana do osobnego
procesu, tam liczona, a wynik wraca z powrotem. Procesy mają własne GIL-e, więc liczą
naprawdę równolegle, ale płacą za: start procesów (pula tworzona w `fit`, więc wliczona w
pomiar), pickle/unpickle danych i komunikację. Przy tak taniej pracy na element ten koszt
przeważa.

### Testy (`tests/test_lr.py`)

Dane `x = 0..9`, `y = [1,3,2,5,7,8,8,9,10,12]`. Każda implementacja jest tworzona
(`model_cls()`), dopasowywana i porównywana z ręcznie policzonymi wartościami:
`b0 ≈ 1,2364`, `b1 ≈ 1,1697` (`_assert_params`) oraz sumą kwadratów reszt ≈ 5,624
(`_assert_error`). `assertAlmostEqual` toleruje błędy zmiennoprzecinkowe (7 miejsc po
przecinku). Uruchomienie: `python3 -m pytest tests` — wszystkie 4 przechodzą.

---

## Zadanie 4.3 — skrypt eksperymentów (`scripts/run_experiments.py`)

**Wymaganie:** wczytać zbiory, uruchomić każdy model na każdym zbiorze z poprawnym
pomiarem czasu i powtórzeniami, zapisać JSON i dwa wykresy.

### Wczytywanie danych (linie 70–82)

```python
def find_datasets(datasets_dir):
    paths = sorted(Path(datasets_dir).glob("*.pkl"), key=lambda p: int(p.stem))   # 72
    ...
    return paths

def load_dataset(path):
    with open(path, "rb") as f:
        return pickle.load(f)
```

`find_datasets` zwraca ścieżki posortowane po liczbie próbek (nazwa pliku bez
rozszerzenia → `int`). `load_dataset` wczytuje **jeden** zbiór. Zbiory ładujemy po kolei
(tuż przed pomiarem), a nie wszystkie naraz — inaczej proces główny rośnie do kilku GB,
a `fork` w `lr_proc` kopiuje tablice stron tego procesu, co sztucznie podbijało czasy
Processes do ok. 450 ms nawet dla 1000 próbek. To była wcześniejsza wada pomiaru,
poprawiona w tej wersji.

### Pomiar czasu — `time_fit` (linie 85–104)

```python
make_model().fit(X, y)              # 89 — rozgrzewka, wynik odrzucany
times = []
for _ in range(repeats):            # 91
    model = make_model()            # 92 — świeży model
    gc.collect()                    # 93 — wymuś sprzątanie przed pomiarem
    start = time.perf_counter()     # 94
    model.fit(X, y)                 # 95
    times.append(time.perf_counter() - start)   # 96
```

Dlaczego tak:
- **Rozgrzewka** (linia 89): pierwsze uruchomienie płaci za importy, inicjalizację BLAS,
  zimne cache — nie chcemy tego w wynikach.
- **Wiele powtórzeń** (domyślnie 10): pojedynczy pomiar jest zaszumiony.
- `time.perf_counter()` — zegar monotoniczny o najwyższej rozdzielczości, odpowiedni do
  mierzenia krótkich odcinków (w przeciwieństwie do `time.time()`).
- `gc.collect()` przed startem stopera: żeby odśmiecacz nie uruchomił się w środku
  pomiaru.
- Model tworzymy **poza** stoperem, mierzymy tylko `fit()`.

Zwracane statystyki (linie 97–104): lista czasów, średnia, **mediana** (odporna na
odstające wartości — używana w tabelach), odchylenie standardowe, minimum oraz `coef`
(współczynniki, do sprawdzenia poprawności we wszystkich konfiguracjach).

### Liczby workerów i metadane (linie 107–124)

`worker_counts(16)` zwraca `[1, 2, 4, 8, 16]` — potęgi dwójki aż do liczby rdzeni.
`get_metadata` zapisuje wersję Pythona, NumPy, liczbę CPU, liczbę powtórzeń i zmienne
środowiskowe BLAS — dzięki temu każdy JSON mówi, w jakich warunkach powstał.

### Pętla eksperymentu — `run_experiments` (linie 127–173)

Część porównawcza (pętla po zbiorach, wewnątrz pętla po modelach):

```python
for path in dataset_paths:
    X, y = load_dataset(path)
    for model_cls in models:
        res = time_fit(model_cls, X, y, repeats)
        results["comparison"].append({"model": ..., "n_samples": len(X), **res})
    del X, y
    gc.collect()               # zwolnij zbiór przed wczytaniem następnego
```

Część skalowania (tylko na największym zbiorze):

```python
X, y = load_dataset(dataset_paths[-1])
scalable = [m for m in models if "n_workers" in inspect.signature(m.__init__).parameters]
for model_cls in scalable:
    for k in worker_counts(os.cpu_count() or 1):
        res = time_fit(lambda: model_cls(n_workers=k), X, y, repeats)
        results["scaling"].append({..., "n_workers": k, **res})
```

`inspect.signature` sprawdza, które klasy mają parametr `n_workers` — czyli Threads i
Processes (Sequential i NumPy nie mają workerów). `lambda: model_cls(n_workers=k)` to
fabryka modeli, której `time_fit` używa do tworzenia świeżego modelu przed każdym
pomiarem.

### Wykresy (linie 176–300)

- `_style_axes`: wspólny styl osi (kolory, siatka, ukryte górna i prawa ramka).
- `_errorbars`: słupki błędów jako odległości mediana→min i max→mediana (asymetryczne).
- `plot_comparison` → `comparison.png`: czas mediany vs liczba próbek, **skala
  logarytmiczna na obu osiach** (rozmiary i czasy zmieniają się o rzędy wielkości).
  Każdy model ma stały kolor i znacznik (`STYLE`, linie 31–36).
- `plot_scaling` → `scaling.png`: czas vs liczba wątków/procesów dla największego n.
  `Sequential` i `NumPy` nie mają workerów, więc są narysowane jako poziome przerywane
  linie referencyjne (`axhline`). Oś X w skali log₂, oś Y od zera.

`main` (linie 306–331) składa to w całość: parsuje argumenty, wywołuje
`run_experiments`, zapisuje `time_measurements.json` i oba wykresy.

---

## Zadanie 4.4 — `run_all.sh` i Docker

**Wymaganie:** skrypt Bash generujący zbiory, uruchamiający eksperymenty w kontenerach
pod co najmniej 3 wersjami Pythona, z doborem wersji zależności i uwzględnieniem wątków
BLAS.

### `Dockerfile`

```dockerfile
ARG PYTHON_VERSION=3.11
FROM python:${PYTHON_VERSION}-slim          # obraz bazowy zależny od argumentu
ARG NUMPY_VERSION=1.26.4
ARG MATPLOTLIB_VERSION=3.9.4
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ... HOME=/tmp MPLCONFIGDIR=/tmp/mpl
WORKDIR /app
RUN pip install numpy==${NUMPY_VERSION} matplotlib==${MATPLOTLIB_VERSION}   # zależności najpierw (cache warstwy)
COPY pyproject.toml setup.py ./
COPY lr ./lr
COPY scripts ./scripts
RUN pip install --no-deps -e . && chmod -R a+rX /app
ENTRYPOINT ["python"]                       # `docker run obraz skrypt.py` → `python skrypt.py`
```

Wersje Pythona i NumPy są **argumentami budowania**, więc jeden Dockerfile obsługuje
wszystkie konfiguracje. `HOME=/tmp` i `MPLCONFIGDIR` są potrzebne, bo kontener działa jako
zwykły użytkownik (`--user`), bez katalogu domowego, a matplotlib chce gdzieś zapisać
cache.

### `run_all.sh`

**Konfiguracja (linie 11–31):**
- `set -euo pipefail` — przerwij przy błędzie, przy niezdefiniowanej zmiennej i przy
  błędzie w potoku.
- `SIZES` — rozmiary zbiorów: `1000 … 10000000` (linia 15).
- `REPEATS=10` (linia 16).
- `BLAS_THREADS="default 1"` — dwa tryby: wszystkie wątki BLAS albo jeden.
- `CONFIGS` — pary „wersja Pythona, wersja NumPy":
  `3.10/1.26.4`, `3.11/1.26.4`, `3.12/1.26.4`, `3.12/2.1.3`, `3.13/2.1.3`.
  NumPy 1.26 nie ma wheeli dla Pythona 3.13, więc dla 3.13 użyto NumPy 2.1.3. Para
  3.12 + 1.26.4 / 3.12 + 2.1.3 pozwala oddzielić wpływ **wersji NumPy** od wpływu
  **wersji Pythona** (zmienia się tylko jedno).
- Wszystkie zmienne można nadpisać z zewnątrz (`${ZMIENNA:-domyślna}`).

**Krok 1 — budowa obrazów (linie 36–50):** dla każdej pary z `CONFIGS` wywołuje
`docker build` z odpowiednimi `--build-arg`. Tag obrazu: `lab4:py<PY>-np<NP>`.

**Krok 2 — generowanie zbiorów (linie 52–60):** raz, w kontenerze pierwszej
konfiguracji, dla każdego rozmiaru z `SIZES`. Zbiory trafiają do wspólnego katalogu
`results/datasets` zamontowanego jako wolumen (`-v`). Dzięki generowaniu raz **wszystkie
konfiguracje mierzą dokładnie te same dane**. `--user "$(id -u):$(id -g)"` sprawia, że
pliki mają właściciela hosta, a nie roota.

**Krok 3 — eksperymenty (linie 62–83):** podwójna pętla: konfiguracja × tryb BLAS. Dla
trybu innego niż `default` ustawia `OPENBLAS_NUM_THREADS` i `OMP_NUM_THREADS` na 1
(`-e`), co ogranicza BLAS do jednego wątku. Dane montowane są tylko do odczytu (`:ro`),
wyniki zapisywane do `results/py<PY>_np<NP>_blas<B>/`. Pętla `grep -v '^\['` ukrywa linie
postępu, a `|| true` zapobiega przerwaniu skryptu przez `grep`, gdy nic nie przefiltruje.

**Krok 4 — porównanie (linie 85–92):** `scripts/compare_runs.py` wczytuje wszystkie JSON-y
i buduje `summary.md` (tabele) oraz `versions_comparison.png`.

---

## Jak odczytać wyniki (i dlaczego są takie, a nie inne)

1. **Wątki wolniejsze niż sekwencyjnie** — GIL. `partial_sums` to czysty Python, więc
   wątki nie liczą równolegle, a płacą za pulę i kopie slice'ów.
2. **Procesy wolniejsze niż sekwencyjnie** — omijają GIL, ale: start puli (~28 ms stałego
   kosztu), pickle batchy tam i z powrotem; praca na element jest za tania względem tego
   narzutu. Skalowanie: z 1 do 8 procesów czas spada ok. 1,8× (prawo Amdahla — część
   sekwencyjna to serializacja w procesie głównym), przy 16 procesach już rośnie.
3. **NumPy prawie nie wygrywa** — wejście to listy, więc konwersja do tablicy (linie
   12–13 `lr_np.py`) zjada zysk z wektoryzacji; dla małych n dominuje narzut `lstsq`.
4. **Wersja Pythona ma większy wpływ niż wersja NumPy** — Python 3.11 jest najszybszy w
   pętli czysto pythonowej.
5. **Wątki BLAS** — nie mają znaczenia, bo macierz `(n, 2)` jest za „chuda", a `seq`,
   `thread`, `proc` w ogóle nie używają BLAS.

Szczegółowe liczby i ograniczenia pomiaru (szum, jedna maszyna) są w `README.md`.

---

## Możliwe pytania na obronie

- **Dlaczego sumy częściowe, a nie np. regresja na każdej paczce osobno?** Regresja na
  paczkach dałaby inne współczynniki (średnia z nachyleń ≠ nachylenie z całości). Sumy są
  addytywne, więc agregacja jest dokładna.
- **Dlaczego mediana, a nie średnia?** Jest odporna na pojedyncze odstające pomiary
  (np. gdy system na chwilę zajmie CPU).
- **Czemu funkcja `partial_sums` jest poza klasą?** Żeby dało się ją zserializować i wysłać
  do procesu.
- **Czemu pula procesów jest tworzona w `fit`?** Żeby koszt tworzenia procesów był
  częścią mierzonego czasu — tak działa się „z zewnątrz" bez trzymania puli.
- **Co zmieniłoby się w Pythonie free-threaded (3.13t)?** Bez GIL-a wątki powinny
  zacząć przyspieszać; tej wersji nie testowano.
- **Dlaczego czas Processes przy 16 workerach rośnie?** Więcej procesów to więcej
  forków, więcej serializacji w procesie głównym i rywalizacja o pamięć/cache; część
  sekwencyjna (Amdahl) dominuje.
- **Skąd różnice ~10⁻¹⁰ między współczynnikami modeli?** Dodawanie liczb
  zmiennoprzecinkowych nie jest łączne — inna kolejność sumowania (paczki vs jedna pętla
  vs LAPACK) daje minimalnie inne wyniki. Przy 10⁷ próbek błędy zaokrągleń się kumulują.
