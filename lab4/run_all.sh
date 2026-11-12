#!/usr/bin/env bash
# Generates datasets and runs the experiments in Docker containers for several
# Python / NumPy version pairs and BLAS thread settings.
#
# Layout of the output:
#   results/datasets/<n>.pkl                       shared datasets
#   results/py<PY>_np<NP>_blas<B>/                  time_measurements.json, *.png
#
# Overridable through environment variables, e.g.:
#   SIZES="1000 100000" REPEATS=3 OUT=/tmp/res CONFIGS="3.12 2.1.3" ./run_all.sh
set -euo pipefail

cd "$(dirname "$0")"

SIZES="${SIZES:-1000 10000 100000 1000000 5000000 10000000}"
REPEATS="${REPEATS:-10}"
OUT="${OUT:-results}"
# "default" = leave BLAS alone (all cores), "1" = single BLAS thread.
BLAS_THREADS="${BLAS_THREADS:-default 1}"
MATPLOTLIB_VERSION="${MATPLOTLIB_VERSION:-3.9.4}"
# One "<python> <numpy>" pair per line. numpy 1.26 has no wheels for 3.13;
# 3.12 appears twice to isolate the effect of the NumPy version.
CONFIGS="${CONFIGS:-3.10 1.26.4
3.11 1.26.4
3.12 1.26.4
3.12 2.1.3
3.13 2.1.3}"

mkdir -p "$OUT/datasets"
OUT="$(cd "$OUT" && pwd)"
DATASETS="$OUT/datasets"
USER_ARGS=(--user "$(id -u):$(id -g)")

tag() { echo "lab4:py$1-np$2"; }

build_image() {
    local py="$1" np="$2"
    echo "==> Building $(tag "$py" "$np")"
    docker build -q \
        --build-arg PYTHON_VERSION="$py" \
        --build-arg NUMPY_VERSION="$np" \
        --build-arg MATPLOTLIB_VERSION="$MATPLOTLIB_VERSION" \
        -t "$(tag "$py" "$np")" . >/dev/null
}

# --- 1. Build all images -----------------------------------------------------
while read -r py np; do
    [ -z "$py" ] && continue
    build_image "$py" "$np"
done <<< "$CONFIGS"

# --- 2. Generate datasets once (identical for every Python version) ----------
read -r first_py first_np <<< "$(head -n1 <<< "$CONFIGS")"
for n in $SIZES; do
    echo "==> Generating dataset with $n samples"
    docker run --rm "${USER_ARGS[@]}" \
        -v "$DATASETS:/datasets" \
        "$(tag "$first_py" "$first_np")" \
        scripts/generate_data.py --num-samples "$n" --out-dir /datasets
done

# --- 3. Run experiments ------------------------------------------------------
while read -r py np; do
    [ -z "$py" ] && continue
    for blas in $BLAS_THREADS; do
        run_dir="$OUT/py${py}_np${np}_blas${blas}"
        mkdir -p "$run_dir"
        env_args=()
        if [ "$blas" != "default" ]; then
            env_args=(-e "OPENBLAS_NUM_THREADS=$blas" -e "OMP_NUM_THREADS=$blas")
        fi
        echo "==> Experiments: Python $py, NumPy $np, BLAS threads: $blas"
        # Progress lines ("[comparison] ...") are filtered out of the console;
        # grep's exit code is ignored, but a failing docker run still aborts.
        docker run --rm "${USER_ARGS[@]}" "${env_args[@]}" \
            -v "$DATASETS:/datasets:ro" \
            -v "$run_dir:/out" \
            "$(tag "$py" "$np")" \
            scripts/run_experiments.py \
            --datasets-dir /datasets --out-dir /out --repeats "$REPEATS" \
            | { grep -v '^\[' || true; }
    done
done <<< "$CONFIGS"

# --- 4. Compare configurations (tables + plot), inside a container ----------
echo "==> Comparing runs"
docker run --rm "${USER_ARGS[@]}" \
    -v "$OUT:/results" \
    "$(tag "$first_py" "$first_np")" \
    scripts/compare_runs.py --results-dir /results

echo "Done. Results in $OUT (see summary.md, versions_comparison.png)"
