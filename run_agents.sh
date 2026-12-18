#!/usr/bin/env bash
# Compare 5 agent setups on the expense-settlement benchmark, in one AX dataset.
#
#   ./run_agents.sh                 # 5 agents x 12 tasks x 3 attempts, results to AX
#   UPLOAD=1 ./run_agents.sh        # also upload to Harbor Hub and link each AX run to its trial
#   RUN_TAG=baseline ./run_agents.sh   # label for this run's experiment names (default: date and time)
#   ./run_agents.sh -k 1            # extra args go to `harbor run`: 1 attempt per task
#
# AX dataset: $AX_DATASET (default expense-settlement, the same dataset run_ax.sh uses, so
# every run of the same tasks lands side by side). One experiment per agent setup, named
# "<setup> · <RUN_TAG>". The tag keeps names unique, since AX won't reuse a name in a dataset.
set -euo pipefail
cd "$(dirname "$0")"
TAG="${RUN_TAG:-$(date +%Y-%m-%d\ %H:%M)}"

# One name per entry in the config's "agents" list, in the same order.
names=(
  "Tool agent · Sonnet 4.6"
  "Travel agent · Sonnet 4.6"
  "Travel agent, strict prompt · Sonnet 4.6"
  "Tool agent + reviewer · Haiku 4.5"
  "Oracle (reference answers)"
)
json="["
for n in "${names[@]}"; do json+="\"$n · $TAG\","; done
json="${json%,}]"

CONFIG="${CONFIG:-job-configs/expense-agents.json}" exec ./run_ax.sh \
  --plugin-kwarg "variant_names=$json" "$@"
