# Co będzie oceniane

| Obszar | Na co zwracamy uwagę |
| --- | --- |
| Pipeline i poprawność | Uzasadnione partycjonowanie, wyniki częściowe, poprawna agregacja, powtarzalna kontrola na znanej próbce i obsługa błędnych rekordów. |
| Kubernetes i trwałość | Dobór obiektów do pracy wsadowej i obsługi HTTP, sondy, konfiguracja, wersje obrazów, zasoby kontenerów oraz dostępność danych po wymianie poda. |
| Helm i odtwarzalność | Własny chart, dwa profile uruchomienia, instrukcja zweryfikowana w świeżym namespace oraz udokumentowane wdrożenie aktualizacji i rollback. |
| Pomiary skalowania | Porównywalne warunki dla obu poziomów równoległości, powtórzenia, zgodność wyników i interpretacja przepustowości oraz ograniczeń. |
| Odporność na awarie | Obserwacje ze stanu Job, podów, zdarzeń i logów oraz dowód, że ponowienie dało poprawny wynik bez podwójnego zliczania. |
| Raport i kod | Kompletność raportu, czytelność schematu i kodu oraz możliwość powiązania wniosków z pomiarami, logami lub krokami, które można odtworzyć. |

## Dodatkowe elementy

Jeśli rozszerzysz projekt, opisz w raporcie działanie wybranych elementów.

- **Inferencja** — wersja modelu, przygotowanie danych wejściowych, kontrola predykcji na próbce oraz wykorzystanie predykcji w odpowiedzi na pytanie analityczne.
- **Dashboard** — źródła metryk, dobór wykresów i interpretacja przebiegu konkretnego testu.
- **HPA** — źródło metryki, uzasadnienie progu i zakresu replik oraz obserwacje wzrostu i spadku liczby replik w odpowiedzi na zmianę obciążenia.
