"""
Part 2 - Task and Event Extraction.

Only messages classified as `action_required` or `meeting_or_event`
(Part 1) are considered here. For each one we try to pull out:

    title, description, date/deadline, time, person, priority,
    type ("task" or "event"), source_message_id

Hard rule from the brief: "Do not guess missing information." So every
extractor below only fills a field when a regex actually matches inside
the message; anything else is left as `null`. We never infer a date from
context, never assume "next week" means a specific date, and never invent
a person's name that isn't explicitly written in the message.

Priority heuristic (documented + deliberately simple, see README):
    - "high"   if the original (pre-strip) message carried the "Important:"
                filler prefix, i.e. the sender flagged it as important.
    - "medium" if a concrete date/deadline was extracted.
    - "low"    if the item is a task/event with no resolvable date at all.
This is a transparent, rule-based heuristic, not a guess at true urgency.
"""

import re
from dataclasses import dataclass, asdict
from typing import Optional

from .prefixes import strip_known_prefixes

DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
TIME_RE = re.compile(r"\d{1,2}:\d{2}")

# Names that appear as senders in this dataset; used only to recognise an
# *explicitly named* person inside message text, never to guess one.
KNOWN_NAMES = [
    "Meera", "Ishaan", "Kabir", "Aarav", "Ananya", "Neha", "Tara",
    "Rohan", "Vikram", "Maya",
]
_NAME_RE = re.compile(r"\b(" + "|".join(KNOWN_NAMES) + r")\b")

# Location phrases: captured generically from a handful of sentence shapes.
_LOCATION_PATTERNS = [
    re.compile(r"Location:\s*(.+?)\.?$", re.IGNORECASE),
    re.compile(r"\bin (Zoom|Meeting Room A|the city clinic|the cafeteria)\b", re.IGNORECASE),
    re.compile(r"\bat (Conference Room \d+|Google Meet)\b", re.IGNORECASE),
    re.compile(r",\s*(the college auditorium|the library)\b", re.IGNORECASE),
]

TASK_TITLE_RULES = [
    (re.compile(r"^Can you review (.+?) before", re.IGNORECASE), "Review {0}"),
    (re.compile(r"^Can you send (.+?) before", re.IGNORECASE), "Send {0}"),
    (re.compile(r"^Can you update (.+?) before", re.IGNORECASE), "Update {0}"),
    (re.compile(r"^Can you finish (.+?) before", re.IGNORECASE), "Finish {0}"),
    (re.compile(r"^Don't forget to (.+?); deadline is", re.IGNORECASE), "{0}"),
    (re.compile(r"^I need you to (.+?) by", re.IGNORECASE), "{0}"),
    (re.compile(r"^Please complete (.+?) by", re.IGNORECASE), "Complete {0}"),
    (re.compile(r"^Please confirm (.+?) by", re.IGNORECASE), "Confirm {0}"),
    (re.compile(r"^Please reply to (.+?) by", re.IGNORECASE), "Reply to {0}"),
    (re.compile(r"^Please submit (.+?) by", re.IGNORECASE), "Submit {0}"),
    (re.compile(r"^Please call (\S+) when you are free", re.IGNORECASE), "Call {0}"),
<<<<<<< HEAD
    # Negative lookahead excludes L2's "Please note that X is due on ..."
    # deadline-conflict template - that message updates an EXISTING item's
    # deadline (handled in src/tracking.py) rather than creating a new one.
    (re.compile(r"^(?!Please note that)(.+?) is due on", re.IGNORECASE), "{0}"),
    (re.compile(r"^Could you send it soon\??$", re.IGNORECASE), "Send it"),
    (re.compile(r"^If possible, review the file before the meeting\.?$", re.IGNORECASE),
     "Review the file before the meeting"),
    # L2 addition: brand new tasks introduced in the L2/demo batches.
    (re.compile(r"^New task:\s*(.+?)\s+by\s+\d{4}-\d{2}-\d{2}", re.IGNORECASE), "{0}"),
=======
    (re.compile(r"^(.+?) is due on", re.IGNORECASE), "{0}"),
    (re.compile(r"^Could you send it soon\??$", re.IGNORECASE), "Send it"),
    (re.compile(r"^If possible, review the file before the meeting\.?$", re.IGNORECASE),
     "Review the file before the meeting"),
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa
]

