"""Script for generation of artificial datasets."""
import argparse
import pickle
import random
from pathlib import Path
from typing import List
from typing import Tuple

SLOPE = 2.0
INTERCEPT = 5.0
X_MAX = 100.0
NOISE_STD = 1.0


def get_args() -> argparse.Namespace:
    """Parses script arguments."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--num-samples",
        required=True,
        help="Number of samples to generate",
        type=int,
    )
    parser.add_argument(
        "--out-dir",
        required=True,
        help="Name of directory to save generated data",
        type=str,
    )
    parser.add_argument(
        "--seed",
        default=42,
        help="Seed of the random generator (default: 42)",
        type=int,
    )

    return parser.parse_args()


def generate_data(
    num_samples: int, seed: int = 42
) -> Tuple[List[float], List[float]]:
    """Generated X, y with given number of data samples.

    y = SLOPE * x + INTERCEPT + N(0, NOISE_STD), x ~ U(0, X_MAX).
    """
    rng = random.Random(seed)
    X = [rng.uniform(0.0, X_MAX) for _ in range(num_samples)]
    y = [SLOPE * x + INTERCEPT + rng.gauss(0.0, NOISE_STD) for x in X]
    return X, y


def main() -> None:
    """Runs script."""
    args = get_args()
    if args.num_samples < 2:
        raise SystemExit("--num-samples must be >= 2")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    X, y = generate_data(args.num_samples, args.seed)
    out_path = out_dir / f"{args.num_samples}.pkl"
    with open(out_path, "wb") as f:
        pickle.dump((X, y), f, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"Saved {args.num_samples} samples to {out_path}")


if __name__ == "__main__":
    main()
