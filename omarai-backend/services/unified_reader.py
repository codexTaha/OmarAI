from __future__ import annotations

from typing import Any

from services.firebase_service import get_client_doc, list_client_emails, list_connector_records


def _haystack(record: dict[str, Any]) -> str:
    values: list[str] = []
    for key in ("title", "name", "description", "text", "url", "web_link", "html_link", "channel_name"):
        value = record.get(key)
        if value:
            values.append(str(value))
    for attendee in record.get("attendees") or []:
        values.append(str(attendee))
    raw = record.get("raw")
    if raw:
        values.append(str(raw)[:3000])
    return " ".join(values).lower()


def _matches_client(record: dict[str, Any], client_name: str, client_email: str) -> bool:
    text = _haystack(record)
    email = client_email.lower() if client_email and client_email.lower() != "none" else ""
    domain = email.split("@", 1)[1] if "@" in email else ""
    return bool(
        (email and email in text)
        or (domain and domain in text)
        or (client_name and client_name.lower() in text)
    )


def get_all_context_for_client(user_id: str, client_id: str) -> dict[str, list[dict[str, Any]]]:
    client = get_client_doc(user_id, client_id)
    if client is None:
        return {"emails": [], "notion_pages": [], "slack_messages": [], "calendar_events": [], "drive_files": []}

    records = {
        "notion": list_connector_records(user_id, "notion"),
        "slack": list_connector_records(user_id, "slack"),
        "calendar": list_connector_records(user_id, "calendar"),
        "drive": list_connector_records(user_id, "drive"),
    }
    return {
        "emails": list_client_emails(user_id, client_id),
        "notion_pages": [item for item in records["notion"] if _matches_client(item, client.name, client.email or "")],
        "slack_messages": [item for item in records["slack"] if _matches_client(item, client.name, client.email or "")],
        "calendar_events": [item for item in records["calendar"] if _matches_client(item, client.name, client.email or "")],
        "drive_files": [item for item in records["drive"] if _matches_client(item, client.name, client.email or "")],
    }
