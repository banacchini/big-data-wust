"""Zadanie 5.1: 100 asynchronicznych zadań random_number."""
import time

from celery import group

from app.tasks import random_number

N = 100

start = time.perf_counter()
result = group(random_number.s() for _ in range(N)).apply_async()
numbers = result.get(timeout=120)
elapsed = time.perf_counter() - start

print(numbers)
print(f"\nOtrzymano {len(numbers)} liczb (min={min(numbers)}, max={max(numbers)}) w {elapsed:.2f} s")
