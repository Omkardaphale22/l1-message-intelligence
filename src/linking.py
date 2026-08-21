"""
Lightweight, explainable "entity linking": decide whether a new message is
talking about an *existing* task/event, without any embeddings model.

Method: every tracked item contributes one or two normalised key phrases
derived straight from its own title (the full lowercased title, and - for
multi-word titles - the title with its leading verb dropped, since L2
follow-ups often drop the verb, e.g. task title "Review the model results"
is referenced later as just "the model results"). A new message is linked
to whichever *longest* key phrase appears inside it - longest-match-wins
avoids short generic phrases causing false links.

This is deliberately simple substring matching rather than a trained
similarity model: it is 100% local, needs no dependencies, and every link
decision can be explained in one sentence ("matched key phrase X").
"""

from typing import Dict, List, Optional, Tuple

MIN_KEY_LENGTH = 10  # characters; guards against overly generic short keys


def build_keys(title: str) -> List[str]:
    t = title.strip().lower().rstrip(". ")
    if not t:
        return []
    keys = {t}
    words = t.split()
    if len(words) > 2:
        keys.add(" ".join(words[1:]))  # drop the leading verb/word
    return [k for k in keys if len(k) >= MIN_KEY_LENGTH]


class KeyPhraseIndex:
    """Maps normalised key phrase -> item_id, supporting longest-match lookup."""

    def __init__(self):
        self._map: Dict[str, str] = {}

    def add(self, item_id: str, title: str) -> None:
        for key in build_keys(title):
            # First writer wins if two items would somehow share a key -
            # this keeps linking deterministic rather than silently
            # overwriting an older item's key with a newer one.
            self._map.setdefault(key, item_id)

    def match(self, text_lower: str) -> Optional[Tuple[str, str]]:
        """Return (item_id, matched_key) for the longest key phrase found in
        text_lower, or None if nothing matches."""
        best_item, best_key, best_len = None, None, 0
        for key, item_id in self._map.items():
            if len(key) > best_len and key in text_lower:
                best_item, best_key, best_len = item_id, key, len(key)
        if best_item is None:
            return None
        return best_item, best_key
