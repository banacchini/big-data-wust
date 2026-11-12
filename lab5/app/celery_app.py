import os

from celery import Celery

app = Celery(
    "lab5",
    broker=os.environ.get("CELERY_BROKER_URL", "amqp://guest:guest@localhost:5672//"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/0"),
    include=["app.tasks"],
)

app.conf.update(
    broker_connection_retry_on_startup=True,
    task_routes={
        "app.tasks.random_number": {"queue": "random"},
        "app.tasks.scrape_nth_word": {"queue": "scrape"},
        "app.tasks.write_word": {"queue": "write"},
    },
    # Sprawiedliwy podział pracy między instancje scrapera: worker nie
    # pobiera zadań "na zapas", a zadanie jest potwierdzane po wykonaniu.
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    task_default_queue="random",
    result_expires=3600,
)
