"""The only file that talks to Claude.

Every call is logged to logs/llm_calls.jsonl with its latency, token counts
and cost, so the cost per question can be reported honestly.
"""

import json
import time
from datetime import datetime, timezone

import anthropic

from copilot.config import MODEL, PROJECT_DIR

LOG_FILE = PROJECT_DIR / "logs" / "llm_calls.jsonl"

# Claude Opus 5.5 prices in US dollars per million tokens (Dec 2026).
PRICE_INPUT = 4.00
PRICE_OUTPUT = 20.00

_client = None


def client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic()   # reads ANTHROPIC_API_KEY from the environment
    return _client


def call_claude(system, messages, tools=None, purpose="answer"):
    """Send one request to Claude and return the response message."""
    request = dict(
        model=MODEL,
        max_tokens=16000,
        system=system,
        messages=messages,
        output_config={"effort": "medium"},
        # If Claude declines a request for a safety reason, the API retries it
        # on a suitable fallback model instead of returning nothing.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if tools:
        request["tools"] = tools

    start = time.time()
    response = client().beta.messages.create(**request)
    seconds = time.time() - start

    usage = response.usage
    cost = (usage.input_tokens * PRICE_INPUT + usage.output_tokens * PRICE_OUTPUT) / 1_000_000
    LOG_FILE.parent.mkdir(exist_ok=True)
    with open(LOG_FILE, "a") as log:
        log.write(json.dumps({
            "time": datetime.now(timezone.utc).isoformat(),
            "purpose": purpose,
            "seconds": round(seconds, 2),
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "cost_usd": round(cost, 5),
            "stop_reason": response.stop_reason,
        }) + "\n")
    return response


def text_of(response):
    """Join the text blocks of a response (skipping thinking and tool blocks)."""
    return "".join(block.text for block in response.content if block.type == "text").strip()
