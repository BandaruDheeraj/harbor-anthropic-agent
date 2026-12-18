"""Harbor external agents wrapping agent.py.

The agent loop runs on the host (it only needs the Anthropic API). Its final
answer is written to /app/answer.txt in the task sandbox for the verifier, and
an ATIF trajectory is written to logs_dir/trajectory.json so the Phoenix Harbor
plugin (--plugin arize-phoenix) can upload it as the experiment run's trace.

Agents:
    harbor_agent:AnthropicToolAgent      tool-using agent from agent.py
    harbor_agent:TravelExpenseAgent      same, with the travel-expense system prompt
    harbor_agent:ReviewedToolAgent       same, then delegates to a "reviewer"
                                         subagent; the reviewer's run is embedded
                                         as an ATIF subagent trajectory

Usage:
    harbor run -p ./harbor-tasks -a harbor_agent:AnthropicToolAgent \
        -m anthropic/claude-sonnet-4-6 --plugin arize-phoenix --yes
"""

import asyncio
import json
import os
import shlex
from datetime import datetime, timezone
from pathlib import Path

from harbor.agents.base import BaseAgent
from harbor.agents.capabilities import AgentCapabilities
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext
from harbor.models.trajectories import (
    Agent,
    FinalMetrics,
    Metrics,
    Observation,
    ObservationResult,
    Step,
    ToolCall,
    Trajectory,
)
from harbor.models.trajectories.subagent_trajectory_ref import SubagentTrajectoryRef

import agent as tool_agent

ANSWER_PATH = "/app/answer.txt"
# Phoenix's Harbor plugin supports ATIF up to v1.7; Harbor defaults to v1.8.
ATIF_VERSION = "ATIF-v1.7"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# Anthropic list prices in USD per million tokens: input, output. Cache writes
# (5-minute TTL) cost 1.25x input and cache reads 0.1x input. Models not listed
# here get no cost, rather than a wrong one.
PRICES_PER_MTOK = {
    "claude-sonnet-4-6": (3.00, 15.00),
    "claude-opus-4-6": (5.00, 25.00),
    "claude-haiku-4-5": (1.00, 5.00),
}


def _cost_usd(model: str, usage) -> float | None:
    price = PRICES_PER_MTOK.get(model)
    if price is None:
        return None
    input_price, output_price = price
    return (
        usage.input_tokens * input_price
        + (usage.cache_creation_input_tokens or 0) * input_price * 1.25
        + (usage.cache_read_input_tokens or 0) * input_price * 0.1
        + usage.output_tokens * output_price
    ) / 1_000_000


class _Usage:
    def __init__(self, model: str):
        self.model = model
        self.prompt = self.completion = self.cached = 0
        self.cost: float | None = 0.0

    def add(self, usage) -> Metrics:
        cached = usage.cache_read_input_tokens or 0
        prompt = usage.input_tokens + cached + (usage.cache_creation_input_tokens or 0)
        cost = _cost_usd(self.model, usage)
        self.prompt += prompt
        self.completion += usage.output_tokens
        self.cached += cached
        self.cost = None if cost is None or self.cost is None else self.cost + cost
        return Metrics(
            prompt_tokens=prompt,
            completion_tokens=usage.output_tokens,
            cached_tokens=cached,
            cost_usd=cost,
        )


