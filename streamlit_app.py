"""Standalone portfolio demo. No API client, database or remote summarizer."""
import streamlit as st

from processing import clean, extract, local_summary
from train import ROOT, classify, dataset, fit

st.set_page_config(page_title="Grievance desk · Portfolio", layout="wide")
LIMIT = 600
PAGES = {
    "Willow Court": "water.png",
    "Cloud Bridge": "roads.png",
    "Pebble Hall": "sanitation.png",
    "Plum Lane": "electricity.png",
}
state = st.session_state


@st.cache_resource
def trained_model():
    return fit(*dataset())


def clear_case():
    for key in ("draft", "result", "choice", "review"):
        state.pop(key, None)


st.caption("CIVIC SERVICES   /   INTERACTIVE PORTFOLIO")
st.title("Grievance desk")
st.warning("Fictional examples only. Never enter real grievances, personal information or IDs. "
           "Hosted processing is not private. This session is temporary and may disappear on reload.")
st.caption("One case per session · No uploaded files · No external LLM · No case database")

left, right = st.columns(2, gap="large")
with left:
    st.subheader("1 · Read a fictional page")
    selection = st.selectbox("Sample location", list(PAGES), on_change=clear_case)
    page = (ROOT / "samples" / PAGES[selection]).read_bytes()
    st.image(page)
    if st.button("Run OCR and replace draft"):
        try:
            with st.spinner("Reading the sample with Tesseract…"):
                draft = extract(page)
        except ValueError:
            st.error("OCR unavailable. Type a fictional complaint in the draft to continue.")
        else:
            clear_case()
            state.draft = draft[:LIMIT]
    st.caption("OpenCV converts the page to black and white. Tesseract reads the printed English text.")

with right:
    st.subheader("2 · Check or invent the text")
    draft = st.text_area("Fictional draft", key="draft", max_chars=LIMIT, height=160,
                         placeholder="Try “A broken pipe has cut off the water supply.”")
    if state.get("result", {}).get("body") != draft:
        for key in ("result", "choice", "review"):
            state.pop(key, None)
    run, reset = st.columns(2)
    reset.button("Clear session", on_click=clear_case)
    if run.button("Classify", type="primary"):
        if len(draft) > LIMIT or not any(c.isalpha() for c in clean(draft)):
            st.error(f"Enter a fictional complaint containing words, up to {LIMIT} characters.")
        else:
            label, score = classify(trained_model(), draft)
            state.result = dict(body=draft, prediction=label, score=score, summary=local_summary(draft))

if "result" in state:
    result = state.result
    st.divider()
    a, b = st.columns(2, gap="large")
    with a:
        st.subheader("3 · Inspect the prediction")
        st.metric(result["prediction"], f"{result['score']:.1%}")
        if result["score"] < 0.55:
            st.warning("Low model score or no matching vocabulary. Review the original wording.")
        st.caption("Extractive summary · first two qualifying sentences")
        st.text(result["summary"])
    with b:
        st.subheader("4 · Review the case")
        options = [*trained_model().classes_.tolist(), "Other"]
        decision = st.selectbox("Confirm or override", options, index=None, key="choice")
        if st.button("Record decision", disabled=decision is None):
            state.review = decision
        if "review" in state:
            st.success(f"Reviewed as {state.review}. Original prediction: {result['prediction']}.")
        st.caption("Editing the draft or changing samples clears the prediction and review.")

with st.expander("How the classifier works"):
    st.write("TF-IDF weights words and word pairs. Logistic regression scores four categories "
             "using 48 synthetic examples. Scores are uncalibrated and do not measure OCR quality. "
             "The 55% flag is a review prompt. Unknown vocabulary returns Unclassified. "
             "Short summaries may omit important details.")
