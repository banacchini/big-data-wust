# Mini-projekt | Przetwarzanie danych masowych na Kubernetes

Zbuduj pipeline, który dzieli zbiór danych, przetwarza partycje niezależnie, scala wyniki i udostępnia odpowiedź na pytanie analityczne. Wdróż całość przez Helm. Zmierz wpływ równoległości i sprawdź, jak pipeline wznawia pracę po utracie poda.

## Wybór tematu

Wybierz pytanie, dane, język i biblioteki. Możesz użyć danych publicznych lub generatora z ustalonym ziarnem. Podaj źródło i licencję, jeśli dotyczy. Wynik może mieć postać CSV lub JSON dostępnego przez HTTP. Spark i broker wiadomości są opcjonalne.

| Temat | Pytanie | Możliwy podział |
| --- | --- | --- |
| Transport miejski | W których strefach przejazdy trwają najdłużej w godzinach szczytu? | Dzień przejazdu |
| Pogoda | Jak zmienia się liczba dni z ekstremalną temperaturą? | Stacja i miesiąc |
| Logi usług | Które ścieżki HTTP mają najwyższy odsetek błędów? | Okno czasowe |
| Sentiment recenzji | Jaki odsetek recenzji model klasyfikuje jako pozytywne w każdej kategorii? | Plik lub zakres identyfikatorów recenzji |
| Własny temat | Zdefiniuj pytanie i mierzalny wynik | Wybierz klucz i uzasadnij podział |

W projekcie możesz wykorzystać prosty model w trybie inferencji. Przykładowo, wczytaj gotowy klasyfikator tekstu oparty na TF-IDF i regresji logistycznej, oblicz predykcje dla rekordów w każdej partycji i zagreguj liczebności klas. Opisz wersję modelu, przygotowanie wejścia i sposób sprawdzenia wyniku na małej próbce. Trening modelu jest opcjonalny.

## Wymagania

1. **Rozgrzewka.** Wykonaj [instrukcję startera](starter/README.md) w K3d lub w innym klastrze o udokumentowanej konfiguracji. Wyjaśnij na własnym przykładzie, jak selektor Service wybiera pody, jak Deployment zarządza replikami i jak Helm przekazuje wartości do manifestów.
2. **Pipeline.** Przygotuj małą próbkę z oczekiwanym wynikiem i powtarzalną kontrolą poprawności. Większy zbiór podziel na co najmniej cztery partycje. Zapisuj wyniki częściowe i scalaj je w osobnym etapie. Zautomatyzuj kolejność etapów. Opisz schemat, wybór klucza partycji i obsługę błędnych rekordów.
3. **Wdrożenie.** Przygotuj własny chart Helm. Przetwarzanie uruchamiaj jako Kubernetes Job z regulowaną równoległością, np. Indexed Job, w którym indeks wybiera partycję. Operator jest dopuszczalny, jeśli pokazujesz równoważne wykonanie wsadowe i regulację liczby wykonawców. Udostępnij wynik przez Deployment i Service. Skonfiguruj readiness i liveness dla usługi HTTP, requests i limits CPU oraz pamięci dla własnych kontenerów i ustawienia aplikacji przez ConfigMap. Jeśli potrzebujesz poświadczeń, użyj Secret dostarczanego spoza repozytorium. Określ konkretne wersje obrazów i opisz ich budowę oraz dostarczenie do klastra.
4. **Trwałość danych.** Użyj magazynu, z którego mogą korzystać odpowiednie pody, np. magazynu obiektowego lub PVC. Pokaż, że wynik przetrwa wymianę poda usługi HTTP. Sprawdź rozmieszczenie podów poleceniem kubectl get pods -o wide i uzasadnij, czy magazyn działa przy pracy na wielu węzłach. Zaprojektuj ponawianie partycji tak, by jej ponowny zapis nie powodował podwójnego zliczania.
5. **Skalowanie.** Wykonaj co najmniej trzy uruchomienia z równoległością 1 i trzy z równoległością 3. Zachowaj ten sam zbiór, liczbę partycji i zasoby pojedynczego wykonawcy. Podaj rozmiar i liczbę rekordów, zasoby klastra, rzeczywistą współbieżność oraz granice pomiaru, np. od utworzenia Job do ukończenia Job. Podaj czasy uruchomień, medianę, rekordy na sekundę i przyspieszenie (mediana dla 1 podzielona przez medianę dla 3). Sprawdź zgodność wyników. Dobierz obciążenie, przy którym widać pracę wykonawców, i wyjaśnij ograniczenia, np. nierówne partycje, I/O albo oczekiwanie na start poda. Przyspieszenie może być mniejsze niż 1.
6. **Awaria i aktualizacja.** Usuń jeden aktywny pod wykonawcy w klastrze testowym. Pokaż, jak kontroler ponawia pracę, i porównaj wynik z wykonaniem bez awarii. Zapisz istotne logi, zdarzenia i stan Job oraz podów. Zmień obraz usługi HTTP przez helm upgrade, pokaż stan rolloutu i wróć do poprzedniej wersji przez helm rollback. Zweryfikuj zachowanie usługi po każdej zmianie. Zaprojektuj uruchamianie obliczeń tak, aby aktualizacja usługi nie inicjowała kolejnego przebiegu pipeline’u.
7. **Odtwarzalność.** Sprawdź helm lint i helm template. Zweryfikuj instrukcję od nowego namespace’u. Podaj polecenia budowy obrazów, przygotowania danych i magazynu, wdrożenia, uruchomienia oraz odczytu wyniku i sprzątania. Dodaj profil małej próbki i profil pomiarowy, np. dwa pliki wartości z poleceniami uruchomienia.

