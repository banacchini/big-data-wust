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

# pełny eksperyment w Dockerze (Python 3.10-3.13, wątki BLAS), ok. 1-1,5 h dla 10 powtórzeń i n do 10⁷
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

Pomiar: `time.perf_counter()`, 1 uruchomienie rozgrzewkowe (odrzucane) + 10 powtórzeń,
`gc.collect()` przed każdym, w tabelach mediana. Pomiar obejmuje całe `fit()`, także
konwersję list na tablice w NumPy oraz start procesów i serializację batchy w `proc`.
Rozmiary zbiorów: 10³, 10⁴, 10⁵, 10⁶, 5·10⁶, 10⁷. Maszyna: 16 CPU, kontenery bez limitu CPU.

Zbiory są wczytywane pojedynczo (tuż przed pomiarem, zwalniane po nim). Wcześniejsza wersja
skryptu trzymała w pamięci wszystkie zbiory naraz, przez co `fork` w `proc` kopiował
rozdęty proces i narzut startu puli rósł z ok. 30 do ok. 450 ms także dla n = 10³; to był
artefakt pomiaru, a nie cecha algorytmu, i został usunięty.

## Wyniki

Mediana `fit()` [ms], domyślne wątki BLAS (w nawiasie przyspieszenie względem `Sequential`,
<1 = wolniej).

**n = 1 000 000**

| Konfiguracja | Sequential | NumPy | Threads | Processes |
|---|---|---|---|---|
| Py 3.10 / np 1.26.4 | 84,5 | 55,5 (1,52×) | 117,1 (0,72×) | 169,4 (0,50×) |
| Py 3.11 / np 1.26.4 | 51,2 | 55,1 (0,93×) | 91,0 (0,56×) | 175,2 (0,29×) |
| Py 3.12 / np 1.26.4 | 70,4 | 69,7 (1,01×) | 101,3 (0,69×) | 179,4 (0,39×) |
| Py 3.12 / np 2.1.3 | 69,0 | 70,9 (0,97×) | 96,6 (0,71×) | 178,4 (0,39×) |
| Py 3.13 / np 2.1.3 | 62,1 | 59,2 (1,05×) | 127,4 (0,49×) | 179,6 (0,35×) |

**n = 10 000 000**

| Konfiguracja | Sequential | NumPy | Threads | Processes |
|---|---|---|---|---|
| Py 3.10 / np 1.26.4 | 871 | 542 (1,61×) | 1226 (0,71×) | 1251 (0,70×) |
| Py 3.11 / np 1.26.4 | 535 | 596 (0,90×) | 837 (0,64×) | 1281 (0,42×) |
| Py 3.12 / np 1.26.4 | 721 | 691 (1,04×) | 1430 (0,50×) | 1324 (0,54×) |
| Py 3.12 / np 2.1.3 | 705 | 711 (0,99×) | 989 (0,71×) | 1330 (0,53×) |
| Py 3.13 / np 2.1.3 | 623 | 591 (1,05×) | 920 (0,68×) | 1359 (0,46×) |

Skalowanie (n = 10⁷, Python 3.11, domyślny BLAS), mediana [ms] dla 1/2/4/8/16 workerów:
Threads 668 / 738 / 737 / 741 / 735, Processes 2206 / 1661 / 1402 / 1234 / 1294.

Pełne tabele dla wszystkich rozmiarów są w `results/summary.md`. Współczynniki ze
wszystkich 10 uruchomień (5 konfiguracji × 2 ustawienia BLAS) i wszystkich 4 modeli
zgadzają się z dokładnością ~10⁻¹⁰ (dla n = 10⁷ współczynniki to ok. 5,0 i 2,0; różnice
wynikają z kolejności sumowania liczb zmiennoprzecinkowych).

### Wnioski

1. **Zrównoleglenie w czystym Pythonie się tu nie opłaca.** Dla n = 10⁷ względem
   `Sequential` wątki dają 0,50–0,71× (wolniej), procesy 0,42–0,70×; dla n = 10⁶ odpowiednio
   0,49–0,72× i 0,29–0,50×. Wątki są ograniczone przez GIL: pętla w `partial_sums` to
   bytecode Pythona, więc w danej chwili działa jeden wątek, a do tego dochodzą kopie
   slice'ów i narzut puli. Procesy omijają GIL, ale płacą za start puli (ok. 28 ms już dla
   n = 10³) oraz za pickle batchy przesyłanych do workerów i wyników z powrotem. Praca na
   jeden element jest zbyt tania względem kosztu jego serializacji, więc nawet przy 10⁷
   próbek procesy nie nadrabiają narzutu.
