"""Compares results of run_all.sh across Python / NumPy versions and BLAS threads.

Reads <results-dir>/*/time_measurements.json and writes into <out-dir>:
  - summary.md              tables with median times, speed-ups and BLAS effect
  - versions_comparison.png median fit time per configuration (largest dataset)
"""
import argparse
import json
from pathlib import Path
from typing import Any
from typing import Dict
from typing import List
from typing import Tuple

from run_experiments import GRID
from run_experiments import INK
from run_experiments import INK_2
from run_experiments import STYLE
from run_experiments import SURFACE
from run_experiments import _style_axes
from run_experiments import plt

MODELS = list(STYLE)  # fixed order: Sequential, NumPy, Threads, Processes


def get_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--results-dir",
        default="results",
        help="Directory with py*_np*_blas*/ subdirectories (default: results)",
        type=str,
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Where to write summary.md and the plot (default: results dir)",
        type=str,
    )
    return parser.parse_args()


def _version_key(version: str) -> Tuple[int, ...]:
    return tuple(int(p) for p in version.split(".") if p.isdigit())


def load_runs(results_dir: Path) -> List[Dict[str, Any]]:
    """Loads runs; each gets `config` ("Py 3.12 / np 2.1.3") and `blas`."""
    runs = []
    for path in results_dir.glob("*/time_measurements.json"):
        with open(path) as f:
            data = json.load(f)
        meta = data["metadata"]
        py = ".".join(meta["python"].split(".")[:2])
        threads = meta["blas_env"].get("OPENBLAS_NUM_THREADS")
        runs.append(
            {
                "py": py,
                "numpy": meta["numpy"],
                "config": f"Py {py} / np {meta['numpy']}",
                "blas": threads if threads else "default",
                "cpu_count": meta["cpu_count"],
                "data": data,
            }
        )
    if not runs:
        raise SystemExit(f"No */time_measurements.json found in {results_dir}")
    runs.sort(
        key=lambda r: (_version_key(r["py"]), _version_key(r["numpy"]), r["blas"] != "default")
    )
    return runs


def median_of(run: Dict[str, Any], model: str, n: int) -> float:
    for row in run["data"]["comparison"]:
        if row["model"] == model and row["n_samples"] == n:
            return row["median"]
    return float("nan")


def sizes_of(runs: List[Dict[str, Any]]) -> List[int]:
    return sorted(
        {row["n_samples"] for r in runs for row in r["data"]["comparison"]}
    )


def _table(header: List[str], rows: List[List[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |"]
    lines.append("|" + "|".join("---" for _ in header) + "|")
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


def build_summary(runs: List[Dict[str, Any]]) -> str:
    sizes = sizes_of(runs)
    largest = sizes[-1]
    labels = [STYLE[m][0] for m in MODELS]
    parts = [
        "# Porównanie konfiguracji",
        f"Mediana czasu `fit()` w ms. BLAS: `default` = wszystkie wątki, "
        f"`1` = `OPENBLAS_NUM_THREADS=1`. CPU: {runs[0]['cpu_count']}.",
    ]

    for n in sizes:
        rows = [
            [r["config"], r["blas"]]
            + [f"{median_of(r, m, n) * 1e3:.2f}" for m in MODELS]
            for r in runs
        ]
        parts += [f"## n = {n:,}", _table(["Konfiguracja", "BLAS"] + labels, rows)]

    rows = []
    for r in runs:
        seq = median_of(r, "LinearRegressionSequential", largest)
        rows.append(
            [r["config"], r["blas"]]
            + [f"{seq / median_of(r, m, largest):.2f}" for m in MODELS]
        )
    parts += [
        f"## Przyspieszenie względem Sequential (n = {largest:,}; >1 = szybciej)",
        _table(["Konfiguracja", "BLAS"] + labels, rows),
    ]

    # BLAS effect: median(blas=1) / median(default), same config.
    by_cfg: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for r in runs:
        by_cfg.setdefault(r["config"], {})[r["blas"]] = r
    rows = []
    for cfg, variants in by_cfg.items():
        if "default" in variants and "1" in variants:
            rows.append(
                [cfg]
                + [
                    f"{median_of(variants['1'], m, largest) / median_of(variants['default'], m, largest):.2f}"
                    for m in MODELS
                ]
            )
    if rows:
        parts += [
            f"## Wpływ BLAS: czas(1 wątek) / czas(domyślnie), n = {largest:,}",
            "Wartość ≈ 1 oznacza brak wpływu; >1 = wolniej z 1 wątkiem BLAS.",
            _table(["Konfiguracja"] + labels, rows),
        ]
    return "\n\n".join(parts) + "\n"


def plot_versions(runs: List[Dict[str, Any]], path: Path) -> None:
    """Grouped bars: one panel per BLAS setting, groups = configurations."""
    largest = sizes_of(runs)[-1]
    blas_settings = sorted({r["blas"] for r in runs}, key=lambda b: b != "default")
    configs = list(dict.fromkeys(r["config"] for r in runs))

    fig, axes = plt.subplots(
        1,
        len(blas_settings),
        figsize=(6 * len(blas_settings), 5),
        dpi=150,
        sharey=True,
        squeeze=False,
    )
    width = 0.8 / len(MODELS)
    for ax, blas in zip(axes[0], blas_settings):
        by_cfg = {r["config"]: r for r in runs if r["blas"] == blas}
        for i, model in enumerate(MODELS):
            label, color, _ = STYLE[model]
            xs = [j + (i - (len(MODELS) - 1) / 2) * width for j in range(len(configs))]
            ys = [
                median_of(by_cfg[c], model, largest) if c in by_cfg else float("nan")
                for c in configs
            ]
            ax.bar(
                xs,
                ys,
                width=width * 0.9,
                color=color,
                edgecolor=SURFACE,
                linewidth=1.5,
                label=label,
            )
        ax.set_xticks(range(len(configs)))
        ax.set_xticklabels([c.replace(" / ", "\n") for c in configs], fontsize=8)
        _style_axes(
            fig,
            ax,
            f"BLAS threads: {blas}",
            "",
            "Median time [s]" if ax is axes[0][0] else "",
        )
        ax.grid(False, axis="x")
    # Head-room above the tallest bar for a one-row legend.
    ymax = max(median_of(r, m, largest) for r in runs for m in MODELS)
    axes[0][0].set_ylim(0, ymax * 1.2)
    legend = axes[0][0].legend(frameon=False, ncol=len(MODELS), loc="upper left")
    for text in legend.get_texts():
        text.set_color(INK)
    fig.suptitle(
        f"fit() time by Python / NumPy version (n = {largest:,})",
        color=INK,
        x=0.01,
        ha="left",
    )
    fig.patch.set_facecolor(SURFACE)
    fig.tight_layout()
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)


def main() -> None:
    args = get_args()
    results_dir = Path(args.results_dir)
    out_dir = Path(args.out_dir) if args.out_dir else results_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    runs = load_runs(results_dir)
    (out_dir / "summary.md").write_text(build_summary(runs))
    plot_versions(runs, out_dir / "versions_comparison.png")
    print(f"Loaded {len(runs)} runs; wrote summary.md and versions_comparison.png to {out_dir}")


if __name__ == "__main__":
    main()
