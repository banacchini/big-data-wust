# Laboratorium 7

## Wykorzystanie Flink

### Linki

* [Flink Docs](https://nightlies.apache.org/flink/flink-docs-stable/)
* [PyFLink](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/python/overview/)

## Zadanie 7.0 

Przetestuj Flinka lokalnie:

* Zainstaluj wersję JDK obsługiwaną przez wybraną wersję Flinka (sprawdź dokumentację zgodności, nie zakładaj automatycznie JDK 21)
* Utwórz środowisko wirtualne (`python -m venv .venv`), aktywuj je (`source .venv/bin/activate`) i zainstaluj zależności `pip install apache-flink (dobierz kompatybilne wersje Pythona, Javy i PyFlinka)`
* Uruchom przykładową aplikację Flinkową  `python sample.py`

```bash
source .venv/bin/activate
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
"$JAVA_HOME/bin/java" -version
python --version
uv pip show apache-flink
python sample.py
```

## Zadanie 7.1

Przygotuj środowisko do uruchomienia aplikacji Flink z zastosowaniem Dockera/Docker-Compose'a (zobacz: `https://nightlies.apache.org/flink/flink-docs-stable/docs/deployment/resource-providers/standalone/docker/`). Pamiętaj o zweryfikowaniu pobranej dystrybucji Flinka.

- `Dockerfile` i `docker-compose.yml`

```bash
docker build -t pyflink-lab:2.3.0 .
docker compose up -d
docker compose ps
docker compose exec jobmanager python --version
docker image inspect flink:2.3.0-java17 --format '{{index .RepoDigests 0}}'
```

## Zadanie 7.2

Stwórz przykładową aplikację Flink, która wygeneruje 10 000 000 losowych liczb double oraz zapisze je do pliku

- `generate_doubles.py`

```bash
docker compose exec jobmanager flink run -py /job/generate_doubles.py --output /data/doubles
find data/doubles -type f -name 'doubles-*.txt' | wc -l
find data/doubles -type f -name 'doubles-*.txt' | xargs cat | wc -l
du -sh data/doubles
head -n 3 "$(find data/doubles -type f -name 'doubles-*.txt' | head -1)"
```

## Zadanie 7.3

Stwórz aplikację Flink, która wygeneruje 1 000 000 losowych stringów o losowej długości z zadanego (konfigurowalnego przedziału), następnie zapisz je na dysku. Stwórz kolejną aplikację która wczyta zapisane dane oraz policzy liczbe znaków.
- `generate_strings.py`, `count_chars.py`

```bash
docker compose exec jobmanager flink run -py /job/generate_strings.py --output /data/strings
find data/strings -type f -name 'strings-*.txt' | xargs cat | wc -l
find data/strings -type f -name 'strings-*.txt' | xargs awk '{ n=length($0); if (n<5 || n>50) bad++ } END { print "poza zakresem:", bad+0 }'
find data/strings -type f -name 'strings-*.txt' | xargs cat | tr -d '\n' | wc -c

docker compose exec jobmanager flink run -py /job/count_chars.py --input /data/strings --output /data/char_count
find data/char_count -type f -name 'char_count-*.txt' | xargs cat
head -n 3 "$(find data/strings -type f -name 'strings-*.txt' | head -1)"
```

## Zadanie 7.4

Zapoznaj się ze Web-UI Flinka, dodaj odpowiednie mapowanie portów do docker-compose.yml tak by uzyskać do niego dostęp. 
- http://localhost:8081

## Zadanie 7.5

Stwórz kolejną aplikację która policzy liczbę słów w zadanym dodatkowym źródle danych. Znajdź dowolne źródło oraz przygotuj skrypt bash który je pobierze oraz umożliwi przetwarzanie za pomocą przygotowanej aplikacji.
- `word_count.py`, `run_wordcount.sh`

```bash
chmod +x run_wordcount_plus.sh
./run_wordcount_plus.sh                    # Wojna i pokój, top 10
./run_wordcount_plus.sh conda 30           # CONDA, top 30   
./run_wordcount_plus.sh sentiment140 30
```