# harbor-anthropic-agent

A small Claude tool-using agent plus a set of [Harbor](https://github.com/laude-institute/harbor) task datasets for trying out Harbor end to end: running trials in Docker sandboxes, custom verifiers, custom metrics, multi-step tasks, repeated attempts (pass@k), and publishing results and traces to [Arize AX](https://arize.com), [Harbor Hub](https://hub.harborframework.com) and [Arize Phoenix](https://github.com/Arize-ai/phoenix).

The agent has two tools, `get_weather` (stubbed, always "sunny and 72°F") and `calculate`, so every task is cheap and deterministic enough to grade.

## Requirements

- Python 3.12+
- Docker (Harbor runs each task in a container)
- An `ANTHROPIC_API_KEY`
- For Arize AX: an AX API key and space ID
- For Harbor Hub: a Harbor account (`harbor auth login`)
- Optional: a Phoenix server for traces and experiments (default `http://localhost:6006`)

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in the keys
```

`run_ax.sh` loads `.env` itself. For the other commands, load it into your shell with `set -a; source .env; set +a`.

Run the agent once on its own:

```bash
python agent.py
```

## Quick start: Harbor Hub and Arize AX

The `harbor-tasks-expense/` benchmark compares two agent variants, `TravelExpenseAgent` on Claude Sonnet 4.6 and on Claude Haiku 4.5, on twelve expense-settlement problems with five attempts each (120 trials, about $1).

```bash
./run_ax.sh                 # run, then publish to Arize AX
UPLOAD=1 ./run_ax.sh        # also upload the job to Harbor Hub and link each AX run to its Hub trial
./run_ax.sh -k 1            # a cheaper smoke test: 1 attempt per task (24 trials)
```

What the script runs (`job-configs/expense-ax.json` plus the `arize-ax` plugin):

```bash
PYTHONPATH=. harbor run -c job-configs/expense-ax.json \
  --plugin arize-ax \
  --plugin-kwarg dataset=expense-settlement \
  --plugin-kwarg grader_repeats=2 \
  --upload --plugin-kwarg hub_url=https://hub.harborframework.com \
  --yes
```

When the job finishes, look for **Arize AX published** and the **View in Arize AX** link. In AX you get:

- a dataset, `expense-settlement`, with one example per task, its instructions and expected answer;
- one experiment per agent variant, with one run per trial: the agent's answer, every verifier score (`reward`, `format_ok`, `used_calculator`, ...), cost and a trace;
- **Run stability** (do repeated attempts at a task agree on pass/fail?) and **Grader stability** (does grading the same saved output again agree?) on the dataset's experiments list.

Settings, all optional:

| Variable | Default | Effect |
| --- | --- | --- |
| `UPLOAD` | `0` | `1` adds `--upload`, so the job also goes to Harbor Hub. Run `harbor auth login` once first. |
| `GRADER_REPEATS` | `2` | How many extra times each saved output is graded. `0` skips regrading and Grader stability. |
| `AX_DATASET` | `expense-settlement` | The AX dataset name. |
| `CONFIG` | `job-configs/expense-ax.json` | Another job config, for other agents, models or datasets. |

Extra arguments go straight to `harbor run`. Use a fresh job for each publish.

Grader stability works because these tasks grade in a separate container from saved artifacts (`/app/answer.txt` and the trajectory). See [`harbor-tasks-expense/README.md`](harbor-tasks-expense/README.md) to reuse that setup in your own tasks. The other datasets here grade in the agent's container, so publish them with `GRADER_REPEATS=0`.

### Comparing five agent setups

`run_agents.sh` runs five setups on the same twelve tasks, three attempts each (180 trials, 36 of them the free oracle), and publishes them into the same `expense-settlement` dataset:

| Experiment name in AX | Agent |
| --- | --- |
| Tool agent · Sonnet 4.6 · *tag* | `AnthropicToolAgent`, no system prompt |
| Travel agent · Sonnet 4.6 · *tag* | `TravelExpenseAgent` |
| Travel agent, strict prompt · Sonnet 4.6 · *tag* | `TravelExpenseAgent` with a `system_prompt` agent kwarg |
| Tool agent + reviewer · Haiku 4.5 · *tag* | `ReviewedToolAgent` |
| Oracle (reference answers) · *tag* | Harbor's `oracle` agent, which runs each task's `solution/solve.sh` |

```bash
UPLOAD=1 ./run_agents.sh                    # tag = current date and time
UPLOAD=1 RUN_TAG=baseline ./run_agents.sh   # your own tag
```

It takes the same `UPLOAD`, `GRADER_REPEATS` and `AX_DATASET` settings as `run_ax.sh`. The tag is there because AX won't reuse an experiment name within a dataset, so every run needs a new one. The names are passed through the plugin's `variant_names` argument, one per entry in `job-configs/expense-agents.json`'s `agents` list, in the same order.

To publish any other run, add the plugin to its command, for example:

```bash
PYTHONPATH=. harbor run -p ./harbor-tasks -a harbor_agent:AnthropicToolAgent \
  -m anthropic/claude-sonnet-4-6 -k 3 --plugin arize-ax --yes
```

The full list of plugin arguments is in the `arize-harbor` package README.

## Running Harbor with Phoenix

Start Phoenix in another terminal. Its server package isn't in `requirements.txt` because its dependencies conflict with the AX plugin's, so run it on its own:

```bash
docker run -p 6006:6006 -p 4317:4317 arizephoenix/phoenix   # or: uvx --from arize-phoenix phoenix serve
```

Then:

```bash
./run_harbor.sh                 # harbor-tasks with AnthropicToolAgent, results sent to Phoenix
./run_harbor.sh -k 3            # extra args go to `harbor run`, e.g. 3 attempts per task
MODEL=anthropic/claude-opus-4-6 ./run_harbor.sh
```

Point at a different Phoenix with `PHOENIX_COLLECTOR_ENDPOINT`. To skip Phoenix, call Harbor directly without the plugin:

```bash
PYTHONPATH=. harbor run -p ./harbor-tasks -a harbor_agent:AnthropicToolAgent \
  -m anthropic/claude-sonnet-4-6 --yes
```

Job outputs land in `jobs/` (gitignored).

### Agents (`harbor_agent.py`)

| Import path | What it does |
| --- | --- |
| `harbor_agent:AnthropicToolAgent` | Runs the tool loop from `agent.py` on the host, writes the answer to `/app/answer.txt` in the sandbox, and saves an ATIF trajectory. The `system_prompt` agent kwarg (`--ak system_prompt=...` or `kwargs` in a job config) overrides any agent's system prompt. |
| `harbor_agent:TravelExpenseAgent` | Same agent with a travel-expense system prompt. Use with `harbor-tasks-expense` or `harbor-tasks-travel`. |
| `harbor_agent:ReviewedToolAgent` | Adds a "reviewer" subagent pass, recorded as an embedded ATIF subagent trajectory. |

For retry/resume demos, `DEMO_FAIL_ALWAYS=<substring>` and `DEMO_FAIL_ONCE=<substring>` inject failures into trials whose instruction contains the substring.

### Datasets

| Directory | Shows |
| --- | --- |
| `harbor-tasks/` | Basic tasks graded by `tests/test.sh` writing `reward.txt`. |
| `harbor-tasks-regrade/`, `harbor-tasks-regrade-strict/` | The same tasks with lenient vs. strict graders, for re-grading a run. |
| `harbor-tasks-reliability/` | Includes a deliberately flaky `coin-flip` task; run with `-k N` for pass@k. |
| `harbor-tasks-metric/` | A custom dataset metric (`metric.py`, a uv script). See `job-configs/custom-metric.json`. |
| `harbor-tasks-multistep/` | A three-step task (`trip-planner`) with per-step verifiers. |
| `harbor-tasks-expense/` | Twelve expense-settlement problems with separate-container graders and expected answers. Used by `run_ax.sh`. |
| `harbor-tasks-travel/` | Eight word problems with traps. Generated by `make_tasks.py`, graded by `grade.py`. |
| `harbor-tasks-cc/` | Tasks for a coding agent (e.g. Harbor's built-in `claude-code`), including a RewardKit LLM judge. |

Examples:

```bash
# custom verifier instead of tests/test.sh
PYTHONPATH=. harbor run -p ./harbor-tasks -a harbor_agent:AnthropicToolAgent \
  -m anthropic/claude-sonnet-4-6 --verifier custom_verifier:AnswerVerifier \
  --verifier-kwarg max_chars=200 --yes

# job config files
PYTHONPATH=. harbor run -c job-configs/custom-metric.json
PYTHONPATH=. harbor run -c job-configs/two-datasets.json

# coding-agent tasks with Harbor's claude-code agent
harbor run -p ./harbor-tasks-cc -a claude-code -m anthropic/claude-sonnet-4-6 --yes
```

## Phoenix scripts (no Harbor)

```bash
python phoenix_experiments.py basic          # native Phoenix experiment, 1 run per example
python phoenix_experiments.py reps --reps 3  # 3 repetitions per example
python phoenix_reps_travel.py run --reps 5   # run-to-run variance on the travel questions
python phoenix_reps_travel.py summary
python phoenix_pass_at_k.py harbor-tasks-reliability <experiment-name-substring>
```

`phoenix_pass_at_k.py` reads a Harbor run's repetitions back from Phoenix and computes pass@k.

## Notes

- `calculate` uses a restricted `eval`. It's fine for a local test agent; don't expose it to untrusted input.
- Tested with Harbor 0.25.0. The `arize-harbor` plugin needs Harbor 0.25.x.
- Each trajectory records the run's cost (`cost_usd`), which AX shows per run.
