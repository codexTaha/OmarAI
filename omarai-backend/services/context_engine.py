from __future__ import annotations

from typing import Any

from services.firebase_service import update_client_context
from services.gemini_service import generate_text
from services.unified_reader import get_all_context_for_client


SYSTEM_PROMPT = (
    "You are a client relationship memory system. You reconstruct accurate project, "
        "payment, and communication context from connected app history. Be concise, specific, "
        "and do not invent facts. If evidence is missing, say so."
)


def format_email_thread(emails: list[dict[str, Any]]) -> str:
    if not emails:
        return "No emails found for this client."

    formatted: list[str] = []
    for email in emails:
        formatted.append(
            "\n".join(
                [
                    f"Date: {email.get('date', '')}",
                    f"From: {email.get('from', '')}",
                    f"To: {email.get('to', '')}",
                    f"Subject: {email.get('subject', '')}",
                    f"Body: {email.get('body_text', '')}",
                ]
            )
        )
    return "\n\n---\n\n".join(formatted)


def format_connector_records(label: str, records: list[dict[str, Any]]) -> str:
    if not records:
        return f"[{label}] No connected records found."
    lines: list[str] = []
    for record in records[:40]:
        title = record.get("title") or record.get("name") or record.get("channel_name") or record.get("type") or "Record"
        body = record.get("description") or record.get("text") or record.get("url") or record.get("web_link") or str(record.get("raw", ""))[:800]
        date = record.get("last_edited_time") or record.get("modified_time") or record.get("start") or record.get("ts") or ""
        lines.append(f"[{label}] {date}\nTitle: {title}\n{body}\n---")
    return "\n".join(lines)


def format_unified_context(context: dict[str, list[dict[str, Any]]]) -> str:
    return "\n\n".join(
        [
            "[EMAIL]\n" + format_email_thread(context["emails"]),
            format_connector_records("NOTION", context["notion_pages"]),
            format_connector_records("SLACK", context["slack_messages"]),
            format_connector_records("CALENDAR", context["calendar_events"]),
            format_connector_records("DRIVE", context["drive_files"]),
        ]
    )


def build_context_prompt(client_name: str, source_text: str) -> tuple[str, str]:
    user_prompt = f"""
Client: {client_name}

Connected source history:
{source_text}

Return the analysis using exactly these sections:

## AGREED DELIVERABLES

## OPEN ITEMS

## PAYMENT STATUS (flag anything >30 days unpaid)

## MISSED BILLINGS (completed work with no invoice)

## RELATIONSHIP HEALTH

## WHAT OMAR SHOULD DO NEXT (top 2 actions)
""".strip()
    return SYSTEM_PROMPT, user_prompt


def reconstruct_client_context(user_id: str, client_id: str, client_name: str) -> str:
    context = get_all_context_for_client(user_id, client_id)
    source_text = format_unified_context(context)
    system_prompt, user_prompt = build_context_prompt(client_name, source_text)
    summary = generate_text(user_prompt, system_instruction=system_prompt)
    update_client_context(user_id, client_id, summary)
    return summary
