#!/bin/bash
set -euo pipefail
mkdir -p /app
cat > /app/answer.txt <<'ANSWER'
Alex: 61.20, Jo: 61.20, Lee: 61.20, Mia: 43.20, Sam: 61.20
ANSWER
