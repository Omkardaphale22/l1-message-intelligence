"""
Utilities for stripping the small set of decorative "filler" prefixes that
appear at the start of many messages in this dataset (e.g. "FYI: ",
"Just checking-", "Can you help? "). These prefixes carry no classification
signal on their own — they are conversational padding — so we strip them
before running pattern matching, but we always keep the original message
text for display / audit purposes.
"""

import re

# Longest-prefix-first isn't required because we strip in a loop until no
# more prefixes match, but ordering them predictably makes the code easier
# to reason about.
KNOWN_PREFIXES = [
    "For today: ",
    "FYI: ",
    "Important: ",
    "One more thing: ",
    "Just checking\u2014",   # em-dash used in the source data
    "Just checking-",
    "Please note: ",
    "Quick update: ",
    "Can you help? ",
    "Hi, ",
]


def strip_known_prefixes(text: str) -> str:
    """Repeatedly strip any leading filler prefix until the text is stable.

    Some messages are wrapped in a single filler prefix. We loop (rather
    than doing a single pass) purely as a safety net in case a future data
    refresh stacks more than one.
    """
    if text is None:
        return ""
    stripped = text.strip()
    changed = True
    while changed:
        changed = False
        for prefix in KNOWN_PREFIXES:
            if stripped.startswith(prefix):
                stripped = stripped[len(prefix):].strip()
                changed = True
    return stripped
