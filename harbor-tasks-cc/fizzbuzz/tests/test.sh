#!/bin/bash
# Programmatic check + RewardKit LLM judge (tests/quality.toml) -> /logs/verifier/reward.json
mkdir -p /logs/verifier
expected=$(python3 -c "print('\n'.join('FizzBuzz' if i%15==0 else 'Fizz' if i%3==0 else 'Buzz' if i%5==0 else str(i) for i in range(1,16)))")
actual=$(python3 /app/fizzbuzz.py 2>/dev/null)
correct=$([ "$actual" = "$expected" ] && echo 1 || echo 0)
echo "correct=$correct"
if ! command -v uvx >/dev/null; then curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null 2>&1; export PATH="$HOME/.local/bin:$PATH"; fi
uvx --python '>=3.12,<3.14' --from 'harbor-rewardkit==0.2.*' rewardkit /tests --output /logs/verifier/judge.json || echo '{}' > /logs/verifier/judge.json
python3 - "$correct" <<'EOF'
import json, sys
judge = json.load(open("/logs/verifier/judge.json"))
out = {"correct": int(sys.argv[1])}
out.update({f"judge_{k}": v for k, v in judge.items()})
out["reward"] = out["correct"]
json.dump(out, open("/logs/verifier/reward.json", "w"))
print(out)
EOF
