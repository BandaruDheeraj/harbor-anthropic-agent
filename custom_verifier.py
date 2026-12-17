"""Harbor custom verifier (replaces tests/test.sh) for the harbor-tasks dataset.

Reads /app/answer.txt from the sandbox and compares it to the task's
tests/expected.json reference with three scores:
  reward       1 if every number in the reference appears in the answer
  overlap      word-overlap ratio with the reference (0-1)
  length_ok    1 if the answer is <= max_chars

    harbor run -p ./harbor-tasks ... --verifier custom_verifier:AnswerVerifier \
        --verifier-kwarg max_chars=200
"""

import json
import re
from typing import Any

from harbor.models.verifier.result import VerifierResult
from harbor.verifier.base import BaseVerifier


def _words(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9.]+", s.lower()))


class AnswerVerifier(BaseVerifier):
    def __init__(self, *, max_chars: int | str = 300, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.max_chars = int(max_chars)

    async def verify(self) -> VerifierResult:
        res = await self.environment.exec(command="cat /app/answer.txt 2>/dev/null || true")
        answer = (res.stdout or "").strip()
        expected_path = self.task.paths.task_dir / "tests" / "expected.json"
        reference = json.loads(expected_path.read_text())
        if not isinstance(reference, str):
            reference = json.dumps(reference)

        numbers = re.findall(r"\d+(?:\.\d+)?", reference)
        found = all(re.search(rf"\b{re.escape(n.split('.')[0])}\b", answer) for n in numbers)
        ref_words = _words(reference)
        overlap = len(ref_words & _words(answer)) / len(ref_words) if ref_words else 0.0

        self.logger.info(f"answer={answer!r} reference={reference!r}")
        return VerifierResult(
            rewards={
                "reward": int(bool(answer) and found),
                "overlap": round(overlap, 3),
                "length_ok": int(len(answer) <= self.max_chars),
            }
        )
