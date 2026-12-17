#!/bin/bash
set -euo pipefail
mkdir -p /app
cat > /app/answer.txt <<'ANSWER'
Alex -> Jo: 8.34, Sam -> Jo: 123.33
ANSWER
