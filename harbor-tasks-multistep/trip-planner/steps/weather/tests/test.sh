#!/bin/bash
# Two scores per step: correct (expected facts present) and concise (answer under 300 chars).
A=/app/answer.txt
mkdir -p /logs/verifier
correct=1
[ -s "$A" ] || correct=0
grep -qi "paris" "$A" || correct=0
grep -qiE "72|sunny" "$A" || correct=0
len=$(wc -c < "$A" 2>/dev/null || echo 0)
concise=$([ "$len" -le 300 ] && echo 1 || echo 0)
echo "answer ($len chars): $(cat "$A" 2>/dev/null)"
printf '{"reward": %s, "correct": %s, "concise": %s}\n' "$correct" "$correct" "$concise" > /logs/verifier/reward.json
