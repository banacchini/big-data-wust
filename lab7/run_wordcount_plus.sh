#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

DATASET="${1:-war_and_peace}"
TOP_N="${2:-10}"

RAW_DIR="data/${DATASET}_raw"
INPUT_DIR="data/${DATASET}_input"
OUTPUT_DIR="data/${DATASET}_output"
RESULT_FILE="data/${DATASET}_result.tsv"

# pobierz dane
download() {
  local dest="$1"
  shift
  if [[ -s "$dest" ]]; then
    echo "już pobrane: $dest"
    return 0
  fi
  mkdir -p "$(dirname "$dest")"
  local url
  for url in "$@"; do
    echo "pobieram: $url"
    if curl -fL --max-time 300 -o "$dest" "$url" && [[ -s "$dest" ]]; then
      return 0
    fi
    echo "nie udało się: $url" >&2
  done
  rm -f "$dest"
  echo "żadne źródło nie zadziałało dla $dest" >&2
  return 1
}

# parsowanie danych per zbiór
prepare_war_and_peace() {
  download "$RAW_DIR/war_and_peace.txt" \
    "https://web.stanford.edu/class/archive/cs/cs110/cs110.1204/lecture-examples/map-reduce/long-novels/war-and-peace.txt" \
    "https://www.gutenberg.org/cache/epub/2600/pg2600.txt"
  cp "$RAW_DIR/war_and_peace.txt" "$INPUT_DIR/war_and_peace.txt"
}

prepare_conda() {
  local part
  for part in train valid test; do
    download "$RAW_DIR/CONDA_${part}.csv" \
      "https://raw.githubusercontent.com/usydnlp/CONDA/main/data/CONDA_${part}.csv"
  done
  uv run --no-project python prep_conda.py \
    --csv "$RAW_DIR"/CONDA_*.csv --output "$INPUT_DIR/chat.txt"
}

prepare_sentiment140() {
  download "$RAW_DIR/trainingandtestdata.zip" \
    "https://cs.stanford.edu/people/alecmgo/trainingandtestdata.zip"
  uv run --no-project python prep_sentiment140.py \
    --zip "$RAW_DIR/trainingandtestdata.zip" --output "$INPUT_DIR/tweets.txt"
}


# walidacja argumentów i przygotowanie danych
case "$DATASET" in
  war_and_peace | conda | sentiment140) ;;
  *)
    echo "użycie: $0 [war_and_peace|conda|sentiment140] [TOP_N]" >&2
    exit 1
    ;;
esac

echo "== zbiór: $DATASET"

mkdir -p "$INPUT_DIR"
rm -f "$INPUT_DIR"/*
"prepare_${DATASET}"

if [[ -z "$(find "$INPUT_DIR" -type f -size +0 -print -quit)" ]]; then
  echo "katalog wejściowy jest pusty: $INPUT_DIR" >&2
  exit 1
fi

# uruchomienie klastra
docker compose up -d
docker compose restart taskmanager


echo "czekam na taskmanagera..."
for _ in $(seq 1 30); do
  if curl -fs http://localhost:8081/overview | grep -q '"taskmanagers":[1-9]'; then
    break
  fi
  sleep 2
done

docker compose exec -T jobmanager rm -rf "/data/${DATASET}_output"
docker compose exec -T jobmanager flink run -py /job/word_count.py \
  --input "/data/${DATASET}_input" \
  --output "/data/${DATASET}_output"

# zebranie wyniku
  find "$OUTPUT_DIR" -type f -print0 | xargs -0 -r cat \
  | LC_ALL=C sort -t$'\t' -k2,2nr -k1,1 > "$RESULT_FILE"

if [[ ! -s "$RESULT_FILE" ]]; then
  echo "wynik jest pusty: $RESULT_FILE" >&2
  exit 1
fi

echo "== top $TOP_N ($DATASET)"
head -n "$TOP_N" "$RESULT_FILE"
awk -F'\t' '{u++; t+=$2} END {print "unikalnych:", u, " wszystkich:", t}' "$RESULT_FILE"
echo "czas całkowity: ${SECONDS}s"