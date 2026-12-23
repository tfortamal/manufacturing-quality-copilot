"""Command line interface.

  python -m copilot.cli ask "Why are sterile pouches recalled?"
  python -m copilot.cli capa "Seal strength failures on pouch sealer line 3"
  python -m copilot.cli drafts
  python -m copilot.cli approve CAPA-1A2B3C4D --by "Tamal Das" --comment "Checked"
  python -m copilot.cli reject  CAPA-1A2B3C4D --by "Tamal Das" --comment "Wrong cause"
"""

import argparse

from copilot import config
from copilot.agent import run_agent, template_draft
from copilot.answer import answer
from copilot.approvals import decide, pending_drafts
from copilot.documents import load_all_documents
from copilot.search import BM25Index


def main():
    parser = argparse.ArgumentParser(description="Manufacturing quality copilot")
    sub = parser.add_subparsers(dest="command", required=True)
    ask = sub.add_parser("ask")
    ask.add_argument("question")
    capa = sub.add_parser("capa")
    capa.add_argument("issue")
    sub.add_parser("drafts")
    for name in ("approve", "reject"):
        p = sub.add_parser(name)
        p.add_argument("draft_id")
        p.add_argument("--by", required=True)
        p.add_argument("--comment", default="")
    args = parser.parse_args()

    if args.command == "drafts":
        for d in pending_drafts():
            print(f"{d['id']}  {d['title']}  (by {d['created_by']}, {d['created_at']})")
        return
    if args.command in ("approve", "reject"):
        d = decide(args.draft_id, args.by, approve=args.command == "approve", comment=args.comment)
        print(f"{d['id']} {d['status']} by {d['reviewed_by']}")
        return

    index = BM25Index(load_all_documents())
    if args.command == "ask":
        result = answer(args.question, index)
        print(result["answer"])
        if result["blocked"]:
            print(f"\n(Left out {len(result['blocked'])} source(s) that looked like prompt injection.)")
        if result["invalid_citations"]:
            print(f"\nWarning: citations not in the sources: {result['invalid_citations']}")
    elif args.command == "capa":
        if config.LLM_ENABLED:
            draft_id, steps = run_agent(args.issue, index)
            print("\n".join(steps))
        else:
            draft_id = template_draft(args.issue, index)
        print(f"\nDraft: {draft_id or 'none (no relevant records found)'}")


if __name__ == "__main__":
    main()
