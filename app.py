"""Web interface.  Run:  streamlit run app.py"""

import streamlit as st

from copilot import config
from copilot.agent import run_agent, template_draft
from copilot.answer import answer
from copilot.approvals import decide, pending_drafts
from copilot.documents import load_all_documents
from copilot.search import BM25Index

st.set_page_config(page_title="Manufacturing Quality Copilot", layout="wide")


@st.cache_resource
def get_index():
    return BM25Index(load_all_documents())


index = get_index()
st.title("Manufacturing Quality Copilot")
st.caption(f"{len(index.documents):,} FDA device recall records (2020-2026) and 21 CFR Part 820. "
           + ("Answers written by Claude." if config.LLM_ENABLED else
              "No API key set: showing the best matching records instead of a written answer."))

ask_tab, capa_tab, review_tab = st.tabs(["Ask", "Draft a CAPA", "Review drafts"])

with ask_tab:
    question = st.text_input("Question", "Why do sterile barrier pouches fail their seals?")
    if st.button("Ask") and question:
        result = answer(question, index)
        st.markdown(result["answer"])
        if result["invalid_citations"]:
            st.error(f"Citations not found in the sources: {result['invalid_citations']}")
        if result["blocked"]:
            st.warning(f"Left out {len(result['blocked'])} source(s) that looked like prompt injection.")
        for doc in result["sources"]:
            with st.expander(doc["title"]):
                st.text(doc["text"])

with capa_tab:
    issue = st.text_area("Describe the issue seen on the line",
                         "Seal strength failures found on the pouch sealer for a sterile catheter kit.")
    if st.button("Create draft") and issue:
        if config.LLM_ENABLED:
            draft_id, steps = run_agent(issue, index)
            for step in steps:
                st.text(step)
        else:
            draft_id = template_draft(issue, index)
        st.success(f"Draft {draft_id} saved. A person must approve it in 'Review drafts'."
                   if draft_id else "No relevant records found, no draft created.")

with review_tab:
    reviewer = st.text_input("Your name (recorded in the audit log)")
    drafts = pending_drafts()
    if not drafts:
        st.info("No drafts waiting for review.")
    for d in drafts:
        with st.expander(f"{d['id']}: {d['title']}"):
            st.json(d)
            comment = st.text_input("Comment", key=f"c-{d['id']}")
            col1, col2 = st.columns(2)
            if col1.button("Approve", key=f"a-{d['id']}", disabled=not reviewer):
                decide(d["id"], reviewer, approve=True, comment=comment)
                st.rerun()
            if col2.button("Reject", key=f"r-{d['id']}", disabled=not reviewer):
                decide(d["id"], reviewer, approve=False, comment=comment)
                st.rerun()
