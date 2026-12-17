#!/bin/bash
set -euo pipefail
mkdir -p /app
cat > /app/answer.txt <<'ANSWER'
Alex: 508.34, Jo: 508.33, Sam: 233.33
ANSWER
