"""Measure how well the copilot finds the right sources and refuses when it should.

  python -m eval.run_eval            # retrieval + refusal (free, no API key needed)
  python -m eval.run_eval --llm      # also checks Claude's answers (needs ANTHROPIC_API_KEY, costs money)

Questions live in eval/questions.jsonl. Each one lists the record(s) that
answer it; an empty list means the records cannot answer it and the copilot
should say so. The recall questions were written by reading 40 randomly
sampled recalls (seed 7) and describing each problem in different words.

Metrics:
  - hit@5: the question is not refused and the expected record is among the 5 sources shown
  - MRR: 1 / (position of the expected record), averaged; 1.0 means always first
  - correct refusals: unanswerable questions that got "the records do not answer"
  - false refusals: answerable questions wrongly refused
  - with --llm: share of answers whose every citation is one of the given sources
"""

import argparse
import json
from pathlib import Path

from copilot import config
from copilot.answer import NOT_FOUND, answer, check_citations, is_relevant
from copilot.documents import load_all_documents
from copilot.search import BM25Index

QUESTIONS = Path(__file__).parent / "questions.jsonl"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", action="store_true", help="also evaluate Claude's written answers")
    args = parser.parse_args()

    index = BM25Index(load_all_documents())
    questions = [json.loads(line) for line in open(QUESTIONS)]
    answerable = [q for q in questions if q["expected"]]
    unanswerable = [q for q in questions if not q["expected"]]

    hits, reciprocal_ranks, false_refusals, misses = 0, [], 0, []
    for q in answerable:
        results = index.search(q["question"], top_k=config.TOP_K)
        ids = [d["id"] for _s, d in results]
        refused = not is_relevant(q["question"], results, index)
        false_refusals += refused
        # A refused question shows no sources, so it cannot count as a hit.
        rank = next((i + 1 for i, doc_id in enumerate(ids) if doc_id in q["expected"] and not refused), None)
        if rank:
            hits += 1
            reciprocal_ranks.append(1 / rank)
        else:
            reciprocal_ranks.append(0)
            misses.append(q["question"])

    correct_refusals = sum(not is_relevant(q["question"], index.search(q["question"]), index)
                           for q in unanswerable)

    print(f"Answerable questions:   {len(answerable)}")
    print(f"  hit@5:                {hits}/{len(answerable)} = {hits / len(answerable):.0%}")
    print(f"  MRR:                  {sum(reciprocal_ranks) / len(reciprocal_ranks):.2f}")
    print(f"  false refusals:       {false_refusals}")
    print(f"Unanswerable questions: {len(unanswerable)}")
    print(f"  correct refusals:     {correct_refusals}/{len(unanswerable)}")
    if misses:
        print("Missed:")
        for m in misses:
            print("  -", m)

    if args.llm:
        if not config.LLM_ENABLED:
            raise SystemExit("Set ANTHROPIC_API_KEY to run the --llm evaluation.")
        clean, refused_ok = 0, 0
        for q in answerable:
            result = answer(q["question"], index)
            _valid, invalid = check_citations(result["answer"], result["sources"])
            clean += not invalid
        for q in unanswerable:
            refused_ok += answer(q["question"], index)["answer"] == NOT_FOUND
        print(f"LLM answers with only valid citations: {clean}/{len(answerable)}")
        print(f"LLM correct refusals:                  {refused_ok}/{len(unanswerable)}")


if __name__ == "__main__":
    main()
