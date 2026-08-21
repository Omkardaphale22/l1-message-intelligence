"""
Privacy-aware routing.

Reuses Part 3's sensitivity detection (src/sensitive.py) rather than
re-implementing risk assessment: whatever risk level a message already
carries there determines how it may be routed/processed here. This keeps
"how sensitive is this" and "what do we do about it" as two clearly
separate, individually explainable steps.

Routes:
  - "local"   - safe to process entirely on-device (no sensitive content).
  - "confirm" - medium-risk content (e.g. a phone number, a medical note);
                ask the user before doing anything with it.
  - "blocked" - high-risk content (passwords, OTPs, card numbers, bank
                details, tokens, government IDs); never sent anywhere,
                never stored, processing stops.
"""

from dataclasses import dataclass
from typing import Optional

from .sensitive import detect_sensitive, SensitiveFinding

_ROUTE_REASON = {
    "blocked": "Message contains high-risk sensitive data ({t}); it must never be stored or sent externally.",
    "confirm": "Message contains medium-risk sensitive data ({t}); ask for confirmation before processing.",
    "local": "No sensitive data detected; safe to process locally.",
}


@dataclass
class RoutingDecision:
    message_id: str
    route: str
    reason: str
    sensitivity_type: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "message_id": self.message_id,
            "route": self.route,
            "reason": self.reason,
            "sensitivity_type": self.sensitivity_type,
        }


def route_message(message_id: str, stripped_text: str,
                   finding: Optional[SensitiveFinding] = None) -> RoutingDecision:
    if finding is None:
        finding = detect_sensitive(message_id, stripped_text)

    if finding is None:
        return RoutingDecision(message_id, "local", _ROUTE_REASON["local"])

    if finding.risk == "high":
        route = "blocked"
    else:
        route = "confirm"

    reason = _ROUTE_REASON[route].format(t=finding.sensitivity_type)
    return RoutingDecision(message_id, route, reason, finding.sensitivity_type)
