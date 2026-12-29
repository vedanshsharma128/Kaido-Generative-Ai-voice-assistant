"""Agent loop: the model picks a tool, sees the result, then decides the next step."""
import re

import eel
import ollama

from engine import tools
from engine.config import ASSISTANT_NAME, OLLAMA_MODEL, OLLAMA_NUM_GPU

MAX_STEPS = 5

SYSTEM_PROMPT = (
    f"You are {ASSISTANT_NAME}, a concise desktop voice assistant on a Windows computer. "
    "Use a tool whenever the user asks you to do something on the computer or needs live "
    "information from it. For several requests, call each tool in turn. "
    "Only say something was done if a tool result says so. If no tool can do it, say you "
    "cannot. You cannot send messages or make calls here. "
    "Reply in one or two plain sentences without markdown."
)

_REFUSAL = re.compile(r"\b(?:can(?:not|'t)|unable to|don't have|do not have|not able to)\b", re.I)
_history = []
_force_cpu = OLLAMA_NUM_GPU == 0


def _error_message(error):
    if isinstance(error, ConnectionError):
        return "Ollama is not running. Start Ollama and try again."
    if isinstance(error, ollama.ResponseError):
        if error.status_code == 404:
            return f"The model {OLLAMA_MODEL} is not installed. Run: ollama pull {OLLAMA_MODEL}"
        return f"Ollama returned an error: {error.error}"
    return f"The language model request failed: {error}"


def _is_gpu_error(error):
    text = str(error).lower()
    return error.status_code == 500 or "cuda" in text or "memory" in text


def _chat(messages):
    global _force_cpu

    def ask():
        options = {"num_predict": 400, "temperature": 0.2}
        if _force_cpu:
            options["num_gpu"] = 0
        elif OLLAMA_NUM_GPU > 0:
            options["num_gpu"] = OLLAMA_NUM_GPU
        return ollama.chat(model=OLLAMA_MODEL, messages=messages, tools=tools.schemas(),
                           options=options, keep_alive="15m")

    try:
        return ask()
    except ollama.ResponseError as e:
        if _force_cpu or not _is_gpu_error(e):
            raise
        print(f"Ollama GPU error, retrying on CPU: {e}")
        _force_cpu = True
        return ask()


def run(user_input):
    """Carry out the request and return the reply to show and speak."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, *_history,
                {"role": "user", "content": user_input}]
    results = []
    reply = ""

    try:
        eel.DisplayMessage("Thinking...")
        for _ in range(MAX_STEPS):
            message = _chat(messages).message
            if not message.tool_calls and _history and not results:
                # A small model copies its own earlier answers, including wrong refusals.
                # Ask again without them, and use that only if it picks a tool.
                clean = [messages[0], messages[-1]]
                retry = _chat(clean).message
                if retry.tool_calls:
                    messages, message = clean, retry
            if not message.tool_calls:
                reply = (message.content or "").strip()
                break
            messages.append(message)
            for call in message.tool_calls:
                name, arguments = call.function.name, dict(call.function.arguments or {})
                print(f"tool: {name} {arguments}")
                result = tools.run(name, arguments)
                print(f"  -> {result}")
                results.append(result)
                messages.append({"role": "tool", "tool_name": name, "content": result})
    except Exception as e:
        print(f"Agent error: {e}")
        # Report anything that already happened before the failure.
        return " ".join([*results, _error_message(e)])

    reply = reply or " ".join(results) or "I could not finish that."
    # A remembered refusal makes the model refuse the same thing again.
    if not _REFUSAL.search(reply):
        _history.extend([{"role": "user", "content": user_input}, {"role": "assistant", "content": reply}])
        del _history[:-20]
    return reply
