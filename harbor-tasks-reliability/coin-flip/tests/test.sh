#!/bin/bash
# Nondeterministic demo task: reward 1 only when the model chose heads.
A=/app/answer.txt
mkdir -p /logs/verifier
ok=0
grep -qi "heads" "$A" && ! grep -qi "tails" "$A" && ok=1
echo "answer: $(cat "$A" 2>/dev/null)"
echo $ok > /logs/verifier/reward.txt