class AnthropicToolAgent(BaseAgent):
    capabilities = AgentCapabilities(atif=True)
    SYSTEM: str | None = None  # optional system prompt; set by subclasses

    def __init__(self, *args, system_prompt: str | None = None, **kwargs):
        """system_prompt (agent kwarg) overrides the class's system prompt."""
        super().__init__(*args, **kwargs)
        if system_prompt:
            self.SYSTEM = system_prompt

    @staticmethod
    def name() -> str:
        return "anthropic-tool-agent"

    def version(self) -> str | None:
        return "1.0.0"

    async def setup(self, environment: BaseEnvironment) -> None:
        pass

    def _maybe_inject_failure(self, instruction: str) -> None:
        """Opt-in failure injection for demoing retries/resume. Off unless env vars are set.

        DEMO_FAIL_ALWAYS=<substring>  raise for every attempt whose instruction contains it
        DEMO_FAIL_ONCE=<substring>    raise only on the first attempt of each trial
                                      (marker kept in DEMO_MARKER_DIR, outside the trial
                                      dir, because Harbor deletes the trial dir on retry)
        """
        always = os.getenv("DEMO_FAIL_ALWAYS")
        if always and always in instruction:
            raise RuntimeError(f"Injected failure (DEMO_FAIL_ALWAYS={always!r})")
        once = os.getenv("DEMO_FAIL_ONCE")
        if once and once in instruction:
            marker_dir = Path(os.getenv("DEMO_MARKER_DIR", "/tmp/harbor-demo-markers"))
            marker_dir.mkdir(parents=True, exist_ok=True)
            marker = marker_dir / self.logs_dir.parent.name
            if not marker.exists():
                marker.touch()
                raise RuntimeError(f"Injected first-attempt failure (DEMO_FAIL_ONCE={once!r})")

    def _model(self) -> str:
        model = self.model_name or tool_agent.MODEL
        return model.split("/", 1)[1] if "/" in model else model

    def _turn_steps(self, turns, model: str, usage: _Usage, first_id: int) -> list[Step]:
        steps = []
        for turn in turns:
            resp, results = turn["response"], turn["tool_results"]
            metrics = usage.add(resp.usage)
            calls = [
                ToolCall(tool_call_id=b.id, function_name=b.name, arguments=b.input)
                for b in resp.content
                if b.type == "tool_use"
            ]
            steps.append(
                Step(
                    step_id=first_id + len(steps),
                    timestamp=_now(),
                    source="agent",
                    model_name=model,
                    message="".join(b.text for b in resp.content if b.type == "text"),
                    tool_calls=calls or None,
                    observation=Observation(
                        results=[
                            ObservationResult(source_call_id=r["tool_use_id"], content=r["content"])
                            for r in results
                        ]
                    )
                    if results
                    else None,
                    metrics=metrics,
                )
            )
        return steps

    async def _finalize(self, instruction, answer, steps, model, usage):
        """Hook for subclasses. Returns (final_answer, subagent_trajectories)."""
        return answer, None

    async def run(
        self,
        instruction: str,
        environment: BaseEnvironment,
        context: AgentContext,
    ) -> None:
        self._maybe_inject_failure(instruction)
        model = self._model()
        usage = _Usage(model)
        steps = [Step(step_id=1, timestamp=_now(), source="user", message=instruction)]

        answer, turns = await asyncio.to_thread(
            tool_agent.run_agent_with_turns, instruction, model, self.SYSTEM
        )
        steps += self._turn_steps(turns, model, usage, first_id=2)
        answer, subagents = await self._finalize(instruction, answer, steps, model, usage)

        # Hand the answer to the verifier inside the sandbox.
        await environment.exec(
            command=f"mkdir -p /app && printf '%s\\n' {shlex.quote(answer)} > {ANSWER_PATH}"
        )

        trajectory = Trajectory(
            schema_version=ATIF_VERSION,
            session_id=getattr(self, "session_id", None),
            agent=Agent(
                name=self.name(),
                version=self.version(),
                model_name=model,
                tool_definitions=tool_agent.tools,
            ),
            steps=steps,
            final_metrics=FinalMetrics(
                total_prompt_tokens=usage.prompt,
                total_completion_tokens=usage.completion,
                total_cached_tokens=usage.cached,
                total_cost_usd=usage.cost,
                total_steps=len(steps),
            ),
            subagent_trajectories=subagents,
        )
        (self.logs_dir / "trajectory.json").write_text(
            json.dumps(trajectory.to_json_dict(), indent=2) + "\n"
        )

        context.n_input_tokens = usage.prompt
        context.n_cache_tokens = usage.cached
        context.n_output_tokens = usage.completion
        context.cost_usd = usage.cost
        context.metadata = {"answer": answer}

        # Flush live OTel spans before Harbor moves on to the verifier.
        tool_agent.tracer_provider.force_flush()


REVIEWER_PROMPT = (
    "You are a reviewer. Rewrite the draft answer below as one concise plain-text "
    "sentence (no markdown, no emoji). Keep every number and fact exactly.\n\n"
    "Question: {question}\n\nDraft answer: {draft}"
)


class ReviewedToolAgent(AnthropicToolAgent):
    """Tool agent plus a reviewer subagent, recorded as an embedded ATIF subagent."""

    @staticmethod
    def name() -> str:
        return "anthropic-tool-agent-reviewed"

    async def _finalize(self, instruction, answer, steps, model, usage):
        sub_id = "reviewer-1"
        prompt = REVIEWER_PROMPT.format(question=instruction.strip(), draft=answer)
        started = _now()
        resp = await asyncio.to_thread(
            tool_agent.client.messages.create,
            model=model,
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )
        reviewed = "".join(b.text for b in resp.content if b.type == "text").strip()
        metrics = usage.add(resp.usage)

        sub = Trajectory(
            schema_version=ATIF_VERSION,
            trajectory_id=sub_id,
            agent=Agent(name="reviewer", version="1.0.0", model_name=model),
            steps=[
                Step(step_id=1, timestamp=started, source="user", message=prompt),
                Step(step_id=2, timestamp=_now(), source="agent", model_name=model,
                     message=reviewed, metrics=metrics),
            ],
            final_metrics=FinalMetrics(
                total_prompt_tokens=metrics.prompt_tokens,
                total_completion_tokens=metrics.completion_tokens,
                total_cost_usd=metrics.cost_usd,
                total_steps=2,
            ),
        )
        call_id = "delegate-review-1"
        steps.append(
            Step(
                step_id=len(steps) + 1,
                timestamp=_now(),
                source="agent",
                message="Delegating final answer to the reviewer subagent.",
                llm_call_count=0,
                tool_calls=[ToolCall(tool_call_id=call_id, function_name="review",
                                     arguments={"draft": answer})],
                observation=Observation(results=[ObservationResult(
                    source_call_id=call_id,
                    content=reviewed,
                    subagent_trajectory_ref=[SubagentTrajectoryRef(trajectory_id=sub_id)],
                )]),
            )
        )
        return reviewed, [sub]


class TravelExpenseAgent(AnthropicToolAgent):
    """The tool agent with the travel-expense system prompt (harbor-tasks-travel)."""

    SYSTEM = (
        "You are a travel expense assistant. Use the calculate tool for arithmetic. "
        "Round money to 2 decimals and temperatures to 1 decimal. Reply in one or two "
        "plain sentences with no markdown."
    )

    @staticmethod
    def name() -> str:
        return "travel-expense-agent"
