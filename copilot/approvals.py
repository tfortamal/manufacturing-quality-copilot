"""CAPA drafts and the human approval step.

Nothing the assistant writes becomes a record on its own. A draft is saved to
drafts/, a person reads it, and approves or rejects it. Every decision is
appended to audit_log.jsonl (who, what, when, why) and the log is never
rewritten, which is the idea behind audit trails in regulated plants
(21 CFR Part 11).
"""

import json
import uuid
from datetime import datetime, timezone

from copilot.config import APPROVED_DIR, AUDIT_LOG, DRAFTS_DIR

DRAFT_FIELDS = ["title", "issue", "probable_root_cause", "regulation_sections",
                "similar_recalls", "suggested_actions"]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log_event(event):
    with open(AUDIT_LOG, "a") as log:
        log.write(json.dumps({"time": now(), **event}) + "\n")


def save_draft(fields, created_by):
    """Save a draft and return its ID. created_by is 'assistant' or 'template'."""
    DRAFTS_DIR.mkdir(exist_ok=True)
    draft_id = "CAPA-" + uuid.uuid4().hex[:8].upper()
    draft = {"id": draft_id, "status": "awaiting approval", "created_by": created_by,
             "created_at": now(), **{k: fields.get(k, "") for k in DRAFT_FIELDS}}
    (DRAFTS_DIR / f"{draft_id}.json").write_text(json.dumps(draft, indent=2))
    log_event({"action": "draft_created", "draft": draft_id, "by": created_by})
    return draft_id


def pending_drafts():
    if not DRAFTS_DIR.exists():
        return []
    return [json.loads(p.read_text()) for p in sorted(DRAFTS_DIR.glob("CAPA-*.json"))]


def decide(draft_id, reviewer, approve, comment=""):
    """Approve or reject a pending draft. A reviewer name is required."""
    if not reviewer.strip():
        raise ValueError("A reviewer name is required.")
    path = DRAFTS_DIR / f"{draft_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"No pending draft {draft_id}")
    draft = json.loads(path.read_text())
    draft.update(status="approved" if approve else "rejected",
                 reviewed_by=reviewer, reviewed_at=now(), review_comment=comment)
    if approve:
        APPROVED_DIR.mkdir(exist_ok=True)
        (APPROVED_DIR / f"{draft_id}.json").write_text(json.dumps(draft, indent=2))
    path.unlink()
    log_event({"action": "approved" if approve else "rejected", "draft": draft_id,
               "by": reviewer, "comment": comment})
    return draft
