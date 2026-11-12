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

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import lr  # noqa: E402

Dataset = Tuple[List[float], List[float]]

# One fixed color + marker per model (identity, not rank). Palette slots 1-4
# of the validated reference palette; markers give a non-color cue because
# aqua/yellow are below 3:1 contrast on the light surface.
STYLE = {
    "LinearRegressionSequential": ("Sequential", "#2a78d6", "o"),
    "LinearRegressionNumpy": ("NumPy", "#eb6834", "s"),
    "LinearRegressionThreads": ("Threads", "#1baf7a", "^"),
    "LinearRegressionProcess": ("Processes", "#eda100", "D"),
}
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
GRID = "#e4e3df"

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


def find_datasets(datasets_dir: str) -> List[Path]:
    """Returns paths of *.pkl datasets, sorted by number of samples."""
    paths = sorted(Path(datasets_dir).glob("*.pkl"), key=lambda p: int(p.stem))
    if not paths:
        raise SystemExit(f"No *.pkl datasets found in {datasets_dir}")
    return paths


def load_dataset(path: Path) -> Dataset:
    """Loads a single dataset. Datasets are loaded one at a time so that the
    parent process stays small (fork cost grows with its memory footprint)."""
    with open(path, "rb") as f:
        return pickle.load(f)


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
    dataset_paths: List[Path],
    repeats: int = 5,
) -> Dict[str, Any]:
    """Runs comparison (all models x all datasets) and worker-scaling runs."""
    results: Dict[str, Any] = {
        "metadata": get_metadata(repeats),
        "comparison": [],
        "scaling": [],
    }

    for path in dataset_paths:
        X, y = load_dataset(path)
        for model_cls in models:
            print(f"[comparison] n={len(X)} {model_cls.__name__}", flush=True)
            res = time_fit(model_cls, X, y, repeats)
            results["comparison"].append(
                {"model": model_cls.__name__, "n_samples": len(X), **res}
            )
        del X, y
        gc.collect()

    # Scaling: models with `n_workers` parameter on the largest dataset.
    X, y = load_dataset(dataset_paths[-1])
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


def _style_axes(fig, ax, title: str, xlabel: str, ylabel: str) -> None:
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    ax.set_title(title, color=INK, fontsize=12, loc="left")
    ax.set_xlabel(xlabel, color=INK_2)
    ax.set_ylabel(ylabel, color=INK_2)
    ax.tick_params(colors=INK_2)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)


def _errorbars(entry: Dict[str, Any]) -> Tuple[float, float]:
    """Asymmetric (median - min, max - median) spread of repeated runs."""
    return (
        entry["median"] - min(entry["times"]),
        max(entry["times"]) - entry["median"],
    )


def plot_comparison(results: Dict[str, Any], path: Path) -> None:
    """Median fit time vs dataset size for every model (log-log)."""
    fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
    for model, (label, color, marker) in STYLE.items():
        rows = [r for r in results["comparison"] if r["model"] == model]
        if not rows:
            continue
        lo, hi = zip(*(_errorbars(r) for r in rows))
        ax.errorbar(
            [r["n_samples"] for r in rows],
            [r["median"] for r in rows],
            yerr=[lo, hi],
            label=label,
            color=color,
            marker=marker,
            markersize=8,
            markeredgecolor=SURFACE,
            markeredgewidth=1.5,
            linewidth=2,
            elinewidth=1,
            capsize=0,
        )
    ax.set_xscale("log")
    ax.set_yscale("log")
    meta = results["metadata"]
    _style_axes(
        fig,
        ax,
        f"fit() time vs dataset size (Python {meta['python']}, "
        f"{meta['cpu_count']} CPUs)",
        "Number of samples",
        "Median time [s] (bars: min-max of repeats)",
    )
    legend = ax.legend(frameon=False)
    for text in legend.get_texts():
        text.set_color(INK)
    fig.tight_layout()
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)


def plot_scaling(results: Dict[str, Any], path: Path) -> None:
    """Median fit time vs number of threads / processes (largest dataset)."""
    if not results["scaling"]:
        return
    n = results["scaling"][0]["n_samples"]
    fig, ax = plt.subplots(figsize=(8, 5), dpi=150)

    # Single-worker references (not parameterised by n_workers) as flat lines.
    for model in ("LinearRegressionSequential", "LinearRegressionNumpy"):
        label, color, _ = STYLE[model]
        ref = [
            r
            for r in results["comparison"]
            if r["model"] == model and r["n_samples"] == n
        ]
        if ref:
            ax.axhline(
                ref[0]["median"],
                color=color,
                linewidth=2,
                linestyle="--",
                label=f"{label} (no workers)",
            )

    for model in ("LinearRegressionThreads", "LinearRegressionProcess"):
        label, color, marker = STYLE[model]
        rows = [r for r in results["scaling"] if r["model"] == model]
        if not rows:
            continue
        lo, hi = zip(*(_errorbars(r) for r in rows))
        ax.errorbar(
            [r["n_workers"] for r in rows],
            [r["median"] for r in rows],
            yerr=[lo, hi],
            label=label,
            color=color,
            marker=marker,
            markersize=8,
            markeredgecolor=SURFACE,
            markeredgewidth=1.5,
            linewidth=2,
            elinewidth=1,
            capsize=0,
        )

    workers = sorted({r["n_workers"] for r in results["scaling"]})
    ax.set_xscale("log", base=2)
    ax.set_xticks(workers)
    ax.set_xticklabels([str(k) for k in workers])
    ax.minorticks_off()
    ax.set_ylim(bottom=0)
    _style_axes(
        fig,
        ax,
        f"Time vs number of workers (n = {n:,} samples)",
        "Number of threads / processes",
        "Median time [s] (bars: min-max of repeats)",
    )
    legend = ax.legend(frameon=False, loc="center right")
    for text in legend.get_texts():
        text.set_color(INK)
    fig.tight_layout()
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)


def main() -> None:
    """Runs script."""
    args = get_args()

    models = [
        lr.LinearRegressionNumpy,
        lr.LinearRegressionProcess,
        lr.LinearRegressionSequential,
        lr.LinearRegressionThreads,
    ]

    dataset_paths = find_datasets(args.datasets_dir)

    results = run_experiments(models, dataset_paths, repeats=args.repeats)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "time_measurements.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved results to {out_path}")

    plot_comparison(results, out_dir / "comparison.png")
    plot_scaling(results, out_dir / "scaling.png")
    print(f"Saved plots to {out_dir}/comparison.png, {out_dir}/scaling.png")


if __name__ == "__main__":
    main()
