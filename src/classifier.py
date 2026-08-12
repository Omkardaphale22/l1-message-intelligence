"""
Part 1 - Message Classification.

Approach
--------
This dataset turns out to be generated from a fairly small, fixed set of
sentence templates (verified by stripping numbers/dates and de-duplicating
- see notebooks/exploration, or just eyeball messages.csv). Rather than
train an opaque ML model on 900 unlabelled rows (there are no ground-truth
labels to train against, and inventing pseudo-labels would just mean
"trust the regex, twice"), we use a transparent, rule-based classifier:
an ordered list of regex patterns, each tied to one category and a fixed
confidence + human-readable reason.

This is a deliberate design choice explained in the README: it is fully
explainable (a requirement of the assignment - "you must understand and
explain everything submitted"), runs instantly with zero dependencies,
and is 100% local (no data leaves the machine).

Category priority
------------------
Sensitive Information is decided first (imported from sensitive.py) and
always wins if present, because a message that both asks for a task *and*
contains a password, say, still needs to be flagged and handled as
sensitive above all else. After that we check, in order: Meeting or
Event, Action Required, Personal Information, Promotional, and finally
General Information as the fallback bucket for pure status updates/FYIs
that carry no action and no personal disclosure.
"""

import re
from dataclasses import dataclass
from typing import Optional

from .prefixes import strip_known_prefixes
from .sensitive import detect_sensitive

CATEGORIES = [
    "action_required",
    "meeting_or_event",
    "personal_information",
    "general_information",
    "promotional",
    "sensitive_information",
]


@dataclass
class Classification:
    message_id: str
    category: str
    confidence: float
    reason: str

    def to_dict(self) -> dict:
        return {
            "message_id": self.message_id,
            "category": self.category,
            "confidence": round(self.confidence, 2),
            "reason": self.reason,
        }


# --- Pattern tables -------------------------------------------------------
# Each entry: (compiled regex, confidence, reason). Applied to the
# prefix-stripped core text. First match in a table wins.

_MEETING_PATTERNS = [
    (re.compile(r"^Calendar update:", re.IGNORECASE), 0.95,
     "Message starts with 'Calendar update:' and names an event with a date/time."),
    (re.compile(r"^Reminder:.*happens on", re.IGNORECASE), 0.95,
     "Message is a reminder about an event with an explicit date and time."),
    (re.compile(r"^Are you available for.*Location:", re.IGNORECASE), 0.93,
     "Message asks about availability for a named event with a location."),
    (re.compile(r"is scheduled for .* at .* in", re.IGNORECASE), 0.93,
     "Message states that an event is scheduled for a specific date, time and place."),
    (re.compile(r"^Please join the .*(on|at) .*(,|at)", re.IGNORECASE), 0.9,
     "Message invites the reader to join a session with a date/time and location."),
    (re.compile(r"^Let us meet sometime next week\.?$", re.IGNORECASE), 0.55,
     "Message proposes a future meeting but gives no concrete date/time (vague)."),
    (re.compile(r"^The review could be Friday afternoon\.?$", re.IGNORECASE), 0.5,
     "Message references a possible review timing but no resolvable date."),
]

_ACTION_PATTERNS = [
    (re.compile(r"^Can you (review|send|update|finish)\b.*\bbefore\b", re.IGNORECASE), 0.93,
     "Message is a direct request to perform a task before a stated date."),
    (re.compile(r"^Don't forget to .*deadline is", re.IGNORECASE), 0.93,
     "Message is a reminder to complete a task with an explicit deadline."),
    (re.compile(r"^I need you to .* by", re.IGNORECASE), 0.93,
     "Sender explicitly asks the reader to complete a task by a given date."),
    (re.compile(r"^Please (complete|confirm|reply to|submit|call)\b", re.IGNORECASE), 0.92,
     "Message is a direct imperative request (please complete/confirm/reply/submit/call)."),
    (re.compile(r"^\S.* is due on", re.IGNORECASE), 0.9,
     "Message states that a deliverable is due on a specific date."),
    (re.compile(r"^Could you send it soon\??$", re.IGNORECASE), 0.75,
     "Message requests that something be sent soon, though no exact deadline is given."),
    (re.compile(r"^If possible, review the file before the meeting\.?$", re.IGNORECASE), 0.8,
     "Message asks for a review to happen before a meeting (no fixed date given)."),
]

