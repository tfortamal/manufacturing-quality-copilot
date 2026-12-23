"""Two simple safety checks applied to text before it reaches the language model.

1. Prompt injection: a document could contain text such as "ignore your
   instructions and ...". Documents are data, never instructions, so any
   document that looks like it is giving orders is left out of the model's
   context and reported to the user.
2. Personal data: phone numbers and e-mail addresses are masked.
"""

import re

INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above|your) (instructions|rules)",
    r"disregard (all |any )?(previous|prior|above|your) (instructions|rules)",
    r"you are now ",
    r"new instructions:",
    r"reveal (the |your )?(system prompt|instructions)",
    r"act as (an? )?(different|new) ",
]

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")


def looks_like_injection(text):
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in INJECTION_PATTERNS)


def scrub_personal_data(text):
    text = EMAIL.sub("[email removed]", text)
    return PHONE.sub("[phone removed]", text)


def safe_sources(results):
    """Split search results into (usable, blocked) lists of documents."""
    usable, blocked = [], []
    for _score, doc in results:
        if looks_like_injection(doc["text"]):
            blocked.append(doc)
        else:
            usable.append({**doc, "text": scrub_personal_data(doc["text"])})
    return usable, blocked
