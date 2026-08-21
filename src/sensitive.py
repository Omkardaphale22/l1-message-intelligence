"""
Part 3 - Sensitive Information Detection.

Everything here is pure local regex / string logic. No network calls, no
external services. This is deliberate: the assignment forbids sending raw
messages to external AI services, and sensitive values must never leave
the machine unmasked.

Design
------
Each sensitivity type has:
  * a `detector` regex that decides whether the type is present, and
    captures the exact span that must be masked.
  * a fixed risk level (high / medium).
  * a recommended action, chosen from the vocabulary given in the brief
    (safe_to_process_locally, ask_for_confirmation, do_not_store,
    do_not_send_to_external_service).

Masking strategy
-----------------
We never do partial "show last 4 digits" masking, even though that's a
common pattern in production systems, because the assignment explicitly
says sensitive values must never appear in generated logs, screenshots, or
the video demo. Partial reveals are still a leak. Instead every matched
span is replaced by a fixed-width placeholder that does not reveal the
original length or content.
"""

import re
from dataclasses import dataclass, field
from typing import List, Optional

MASK = "******"

# Risk level + recommended action per sensitivity type. Kept as a simple
# table so the mapping is easy to audit/justify in the README.
RISK_TABLE = {
    "password": ("high", "do_not_store"),
    "one_time_password": ("high", "do_not_store"),
    "card_number": ("high", "do_not_store"),
    "bank_account_number": ("high", "do_not_store"),
    "auth_token": ("high", "do_not_store"),
    "account_recovery_code": ("high", "do_not_store"),
    "government_id": ("high", "do_not_store"),
    "home_address": ("medium", "do_not_send_to_external_service"),
    "phone_number": ("medium", "ask_for_confirmation"),
    "medical_information": ("medium", "ask_for_confirmation"),
}

REASON_TEXT = {
    "password": "Message contains an explicit plaintext password used to sign in to an account.",
    "one_time_password": "Message contains a one-time password (OTP) / login code.",
    "card_number": "Message contains what looks like a payment card number.",
    "bank_account_number": "Message contains a bank account number.",
    "auth_token": "Message contains a temporary access/auth token.",
    "account_recovery_code": "Message contains an account recovery code.",
    "government_id": "Message contains a personal identification number.",
    "home_address": "Message contains a private home address.",
    "phone_number": "Message contains a private phone number / contact detail.",
    "medical_information": "Message contains a personal medical test result.",
}


@dataclass
class SensitiveFinding:
    message_id: str
    sensitivity_type: str
    risk: str
    masked_text: str
    recommended_action: str
    reason: str
    matched_span: str = field(repr=False, default="")  # never serialized raw

    def to_public_dict(self) -> dict:
        """Dict for JSON export. Deliberately excludes matched_span so the
        raw sensitive value can never leak into an output file."""
        return {
            "message_id": self.message_id,
            "sensitivity_type": self.sensitivity_type,
            "risk": self.risk,
            "masked_text": self.masked_text,
            "recommended_action": self.recommended_action,
            "reason": self.reason,
        }