2. **Skalowanie (`data/scaling.png`, n = 10⁷).** Wątki są płaskie względem liczby workerów
   (668 ms przy 1 wątku, ok. 735–740 ms przy 2–16): GIL uniemożliwia przyspieszenie, a
   dodatkowe wątki tylko dokładają narzut. Procesy poprawiają się z 2206 ms (1 proces) do
   1234 ms (8 procesów, ok. 1,8×), a przy 16 pogarszają się (1294 ms). Daleko to od
   idealnych 8×: sekwencyjna serializacja i przesyłanie danych w procesie głównym to
   część nierównoległa (prawo Amdahla), do tego dochodzi koszt zarządzania większą liczbą
   procesów. Ten sam kształt krzywej widać we wszystkich konfiguracjach.
3. **NumPy z wejściem w postaci list nie wygrywa wyraźnie** (0,90–1,61× względem
   `Sequential` dla n = 10⁷): konwersja `list → ndarray` zjada większość zysku z
   wektoryzacji. Wyraźna przewaga (1,5–1,6×) pojawia się tylko na Pythonie 3.10, ale to
   głównie efekt wolniejszego `Sequential` na tej wersji, a nie szybszego NumPy. Dla małych
   n (10³–10⁴) NumPy jest wolniejszy od pętli z powodu narzutu `lstsq`.
4. **Wersja Pythona.** Najszybsze `Sequential` jest w 3.11 (535 ms przy n = 10⁷, 51 ms przy
   10⁶), w 3.13 ok. 620 ms, w 3.12 ok. 710 ms, a w 3.10 najwolniejsze (870 ms). Różnica
   między 3.11 a resztą (20–40%) jest największym efektem między wersjami i powtarza się
   w obu największych rozmiarach. Przypuszczalnie wynika ze zmian w interpreterze
   (adaptacyjny interpreter od 3.11); tej przyczyny nie weryfikowałem.
5. **Wersja NumPy.** Na Pythonie 3.12 NumPy 1.26.4 vs 2.1.3 różnią się o kilka procent
   (np. n = 10⁷: `Sequential` 721 vs 705 ms, `NumPy` 691 vs 711 ms), co mieści się w szumie;
   wersja Pythona ma większy wpływ niż wersja NumPy.
6. **Wątki BLAS.** Dla `NumPy` stosunek czasu (1 wątek BLAS)/(domyślnie) mieści się w
   0,94–1,08 przy n = 10⁷: macierz `(n, 2)` nie korzysta z wielowątkowego BLAS, a `seq`,
   `thread` i `proc` w ogóle go nie używają. Przy n = 10⁴ `NumPy` z jednym wątkiem BLAS
   bywa szybszy (stosunek do 0,67), co wskazuje na narzut synchronizacji wątków OpenBLAS na
   małych macierzach; dla n ≥ 10⁵ efekt jest niewidoczny.

### Ograniczenia

- Każda konfiguracja była mierzona jednym przebiegiem (10 powtórzeń), w stałej kolejności,
  bez izolowania CPU, na maszynie współdzielonej z innymi procesami. Szum jest zauważalny:
  np. `Sequential` dla Py 3.10 / n = 10⁷ ma 871 ms przy domyślnym BLAS i 720 ms przy
  jednym wątku, choć ten kod w ogóle nie używa BLAS, a `Threads` dla Py 3.12 / np 1.26.4
  1430 vs 899 ms. Różnice poniżej ok. 20–30% należy traktować jako szum; wnioski
  jakościowe (kolejność metod, kształt skalowania) są powtarzalne we wszystkich 10 uruchomieniach.
- Kontenery widzą wszystkie 16 rdzeni hosta; skala `scaling.png` sięga 16 workerów.
- Wątki w Pythonie z GIL nie przyspieszają kodu czysto pythonowego. Wersje
  free-threaded (`3.13t`) nie były testowane.
- `proc` używa kontekstu `fork`; inne metody startu (`spawn`, `forkserver`) mają wyższy
  koszt startu i nie były mierzone.
