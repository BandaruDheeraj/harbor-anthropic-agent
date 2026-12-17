#!/bin/bash
set -euo pipefail
mkdir -p /app
cat > /app/answer.txt <<'ANSWER'
Alex: 18.00, Jo: 18.00, Mia: 9.00, Sam: 18.00
ANSWER
