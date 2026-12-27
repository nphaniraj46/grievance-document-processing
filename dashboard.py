import base64
import os
from collections import Counter

import httpx
import streamlit as st

st.set_page_config(page_title="Grievance desk", layout="wide")
state = st.session_state
api_port = int(os.getenv("GRIEVANCE_API_PORT", "8000"))


def request(route, payload=None):
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{api_port}", trust_env=False, timeout=35) as client:
            response = client.get(route) if payload is None else client.post(route, json=payload)
        if response.is_success:
            return response.json()
        detail = response.json().get("detail")
        st.error(detail if isinstance(detail, str) else "Invalid entry. Check the text length and image size.")
    except (httpx.HTTPError, ValueError):
        st.error("Cannot reach the local API or read its response. Check the Uvicorn terminal and refresh before resubmitting.")
    st.stop()


def refresh(message):
    state.notice = message
    st.rerun()


st.caption("CIVIC SERVICES   /   FICTIONAL DEMO")
st.title("Grievance desk")
st.write("AI-Powered Document Processing and Grievance Classification System")
st.info("Synthetic material only. Never enter personal information or identity documents.")
if "notice" in state:
    st.success(state.pop("notice"))
data = request("/cases")
items = data["items"]
labels = data["labels"]
threshold = 0.55
pending = [r for r in items if not r["decision"]]
metrics = st.columns(4)
for column, name, value in zip(metrics, ["All cases", "Awaiting review", "Low score · pending", "Reviewed"],
                               [len(items), len(pending), sum(r["confidence"] < threshold for r in pending),
                                len(items) - len(pending)]):
    column.metric(name, value, border=True)

intake, queue, insights = st.tabs(["New grievance", "Review queue", "Trends"])
with intake:
    if state.pop("clear_next", False):
        state.draft = ""
        state.origin = "Manual"
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("1 · Read a page")
        upload = st.file_uploader("Single PNG or JPEG · up to 5 MiB", type=["png", "jpg", "jpeg"])
        if upload:
            st.caption(upload.name)
        if st.button("Extract text and replace draft", disabled=not upload):
            with st.spinner("Reading locally…"):
                result = request("/ocr", {"data": base64.b64encode(upload.getvalue()).decode()})
            state.draft = result["text"]
            state.origin = "OCR"
            state.preview = upload.getvalue()
        if "preview" in state:
            st.caption("Source of current draft")
            st.image(state.preview)
    with right:
        st.subheader("2 · Check the text")
        st.caption("Correct OCR errors or type a fictional complaint directly. Only this draft is saved.")
        body = st.text_area("Grievance", key="draft", height=200, max_chars=6000)
        submit, clear = st.columns(2)
        if submit.button("Classify and save", type="primary", disabled=not body.strip()):
            row = request("/cases", {"text": body, "source": state.get("origin", "Manual")})
            state.clear_next = True
            state.pop("preview", None)
            refresh(f"Saved #{row['id']} · {row['prediction']} ({row['confidence']:.0%}). Open Review queue to verify.")
        if clear.button("Clear draft"):
            state.clear_next = True
            state.pop("preview", None)
            st.rerun()

with queue:
    st.caption("Every case needs review. Scores below 55% are flagged. Model probabilities are uncalibrated and can be wrong even at high scores.")
    a, b, c = st.columns(3)
    status = a.selectbox("Status", ["All", "Pending", "Reviewed"])
    category = b.selectbox("Current category", ["All", *labels, "Other", "Unclassified"])
    query = c.text_input("Find text or case number").strip().lower()
    low = st.checkbox("Only scores below 55%")
    selected = {r["id"]: r for r in items
                if status in ("All", "Reviewed" if r["decision"] else "Pending")
                and category in ("All", r["decision"] or r["prediction"])
                and (not low or r["confidence"] < threshold)
                and (query in r["body"].lower() or query == str(r["id"]))}
    if not selected:
        st.info("No matching cases. Adjust the filters or save a new grievance.")
    else:
        def title(i):
            row = selected[i]
            return f"#{i}  ·  {row['decision'] or row['prediction']}  ·  {row['created']} UTC  ·  {'Reviewed' if row['decision'] else 'Pending'}"

        i = st.selectbox(f"Case ({len(selected)} matching)", list(selected), format_func=title)
        r = selected[i]
        left, right = st.columns(2, gap="large")
        with left:
            st.subheader(f"#{i} · {r['source']} text")
            st.text(r["body"])
            st.markdown(f"**{r['method']} summary**")
            st.text(r["summary"])
            if data["configured"]:
                with st.expander("Optional external summary"):
                    st.warning("Sends the entire saved text above to OpenAI. Charges and provider retention may apply. Verify the result. Failure restores the local summary.")
                    with st.form(f"send-{i}", clear_on_submit=True):
                        consent = st.checkbox(f"I authorize sending case #{i} text once.")
                        if st.form_submit_button("Send text to OpenAI"):
                            if consent:
                                result = request(f"/cases/{i}/summary", {"consent": True})
                                refresh(f"#{i} · LLM summary saved." if result["method"] == "LLM"
                                        else f"#{i} · External summary unavailable. Local summary used.")
                            else:
                                st.warning("Consent is required. Nothing sent.")
            else:
                st.caption("External summaries disabled. Local processing only.")
        with right:
            st.subheader("Reviewer decision")
            st.write(f"Original prediction · {r['prediction']} · {r['confidence']:.1%}")
            if r["confidence"] < threshold:
                st.warning("Low confidence or no vocabulary match. Check the full text.")
            if r["reviewed"]:
                st.caption(f"Last reviewed {r['reviewed']} UTC")
            options = [*labels, "Other"]
            with st.form(f"review-{i}"):
                decision = st.selectbox("Confirm or override", options,
                                        index=options.index(r["decision"]) if r["decision"] else None)
                notes = st.text_area("Reviewer notes", value=r["notes"], max_chars=500)
                if st.form_submit_button("Save decision", type="primary"):
                    if decision:
                        request(f"/cases/{i}/review", {"decision": decision, "notes": notes})
                        refresh(f"Review saved for #{i}.")
                    else:
                        st.warning("Select a category first.")

with insights:
    if items:
        a, b = st.columns(2)
        for col, heading, counts in [
            (a, "Current categories", Counter(r["decision"] or r["prediction"] for r in items)),
            (b, "Daily intake · UTC", Counter(r["created"][:10] for r in items))]:
            col.subheader(heading)
            for key, count in sorted(counts.items()):
                share = count / len(items)
                col.progress(share, text=f"{key} · {count} of {len(items)} ({share:.0%})")
        changes = sum(bool(r["decision"]) and r["decision"] != r["prediction"] for r in items)
        st.caption(f"{changes} reviewer overrides. Categories use reviewer decisions when available and predictions otherwise. Overrides are not an accuracy measure.")
    else:
        st.info("Save a complaint to see category counts and daily intake.")
