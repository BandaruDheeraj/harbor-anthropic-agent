"""Repetitions experiment: how much does ONE version of the agent vary?

The agent (Sonnet + a travel-expense system prompt) is fixed. Each question is run
N times unchanged. Because Claude samples, the same question can come back with a
different reading of the request, different rounding, a skipped calculator call,
or stray markdown. Reps turn one sample into a distribution per question:

  * Is it stable?            every rep passes (pass^N) vs. at least one (pass@N)
  * Which inputs are flaky?  questions whose reps disagree, with the answers shown
  * Is the average real?     mean +- stdev across reps, not one lucky run

    python phoenix_reps_travel.py run --reps 5
    python phoenix_reps_travel.py summary
"""

import argparse
import collections
import os
import re
import statistics

os.environ.setdefault("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006")

import httpx
from phoenix.client import Client

import agent as tool_agent

DATASET_NAME = "travel-expense-hard"
BASE = os.environ["PHOENIX_COLLECTOR_ENDPOINT"].rstrip("/")

MODEL = tool_agent.MODEL
SYSTEM = (
    "You are a travel expense assistant. Use the calculate tool for arithmetic. "
    "Round money to 2 decimals and temperatures to 1 decimal. Reply in one or two "
    "plain sentences with no markdown."
)

# numbers: every one must appear in the answer (within rounding tolerance).
# trap: the plausible wrong reading that makes this question vary between reps.
EXAMPLES = [
    {
        "question": "Dinner was $240 before tip, and $60 of that was drinks. Five of us ate, "
                    "but Mia didn't drink. We tip 20%, and everyone pays tip on their own "
                    "share. What does Mia pay, and what does everyone else pay?",
        "numbers": [43.20, 61.20],
        "trap": "splitting drinks 5 ways, or splitting the tip evenly",
    },
    {
        "question": "I check into the hotel Friday and check out Monday. It's €135 a night "
                    "plus 7% tax. What's the total?",
        "numbers": [433.35],
        "trap": "counting 4 nights instead of 3",
    },
    {
        "question": "A rental car is $49 a day or $280 for a full week. I need it for 10 days. "
                    "What's the cheapest way to pay, and how much?",
        "numbers": [427],
        "trap": "comparing only 10 daily vs 2 weekly, missing week + 3 days",
    },
    {
        "question": "We're driving 420 km. The car uses 7.5 L per 100 km and fuel is €1.89 "
                    "a litre. What will fuel cost?",
        "numbers": [59.54],
        "trap": "unit handling; 59.535 rounds either way",
    },
    {
        "question": "Our Airbnb was $1,250 total, which includes a $150 cleaning fee we split "
                    "evenly. Split the rest by nights: Sam stayed 2 nights, Alex and Jo 5 "
                    "nights each. What does each person owe?",
        "numbers": [233.33, 508.33],
        "trap": "prorating the cleaning fee too, or splitting everything evenly",
    },
    {
        "question": "On our trip Jo paid $300 for gas, Alex paid $160 for groceries, and Sam "
                    "paid $45 for parking. We split everything evenly three ways. Who pays "
                    "whom, and how much, to settle up?",
        "numbers": [123.33, 8.33],
        "trap": "reporting each person's share instead of the transfers",
    },
    {
        "question": "What's the weather in Lisbon in Celsius? My jacket is rated down to "
                    "10°C, so how many degrees of margin do I have?",
        "numbers": [22.2, 12.2],
        "trap": "tool returns °F; must convert before subtracting",
    },
    {
        "question": "Our bill was $86.50, which already includes 8.875% sales tax. We tip "
                    "20% on the pre-tax amount. What's the total we pay?",
        "numbers": [102.39],
        "trap": "tipping on the taxed total ($103.80)",
    },
]


def get_or_create_dataset(client: Client):
    try:
        return client.datasets.get_dataset(dataset=DATASET_NAME)
    except Exception:
        return client.datasets.create_dataset(
            name=DATASET_NAME,
            inputs=[{"question": e["question"]} for e in EXAMPLES],
            outputs=[{"numbers": e["numbers"]} for e in EXAMPLES],
            metadata=[{"trap": e["trap"]} for e in EXAMPLES],
            dataset_description="Hard travel-expense questions; run one agent version with reps",
        )


def task(input):
    answer, turns = tool_agent.run_agent_with_turns(input["question"], model=MODEL, system=SYSTEM)
    tools_used = [b.name for t in turns for b in t["response"].content if b.type == "tool_use"]
    return {"answer": answer, "tools_used": tools_used, "llm_calls": len(turns)}


# ---------------------------------------------------------------- evaluators

def _numbers_in(text: str) -> list[float]:
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def correct(output, expected) -> float:
    """Fraction of expected numbers present in the answer (±0.06 or ±0.2%)."""
    found = _numbers_in(output["answer"])
    want = expected["numbers"]
    return sum(any(abs(f - w) <= max(0.06, w * 0.002) for f in found) for w in want) / len(want)


def used_calculator(output) -> bool:
    return "calculate" in output["tools_used"]


def concise(output) -> bool:
    a = output["answer"]
    return len(a) <= 350 and not re.search(r"\*\*|^#|^\s*[-*] |\|", a, re.M)


# ---------------------------------------------------------------- run / summary

def run(reps: int):
    client = Client(base_url=BASE)
    client.experiments.run_experiment(
        dataset=get_or_create_dataset(client),
        task=task,
        evaluators=[correct, used_calculator, concise],
        experiment_name=f"{MODEL} · x{reps}",
        experiment_description=f"One agent version, {reps} repetitions per question",
        experiment_metadata={"model": MODEL, "system_prompt": SYSTEM, "repetitions": reps},
        repetitions=reps,
    )


def _get(path):
    r = httpx.get(BASE + "/v1" + path, timeout=30)
    r.raise_for_status()
    return r.json()


def summary():
    ds = next(d for d in _get("/datasets?limit=100")["data"] if d["name"] == DATASET_NAME)
    examples = {e["id"]: e for e in _get(f"/datasets/{ds['id']}/examples")["data"]["examples"]}
    exp = max(_get(f"/datasets/{ds['id']}/experiments?limit=100")["data"],
              key=lambda e: e["created_at"])
    runs = _get(f"/experiments/{exp['id']}/json")

    scores = collections.defaultdict(lambda: collections.defaultdict(list))
    answers = collections.defaultdict(list)
    for r in runs:
        a = {x["name"]: x["score"] for x in r["annotations"]}
        for name, s in a.items():
            scores[r["example_id"]][name].append(s)
        answers[r["example_id"]].append((a, (r.get("output") or {}).get("answer", "")))
    evals = ["correct", "used_calculator", "concise"]
    n = max(len(v) for d in scores.values() for v in d.values())

    print(f"\n=== {exp['name']}: {len(scores)} questions x {n} reps = {len(runs)} runs\n")
    print(f"{'question':44}" + "".join(f"{e:>18}" for e in evals))
    for ex_id in scores:
        q = examples[ex_id]["input"]["question"][:42]
        row = "".join(f"{f'{sum(s >= 1 for s in scores[ex_id][e])}/{n} pass':>18}" for e in evals)
        print(f"{q:44}{row}")

    print("\noverall (mean ± stdev across all reps; pass^N = every rep passed):")
    for e in evals:
        per_q = [scores[x][e] for x in scores]
        flat = [s for v in per_q for s in v]
        print(f"  {e:16} {statistics.mean(flat):.2f} ± {statistics.pstdev(flat):.2f}"
              f"   pass@{n} {sum(any(s >= 1 for s in v) for v in per_q)}/{len(per_q)}"
              f"   pass^{n} {sum(all(s >= 1 for s in v) for v in per_q)}/{len(per_q)}")

    flaky = [x for x in scores if any(0 < sum(s >= 1 for s in scores[x][e]) < n for e in evals)]
    print(f"\nflaky questions ({len(flaky)}): reps of the SAME version disagreed")
    for x in flaky:
        ex = examples[x]
        print(f"\n  Q: {ex['input']['question']}\n  expected {ex['output']['numbers']}"
              f"  (trap: {ex['metadata']['trap']})")
        for a, ans in answers[x]:
            mark = "PASS" if all(a[e] >= 1 for e in evals) else "FAIL " + ",".join(
                e for e in evals if a[e] < 1)
            print(f"    [{mark}] {ans.strip()[:180]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["run", "summary"])
    ap.add_argument("--reps", type=int, default=5)
    args = ap.parse_args()
    if args.mode == "run":
        run(args.reps)
    summary()


if __name__ == "__main__":
    main()
