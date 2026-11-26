# 1. env
cd ~/projects/wust/sem2/big-data/lab4
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[test]"


# 2. test
python -m pytest -s tests/

# 3. generowanie danych
python scripts/generate_data.py --num-samples 1000   --out-dir datasets/
python scripts/generate_data.py --num-samples 100000 --out-dir datasets/

# 4. lokalnie
PYTHONPATH=. python scripts/run_experiments.py \
    --datasets-dir datasets/ \
    --out-dir data/ \
    --repeats 5

# 5. full experyment

./run_all.sh
SIZES="1000 100000" REPEATS=3 CONFIGS="3.12 1.26.4" BLAS_THREADS="default" OUT=/tmp/lab4_demo ./run_all.sh
