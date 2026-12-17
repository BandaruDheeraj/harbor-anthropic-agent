"""Generate harbor-tasks-travel/<task>/ from the question list in phoenix_reps_travel.py."""

import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import ast
src = (HERE.parent / "phoenix_reps_travel.py").read_text()
EXAMPLES = ast.literal_eval(src.split("EXAMPLES = ", 1)[1].split("\n]\n", 1)[0] + "\n]")

NAMES = ["dinner-split", "hotel-nights", "car-rental", "fuel-cost",
         "airbnb-split", "settle-up", "jacket-margin", "pretax-tip"]

TASK_TOML = """schema_version = "1.4"
artifacts = []

[task]
name = "test-anthropic-agent/travel-{name}"
version = "1.0.0"
description = "Travel-expense question. Trap: {trap}"
keywords = ["travel", "arithmetic", "tool-use"]

[metadata.arize-phoenix]
reference_output_path = "tests/expected.json"

[verifier]
timeout_sec = 120.0
environment_mode = "shared"

[agent]
timeout_sec = 300.0

[environment]
network_mode = "public"
build_timeout_sec = 600.0
os = "linux"
"""

TEST_SH = """#!/bin/bash
# Grade /app/answer.txt + the agent trajectory; writes /logs/verifier/reward.json
python3 /tests/grade.py
"""

for name, ex in zip(NAMES, EXAMPLES):
    d = HERE / name
    for sub in ("environment", "tests", "solution"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    (d / "task.toml").write_text(TASK_TOML.format(name=name, trap=ex["trap"]))
    (d / "instruction.md").write_text(ex["question"] + "\n")
    (d / "environment" / "Dockerfile").write_text("FROM python:3.13-slim\n\nWORKDIR /app\n")
    (d / "tests" / "expected.json").write_text(json.dumps({"numbers": ex["numbers"]}) + "\n")
    shutil.copy(HERE / "grade.py", d / "tests" / "grade.py")
    (d / "tests" / "test.sh").write_text(TEST_SH)
    (d / "tests" / "test.sh").chmod(0o755)
    ans = " and ".join(f"{n:.2f}" for n in ex["numbers"])
    (d / "solution" / "solve.sh").write_text(f"#!/bin/bash\necho 'The answer is {ans}.' > /app/answer.txt\n")
    (d / "solution" / "solve.sh").chmod(0o755)
    print("wrote", d.name)
