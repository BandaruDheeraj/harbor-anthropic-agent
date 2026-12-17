import os

# Phoenix tracing: send this agent's live OTel traces to the local Phoenix server.
os.environ.setdefault("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006")

from phoenix.otel import register

tracer_provider = register(
    project_name=os.getenv("PHOENIX_PROJECT_NAME", "test-anthropic-agent"),
    auto_instrument=True,  # picks up openinference-instrumentation-anthropic
)

import anthropic

# open_telemetry=False: the OpenInference instrumentor traces calls; skip the SDK's
# own spans (anthropic>=1.14.0) so calls aren't duplicated in Phoenix.
client = anthropic.Anthropic(open_telemetry=False)

MODEL = "claude-sonnet-4-6"

tools = [
    {
        "name": "get_weather",
        "description": "Get the current weather for a city.",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "The city name"}
            },
            "required": ["city"],
        },
    },
    {
        "name": "calculate",
        "description": "Evaluate a math expression.",
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Math expression to evaluate"}
            },
            "required": ["expression"],
        },
    },
]


def get_weather(city: str) -> str:
    return f"The weather in {city} is sunny and 72°F."


def calculate(expression: str) -> str:
    try:
        result = eval(expression, {"__builtins__": {}})
        return str(result)
    except Exception as e:
        return f"Error: {e}"


tool_map = {"get_weather": get_weather, "calculate": calculate}


def run_agent_with_turns(user_message: str, model: str = MODEL, system: str | None = None):
    """Run the tool loop. Returns (final_text, turns).

    Each turn is {"response": anthropic Message, "tool_results": list[dict]}.
    The Harbor wrapper uses the turns to build an ATIF trajectory.
    """
    messages = [{"role": "user", "content": user_message}]
    turns = []

    while True:
        response = client.messages.create(
            model=model,
            max_tokens=1024,
            tools=tools,
            messages=messages,
            **({"system": system} if system else {}),
        )

        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = tool_map[block.name](**block.input)
                    print(f"Tool call: {block.name}({block.input}) -> {result}")
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    })
            turns.append({"response": response, "tool_results": tool_results})
            messages.append({"role": "user", "content": tool_results})
        else:
            turns.append({"response": response, "tool_results": []})
            text = "".join(b.text for b in response.content if hasattr(b, "text"))
            return text, turns


def run_agent(user_message: str):
    return run_agent_with_turns(user_message)[0]


if __name__ == "__main__":
    answer = run_agent("What's the weather in Berlin? Also, what is 144 ** 0.5?")
    print("\nFinal answer:", answer)
