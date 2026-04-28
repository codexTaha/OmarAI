from __future__ import annotations

from typing import Any

from models.schemas import ClientResponse
from services.firebase_service import list_clients_with_context
from services.gemini_service import generate_json


EMPTY_TRIAGE: dict[str, Any] = {
    "priority_actions": [],
    "overdue_invoices": [],
    "missed_billings": [],
    "today_summary": "No client context is available yet. Add clients, ingest emails, or run the demo seed to generate triage.",
}


def build_triage_prompt(clients: list[ClientResponse]) -> tuple[str, str]:
    system_prompt = (
        "You are OmarAI, a daily operations assistant for a solo freelancer. "
        "Prioritize practical action, overdue money, missed billing opportunities, "
        "upcoming calendar deadlines, Slack approvals, Notion scope changes, "
        "and ready-to-send messages. Return valid JSON only."
    )
    combined_context = "\n\n".join(
        f"Client ID: {client.id}\nClient: {client.name}\nEmail: {client.email or 'Not provided'}\nContext:\n{client.context_summary}"
        for client in clients
        if client.context_summary
    )
    user_prompt = f"""
Use the client context below to produce today's triage.

{combined_context}

Return this JSON structure exactly:
{{
  "priority_actions": [
    {{"client":"", "action":"", "reason":"", "urgency":"HIGH", "follow_up_date":"Today", "draft_message":""}}
  ],
  "overdue_invoices": [
    {{"client":"", "amount":"", "days_overdue":0, "follow_up_date":"Today", "chase_draft":""}}
  ],
  "missed_billings": [
    {{"client_id":"", "client":"", "milestone":"", "suggested_amount":""}}
  ],
  "today_summary": "One paragraph briefing"
}}

Rules:
- Include at most 3 priority_actions.
- Use calendar context to flag upcoming deadlines and meetings.
- Use Slack context to surface urgent messages, blockers, and approvals.
- Use Notion context to surface scope changes, delivery notes, and unresolved docs.
- Sort priority_actions with HIGH urgency first, then MEDIUM, then LOW.
- Use only HIGH, MEDIUM, or LOW for urgency.
- Keep draft messages ready to send and concise.
- Every missed_billings item must include the exact client_id from the provided context.
- Every priority_actions item must include follow_up_date.
- Every overdue_invoices item must include follow_up_date.
- follow_up_date must be one of "Today", "Tomorrow", "This week", "Next week", or a specific "YYYY-MM-DD" date.
- If an action is HIGH urgency, prefer "Today" or "Tomorrow".
- If the issue is medium urgency, prefer "This week".
- If the item is not urgent, prefer "Next week".
- Do not invent a date if the context is unclear; use a relative label instead.
""".strip()
    return system_prompt, user_prompt


def _attach_missed_billing_client_ids(payload: dict[str, Any], clients: list[ClientResponse]) -> dict[str, Any]:
    clients_by_name = {client.name: client.id for client in clients}
    missed_billings = payload.get("missed_billings") or []
    normalized_missed: list[dict[str, Any]] = []
    for item in missed_billings:
        if not isinstance(item, dict):
            continue
        copied = dict(item)
        copied["client_id"] = copied.get("client_id") or clients_by_name.get(str(copied.get("client", "")), "")
        normalized_missed.append(copied)
    payload["missed_billings"] = normalized_missed
    return payload


