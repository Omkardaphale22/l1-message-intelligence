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
<<<<<<< HEAD
from src.tracking import TrackingEngine
from src.routing import route_message
from src.prefixes import strip_known_prefixes
from src.search import Assistant
=======
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa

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


<<<<<<< HEAD
st.title("\U0001F4EC Message Intelligence Dashboard (L1 + L2)")
st.caption(
    "Local, rule-based classification, task/event extraction, sensitive-data "
    "detection & masking (L1), plus priority scoring, related-message grouping, "
    "privacy-aware routing, and a semantic-search assistant (L2). No message "
    "content is ever sent to an external service."
)

with st.sidebar:
    st.header("1. Load L1 data")
    uploaded = st.file_uploader("Upload messages.csv (L1)", type=["csv"], key="l1_upload")
=======
st.title("\U0001F4EC L1 Message Intelligence Dashboard")
st.caption(
    "Local, rule-based classification, task/event extraction, and sensitive-data "
    "detection & masking. No message content is ever sent to an external service."
)

with st.sidebar:
    st.header("1. Load data")
    uploaded = st.file_uploader("Upload messages.csv", type=["csv"])
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa
    use_sample = st.checkbox("Use bundled sample data instead", value=uploaded is None)
    st.caption(
        "The real assignment dataset is intentionally **not** included in this "
        "repository. Upload your own copy of messages.csv, or explore the app "
        "with the small invented sample."
    )
<<<<<<< HEAD
    st.header("2. Load L2 data (optional)")
    l2_uploaded = st.file_uploader("Upload l2_messages.csv", type=["csv"], key="l2_upload")
    demo_uploaded = st.file_uploader("Upload l2_demo_messages.csv (unseen batch)", type=["csv"], key="demo_upload")
    st.caption("Upload L2 to unlock the Priority, Groups, Privacy Routing, and Assistant tabs.")
=======
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa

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
<<<<<<< HEAD
# L2: priority / grouping / routing / assistant (only if L2 data is loaded)
# --------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def _run_l2(l1_items, l1_sensitive, l1_raw_bytes, l2_raw_bytes, demo_raw_bytes):
    l1_sensitive_ids = {row["message_id"] for row in l1_sensitive}
    engine = TrackingEngine(l1_items, sensitive_message_ids=l1_sensitive_ids)

    message_texts = {}
    for m in _parse_csv_bytes(l1_raw_bytes):
        message_texts[m.message_id] = m.text

    l2_messages = _parse_csv_bytes(l2_raw_bytes)
    for m in l2_messages:
        message_texts[m.message_id] = m.text
        engine.process(m.message_id, m.sender, m.text, m.timestamp)

    demo_messages = []
    if demo_raw_bytes is not None:
        demo_messages = _parse_csv_bytes(demo_raw_bytes)
        for m in demo_messages:
            message_texts[m.message_id] = m.text
            engine.process(m.message_id, m.sender, m.text, m.timestamp)

    routing_decisions = [
        route_message(mid, strip_known_prefixes(text)).to_dict()
        for mid, text in message_texts.items()
    ]
    assistant = Assistant(engine, routing_decisions, message_texts)
    demo_ids = {m.message_id for m in demo_messages}
    return engine, routing_decisions, assistant, message_texts, demo_ids


l2_engine = l2_assistant = l2_routing = None
l2_msg_texts, l2_demo_ids = {}, set()
if l2_uploaded is not None:
    l2_engine, l2_routing, l2_assistant, l2_msg_texts, l2_demo_ids = _run_l2(
        tasks_events, sensitive_findings, raw_bytes,
        l2_uploaded.getvalue(), demo_uploaded.getvalue() if demo_uploaded else None,
    )

# --------------------------------------------------------------------------
=======
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa
# Overview
# --------------------------------------------------------------------------
st.subheader("Overview")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total messages", summary["total_messages"])
c2.metric("Tasks / events extracted", summary["tasks_events_extracted"])
c3.metric("Sensitive findings", summary["sensitive_findings"])
c4.metric("Categories used", len(summary["category_counts"]))

st.bar_chart(pd.Series(summary["category_counts"]).sort_values(ascending=False))

<<<<<<< HEAD
tab_names = ["\U0001F4C2 Classifications", "\U0001F4CB Tasks & Events", "\U0001F512 Sensitive Findings", "\U0001F3AF Demo lookup"]
if l2_engine is not None:
    tab_names += ["\u26A1 Priority (L2)", "\U0001F517 Groups (L2)", "\U0001F6E1\uFE0F Privacy Routing (L2)", "\U0001F916 Assistant (L2)"]
