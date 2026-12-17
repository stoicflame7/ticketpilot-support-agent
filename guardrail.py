import json
from datetime import datetime, timezone

from agent import triage_ticket
from tools import CATEGORY_KEYWORDS

POLICY_WORDS = ("refund", "cancel", "deliver", "warranty", "charge", "policy", "late")
LOG_FILE = "triage_log.jsonl"


def escalate(result: dict, reason: str) -> dict:
    return {
        **result,
        "escalated": True,
        "escalation_reason": reason,
        "reply": "This ticket needs review by a human agent. It has been marked for human review.",
    }


def log_request(ticket: dict, result: dict) -> None:
    entry = {
        "time": datetime.now(timezone.utc).isoformat(),
        "ticket_id": ticket.get("id"),
        "category": result["category"],
        "tools_called": result["tools_called"],
        "escalated": result["escalated"],
        "escalation_reason": result["escalation_reason"],
    }
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def decide(ticket: dict, result: dict) -> dict:
    text = f"{ticket.get('subject', '')} {ticket.get('body', '')}".lower()
    searched = "search_policy_docs" in result["tools_called"]

    if result["hit_cap"]:
        return escalate(result, "agent hit the tool-round cap")
    if result["category"] not in {*CATEGORY_KEYWORDS, "other"}:
        return escalate(result, f"unclear category: {result['category']}")
    if any(w in text for w in POLICY_WORDS) and not searched:
        return escalate(result, "policy-related ticket but no policy lookup")
    if searched and not result["sources"]:
        return escalate(result, "policy docs do not cover this")
    return {**result, "escalated": False, "escalation_reason": None}


def safe_triage(ticket: dict) -> dict:
    result = decide(ticket, triage_ticket(ticket))
    log_request(ticket, result)
    return result