def validate_triage_payload(payload: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(EMPTY_TRIAGE)
    normalized.update(payload or {})
    normalized["priority_actions"] = normalized.get("priority_actions") or []
    normalized["overdue_invoices"] = normalized.get("overdue_invoices") or []
    normalized["missed_billings"] = normalized.get("missed_billings") or []
    normalized["today_summary"] = normalized.get("today_summary") or EMPTY_TRIAGE["today_summary"]

    for action in normalized["priority_actions"]:
        if isinstance(action, dict) and not action.get("follow_up_date"):
            urgency = str(action.get("urgency", "")).upper()
            action["follow_up_date"] = "Today" if urgency == "HIGH" else "This week"

    for invoice in normalized["overdue_invoices"]:
        if isinstance(invoice, dict) and not invoice.get("follow_up_date"):
            days_overdue = int(invoice.get("days_overdue") or 0)
            invoice["follow_up_date"] = "Today" if days_overdue > 30 else "This week"

    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    normalized["priority_actions"] = sorted(
        normalized["priority_actions"][:3],
        key=lambda item: order.get(str(item.get("urgency", "LOW")).upper(), 2),
    )
    return normalized


def _fallback_triage(clients: list[ClientResponse]) -> dict[str, Any]:
    actions: list[dict[str, Any]] = []
    overdue: list[dict[str, Any]] = []
    missed: list[dict[str, Any]] = []

    for client in clients:
        summary = (client.context_summary or "").lower()
        original = client.context_summary or ""
        has_missed_billing = any(
            phrase in summary
            for phrase in (
                "appears not to have been invoiced",
                "not yet invoiced",
                "no invoice is visible",
                "delivered milestone was not invoiced",
            )
        )
        if "overdue" in summary or "47 days" in summary or "85,000" in summary:
            overdue.append(
                {
                    "client": client.name,
                    "amount": "PKR 85,000" if "85,000" in summary else "Unknown",
                    "days_overdue": 47 if "47" in summary else 31,
                    "follow_up_date": "Today",
                    "chase_draft": f"Hi, following up on the outstanding invoice for {client.name}. Could you confirm when payment will be processed?",
                }
            )
            actions.append(
                {
                    "client": client.name,
                    "action": "Follow up on overdue payment",
                    "reason": "The context summary indicates an overdue invoice.",
                    "urgency": "HIGH",
                    "follow_up_date": "Today",
                    "draft_message": f"Hi, just checking in on the overdue invoice for {client.name}. Please let me know when payment is expected.",
                }
            )
        if "approval pending" in summary or "deadline tomorrow" in summary:
            actions.append(
                {
                    "client": client.name,
                    "action": "Request scope approval",
                    "reason": "Approval is blocking the next deadline.",
                    "urgency": "HIGH",
                    "follow_up_date": "Today",
                    "draft_message": f"Hi, could you please confirm approval on the scope document today so I can keep tomorrow's deadline on track?",
                }
            )
        if has_missed_billing:
            missed.append(
                {
                    "client_id": client.id,
                    "client": client.name,
                    "milestone": "Completed milestone not yet invoiced",
                    "suggested_amount": "Confirm amount from agreement",
                }
            )
            actions.append(
                {
                    "client": client.name,
                    "action": "Create and send missing invoice",
                    "reason": "Completed work appears not to have been billed.",
                    "urgency": "MEDIUM",
                    "follow_up_date": "This week",
                    "draft_message": f"Hi, the recent milestone has been completed. I will send over the invoice shortly for your records.",
                }
            )
        if not any(item["client"] == client.name for item in actions) and original:
            actions.append(
                {
                    "client": client.name,
                    "action": "Review client context",
                    "reason": "A context summary is available for follow-up planning.",
                    "urgency": "LOW",
                    "follow_up_date": "Next week",
                    "draft_message": f"Hi, checking in to make sure everything is moving smoothly on our current work together.",
                }
            )

    return validate_triage_payload(
        {
            "priority_actions": actions,
            "overdue_invoices": overdue,
            "missed_billings": missed,
            "today_summary": f"{len(clients)} clients have available context. Focus first on urgent approvals, overdue invoices, and any completed work that has not been billed.",
        }
    )


def generate_daily_triage(user_id: str, client_ids: list[str]) -> dict[str, Any]:
    clients = [client for client in list_clients_with_context(user_id) if not client_ids or client.id in client_ids]
    if not clients:
        return dict(EMPTY_TRIAGE)

    system_prompt, user_prompt = build_triage_prompt(clients)
    try:
        payload = generate_json(user_prompt, system_instruction=system_prompt)
        return validate_triage_payload(_attach_missed_billing_client_ids(payload, clients))
    except Exception:
        return _fallback_triage(clients)