EVENT_TITLE_RULES = [
    (re.compile(r"^Calendar update:\s*(.+?),", re.IGNORECASE), "{0}"),
    (re.compile(r"^Reminder:\s*(.+?) happens on", re.IGNORECASE), "{0}"),
    (re.compile(r"^Are you available for (.+?) at", re.IGNORECASE), "{0}"),
    (re.compile(r"^(.+?) is scheduled for", re.IGNORECASE), "{0}"),
    (re.compile(r"^Please join (?:the )?(.+?) on", re.IGNORECASE), "{0}"),
    (re.compile(r"^Let us meet sometime next week\.?$", re.IGNORECASE), "Team meeting (unscheduled)"),
    (re.compile(r"^The review could be Friday afternoon\.?$", re.IGNORECASE), "Review (tentative)"),
<<<<<<< HEAD
    # L2 addition: brand new sessions/meetings introduced in the L2/demo batches.
    (re.compile(r"^A new (.+?) (?:session|meeting) is scheduled for", re.IGNORECASE), "{0}"),
=======
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa
]


@dataclass
class ExtractedItem:
    item_id: str
    type: str  # "task" or "event"
    title: str
    description: str
    deadline: Optional[str]
    time: Optional[str]
    person: Optional[str]
    priority: str
    source_message_id: str

    def to_dict(self) -> dict:
        return asdict(self)


def _find_date(text: str) -> Optional[str]:
    m = DATE_RE.search(text)
    return m.group(0) if m else None


def _find_time(text: str) -> Optional[str]:
    m = TIME_RE.search(text)
    return m.group(0) if m else None


def _find_person(text: str) -> Optional[str]:
    m = _NAME_RE.search(text)
    return m.group(1) if m else None


def _find_location(text: str) -> Optional[str]:
    for pattern in _LOCATION_PATTERNS:
        m = pattern.search(text)
        if m:
            return m.group(1).strip().rstrip(".")
    return None


def _titled(text: str, rules) -> Optional[str]:
    for pattern, template in rules:
        m = pattern.match(text)
        if m:
            groups = [g.strip().rstrip(".?") for g in m.groups()]
            title = template.format(*groups) if groups else template
            # Capitalise first letter only, keep the rest as written.
            return title[0].upper() + title[1:] if title else title
    return None


def extract_item(message_id: str, raw_text: str, category: str,
                  is_important_prefix: bool, item_counter: int) -> Optional[ExtractedItem]:
    """Return an ExtractedItem for this message, or None if the message's
    category isn't actionable (only action_required / meeting_or_event are
    considered) or no title could be confidently derived.
    """
    if category not in ("action_required", "meeting_or_event"):
        return None

    text = strip_known_prefixes(raw_text)
    item_type = "task" if category == "action_required" else "event"
    rules = TASK_TITLE_RULES if item_type == "task" else EVENT_TITLE_RULES

    title = _titled(text, rules)
    if title is None:
        # No confident title pattern matched; do not fabricate one.
        return None

    date = _find_date(text)
    time = _find_time(text)
    person = _find_person(text)
    location = _find_location(text)

    description = text
    if location:
        description = f"{text} (Location: {location})"

    if is_important_prefix:
        priority = "high"
    elif date:
        priority = "medium"
    else:
        priority = "low"

    return ExtractedItem(
        item_id=f"ITEM_{item_counter:04d}",
        type=item_type,
        title=title,
        description=description,
        deadline=date,
        time=time,
        person=person,
        priority=priority,
        source_message_id=message_id,
    )
