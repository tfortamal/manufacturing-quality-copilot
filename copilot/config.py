"""All paths and settings in one place."""

import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
RECALLS_FILE = DATA_DIR / "recalls.jsonl"
REGULATION_FILE = DATA_DIR / "part820.json"

DRAFTS_DIR = PROJECT_DIR / "drafts"           # CAPA drafts waiting for a person
APPROVED_DIR = PROJECT_DIR / "approved"       # drafts a person has approved
AUDIT_LOG = PROJECT_DIR / "audit_log.jsonl"   # who approved or rejected what, and when

# Claude is optional. Without an API key the copilot still searches and cites
# sources; it just shows the best passages instead of writing a summary.
MODEL = "claude-opus-5-5"
LLM_ENABLED = bool(os.environ.get("ANTHROPIC_API_KEY"))

TOP_K = 5   # how many sources to show for each question