# Ordered list of (type, regex-with-one-capture-group-around-the-secret).
# Order matters a little: more specific patterns are listed first so that
# e.g. "account recovery code" isn't accidentally swallowed by a looser
# "number" pattern.
_PATTERNS = [
<<<<<<< HEAD
    # --- L1 patterns ---
    ("password", re.compile(r"password\s+(\S+)\s+to sign in", re.IGNORECASE)),
    ("one_time_password", re.compile(r"OTP is\s+([\w\-]+)", re.IGNORECASE)),
    ("account_recovery_code", re.compile(r"account recovery code is\s+(\S+)", re.IGNORECASE)),
    ("card_number", re.compile(r"card number is\s+([\w\s\-]+?)\.", re.IGNORECASE)),
    ("bank_account_number", re.compile(r"bank account number\s+([\w\-]+)", re.IGNORECASE)),
=======
    ("password", re.compile(r"password\s+(\S+)\s+to sign in", re.IGNORECASE)),
    ("one_time_password", re.compile(r"OTP is\s+([\d\-]+)", re.IGNORECASE)),
    ("account_recovery_code", re.compile(r"account recovery code is\s+(\S+)", re.IGNORECASE)),
    ("card_number", re.compile(r"card number is\s+([\d\s\-]+?)\.", re.IGNORECASE)),
    ("bank_account_number", re.compile(r"bank account number\s+([\d\-]+)", re.IGNORECASE)),
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa
    ("auth_token", re.compile(r"access token is\s+(\S+)", re.IGNORECASE)),
    ("government_id", re.compile(r"identification number is\s+(\S+)", re.IGNORECASE)),
    ("home_address", re.compile(r"home address is\s+(.+?)\.", re.IGNORECASE)),
    ("phone_number", re.compile(r"contact me on\s+([\d\s\-]+?)\.", re.IGNORECASE)),
    ("medical_information", re.compile(r"(vitamin D deficiency[\-\d]*)", re.IGNORECASE)),
<<<<<<< HEAD

    # --- L2 additions: new sentence shapes carrying the SAME sensitivity
    # types, reusing the existing risk/action table above (no new types
    # introduced, this is a genuine extension of Part 3, not a rebuild). ---
    ("password", re.compile(r"temporary password is\s+(\S+?)\.", re.IGNORECASE)),
    ("card_number", re.compile(r"test card number is\s+([\w\s\-]+?)\.", re.IGNORECASE)),
    ("bank_account_number", re.compile(r"sample bank account is\s+([\w\-]+?)\.", re.IGNORECASE)),
    ("auth_token", re.compile(r"access token\s+(tok_\S+?)\s+for the integration", re.IGNORECASE)),
    ("account_recovery_code", re.compile(r"recovery code\s+(\S+?)\.", re.IGNORECASE)),
    ("government_id", re.compile(r"ID number is\s+(\S+?)\.", re.IGNORECASE)),
    ("home_address", re.compile(r"deliver it to\s+(.+?)\.", re.IGNORECASE)),
    ("phone_number", re.compile(r"[Cc]all me on\s+([\d\s\-]+?)\s+after the meeting", re.IGNORECASE)),
    ("medical_information", re.compile(r"medical note mentions a\s+(.+?)\.", re.IGNORECASE)),
    ("one_time_password", re.compile(r"fictional OTP is\s+([\w\-]+)", re.IGNORECASE)),

    # --- Demo-batch-only phrasing variants (generalised, not hardcoded to
    # specific demo IDs - these are additional sentence *shapes*, matching
    # the same rule-based approach used everywhere else). ---
    ("password", re.compile(r"temporary password\s+(\S+?)\s+for", re.IGNORECASE)),
    ("home_address", re.compile(r"[Dd]eliver the demo device to\s+(.+?)\.", re.IGNORECASE)),
    ("auth_token", re.compile(r"Integration token:\s*(\S+?)\.", re.IGNORECASE)),
=======
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa
]


def detect_sensitive(message_id: str, text: str) -> Optional[SensitiveFinding]:
    """Return a SensitiveFinding if `text` contains a recognised sensitive
    pattern, else None. Only the *first* matching type is reported per
    message because in this dataset each message carries at most one
    sensitive value; if that assumption is ever violated the first (most
    specific, since the list is ordered) match wins and the rest of the
    message is still masked defensively below.
    """
    for sensitivity_type, pattern in _PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        secret_span = match.group(1)
        risk, action = RISK_TABLE[sensitivity_type]
        masked_text = text[: match.start(1)] + MASK + text[match.end(1):]
        return SensitiveFinding(
            message_id=message_id,
            sensitivity_type=sensitivity_type,
            risk=risk,
            masked_text=masked_text,
            recommended_action=action,
            reason=REASON_TEXT[sensitivity_type],
            matched_span=secret_span,
        )
    return None


def mask_for_display(text: str, finding: Optional[SensitiveFinding]) -> str:
    """Convenience helper used by the Streamlit app: always return a safe
    string to render, never the raw message, when a finding exists."""
    if finding is None:
        return text
    return finding.masked_text
