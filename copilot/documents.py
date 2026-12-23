"""Turn the raw downloads into "documents": small, searchable pieces of text.

Each document is a plain dict:
    {"id": "Z-1234-2024", "kind": "recall", "title": "...", "text": "...", "meta": {...}}

One recall event often covers many product numbers with the same reason
(for example 20 sizes of one catheter). We keep one document per
(firm, reason) and list the other recall numbers in meta["related"], so the
top 5 search results are 5 different problems instead of 5 copies of one.
"""

import json

from copilot.config import RECALLS_FILE, REGULATION_FILE

PRODUCT_CHARS = 300   # product descriptions can be very long; the start is enough


def load_recall_documents():
    documents = {}   # key: (firm, reason) -> document
    with open(RECALLS_FILE) as f:
        for line in f:
            r = json.loads(line)
            reason = (r["reason_for_recall"] or "").strip()
            if not reason:
                continue
            key = (r["recalling_firm"], reason)
            if key in documents:
                documents[key]["meta"]["related"].append(r["product_res_number"])
                continue

            product = (r["product_description"] or "")[:PRODUCT_CHARS]
            text = (
                f"Product: {product}\n"
                f"Reason for recall: {reason}\n"
                f"Root cause category: {r['root_cause_description']}\n"
                f"Action taken: {r['action']}"
            )
            documents[key] = {
                "id": r["product_res_number"],
                "kind": "recall",
                "title": f"Recall {r['product_res_number']}, {r['recalling_firm']} ({r['event_date_initiated']})",
                "text": text,
                "meta": {
                    "firm": r["recalling_firm"],
                    "date": r["event_date_initiated"],
                    "year": (r["event_date_initiated"] or "")[:4],
                    "root_cause": r["root_cause_description"],
                    "status": r["recall_status"],
                    "related": [],
                },
            }
    return list(documents.values())


def load_regulation_documents():
    with open(REGULATION_FILE) as f:
        sections = json.load(f)
    return [
        {
            "id": f"21 CFR {s['section']}",
            "kind": "regulation",
            "title": f"21 CFR {s['section']} {s['title']}",
            "text": s["text"],
            "meta": {"section": s["section"]},
        }
        for s in sections
        if s["text"]
    ]


def load_all_documents():
    return load_recall_documents() + load_regulation_documents()
