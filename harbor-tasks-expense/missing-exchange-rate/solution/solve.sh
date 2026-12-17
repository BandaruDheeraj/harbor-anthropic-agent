#!/bin/bash
set -euo pipefail
mkdir -p /app
cat > /app/answer.txt <<'ANSWER'
What EUR-to-USD exchange rate should I use?
ANSWER
