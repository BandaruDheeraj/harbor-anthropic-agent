#!/bin/bash
set -euo pipefail
mkdir -p /app
cat > /app/answer.txt <<'ANSWER'
Alex: 33.34, Jo: 33.33, Mia: 33.33
ANSWER