## Zalecane rozszerzenia

- **Dashboard operacyjny.** Zachęcamy do zbierania metryk w Prometheusie i pokazania ich w Grafanie. Wybierz wykresy, które pomagają wyjaśnić konkretny eksperyment, np. użycie CPU i liczbę gotowych replik podczas obciążenia albo przepustowość i opóźnienie p95 usługi HTTP. W raporcie wskaż przedział czasu testu i zinterpretuj zmiany. Do repozytorium dołącz konfigurację zbierania metryk oraz eksport dashboardu lub konfigurację jego automatycznego wczytania.
- **Autoskalowanie usługi HTTP.** Zachęcamy do dodania opcjonalnego `HorizontalPodAutoscaler` (`autoscaling/v2`) dla Deploymentu, np. serwisu wyników lub endpointu inferencji. Zacznij od zakresu 1–3 replik i celu opartego na wykorzystaniu CPU względem `requests.cpu`. Sprawdź dostępność metryk zasobów przez `kubectl top pods`. Zapewnij Metrics Server, jeśli klaster go jeszcze nie udostępnia. Wygeneruj obciążenie przez Service, obserwuj `kubectl get hpa -w` i porównaj metrykę oraz liczbę replik przed wzrostem ruchu, w jego trakcie i po zakończeniu. Uwzględnij czas stabilizacji przy zmniejszaniu liczby replik. Przeprowadź tę demonstrację osobno od pomiaru równoległości Job. [Dokumentacja HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/)

## Wskazówki do implementacji

- Dla Indexed Job ustaw liczbę ukończeń na liczbę partycji, a równoległość na 1 lub 3. Użyj indeksu ukończenia do wybrania partycji. Wynik zapisuj pod kluczem identyfikującym przebieg i partycję. Agregację rozpocznij po ukończeniu wszystkich partycji.
- Przy liczeniu średniej zapisz dla każdej partycji sumę i liczność. Po zsumowaniu obu wielkości oblicz średnią globalną. Test na próbce z partycjami różnej wielkości pomaga wykryć błędne uśrednianie średnich.
- Ukończony Job zachowuje swój stan, a część jego specyfikacji jest niezmienna. Możesz zarządzać usługą HTTP w stałym wydaniu Helm, a dla każdego przebiegu tworzyć nowe nazwane zadanie z szablonu. W pomiarach używaj świeżych identyfikatorów, żeby wyniki częściowe z wcześniejszego przebiegu nie wpływały na pomiar.
- Podczas awarii obserwuj pody przez `kubectl get pods -l job-name=<nazwa-job> -w`. Zbierz logi aktywnego poda przed usunięciem oraz logi nowego poda po wznowieniu pracy. Sprawdź stan kontrolera przez `kubectl describe job <nazwa-job>`.

## Oddanie

Na koniec oddaj **raport i kod**. Umieść oba w repozytorium projektu.

**Raport** ma zawierać co najmniej pięć części.

1. **Wstęp** — cel, pytanie analityczne, źródło oraz charakterystyka danych.
2. **Projekt systemu** — schemat przepływu danych z partycjami, magazynem i obiektami Kubernetes oraz uzasadnienie decyzji projektowych.
3. **Implementacja** — opis komponentów, przetwarzania, konfiguracji i wdrożenia. Jeśli używasz modelu, opisz także wykonanie inferencji.
4. **Opis elementów z [OCENA.md](OCENA.md)** — omów każdy obowiązkowy obszar, wskaż dowody działania i omów wykonane rozszerzenia. Zamieść tabelę pomiarów z interpretacją, porównanie wyników oraz obserwacje z awarii, aktualizacji i rollbacku.
5. **Podsumowanie** — odpowiedz na pytanie analityczne, zbierz najważniejsze wnioski z eksperymentów i wskaż ograniczenia rozwiązania.

**Kod** obejmuje kod źródłowy, Dockerfile’e własnych komponentów, chart Helm, skrypty uruchomieniowe i instrukcję odtworzenia projektu. Dołącz próbkę z oczekiwanym wynikiem i generator lub skrypt pobierający dane pomiarowe.

Na prezentacji uruchom małą próbkę, pokaż wynik i wyjaśnij działanie wdrożenia na podstawie manifestów oraz obserwacji z klastra.

Zobacz [kryteria oceny](OCENA.md).
