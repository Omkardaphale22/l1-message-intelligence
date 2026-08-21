"""
Orchestrates Parts 1-3 over the full message list, in chronological order,
and writes three structured JSON output files:

    output/classifications.json   - Part 1 result for every message
    output/tasks_events.json      - Part 2 result for actionable messages
    output/sensitive_findings.json- Part 3 result for sensitive messages

Also writes output/summary.json with simple aggregate counts, useful for
a quick sanity check and for the Streamlit dashboard header.
"""

import json
import os
from typing import List

from .io_utils import load_messages, Message
from .classifier import classify_message
from .extractor import extract_item
from .sensitive import detect_sensitive
from .prefixes import strip_known_prefixes


def process_messages(messages: List[Message]) -> dict:
    """Core pipeline logic, decoupled from file IO so it can be reused by
    both the CLI entry point and the Streamlit app (which may receive an
    uploaded file rather than a path on disk)."""
    classifications = []
    tasks_events = []
    sensitive_findings = []

    item_counter = 0
    category_counts = {}

    for msg in messages:
        clf = classify_message(msg.message_id, msg.sender, msg.text)
        classifications.append(clf.to_dict())
        category_counts[clf.category] = category_counts.get(clf.category, 0) + 1

        # Part 3: sensitive detection runs independently of the assigned
        # category so a finding is always produced whenever the pattern is
        # present, even though classify_message() also folds it into
        # category="sensitive_information".
        finding = detect_sensitive(msg.message_id, strip_known_prefixes(msg.text))
        if finding is not None:
            sensitive_findings.append(finding.to_public_dict())
            continue  # do not also extract a task/event from a sensitive message

        # Part 2: only for action_required / meeting_or_event categories.
        is_important = msg.text.strip().startswith("Important:")
        item = extract_item(msg.message_id, msg.text, clf.category, is_important, item_counter + 1)
        if item is not None:
            item_counter += 1
            tasks_events.append(item.to_dict())

    summary = {
        "total_messages": len(messages),
        "category_counts": category_counts,
        "tasks_events_extracted": len(tasks_events),
        "sensitive_findings": len(sensitive_findings),
    }

    return {
        "classifications": classifications,
        "tasks_events": tasks_events,
        "sensitive_findings": sensitive_findings,
        "summary": summary,
    }


def run_pipeline(csv_path: str, output_dir: str) -> dict:
    """CLI-friendly wrapper: load messages from a CSV path, run the
    pipeline, and write all four JSON files to output_dir."""
    os.makedirs(output_dir, exist_ok=True)
    messages: List[Message] = load_messages(csv_path)
    result = process_messages(messages)

    with open(os.path.join(output_dir, "classifications.json"), "w", encoding="utf-8") as f:
        json.dump(result["classifications"], f, indent=2, ensure_ascii=False)
    with open(os.path.join(output_dir, "tasks_events.json"), "w", encoding="utf-8") as f:
        json.dump(result["tasks_events"], f, indent=2, ensure_ascii=False)
    with open(os.path.join(output_dir, "sensitive_findings.json"), "w", encoding="utf-8") as f:
        json.dump(result["sensitive_findings"], f, indent=2, ensure_ascii=False)
    with open(os.path.join(output_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(result["summary"], f, indent=2, ensure_ascii=False)

    return result
