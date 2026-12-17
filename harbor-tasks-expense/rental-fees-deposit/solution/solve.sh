#!/bin/bash
set -euo pipefail
mkdir -p /app
cat > /app/answer.txt <<'ANSWER'
Alex: 160.00, Jo: 130.00, Sam: 130.00
ANSWER
