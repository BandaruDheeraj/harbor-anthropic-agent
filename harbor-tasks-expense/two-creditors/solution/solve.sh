#!/bin/bash
set -euo pipefail
mkdir -p /app
cat > /app/answer.txt <<'ANSWER'
Sam -> Alex: 15.00, Sam -> Jo: 30.00
ANSWER
