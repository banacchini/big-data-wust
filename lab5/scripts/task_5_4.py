"""Zadanie 5.4: 100 łańcuchów random_number -> scrape_nth_word -> write_word."""
import os
import time
from collections import Counter

from app.tasks import random_number, scrape_nth_word, write_word

N = 100
TIMEOUT = int(os.environ.get("PIPELINE_TIMEOUT", "900"))
POEM = os.environ.get("POEM_PATH", "/data/poem.txt")


def lineage(res):
    """Wynik ostatniego zadania łańcucha i jego rodzice (od końca)."""
    while res is not None:
        yield res
        res = res.parent


def chain_state(last):
    """('ok', None) | ('failed', wyjątek) | ('pending', None)."""
    for r in lineage(last):
        if r.failed(): # któryś z kroków się nie udał
            return "failed", r.result
    return ("ok", None) if last.successful() else ("pending", None)


start = time.perf_counter()
results = [
    (random_number.s() | scrape_nth_word.s() | write_word.s()).apply_async() # | buduje chain zadań
    for _ in range(N)
]

pending = set(range(N))
states = {}
while pending and time.perf_counter() - start < TIMEOUT:
    for i in list(pending):
        state, exc = chain_state(results[i])
        if state != "pending":
            states[i] = (state, exc)
            pending.discard(i)
    if pending:
        time.sleep(0.5)
elapsed = time.perf_counter() - start

ok = sum(1 for s, _ in states.values() if s == "ok")
failures = Counter(type(e).__name__ for s, e in states.values() if s == "failed")

print(f"Czas: {elapsed:.2f} s")
print(f"Zakończone pomyślnie: {ok}/{N}")
print(f"Zakończone błędem: {sum(failures.values())}  {dict(failures)}")
print(f"Niezakończone (timeout): {len(pending)}")

print("\n--- poem.txt ---")
try:
    with open(POEM, encoding="utf-8") as f:
        print(f.read())
except FileNotFoundError:
    print("(brak pliku)")
