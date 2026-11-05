"""Script for time measurement experiments on linear regression models."""
import argparse
import gc
import inspect
import json
import os
import pickle
import platform
import statistics
import time
from pathlib import Path
from typing import Any
from typing import Dict
from typing import List
from typing import Tuple
from typing import Type

import numpy as np

import lr

Dataset = Tuple[List[float], List[float]]

BLAS_ENV_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def get_args() -> argparse.Namespace:
    """Parses script arguments."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--datasets-dir",
        required=True,
        help="Name of directory with generated datasets",
        type=str,
    )
    parser.add_argument(
        "--out-dir",
        default="data",
        help="Directory for results (default: data)",
        type=str,
    )
    parser.add_argument(
        "--repeats",
        default=5,
        help="Number of timed repetitions per measurement (default: 5)",
        type=int,
    )

    return parser.parse_args()


def load_datasets(datasets_dir: str) -> List[Dataset]:
    """Loads all *.pkl datasets, sorted by number of samples."""
    paths = sorted(Path(datasets_dir).glob("*.pkl"), key=lambda p: int(p.stem))
    if not paths:
        raise SystemExit(f"No *.pkl datasets found in {datasets_dir}")
    datasets = []
    for path in paths:
        with open(path, "rb") as f:
            datasets.append(pickle.load(f))
    return datasets


def time_fit(
    make_model, X: List[float], y: List[float], repeats: int
) -> Dict[str, Any]:
    """Times model.fit(X, y): 1 discarded warm-up run + `repeats` timed runs."""
    make_model().fit(X, y)  # warm-up (imports, caches, BLAS init)
    times = []
    for _ in range(repeats):
        model = make_model()
        gc.collect()
        start = time.perf_counter()
        model.fit(X, y)
        times.append(time.perf_counter() - start)
    return {
        "times": times,
        "mean": statistics.fmean(times),
        "median": statistics.median(times),
        "std": statistics.stdev(times) if len(times) > 1 else 0.0,
        "min": min(times),
        "coef": list(model._coef),
    }


def worker_counts(max_workers: int) -> List[int]:
    """1, 2, 4, ... up to max_workers (inclusive of max_workers)."""
    counts, k = [], 1
    while k < max_workers:
        counts.append(k)
        k *= 2
    counts.append(max_workers)
    return counts


def get_metadata(repeats: int) -> Dict[str, Any]:
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "cpu_count": os.cpu_count(),
        "repeats": repeats,
        "blas_env": {k: os.environ.get(k) for k in BLAS_ENV_VARS},
    }


def run_experiments(
    models: List[Type[lr.base.LinearRegression]],
    datasets: List[Dataset],
    repeats: int = 5,
) -> Dict[str, Any]:
    """Runs comparison (all models x all datasets) and worker-scaling runs."""
    results: Dict[str, Any] = {
        "metadata": get_metadata(repeats),
        "comparison": [],
        "scaling": [],
    }

    for X, y in datasets:
        for model_cls in models:
            print(f"[comparison] n={len(X)} {model_cls.__name__}", flush=True)
            res = time_fit(model_cls, X, y, repeats)
            results["comparison"].append(
                {"model": model_cls.__name__, "n_samples": len(X), **res}
            )

    # Scaling: models with `n_workers` parameter on the largest dataset.
    X, y = datasets[-1]
    scalable = [
        m
        for m in models
        if "n_workers" in inspect.signature(m.__init__).parameters
    ]
    for model_cls in scalable:
        for k in worker_counts(os.cpu_count() or 1):
            print(
                f"[scaling] n={len(X)} {model_cls.__name__} n_workers={k}",
                flush=True,
            )
            res = time_fit(lambda: model_cls(n_workers=k), X, y, repeats)
            results["scaling"].append(
                {
                    "model": model_cls.__name__,
                    "n_samples": len(X),
                    "n_workers": k,
                    **res,
                }
            )

    return results


def main() -> None:
    """Runs script."""
    args = get_args()

    models = [
        lr.LinearRegressionNumpy,
        lr.LinearRegressionProcess,
        lr.LinearRegressionSequential,
        lr.LinearRegressionThreads,
    ]

    datasets = load_datasets(args.datasets_dir)

    results = run_experiments(models, datasets, repeats=args.repeats)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "time_measurements.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved results to {out_path}")


if __name__ == "__main__":
    main()
