# Manufacturing Quality Copilot

An assistant for quality engineers in medical device manufacturing. It answers questions from **real FDA recall records** and the **FDA Quality System Regulation (21 CFR Part 820)**. Every answer points to its source. It says so when the records do not answer the question. It can draft a CAPA (corrective and preventive action) that **a person must approve** before it counts.

![Ask tab](docs/ask-screenshot.jpg)

## What it does

| Feature | How |
|---|---|
| Search 6,507 distinct recall problems (18,468 FDA recall records, 2020-2026) and 31 regulation sections | BM25 keyword search, written out in full in `copilot/search.py` |
| Cited answers | Claude answers only from the retrieved sources and cites each claim as `[Z-1234-2024]` or `[21 CFR 820.100]`. Every citation is checked against the sources actually given. |
| Says "not found" | If the best source matches too little of the question, the copilot replies "The records do not answer this question." |
| CAPA agent with human approval | Claude uses three tools (search recalls, read regulation, save draft). It can only save a *draft*. A named reviewer approves or rejects it, and every step goes to an append-only audit log. |
| Guardrails | Sources that look like prompt injection are left out; phone numbers and e-mails are masked; personal fields from openFDA (contact name, phone, address) are never downloaded. The agent cannot cite recall numbers that do not exist. |
| Works without an API key | Search, citations, "not found", template CAPA drafts and the approval flow all run offline. Claude adds the written answers and the agent. |

## Results (evaluation set, `python -m eval.run_eval`)

The 40 recall questions were written by reading 40 randomly chosen recalls (random seed 7) and describing each problem in other words. Ten regulation questions and ten off-topic questions complete the set.

| Metric | Result |
|---|---|
| Correct record among the 5 sources shown (hit@5), 50 answerable questions | **45 / 50 (90%)** |
| Mean reciprocal rank | 0.85 |
| Off-topic questions correctly answered "not found" | 8 / 10 |
| Answerable questions wrongly answered "not found" | 2 / 50 |
| Search time per question | about 0.01 s |
| Unit tests | 10 passing |

Honest notes:
- The "not found" thresholds were chosen by looking at this same question set, so the refusal numbers are optimistic. A new set of questions would be a fairer test.
- The misses are vocabulary gaps that keyword search cannot bridge: "latex" vs "natural rubber band", "parathyroid hormone" vs "PTH". Adding embedding search next to BM25 is the obvious next step.
- Two regulation questions (complaint files, nonconforming product) lose to recall records that use the same words.
- The Claude part (`--llm`) has not been run yet: no API key was set when this was built. When it is run, add the results here: share of answers with only valid citations, correct refusals, cost and time per question (logged in `logs/llm_calls.jsonl`).

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m copilot.download          # about 1 minute, 35 MB from openFDA and eCFR
python -m pytest -q                 # unit tests
python -m eval.run_eval             # evaluation
streamlit run app.py                # web app on http://localhost:8501
```

Command line:

```bash
python -m copilot.cli ask "Why do sterile barrier pouches fail their seals?"
python -m copilot.cli capa "Seal strength failures on the pouch sealer for a sterile catheter kit"
python -m copilot.cli drafts
python -m copilot.cli approve CAPA-1A2B3C4D --by "Your Name" --comment "Checked against batch records"
```

With Claude: `export ANTHROPIC_API_KEY=...` before running. The model is set in `copilot/config.py`. Each call's tokens, time and cost are logged.

Docker: `docker build -t quality-copilot . && docker run -p 8501:8501 -e ANTHROPIC_API_KEY quality-copilot`

## How the code is organised

```
copilot/
  config.py      paths and settings
  download.py    gets the recalls (openFDA API) and Part 820 (eCFR API)
  documents.py   turns records into searchable documents; merges duplicates of one recall event
  search.py      BM25 search and the "how much of the question is covered" score
  answer.py      search -> not-found check -> guardrails -> Claude or extractive answer -> citation check
  agent.py       the CAPA agent: a hand-written tool loop, plus an offline template draft
  approvals.py   drafts, approve/reject, audit log
  guardrails.py  prompt-injection and personal-data checks
  llm.py         the only file that calls Claude; logs cost and time
  cli.py         command line
app.py           Streamlit web app
eval/            question set and evaluation script
tests/           unit tests on small hand-made documents
```

## Why these design choices

- **Keyword search first.** BM25 is fast, explainable and strong on exact terms like part names and section numbers. It is easy to show why a record ranked first.
- **The model only writes; the data decides.** The answer must cite retrieved sources. A citation that is not among them is flagged. In a regulated plant an answer you cannot trace is worse than no answer.
- **A person approves every CAPA.** The agent drafts and a named person decides. The append-only log records who decided what and when, which is the idea behind 21 CFR Part 11 audit trails.
- **Part 820 as of 1 January 2025.** FDA replaced the Quality System Regulation with the QMSR (aligned with ISO 13485) on 2 February 2026. Historical recalls and warning letters refer to the older numbered sections, so this project uses that version.

## Data and licence

- FDA device recalls: [openFDA](https://open.fda.gov/apis/device/recall/), US government data, public domain. openFDA asks users not to rely on it for medical decisions.
- 21 CFR Part 820: [eCFR](https://www.ecfr.gov), public domain.
- Code: MIT.

Built with AI-assisted development (Claude Code).
