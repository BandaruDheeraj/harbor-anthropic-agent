#!/bin/bash
# Reward 1 if the agent's answer (written to /app/answer.txt) contains the expected facts.
A=/app/answer.txt
mkdir -p /logs/verifier
ok=1
[ -s "$A" ] || ok=0
grep -qi "berlin" "$A" || ok=0
grep -qiE "72|sunny" "$A" || ok=0
grep -q "°F" "$A" || ok=0
echo "answer: $(cat "$A" 2>/dev/null)"
echo $ok > /logs/verifier/reward.txt
