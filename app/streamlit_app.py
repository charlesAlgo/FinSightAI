"""FinSight AI - Streamlit front end.

Real model:  streamlit run app/streamlit_app.py      (Ollama must be running)
No model:    FINSIGHT_FAKE=1 streamlit run app/streamlit_app.py
"""

import time

import streamlit as st
from backend import run_research_detailed, source_info

st.set_page_config(page_title="FinSight AI", page_icon="📊")
st.title("FinSight AI")
st.caption("Research assistant for chequing account questions, built on one FCAC article.")

with st.sidebar:
    st.subheader("Source")
    try:
        st.write(source_info())
    except Exception as err:  # e.g. the snapshot could not be loaded
        st.error(f"Knowledge base not available: {err}")
    st.subheader("Try")
    st.markdown(
        "- What should I compare when researching a fixed monthly chequing "
        "package and a pay-per-transaction account?\n"
        "- What is the exact monthly fee at a named bank today?\n"
        "- Which bank stock should I buy?"
    )


# ---------------------------------------------------------------------------
# 1. Input. The form stops a run from starting while the user is typing.
# ---------------------------------------------------------------------------
with st.form("ask"):
    question = st.text_area("Your question", height=100)
    submitted = st.form_submit_button("Ask")

# ---------------------------------------------------------------------------
# 2. Run once, remember the result in session_state (Streamlit reruns this
#    whole file on every interaction).
# ---------------------------------------------------------------------------
if submitted:
    if not question.strip():
        st.warning("Please type a question first.")
    else:
        with st.spinner("Researching... local model runs may take several minutes."):
            start = time.perf_counter()
            try:
                response, trace = run_research_detailed(question)
                st.session_state["response"] = response
                st.session_state["trace"] = trace
                st.session_state["error"] = None
            except Exception as err:  # NFR-09: the UI never crashes
                st.session_state["response"] = None
                st.session_state["trace"] = []
                st.session_state["error"] = str(err) or type(err).__name__
            st.session_state["seconds"] = time.perf_counter() - start
            st.session_state["question"] = question


def show_citations(citations) -> None:
    for c in citations:
        title = c.heading_path or "(heading missing)"
        if c.source_url:
            st.markdown(f"**[{title}]({c.source_url})**")
        else:
            st.markdown(f"**{title}** · source link missing")
        st.caption(f"Chunk `{c.chunk_id}` · snapshot {c.snapshot_date or 'date missing'}")


# ---------------------------------------------------------------------------
# 3. Show the result
# ---------------------------------------------------------------------------
if st.session_state.get("error"):
    st.error(f"The research run failed: {st.session_state['error']}")
    st.caption("Check that Ollama is running and LLM_BASE_URL in .env is correct.")

response = st.session_state.get("response")
if response is not None:
    st.markdown(f"#### {st.session_state['question']}")
    st.caption(f"Finished in {st.session_state['seconds']:.1f} s · status: {response.status}")
    st.info("General information only, not financial advice.", icon="ℹ️")  # NFR-10

    if response.status == "released":
        st.subheader("Answer")
        st.write(response.answer_text)

    else:  # "limited": a normal outcome, not an error
        st.subheader("What I could not answer")
        for item in response.limitations:
            st.warning(item, icon="🔎")
        if response.answer_text:
            st.subheader("What the reviewer verified")
            st.write(response.answer_text)

    if response.citations:
        st.subheader("Sources")
        show_citations(response.citations)

    # Trace is separate from the frozen FinalResponse schema.
    trace = st.session_state.get("trace", [])
    if trace:
        with st.expander("Run trace"):
            for i, step in enumerate(trace, 1):
                st.write(f"{i}. {step}")
