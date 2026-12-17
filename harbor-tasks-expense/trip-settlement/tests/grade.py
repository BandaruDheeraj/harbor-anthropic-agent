"""Grade the final answer written by TravelExpenseAgent."""
import json
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

ENTRY = re.compile(
    r"(?P<label>[a-z]+(?:\s*->\s*[a-z]+)?)\s*:\s*[$€]?\s*"
    r"(?P<amount>\d+(?:\.\d{1,2})?)",
    re.IGNORECASE,
)


def grade(answer, rubric, used_calculator):
    answer = answer.strip()
    if rubric["kind"] == "clarification":
        correct = int(
            answer.count("?") == 1
            and answer.endswith("?")
            and not re.search(r"(?:[$€]\s*\d|->|[a-z]+:\s*\d)", answer, re.I)
            and all(re.search(term, answer, re.I) for term in rubric["required_terms"])
        )
        return {"reward": correct, "correct": correct, "clarification_correct": correct}

    expected = {label.casefold(): Decimal(amount) for label, amount in rubric["expected"].items()}
    entries = re.split(r"[,;\n]\s*", answer.rstrip(".")) if answer else []
    observed = {}
    for entry in entries:
        match = ENTRY.fullmatch(entry.strip())
        if match is None:
            break
        label = re.sub(r"\s*->\s*", " -> ", match["label"].casefold())
        if label in observed:
            break
        observed[label] = Decimal(match["amount"])

    format_ok = int(bool(entries) and len(observed) == len(entries))
    amounts_correct = int(
        bool(format_ok) and Counter(observed.values()) == Counter(expected.values())
    )
    correct = int(bool(format_ok) and observed == expected)
    return {
        "reward": correct,
        "correct": correct,
        "amounts_correct": amounts_correct,
        "format_ok": format_ok,
        "used_calculator": int(used_calculator),
    }


def main():
    answer_path = Path("/app/answer.txt")
    trajectory_path = Path("/logs/agent/trajectory.json")
    answer = answer_path.read_text() if answer_path.is_file() else ""
    try:
        trajectory = json.loads(trajectory_path.read_text())
    except (OSError, ValueError):
        trajectory = {}
    used_calculator = any(
        call.get("function_name") == "calculate"
        for step in trajectory.get("steps", [])
        for call in step.get("tool_calls") or []
    )
    rubric = json.loads(Path(__file__).with_name("rubric.json").read_text())
    scores = grade(answer, rubric, used_calculator)
    result = Path("/logs/verifier/reward.json")
    result.parent.mkdir(parents=True, exist_ok=True)
    result.write_text(json.dumps(scores) + "\n")
    print(json.dumps(scores))


if __name__ == "__main__":
    main()
