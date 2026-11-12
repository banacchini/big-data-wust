FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/srv
WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Nieuprzywilejowany użytkownik; /data należy do niego, więc nazwany wolumen
# zamontowany w /data odziedziczy poprawne uprawnienia.
RUN useradd --create-home --uid 1000 celery \
    && mkdir /data && chown celery:celery /data

COPY app ./app
COPY scripts ./scripts
COPY tests ./tests

USER celery
