"""
Streamlit demo for the L1 Message Intelligence pipeline.

Run locally:      streamlit run app.py
Run in Docker:     see Dockerfile / docker-compose.yml
Cloud deployment:  push this repo (WITHOUT the dataset) to GitHub and
                    deploy on Streamlit Community Cloud, pointing at app.py.

Because the raw dataset must never be committed to a public repository,
this app does not ship with messages.csv. Instead, on first run you
upload messages.csv yourself (kept only in the browser session / server
memory for that run - never written to the repo). A tiny bundled sample
file (sample_data/sample_messages.csv, containing invented, non-sensitive
rows) is offered as a fallback so reviewers can click around without any
real data.

Nothing here ever sends message content to an external API. Everything
runs locally with the regex/rule engine in src/.
"""

import csv
import io
import json
import os
import sys
from datetime import datetime

import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.dirname(__file__))

from src.io_utils import Message
from src.pipeline import process_messages

st.set_page_config(page_title="L1 Message Intelligence", layout="wide", page_icon="\U0001F4EC")


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------
def _parse_csv_bytes(raw_bytes: bytes):
    text_stream = io.StringIO(raw_bytes.decode("utf-8-sig"))
    reader = csv.DictReader(text_stream)
    messages = [
        Message(
            message_id=row["message_id"].strip(),
            timestamp=row["timestamp"].strip(),
            sender=row["sender"].strip(),
            text=row["message"],
        )
        for row in reader
    ]

    def _key(m):
        try:
            return datetime.strptime(m.timestamp, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return m.timestamp

    messages.sort(key=_key)
    return messages


@st.cache_data(show_spinner=False)
def _run(raw_bytes: bytes):
    messages = _parse_csv_bytes(raw_bytes)
    result = process_messages(messages)
    msg_lookup = {m.message_id: m for m in messages}
    return result, msg_lookup


st.title("\U0001F4EC L1 Message Intelligence Dashboard")
st.caption(
    "Local, rule-based classification, task/event extraction, and sensitive-data "
    "detection & masking. No message content is ever sent to an external service."
)

with st.sidebar:
    st.header("1. Load data")
    uploaded = st.file_uploader("Upload messages.csv", type=["csv"])
    use_sample = st.checkbox("Use bundled sample data instead", value=uploaded is None)
    st.caption(
        "The real assignment dataset is intentionally **not** included in this "
        "repository. Upload your own copy of messages.csv, or explore the app "
        "with the small invented sample."
    )

raw_bytes = None
if uploaded is not None and not use_sample:
    raw_bytes = uploaded.getvalue()
elif use_sample:
    sample_path = os.path.join(os.path.dirname(__file__), "sample_data", "sample_messages.csv")
    if os.path.exists(sample_path):
        with open(sample_path, "rb") as f:
            raw_bytes = f.read()

if raw_bytes is None:
    st.info("Upload a messages.csv file in the sidebar to get started.")
    st.stop()

result, msg_lookup = _run(raw_bytes)
classifications = result["classifications"]
tasks_events = result["tasks_events"]
sensitive_findings = result["sensitive_findings"]
summary = result["summary"]

df_clf = pd.DataFrame(classifications)
df_items = pd.DataFrame(tasks_events)
df_sens = pd.DataFrame(sensitive_findings)

# --------------------------------------------------------------------------
# Overview
# --------------------------------------------------------------------------
st.subheader("Overview")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total messages", summary["total_messages"])
c2.metric("Tasks / events extracted", summary["tasks_events_extracted"])
c3.metric("Sensitive findings", summary["sensitive_findings"])
c4.metric("Categories used", len(summary["category_counts"]))

st.bar_chart(pd.Series(summary["category_counts"]).sort_values(ascending=False))

tab1, tab2, tab3, tab4 = st.tabs(
    ["\U0001F4C2 Classifications", "\U0001F4CB Tasks & Events", "\U0001F512 Sensitive Findings", "\U0001F3AF Demo lookup"]
)

# --------------------------------------------------------------------------
# Tab 1: Classifications
# --------------------------------------------------------------------------
with tab1:
    st.markdown("Every message, its predicted category, confidence, and reason.")
    categories = ["(all)"] + sorted(df_clf["category"].unique().tolist())
    picked = st.selectbox("Filter by category", categories, key="clf_filter")
    view = df_clf if picked == "(all)" else df_clf[df_clf["category"] == picked]
    search = st.text_input("Search message ID", key="clf_search")
    if search:
        view = view[view["message_id"].str.contains(search, case=False)]
    st.dataframe(view, use_container_width=True, height=420)
    st.download_button(
        "Download classifications.json",
        data=json.dumps(classifications, indent=2),
        file_name="classifications.json",
        mime="application/json",
    )

# --------------------------------------------------------------------------
# Tab 2: Tasks & Events
# --------------------------------------------------------------------------
with tab2:
    st.markdown("Extracted tasks and events (from Action Required / Meeting or Event messages).")
    if df_items.empty:
        st.warning("No tasks or events were extracted from this dataset.")
    else:
        col1, col2 = st.columns(2)
        types = ["(all)"] + sorted(df_items["type"].unique().tolist())
        priorities = ["(all)"] + sorted(df_items["priority"].unique().tolist())
        t_pick = col1.selectbox("Filter by type", types)
        p_pick = col2.selectbox("Filter by priority", priorities)
        view = df_items.copy()
        if t_pick != "(all)":
            view = view[view["type"] == t_pick]
        if p_pick != "(all)":
            view = view[view["priority"] == p_pick]
        st.dataframe(view, use_container_width=True, height=420)
        st.download_button(
            "Download tasks_events.json",
            data=json.dumps(tasks_events, indent=2),
            file_name="tasks_events.json",
            mime="application/json",
        )

# --------------------------------------------------------------------------
# Tab 3: Sensitive Findings
# --------------------------------------------------------------------------
with tab3:
    st.markdown(
        "Only **masked** text is ever shown here. Raw sensitive values are never "
        "rendered in this app, logged, or written to any output file."
    )
    if df_sens.empty:
        st.warning("No sensitive information was detected in this dataset.")
    else:
        risk_pick = st.selectbox("Filter by risk", ["(all)"] + sorted(df_sens["risk"].unique().tolist()))
        view = df_sens if risk_pick == "(all)" else df_sens[df_sens["risk"] == risk_pick]
        st.dataframe(view, use_container_width=True, height=420)
        st.download_button(
            "Download sensitive_findings.json",
            data=json.dumps(sensitive_findings, indent=2),
            file_name="sensitive_findings.json",
            mime="application/json",
        )

# --------------------------------------------------------------------------
# Tab 4: Mandatory demo ID lookup
# --------------------------------------------------------------------------
with tab4:
    st.markdown(
        "Paste a message ID (e.g. one of the 15 mandatory demo IDs) to see its "
        "full breakdown in one place - handy for the video walkthrough."
    )
    lookup_id = st.text_input("Message ID", placeholder="MSG_0001")
    if lookup_id:
        mid = lookup_id.strip()
        msg = msg_lookup.get(mid)
        if msg is None:
            st.error(f"'{mid}' not found in the loaded dataset.")
        else:
            clf_row = next((c for c in classifications if c["message_id"] == mid), None)
            item_rows = [i for i in tasks_events if i["source_message_id"] == mid]
            sens_row = next((s for s in sensitive_findings if s["message_id"] == mid), None)

            st.write(f"**Sender:** {msg.sender}  |  **Timestamp:** {msg.timestamp}")
            display_text = sens_row["masked_text"] if sens_row else msg.text
            st.write(f"**Message:** {display_text}")

            st.write("**Classification**")
            st.json(clf_row)

            if item_rows:
                st.write("**Extracted task/event**")
                for it in item_rows:
                    st.json(it)

            if sens_row:
                st.write("**Sensitive finding**")
                st.json(sens_row)
