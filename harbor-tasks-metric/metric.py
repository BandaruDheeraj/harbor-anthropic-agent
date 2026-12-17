# /// script
# dependencies = []
# ///
"""Custom Harbor dataset metric: mean, pass_rate (reward == 1), failure_count, n_trials."""
import argparse
import json
from pathlib import Path


def main(input_path: Path, output_path: Path):
    rewards = []
    for line in input_path.read_text().splitlines():
        r = json.loads(line)
        rewards.append(0 if r is None else float(r.get("reward", 0)))
    n = len(rewards)
    out = {
        "mean": sum(rewards) / n if n else 0,
        "pass_rate": sum(1 for r in rewards if r >= 1) / n if n else 0,
        "failure_count": sum(1 for r in rewards if r < 1),
        "n_trials": n,
    }
    output_path.write_text(json.dumps(out))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("-i", "--input-path", type=Path, required=True)
    p.add_argument("-o", "--output-path", type=Path, required=True)
    a = p.parse_args()
    main(a.input_path, a.output_path)
