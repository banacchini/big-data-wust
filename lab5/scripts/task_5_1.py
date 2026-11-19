"""Zadanie 5.1: 100 asynchronicznych zadań random_number."""
import time

from celery import group

from app.tasks import random_number

N = 100

start = time.perf_counter()
result = group( # łączy sygnatury w grupę która wykonuje się równolegle
            random_number.s() # tworzy sygnaturę (opis zadania) bez wywołania go
            for _ in range(N)
        ).apply_async() # wysyła 100 wiadomości do brokera naraz i wraca od razu
numbers = result.get(timeout=120) # czeka aż wszystkie 100 wyników będzie w redisie, zwraca listę
elapsed = time.perf_counter() - start

print(numbers)
print(f"\nOtrzymano {len(numbers)} liczb (min={min(numbers)}, max={max(numbers)}) w {elapsed:.2f} s")
