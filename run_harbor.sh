#!/bin/bash
# Run the Harbor experiment and upload results + traces to Phoenix.
# Requires: Phoenix running (see README), Docker, ANTHROPIC_API_KEY.
set -euo pipefail
cd "$(dirname "$0")"
export PHOENIX_COLLECTOR_ENDPOINT="${PHOENIX_COLLECTOR_ENDPOINT:-http://localhost:6006}"
export PYTHONPATH=.
HARBOR="${HARBOR:-$( [ -x .venv/bin/harbor ] && echo .venv/bin/harbor || echo harbor )}"
exec "$HARBOR" run \
  -p ./harbor-tasks \
  -a harbor_agent:AnthropicToolAgent \
  -m "${MODEL:-anthropic/claude-sonnet-4-6}" \
  --plugin arize-phoenix \
  --yes "$@"