tabs = st.tabs(tab_names)
tab1, tab2, tab3, tab4 = tabs[:4]
=======
tab1, tab2, tab3, tab4 = st.tabs(
    ["\U0001F4C2 Classifications", "\U0001F4CB Tasks & Events", "\U0001F512 Sensitive Findings", "\U0001F3AF Demo lookup"]
)
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa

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
<<<<<<< HEAD

# --------------------------------------------------------------------------
# L2 tabs (only rendered if L2 data was uploaded)
# --------------------------------------------------------------------------
if l2_engine is not None:
    tab5, tab6, tab7, tab8 = tabs[4:8]

    with tab5:
        st.markdown(
            "Every priority decision logged as L2 messages arrived. Priority can "
            "rise and later fall as new messages update deadlines/urgency/status - "
            "the log keeps the full history, not just the latest value."
        )
        df_pri = pd.DataFrame(l2_engine.priority_log)
        if df_pri.empty:
            st.warning("No priority decisions were logged.")
        else:
            level_pick = st.selectbox("Filter by priority", ["(all)"] + sorted(df_pri["priority"].unique().tolist()))
            view = df_pri if level_pick == "(all)" else df_pri[df_pri["priority"] == level_pick]
            st.dataframe(view, use_container_width=True, height=420)
            st.download_button("Download priority_log.json", data=json.dumps(l2_engine.priority_log, indent=2),
                                file_name="priority_log.json", mime="application/json")

    with tab6:
        st.markdown(
            "Related-message groups: every task/event and the L2/demo messages linked "
            "back to it, with tracked status, latest deadline, and a plain-language summary."
        )
        groups = l2_engine.groups_output()
        df_groups = pd.DataFrame(groups)
        if df_groups.empty:
            st.warning("No groups accumulated any L2/demo follow-up messages.")
        else:
            status_pick = st.selectbox("Filter by status", ["(all)"] + sorted(df_groups["status"].unique().tolist()))
            view = df_groups if status_pick == "(all)" else df_groups[df_groups["status"] == status_pick]
            st.dataframe(view[["group_id", "title", "status", "latest_deadline", "latest_time", "confidence"]],
                         use_container_width=True, height=380)
            pick = st.selectbox("Inspect a group", ["(none)"] + view["group_id"].tolist())
            if pick != "(none)":
                st.json(next(g for g in groups if g["group_id"] == pick))
            st.download_button("Download related_groups.json", data=json.dumps(groups, indent=2),
                                file_name="related_groups.json", mime="application/json")

    with tab7:
        st.markdown(
            "Privacy-aware routing for every message ever processed. **blocked** = "
            "high-risk sensitive data, never stored/sent externally. **confirm** = "
            "medium-risk, ask before processing. **local** = safe to process on-device."
        )
        df_route = pd.DataFrame(l2_routing)
        route_pick = st.selectbox("Filter by route", ["(all)"] + sorted(df_route["route"].unique().tolist()))
        view = df_route if route_pick == "(all)" else df_route[df_route["route"] == route_pick]
        st.dataframe(view, use_container_width=True, height=420)
        st.download_button("Download privacy_routing.json", data=json.dumps(l2_routing, indent=2),
                            file_name="privacy_routing.json", mime="application/json")

    with tab8:
        st.markdown(
            "Ask a question; the assistant answers only from the structured Part 1-3 "
            "outputs above, with supporting message IDs. If there isn't enough "
            "evidence, it says so instead of guessing."
        )
        example_qs = [
            "What tasks should I complete today?",
            "Which critical or high-priority tasks are still pending?",
            "What meetings were rescheduled?",
            "Which tasks have been completed?",
            "Which messages require confirmation?",
            "Are there any conflicting messages about the same event?",
        ]
        q = st.selectbox("Try an example question", ["(type your own below)"] + example_qs)
        typed = st.text_input("Or type your own question")
        query = typed.strip() or (q if q != "(type your own below)" else "")
        if query:
            scope = l2_demo_ids if l2_demo_ids else None
            ans = l2_assistant.answer(query, scope_ids=scope)
            st.write(f"**Answer:** {ans.answer}")
            st.write(f"**Why:** {ans.reason}")
            if ans.supporting_message_ids:
                st.write(f"**Supporting messages:** {', '.join(ans.supporting_message_ids[:10])}")
            if ans.group_ids:
                st.write(f"**Related groups:** {', '.join(g for g in ans.group_ids if g)}")
            with st.expander("Full answer JSON"):
                st.json(ans.to_dict())
=======
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa
