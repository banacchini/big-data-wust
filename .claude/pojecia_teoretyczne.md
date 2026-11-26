# Laboratorium 4: najważniejsze pojęcia teoretyczne

Written for: studenta przygotowującego się do oddania laboratorium i obrony (zakres: zadania 4.1–4.4 z `zadania.md`).

---

## 1. Zrównoleglanie: wątki vs procesy

- **Wątek** dzieli przestrzeń adresową z procesem macierzystym. Tworzy się szybko, a współdzielone dane są od razu dostępne, ale wymaga synchronizacji (locki, wyścigi).
- **Proces** ma własną, odizolowaną przestrzeń pamięci. Tworzenie jest droższe (interakcja z jądrem, kopia lub `fork` przestrzeni pamięci), a dane trzeba przesłać do workera i wynik odesłać z powrotem, zwykle przez serializację (*pickle*).
- Wniosek z laboratorium: zysk z równoleglenia musi przewyższać koszt tworzenia puli, serializacji i komunikacji. Przy zbyt lekkiej pracy na element narzut dominuje.

## 2. Global Interpreter Lock (GIL)

- W klasycznym CPython w danej chwili tylko jeden wątek wykonuje bytecode Pythona. Wątki są przeplatane, ale nie działają równolegle na wielu rdzeniach przy pracy obliczeniowej.
- GIL jest zwalniany podczas operacji blokujących (I/O, sen) oraz w wielu funkcjach rozszerzeń C (np. w NumPy/LAPACK), więc wątki mogą się wtedy realnie wykonywać równolegle.
- Pętla w `partial_sums` (`lr/sums.py`) to czysty Python, więc wątki się tu nie przyspieszają. Wyniki z `results/summary.md` to potwierdzają: `Threads` jest płaski względem liczby workerów.
- Wersje *free-threaded* (np. `3.13t`) usuwają GIL, ale w tym laboratorium nie były testowane.

## 3. Procesy: start, fork i serializacja

- `ProcessPoolExecutor` tworzy pulę procesów, przesyła do nich argumenty przez pickle i odbiera wyniki. Wszystko to jest wliczane do czasu pomiaru.
- Metody startu: `fork` (kopiuje rodzica, tanio, ale z ryzykiem problemów z wątkami), `spawn` (uruchamia świeży interpreter, wolniej), `forkserver` (pośrednia). Domyślna metoda zmienia się między wersjami Pythona (w kodzie wspomniano zmianę na `forkserver` w 3.14), dlatego projekt wymusza `fork`.
- Część szeregowa (wycinanie batchy, pickle, zbieranie wyników w procesie głównym) ogranicza przyspieszenie (patrz pkt 4).

## 4. Miary wydajności równoleglenia

- **Przyspieszenie (speedup):** `S(N) = T₁ / T_N`, gdzie `T₁` to czas wersji referencyjnej, a `T_N` czas przy N workerach. Wartość `< 1` oznacza, że wersja równoległa jest wolniejsza.
- **Efektywność:** `E(N) = S(N) / N`. Idealnie 1.
- **Prawo Amdahla:** jeśli część `p` programu da się zrównoleglić, a `(1 − p)` pozostaje szeregowa, to `S(N) ≤ 1 / ((1 − p) + p/N)`. Nawet przy nieskończonej liczbie workerów przyspieszenie jest ograniczone przez `1/(1 − p)`.
- **Skalowanie:** wykres czasu względem liczby workerów (`data/scaling.png`). Płaska krzywa oznacza brak zysku (GIL przy wątkach), a malejąca do pewnego punktu oznacza zysk do momentu, aż narzut zacznie dominować.

## 5. Regresja liniowa prostej

- Model: `y = b₀ + b₁·x`. Estymacja metodą najmniejszych kwadratów (MNK) minimalizuje sumę kwadratów reszt `Σ(yᵢ − b₀ − b₁·xᵢ)²`.
- Rozwiązanie zamknięte z **pięciu sum**: `n`, `Σx`, `Σy`, `Σxy`, `Σx²`:
  - `b₁ = (n·Σxy − Σx·Σy) / (n·Σx² − (Σx)²)`
  - `b₀ = (Σy − b₁·Σx) / n`
- Kluczowa własność: sumy są **addytywne** po podziale danych na batche. Każdy batch liczy sumy częściowe, a agregacja to proste dodawanie. To jest wzorzec *map-reduce* i podstawa wersji `thread` i `proc`.
- Warunki poprawności: co najmniej 2 próbki i niezerowa wariancja `x` (mianownik `n·Σx² − (Σx)²` ≠ 0).

## 6. Stabilność numeryczna

- Wzór oparty na sumach może tracić precyzję przez **katastrofalne skracanie** (*catastrophic cancellation*): gdy `n·Σx²` i `(Σx)²` są bardzo bliskie, ich różnica traci cyfry znaczące. Dotyczy to dużych wartości `x` lub dużych `n`.
- Alternatywa to rozwiązanie zadania najmniejszych kwadratów przez rozkład (QR lub SVD) w LAPACK, czyli `np.linalg.lstsq`. Jest stabilniejsze, ale droższe.
- W laboratorium współczynniki wszystkich modeli zgadzają się do ok. 10⁻¹⁰, a różnice wynikają z kolejności sumowania liczb zmiennoprzecinkowych (nieprzemienność dodawania w float).

## 7. NumPy, BLAS i LAPACK

- Macierz projektowa `A = [1, x]` (kolumna jedynek i kolumna `x`), rozwiązanie `lstsq(A, y)`.
- **BLAS** (np. OpenBLAS) i **LAPACK** to biblioteki numeryczne w C/Fortranie, na których stoi NumPy. Mogą używać wielu wątków wewnętrznie.
- Zmienna `OPENBLAS_NUM_THREADS=1` ogranicza liczbę wątków BLAS. W laboratorium wpływ jest mały dla macierzy `(n, 2)`. Dla małych `n` może nawet pomagać, bo synchronizacja wątków kosztuje więcej niż obliczenia.
- Narzut wywołania `lstsq` sprawia, że NumPy jest wolniejszy od pętli dla małych `n`.

## 8. Poprawna metodologia pomiaru czasu

- Używamy `time.perf_counter()` (zegar o wysokiej rozdzielczości, monotoniczny), a nie `time.time()`.
- **Rozgrzewka** (*warm-up*): pierwsze uruchomienie jest odrzucane, bo zawiera koszty jednorazowe (import, cache, inicjalizacja BLAS).
- **Powtórzenia** i **mediana** zamiast średniej: mediana jest odporna na pojedyncze wartości odstające spowodowane szumem systemu.
- `gc.collect()` przed pomiarem, żeby odroczone wywołania garbage collectora nie wpływały na wynik.
- Szum: maszyna współdzielona, brak izolacji CPU. Różnice poniżej ok. 20–30% należy traktować jako szum. Wnioski jakościowe trzeba oceniać na tle powtórzeń, a nie pojedynczych liczb.
- Pomiar obejmuje całe `fit()`, także konwersję `list → ndarray` i koszty puli. To ważne przy interpretacji wyników.

## 9. Wpływ wersji Pythona i bibliotek

- Różne wersje CPython mają różną wydajność interpretera. W laboratorium `Sequential` był najszybszy w 3.11. Przyczyny (np. adaptacyjny interpreter) są hipotezą i nie zostały zweryfikowane.
- Wersje NumPy są powiązane z wersjami Pythona (wheels). NumPy 1.26 nie ma wheeli dla 3.13, stąd para 3.13 + NumPy 2.1.3.
- Aby oddzielić wpływy, porównujemy w kontrolowany sposób: ta sama wersja Pythona z różnymi NumPy (3.12 + 1.26.4 vs 3.12 + 2.1.3) i ta sama wersja NumPy z różnym BLAS.
- **Powtarzalność:** kontenery Docker (`run_all.sh`) pozwalają uruchomić każdą konfigurację w tym samym środowisku i dla każdej wersji Pythona.

## 10. Generowanie danych i reprodukowalność

- Dane syntetyczne `y = a·x + b` z szumem, zapisane jako `<num-samples>.pkl`. Dane generowane raz i współdzielone między konfiguracjami, żeby porównania były uczciwe.
- Zbiory wczytywane pojedynczo tuż przed pomiarem. Wcześniejsze trzymanie wszystkich zbiorów w pamięci zawyżało koszt `fork` w `proc` (artefakt pomiaru, nie cecha algorytmu).

---

## Ściąga do obrony (najczęstsze pytania)

- **Dlaczego wątki nie przyspieszają czystego Pythona?** GIL: jeden wątek wykonuje bytecode naraz.
- **Dlaczego procesy też są wolne?** Koszt startu puli, pickle batchy i wyników; praca na element jest za lekka.
- **Kiedy wątki by pomogły?** Gdy praca zwalnia GIL (I/O, funkcje C/NumPy zwalniające GIL).
- **Co to prawo Amdahla?** Część szeregowa ogranicza maksymalne przyspieszenie, niezależnie od liczby workerów.
- **Dlaczego sumy częściowe?** Są addytywne, więc łatwo je policzyć równolegle i zagregować.
- **Dlaczego mediana i rozgrzewka?** Eliminują jednorazowe koszty i wartości odstające.
