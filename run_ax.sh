#!/usr/bin/env bash
# Run the expense-settlement benchmark and publish it to Arize AX (and optionally Harbor Hub).
#
#   ./run_ax.sh                      # Sonnet vs Haiku, 5 attempts per task, results to AX
#   UPLOAD=1 ./run_ax.sh             # also upload the job to Harbor Hub and link trials from AX
#   GRADER_REPEATS=0 ./run_ax.sh     # skip regrading (no Grader stability)
#   ./run_ax.sh -k 1                 # extra args go to `harbor run`: 1 attempt per task
#
# Needs Docker, ANTHROPIC_API_KEY, ARIZE_API_KEY and ARIZE_SPACE_ID. Put them in .env to load them here.
set -euo pipefail
cd "$(dirname "$0")"

if [ -f .env ]; then set -a; source .env; set +a; fi
: "${ANTHROPIC_API_KEY:?Set ANTHROPIC_API_KEY (or add it to .env).}"
: "${ARIZE_API_KEY:?Set ARIZE_API_KEY (or add it to .env).}"
: "${ARIZE_SPACE_ID:?Set ARIZE_SPACE_ID (or add it to .env).}"

export PYTHONPATH=.
HARBOR="${HARBOR:-$( [ -x .venv/bin/harbor ] && echo .venv/bin/harbor || echo harbor )}"

args=(
  -c "${CONFIG:-job-configs/expense-ax.json}"
  --plugin arize-ax
  --plugin-kwarg "dataset=${AX_DATASET:-expense-settlement}"
  --plugin-kwarg "grader_repeats=${GRADER_REPEATS:-2}"
)
if [ "${UPLOAD:-0}" = 1 ]; then
  args+=(--upload --plugin-kwarg hub_url=https://hub.harborframework.com)
fi

exec "$HARBOR" run "${args[@]}" --yes "$@"
