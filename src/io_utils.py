"""Small IO helpers: load messages.csv and sort chronologically."""

import csv
from dataclasses import dataclass
from datetime import datetime
from typing import List


@dataclass
class Message:
    message_id: str
    timestamp: str
    sender: str
    text: str


def load_messages(csv_path: str) -> List[Message]:
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        messages = [
            Message(
                message_id=row["message_id"].strip(),
                timestamp=row["timestamp"].strip(),
                sender=row["sender"].strip(),
                text=row["message"],
            )
            for row in reader
        ]

    def _sort_key(m: Message):
        try:
            return datetime.strptime(m.timestamp, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            # Fall back to the raw string so a malformed timestamp never
            # crashes the pipeline - it just sorts lexically instead.
            return m.timestamp

    # Rule requirement: process messages in chronological order.
    messages.sort(key=_sort_key)
    return messages
