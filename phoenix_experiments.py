"""Native Phoenix experiments (no Harbor) for the Anthropic tool agent.

    python phoenix_experiments.py basic          # 1 run per example
    python phoenix_experiments.py reps --reps 3  # 3 repetitions per example
"""

import argparse
import os

os.environ.setdefault("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006")

from phoenix.client import Client

import agent as tool_agent

DATASET_NAME = "anthropic-agent-qa"

EXAMPLES = [
    {
        "input": {"question": "What's the weather in Berlin right now?"},
        "output": {"answer": "The weather in Berlin is sunny and 72°F.", "keywords": ["berlin", "72"]},
        "metadata": {"tools": ["get_weather"]},
    },
    {
        "input": {"question": "What is 144 ** 0.5?"},
        "output": {"answer": "12.0", "keywords": ["12"]},
        "metadata": {"tools": ["calculate"]},
    },
    {
        "input": {"question": "What's the weather in Berlin? Also, what is 144 ** 0.5?"},
        "output": {"answer": "Sunny and 72°F; 12.0", "keywords": ["72", "12"]},
        "metadata": {"tools": ["get_weather", "calculate"]},
    },
    {
        "input": {"question": "What's the weather in Tokyo, and what is 17 * 23?"},
        "output": {"answer": "Sunny and 72°F in Tokyo; 391", "keywords": ["tokyo", "391"]},
        "metadata": {"tools": ["get_weather", "calculate"]},
    },
]


def get_or_create_dataset(client: Client):
    try:
        return client.datasets.get_dataset(dataset=DATASET_NAME)
    except Exception:
        return client.datasets.create_dataset(
            name=DATASET_NAME,
            inputs=[e["input"] for e in EXAMPLES],
            outputs=[e["output"] for e in EXAMPLES],
            metadata=[e["metadata"] for e in EXAMPLES],
            dataset_description="Weather + calculator questions for the Anthropic tool agent",
        )


def task(input):
    answer, turns = tool_agent.run_agent_with_turns(input["question"])
    tools_used = [
        b.name for t in turns for b in t["response"].content if b.type == "tool_use"
    ]
    return {"answer": answer, "tools_used": tools_used, "llm_calls": len(turns)}


def contains_keywords(output, expected) -> float:
    text = output["answer"].lower()
    kws = expected["keywords"]
    return sum(k.lower() in text for k in kws) / len(kws)


def used_expected_tools(output, metadata) -> bool:
    return set(metadata["tools"]) <= set(output["tools_used"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["basic", "reps"])
    ap.add_argument("--reps", type=int, default=3)
    args = ap.parse_args()

    client = Client(base_url=os.environ["PHOENIX_COLLECTOR_ENDPOINT"])
    dataset = get_or_create_dataset(client)
    reps = 1 if args.mode == "basic" else args.reps

    client.experiments.run_experiment(
        dataset=dataset,
        task=task,
        evaluators=[contains_keywords, used_expected_tools],
        experiment_name=f"{args.mode} · {tool_agent.MODEL}" + (f" · x{reps}" if reps > 1 else ""),
        experiment_metadata={"model": tool_agent.MODEL, "repetitions": reps},
        repetitions=reps,
    )


if __name__ == "__main__":
    main()
