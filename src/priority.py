"""
Part 1 - Priority and Action Engine.

Pure, stateless scoring function. It is called by `src/tracking.py` once
per "significant" message touching a task/event (creation, deadline
change, reschedule, completion, cancellation, ambiguity...), always with
the item's state *as of that message's own timestamp* - never a real
wall-clock "now", since the dataset has no such reference. This is a
documented assumption (see README), not a guess: "overdue" means "the
deadline had already passed as of when this particular message was sent."

Signals (all boolean, all computed from data actually present in the
message/item, never invented):
  - overdue            deadline < message date
  - deadline_today     deadline == message date
  - deadline_soon      0 < deadline - message date <= 3 days
  - urgent_language    message text contains an explicit urgency word/phrase
  - deadline_moved     this message just moved the deadline earlier
  - response_required  message is a direct question/status-check needing a reply
  - sensitive_related  the item's origin message was itself sensitive

Scoring is a simple, disclosed point system -> bucketed into
critical / high / medium / low. Completed/cancelled items are always
forced to "low" regardless of score, since they no longer need attention.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

URGENT_RE = re.compile(r"\b(urgent|critical|asap|immediately)\b", re.IGNORECASE)

_POINTS = {
    "overdue": 3,
    "deadline_today": 2,
    "deadline_soon": 1,
    "urgent_language": 3,
    "deadline_moved_earlier": 2,
    "response_required": 1,
    "sensitive_related": 1,
}

_SIGNAL_REASON = {
    "overdue": "the deadline has already passed as of this message",
    "deadline_today": "the deadline is today",
    "deadline_soon": "the deadline is within the next 3 days",
    "urgent_language": "the message explicitly uses urgent/critical language",
    "deadline_moved_earlier": "a later message moved the deadline earlier",
    "response_required": "the message directly asks for a status/response",
    "sensitive_related": "the item is linked to a sensitive-information message",
    "completed": "the item has been marked completed and no longer needs action",
    "cancelled": "the item has been cancelled and no longer needs action",
}


@dataclass
class PriorityDecision:
    message_id: str
    item_id: str
    priority: str
    reason: str
    signals: List[str]
    confidence: float

    def to_dict(self) -> dict:
        return {
            "message_id": self.message_id,
            "item_id": self.item_id,
            "priority": self.priority,
            "reason": self.reason,
            "signals": self.signals,
            "confidence": round(self.confidence, 2),
        }


def _parse_date(d: Optional[str]):
    if not d:
        return None
    try:
        return datetime.strptime(d, "%Y-%m-%d").date()
    except ValueError:
        return None


def score_priority(
    message_id: str,
    item_id: str,
    message_text: str,
    message_timestamp: str,
    deadline: Optional[str],
    status: str,
    deadline_moved_earlier: bool = False,
    response_required: bool = False,
    sensitive_related: bool = False,
) -> PriorityDecision:
    # Completed/cancelled items are always low priority - no guessing needed,
    # this is a direct consequence of status, not a heuristic.
    if status == "completed":
        return PriorityDecision(message_id, item_id, "low",
                                 f"Priority is low because {_SIGNAL_REASON['completed']}.",
                                 ["completed"], 0.95)
    if status == "cancelled":
        return PriorityDecision(message_id, item_id, "low",
                                 f"Priority is low because {_SIGNAL_REASON['cancelled']}.",
                                 ["cancelled"], 0.95)

    signals = []
    score = 0

    msg_date = None
    try:
        msg_date = datetime.strptime(message_timestamp, "%Y-%m-%d %H:%M:%S").date()
    except ValueError:
        pass

    deadline_date = _parse_date(deadline)
    if msg_date and deadline_date:
        delta = (deadline_date - msg_date).days
        if delta < 0:
            signals.append("overdue")
            score += _POINTS["overdue"]
        elif delta == 0:
            signals.append("deadline_today")
            score += _POINTS["deadline_today"]
        elif 0 < delta <= 3:
            signals.append("deadline_soon")
            score += _POINTS["deadline_soon"]

    if URGENT_RE.search(message_text or ""):
        signals.append("urgent_language")
        score += _POINTS["urgent_language"]

    if deadline_moved_earlier:
        signals.append("deadline_moved_earlier")
        score += _POINTS["deadline_moved_earlier"]

    if response_required:
        signals.append("response_required")
        score += _POINTS["response_required"]

    if sensitive_related:
        signals.append("sensitive_related")
        score += _POINTS["sensitive_related"]

    if score >= 6:
        level = "critical"
    elif score >= 3:
        level = "high"
    elif score >= 1:
        level = "medium"
    else:
        level = "low"

    if signals:
        reason = "Priority is " + level + " because " + "; ".join(
            _SIGNAL_REASON[s] for s in signals
        ) + "."
    else:
        reason = f"Priority is {level} because no urgency, deadline, or status signals were found."

    confidence = min(0.95, 0.55 + 0.1 * len(signals))
    return PriorityDecision(message_id, item_id, level, reason, signals, confidence)
