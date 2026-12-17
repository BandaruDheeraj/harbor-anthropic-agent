"""Verifier for harbor-tasks-travel (copied into each task's tests/).

Runs inside the sandbox after the agent finishes. Grades three things and writes
/logs/verifier/reward.json:

  correct          1 if every expected number is in /app/answer.txt (rounding tolerance)
  used_calculator  1 if the agent's trajectory (/logs/agent/trajectory.json) shows
                   a `calculate` tool call, i.e. it didn't do the math in its head
  concise          1 if the answer is <= 350 chars with no markdown
  reward           1 only if all three pass
"""

import json
import re
import sys
from pathlib import Path

ANSWER = Path("/app/answer.txt")
TRAJECTORY = Path("/logs/agent/trajectory.json")
EXPECTED = Path(__file__).with_name("expected.json")
OUT = Path("/logs/verifier/reward.json")


def numbers_in(text):
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def grade(answer, expected_numbers, tool_names):
    found = numbers_in(answer)
    missing = [w for w in expected_numbers
               if not any(abs(f - w) <= max(0.06, w * 0.002) for f in found)]
    correct = int(bool(answer) and not missing)
    used_calculator = int("calculate" in tool_names)
    concise = int(bool(answer) and len(answer) <= 350
                  and not re.search(r"\*\*|^#|^\s*[-*] |\|", answer, re.M))
    rewards = {"reward": correct * used_calculator * concise, "correct": correct,
               "used_calculator": used_calculator, "concise": concise}
    return rewards, missing


def tool_calls(path):
    try:
        traj = json.loads(path.read_text())
    except (OSError, ValueError):
        return []
    return [c["function_name"] for s in traj.get("steps", []) for c in (s.get("tool_calls") or [])]


def main():
    answer = ANSWER.read_text().strip() if ANSWER.exists() else ""
    expected = json.loads(EXPECTED.read_text())
    tools = tool_calls(TRAJECTORY)
    rewards, missing = grade(answer, expected["numbers"], tools)
    print(f"answer:   {answer!r}")
    print(f"expected: {expected['numbers']}  missing: {missing}")
    print(f"tools:    {tools}")
    print(f"rewards:  {rewards}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rewards))


if __name__ == "__main__":
    sys.exit(main())