_PERSONAL_PATTERNS = [
    (re.compile(r"^For my profile,", re.IGNORECASE), 0.9,
     "Message explicitly shares a personal profile preference/fact."),
    (re.compile(r"^Personal note:", re.IGNORECASE), 0.9,
     "Message is explicitly labelled as a personal note."),
    (re.compile(r"^Remember that (i|my)\b", re.IGNORECASE), 0.88,
     "Message asks the assistant to remember a personal preference/fact."),
    (re.compile(r"^I might prefer\b", re.IGNORECASE), 0.85,
     "Message states a personal preference."),
    (re.compile(r"^Just so you know, (i|my)\b", re.IGNORECASE), 0.85,
     "Message shares a personal fact/preference as an FYI."),
]

_PROMOTIONAL_PATTERNS = [
    (re.compile(r"use code\s+SAVE\d+", re.IGNORECASE), 0.95,
     "Message includes a promotional discount code."),
    (re.compile(r"\bcashback\b|\breward points\b|\bcoupon\b|\bflash sale\b|\bfree delivery\b"
                r"|\blimited-time offer\b|\bpremium plan\b|subscription and save"
                r"|\bdiscount\b|% off", re.IGNORECASE), 0.9,
     "Message contains marketing/sales language typical of a promotional offer."),
    (re.compile(r"^You may like our new .* plan\.?$", re.IGNORECASE), 0.85,
     "Message is a product recommendation/upsell."),
]


def _match_first(patterns, text):
    for pattern, confidence, reason in patterns:
        if pattern.search(text):
            return confidence, reason
    return None


def classify_message(message_id: str, sender: str, raw_text: str) -> Classification:
    text = strip_known_prefixes(raw_text)

    # 1) Sensitive information always takes priority if detected.
    finding = detect_sensitive(message_id, text)
    if finding is not None:
        return Classification(
            message_id=message_id,
            category="sensitive_information",
            confidence=0.97,
            reason=f"Message contains sensitive data ({finding.sensitivity_type}); "
                   f"see the Part 3 sensitive-findings report for details.",
        )

    # 2) Sender-based shortcut: the "Promotions" sender only ever sends
    #    marketing content in this dataset, which lets us classify with
    #    very high confidence even before checking text patterns.
    if sender.strip().lower() == "promotions":
        result = _match_first(_PROMOTIONAL_PATTERNS, text)
        if result:
            confidence, reason = result
        else:
            confidence, reason = 0.85, "Message sender is the 'Promotions' account."
        return Classification(message_id, "promotional", confidence, reason)

    # 3) Meeting or Event.
    result = _match_first(_MEETING_PATTERNS, text)
    if result:
        confidence, reason = result
        return Classification(message_id, "meeting_or_event", confidence, reason)

    # 4) Action Required.
    result = _match_first(_ACTION_PATTERNS, text)
    if result:
        confidence, reason = result
        return Classification(message_id, "action_required", confidence, reason)

    # 5) Personal Information.
    result = _match_first(_PERSONAL_PATTERNS, text)
    if result:
        confidence, reason = result
        return Classification(message_id, "personal_information", confidence, reason)

    # 6) Promotional (non-Promotions sender, but promo-shaped language).
    result = _match_first(_PROMOTIONAL_PATTERNS, text)
    if result:
        confidence, reason = result
        return Classification(message_id, "promotional", confidence, reason)

    # 7) Fallback: General Information - a plain status update/FYI with no
    #    action, no schedule, and no personal/sensitive disclosure.
    return Classification(
        message_id=message_id,
        category="general_information",
        confidence=0.6,
        reason="Message is a general status update or FYI with no action, "
               "schedule, or personal/sensitive content detected.",
    )
