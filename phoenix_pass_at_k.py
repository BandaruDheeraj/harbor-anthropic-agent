"""Derive pass@k from a Phoenix experiment's repetitions.

Phoenix stores each Harbor attempt (-k N) as an experiment repetition and shows the
mean score, but does not compute pass@k. This reads the runs back and computes it
with the unbiased estimator pass@k = 1 - C(n-c, k) / C(n, k), averaged over examples.

    python phoenix_pass_at_k.py harbor-tasks-reliability reliability-k5
"""

import argparse
import collections
import os
from math import comb

import httpx

BASE = os.getenv("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006").rstrip("/") + "/v1"


def get(path: str):
    r = httpx.get(BASE + path, timeout=30)
    r.raise_for_status()
    return r.json()


def pass_at_k(n: int, c: int, k: int) -> float:
    if n - c < k:
        return 1.0
    return 1.0 - comb(n - c, k) / comb(n, k)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", help="Phoenix dataset name")
    ap.add_argument("experiment", help="substring of the experiment name")
    ap.add_argument("--score", default="reward")
    ap.add_argument("--threshold", type=float, default=1.0)
    args = ap.parse_args()

    ds = next(d for d in get("/datasets")["data"] if d["name"] == args.dataset)
    exp = next(e for e in get(f"/datasets/{ds['id']}/experiments")["data"] if args.experiment in e["name"])
    runs = get(f"/experiments/{exp['id']}/json")

    by_example = collections.defaultdict(list)
    for r in runs:
        score = next((a["score"] for a in r["annotations"] if a["name"] == args.score), None)
        by_example[r["example_id"]].append(score is not None and score >= args.threshold)

    print(f"{exp['name']}  ({len(runs)} runs, {len(by_example)} examples)")
    for ex, results in sorted(by_example.items()):
        print(f"  {ex}: {sum(results)}/{len(results)} passed")

    n_min = min(len(v) for v in by_example.values())
    mean = sum(sum(v) for v in by_example.values()) / sum(len(v) for v in by_example.values())
    print(f"  mean {args.score}: {mean:.3f}")
    for k in range(1, n_min + 1):
        val = sum(pass_at_k(len(v), sum(v), k) for v in by_example.values()) / len(by_example)
        print(f"  pass@{k}: {val:.3f}")


if __name__ == "__main__":
    main()
