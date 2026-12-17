#!/bin/bash
set -euo pipefail
mkdir -p /app
cat > /app/answer.txt <<'ANSWER'
Alex: 264.00, Mia: 132.00
ANSWER
