# Laboratorium 4 — zrównoleglanie w Pythonie: wątki vs procesy

Regresja liniowa `y = b0 + b1·x` zaimplementowana na 4 sposoby i porównana pod
względem czasu `fit()`.

| Moduł | Metoda |
|---|---|
| `lr/lr_seq.py` | czysty Python, jedna pętla (referencja) |
| `lr/lr_np.py` | NumPy, `np.linalg.lstsq` na macierzy `[1, x]` |
| `lr/lr_thread.py` | dane dzielone na batche, sumy częściowe liczone w wątkach (`ThreadPoolExecutor`) |
| `lr/lr_proc.py` | j.w., ale w procesach (`ProcessPoolExecutor`, kontekst `fork`) |

Metody `thread` i `proc` (oraz `seq`) liczą te same sumy `n, Σx, Σy, Σxy, Σx²`
(`lr/sums.py`); sumy są addytywne po batchach, więc agregacja jest trywialna.
Liczba workerów to parametr konstruktora `n_workers` (domyślnie `os.cpu_count()`).

## Uruchomienie

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[test]"
pytest -s tests/

# dane i pomiary lokalnie
python scripts/generate_data.py --num-samples 100000 --out-dir datasets/
python scripts/run_experiments.py --datasets-dir datasets/ --out-dir data/

# pełny eksperyment w Dockerze (Python 3.10-3.13, wątki BLAS), ok. 15-20 min
./run_all.sh
```

`run_all.sh` buduje obraz dla każdej pary (Python, NumPy), generuje zbiory raz
(wspólne dla wszystkich konfiguracji), uruchamia eksperymenty z domyślną liczbą
wątków BLAS i z `OPENBLAS_NUM_THREADS=1`, a na końcu `scripts/compare_runs.py`
buduje porównanie. Parametry (`SIZES`, `REPEATS`, `CONFIGS`, `BLAS_THREADS`,
`OUT`) można nadpisać zmiennymi środowiskowymi.

## Pliki wynikowe

- `data/` — `time_measurements.json`, `comparison.png`, `scaling.png` dla konfiguracji
  domyślnej projektu (Python 3.11, NumPy 1.26.4, domyślny BLAS), skopiowane z `results/`.
- `results/py<PY>_np<NP>_blas<B>/` — to samo dla każdej konfiguracji.
- `results/summary.md`, `results/versions_comparison.png` — porównanie konfiguracji.

Konfiguracje: Python 3.10/3.11/3.12 z NumPy 1.26.4, Python 3.12 i 3.13 z NumPy 2.1.3
(NumPy 1.26 nie ma wheeli dla 3.13). Para 3.12 + 1.26.4 / 3.12 + 2.1.3 oddziela wpływ
wersji biblioteki od wpływu wersji Pythona. Matplotlib jest wszędzie 3.9.4.

Pomiar: `time.perf_counter()`, 1 uruchomienie rozgrzewkowe (odrzucane) + 5 powtórzeń,
`gc.collect()` przed każdym, w tabelach mediana. Pomiar obejmuje całe `fit()`, także
konwersję list na tablice w NumPy oraz start procesów i serializację batchy w `proc`.
Maszyna: 16 CPU, kontenery bez limitu CPU.

## Wyniki

Mediana `fit()` [ms], n = 1 000 000, domyślne wątki BLAS:

| Konfiguracja | Sequential | NumPy | Threads | Processes |
|---|---|---|---|---|
| Py 3.10 / np 1.26.4 | 70,7 | 54,9 | 86,5 | 174,9 |
| Py 3.11 / np 1.26.4 | 51,6 | 58,6 | 71,2 | 176,3 |
| Py 3.12 / np 1.26.4 | 65,1 | 69,1 | 85,4 | 178,1 |
| Py 3.12 / np 2.1.3 | 66,4 | 72,3 | 91,3 | 205,6 |
| Py 3.13 / np 2.1.3 | 65,1 | 59,4 | 84,6 | 183,6 |

Pełne tabele dla wszystkich rozmiarów (10³–10⁶) są w `results/summary.md`.
Współczynniki ze wszystkich 10 uruchomień (5 konfiguracji × 2 ustawienia BLAS) i
wszystkich 4 modeli zgadzają się z dokładnością ~3·10⁻¹².

### Wnioski

1. **Zrównoleglenie w czystym Pythonie się tu nie opłaca.** Dla n = 10⁶ względem
   `Sequential` wątki dają 0,72–0,82× (wolniej), procesy 0,29–0,40×. Wątki są
   ograniczone przez GIL: pętla w `partial_sums` to bytecode Pythona, więc w danej chwili
   działa jeden wątek, a do tego dochodzą kopie slice'ów i narzut puli. Procesy omijają
   GIL, ale płacą stały koszt startu (ok. 55–70 ms już dla n = 10³) oraz pickle batchy;
   przy n = 10⁶ praca jest wciąż za tania względem narzutu.
2. **Skalowanie (`data/scaling.png`, n = 10⁶).** Wątki są płaskie względem liczby workerów
   (61 ms przy 1 wątku, 66–72 ms przy 2–16). Procesy poprawiają się z 217 ms (1 proces)
   do 146 ms (4 procesy), potem stoją (149 ms przy 8) i pogarszają się przy 16 (177 ms).
   Wąskim gardłem jest sekwencyjna serializacja i przesyłanie danych w procesie
   głównym (prawo Amdahla) oraz koszt zarządzania liczbą procesów.
3. **NumPy z wejściem w postaci list nie wygrywa wyraźnie** (0,88–1,33× względem
   `Sequential` dla n = 10⁶): konwersja `list → ndarray` zjada większość zysku z
   wektoryzacji. Dla małych n (10³–10⁴) jest wolniejszy od pętli z powodu narzutu `lstsq`.
4. **Wersja Pythona.** Najszybsze `Sequential` jest w 3.11 (51,6 ms), w 3.12/3.13 ok.
   65 ms, w 3.10 ok. 71 ms. Różnica ok. 25% jest największym efektem między wersjami,
   ale to wynik jednego przebiegu, więc traktuję go jako wstępny.
5. **Wersja NumPy.** Na Pythonie 3.12 NumPy 1.26.4 vs 2.1.3 różnią się o kilka procent
   (65,1 vs 66,4 ms w `Sequential`, 69,1 vs 72,3 ms w `NumPy`), co mieści się w szumie.
6. **Wątki BLAS.** Przy n = 10⁶ wpływ jest zerowy (stosunek czasów 0,9–1,1): macierz
   `(n, 2)` nie korzysta z wielowątkowego BLAS, a `seq`, `thread` i `proc` w ogóle go nie
   używają. Przy n = 10⁴ `NumPy` z 1 wątkiem BLAS jest szybszy (np. Python 3.10: 0,51 vs
   1,03 ms; 3.11: 0,51 vs 0,82 ms), co wskazuje na narzut synchronizacji wątków OpenBLAS
   na małych macierzach; efekt znika dla n ≥ 10⁵.

### Ograniczenia

- Każda konfiguracja była mierzona raz, w stałej kolejności, bez izolowania CPU, więc
  różnice poniżej ~10% należy traktować jako szum. Wnioski 4 i 6 (część dla n = 10⁴) są
  przez to wstępne; wymagałyby kilku przebiegów w losowej kolejności.
- Kontenery widzą wszystkie 16 rdzeni hosta; skala `scaling.png` sięga 16 workerów.
- Wątki w Pythonie z GIL nie przyspieszają kodu czysto pythonowego. Wersje
  free-threaded (`3.13t`) nie były testowane.
