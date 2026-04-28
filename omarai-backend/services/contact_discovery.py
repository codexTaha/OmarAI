from __future__ import annotations

import re
from email.utils import getaddresses
from typing import Any

from services.firebase_service import get_connection, get_user, list_client_docs, list_client_emails, list_connector_records


Contact = dict[str, Any]


def _clean_name(value: str | None) -> str | None:
    if not value:
        return None
    clean = re.sub(r"\s+", " ", value).strip().strip('"')
    return clean or None


def _normalize_email(value: str | None) -> str | None:
    if not value:
        return None
    match = re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", value, flags=re.IGNORECASE)
    return match.group(0).lower() if match else None


def _owner_emails(user_id: str) -> set[str]:
    emails: set[str] = set()
    user = get_user(user_id)
    if user and user.email:
        emails.add(str(user.email).lower())
    gmail = get_connection(user_id, "gmail") or {}
    google_email = ((gmail.get("extra") or {}).get("google_email") or gmail.get("google_email"))
    if google_email:
        emails.add(str(google_email).lower())
    return emails


def _contact_key(contact: Contact) -> str:
    email = contact.get("email")
    if email:
        return f"email:{str(email).lower()}"
    if contact.get("slack_id"):
        return f"slack:{contact['slack_id']}"
    if contact.get("notion_page_id"):
        return f"notion:{contact['notion_page_id']}"
    return f"{contact.get('source')}:{str(contact.get('name', '')).lower()}"


def _merge_contact(existing: Contact, incoming: Contact) -> Contact:
    merged = dict(existing)
    for key, value in incoming.items():
        if value and not merged.get(key):
            merged[key] = value
    return merged


def _dedupe(contacts: list[Contact]) -> list[Contact]:
    by_key: dict[str, Contact] = {}
    for contact in contacts:
        if not contact.get("email") and not contact.get("name"):
            continue
        key = _contact_key(contact)
        by_key[key] = _merge_contact(by_key[key], contact) if key in by_key else contact
    return sorted(by_key.values(), key=lambda item: (str(item.get("source") or ""), str(item.get("name") or item.get("email") or "")))


def _gmail_contacts(user_id: str) -> list[Contact]:
    owners = _owner_emails(user_id)
    headers: list[tuple[str, str]] = []
    for client in list_client_docs(user_id):
        for email in list_client_emails(user_id, client.id):
            sort_key = str(email.get("synced_at") or email.get("date") or "")
            for field in ("from", "to"):
                value = email.get(field)
                if value:
                    headers.append((sort_key, str(value)))

    contacts: list[Contact] = []
    for _, header in sorted(headers, key=lambda item: item[0], reverse=True)[:200]:
        for name, email in getaddresses([header]):
            normalized = _normalize_email(email)
            if not normalized or normalized in owners:
                continue
            contacts.append({"source": "gmail", "name": _clean_name(name), "email": normalized})
    return _dedupe(contacts)


def _slack_contacts(user_id: str) -> list[Contact]:
    contacts: list[Contact] = []
    for record in list_connector_records(user_id, "slack"):
        if record.get("type") != "slack_member":
            continue
        contacts.append(
            {
                "source": "slack",
                "name": _clean_name(record.get("name") or record.get("real_name") or record.get("display_name")),
                "email": _normalize_email(record.get("email")),
                "slack_id": record.get("slack_id"),
            }
        )
    return _dedupe(contacts)


def _plain_text(parts: list[dict[str, Any]] | None) -> str | None:
    if not parts:
        return None
    text = "".join(str(part.get("plain_text") or "") for part in parts).strip()
    return text or None


def _notion_title(record: dict[str, Any]) -> str | None:
    raw = record.get("raw") or {}
    properties = raw.get("properties") or {}
    for value in properties.values():
        if isinstance(value, dict) and value.get("type") == "title":
            return _plain_text(value.get("title")) or _clean_name(record.get("title"))
    return _clean_name(record.get("title"))


def _notion_contacts(user_id: str) -> list[Contact]:
    contacts: list[Contact] = []
    for record in list_connector_records(user_id, "notion"):
        raw = record.get("raw") or {}
        properties = raw.get("properties") or {}
        page_id = record.get("id") or raw.get("id")
        page_title = _notion_title(record)

        for prop_name, value in properties.items():
            if not isinstance(value, dict):
                continue
            prop_key = str(prop_name).lower()
            prop_type = value.get("type")
            if prop_type == "email" or "email" in prop_key:
                email = _normalize_email(value.get("email") or str(value))
                if email:
                    contacts.append({"source": "notion", "name": page_title, "email": email, "notion_page_id": page_id})
            if prop_type == "people" and any(key in prop_key for key in ("owner", "assignee", "client", "contact")):
                for person in value.get("people") or []:
                    person_name = _clean_name(person.get("name"))
                    email = _normalize_email((person.get("person") or {}).get("email"))
                    contacts.append({"source": "notion", "name": person_name or page_title, "email": email, "notion_page_id": page_id})

    return _dedupe(contacts)


def discover_contacts(user_id: str) -> dict[str, Any]:
    contacts: list[Contact] = []
    sources_used: list[str] = []

    gmail_connection = get_connection(user_id, "gmail")
    if gmail_connection and gmail_connection.get("status") == "connected":
        sources_used.append("gmail")
        gmail = _gmail_contacts(user_id)
        if gmail:
            contacts.extend(gmail)

    slack_connection = get_connection(user_id, "slack")
    if slack_connection and slack_connection.get("status") == "connected":
        sources_used.append("slack")
        slack = _slack_contacts(user_id)
        if slack:
            contacts.extend(slack)

    notion_connection = get_connection(user_id, "notion")
    if notion_connection and notion_connection.get("status") == "connected":
        sources_used.append("notion")
        notion = _notion_contacts(user_id)
        if notion:
            contacts.extend(notion)

    return {"contacts": _dedupe(contacts), "sources_used": sources_used}
