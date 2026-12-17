# Expense settlement tasks

Twelve travel-expense word problems for `harbor_agent:TravelExpenseAgent`. Most ask who owes whom after a shared trip; three leave out a fact (a payer, an exchange rate, the riders), and the right answer is one clarifying question.

Each task's `tests/grade.py` reads the agent's answer from `/app/answer.txt` and its trajectory from `/logs/agent/trajectory.json`, then writes these rewards:

| Reward | Meaning |
| --- | --- |
| `reward` | 1 when the answer is fully correct, else 0. |
| `correct` | Same as `reward`. |
| `format_ok` | Settlement tasks: every entry parses as `Name: 12.34` or `A -> B: 12.34`. |
| `amounts_correct` | Settlement tasks: the right amounts, even if attached to the wrong people. |
| `used_calculator` | Settlement tasks: the agent called the `calculate` tool. |
| `clarification_correct` | Clarification tasks: one question that names the missing fact, with no amounts. |

`tests/reference.json` holds the expected answer, which the Arize AX plugin imports as each example's expected output (`[metadata.arize-ax] reference_output_path`).

The verifiers run in a separate container (`[verifier] environment_mode = "separate"`) and only see the files listed under `artifacts`. That makes saved outputs regradable with `harbor job regrade`, which the AX plugin uses for Grader stability.

Task and dataset names use the placeholder org `your-org`. Running them from this folder with `-p` or a job config works for anyone. To publish your own copy to the Harbor registry, replace `your-org` with your Harbor org in `dataset.toml` and every `task.toml`, then run `harbor sync` and `harbor publish`.
