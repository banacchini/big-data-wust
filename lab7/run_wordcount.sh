#!/usr/bin/env bash

## SETUP
set -euo pipefail
cd "$(dirname "$0")"

TOP_N="${1:-10}"
INPUT_DIR="data/wordcount_input"
INPUT_FILE="${INPUT_DIR}/war_and_peace.txt"
OUTPUT_DIR="data/wordcount_output"
RESULT_FILE="data/wordcount_result.tsv"
URLS=(
  "https://web.stanford.edu/class/archive/cs/cs110/cs110.1204/lecture-examples/map-reduce/long-novels/war-and-peace.txt"
  "https://www.gutenberg.org/cache/epub/2600/pg2600.txt"
)

## POBIERANIE DANYCH
mkdir -p "$INPUT_DIR"

if [[ ! -s "$INPUT_FILE" ]]; then
  for url in "${URLS[@]}"; do # próbujemy na różnych adresach, jak któryś zadziała to break
    echo "Pobieranie: $url"
    if curl -fL --max-time 120 -o "$INPUT_FILE" "$url"; then
      break
    fi
    rm -f "$INPUT_FILE"
  done
fi

if [[ ! -s "$INPUT_FILE" ]]; then
  echo "Błąd: nie udało się pobrać danych z żadnego adresu." >&2
  exit 1
fi

## URUCHOMIENIE KLASTRA
docker compose up -d

ready=false
for _ in $(seq 1 30); do # zapytaj flinka /overview czy zarejestrował taskmanager
  overview="$(curl -fs http://localhost:8081/overview || true)" # zapisz do zmiennej, bo jakby grep -q się przerwał to mogłoby się zakończyć błędem mimo tego że było okej
  if grep -q '"taskmanagers":[1-9]' <<< "$overview"; then 
    ready=true
    break
  fi
  sleep 2
done
if [[ "$ready" != true ]]; then
  echo "Błąd: klaster Flink nie jest gotowy." >&2
  exit 1
fi

## JOB I WYNIK

docker compose exec -T jobmanager rm -rf /data/wordcount_output # usuń poprzedni output

# Uruchom job Flinka
docker compose exec -T jobmanager flink run -py /job/word_count.py \
  --input /data/wordcount_input --output /data/wordcount_output

# zbierz wynik i posortuj malejąco po liczbie wystąpień
find "$OUTPUT_DIR" -type f -name 'wordcount-*.txt' -print0 \
  | xargs -0 -r cat \
  | LC_ALL=C sort -t$'\t' -k2,2nr -k1,1 > "$RESULT_FILE" # malejąco po wynikach, rosnąco po słowie

if [[ ! -s "$RESULT_FILE" ]]; then
  echo "Błąd: job nie zapisał wyniku." >&2
  exit 1
fi

echo "Top $TOP_N słów:"
head -n "$TOP_N" "$RESULT_FILE"
awk -F'\t' '{ s += $2 } END { print NR " unikalnych słów, " s " słów łącznie" }' "$RESULT_FILE"