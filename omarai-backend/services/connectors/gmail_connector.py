from __future__ import annotations

import json
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from services.connectors.base import build_google_auth_url, exchange_google_callback, get_valid_token_sync
from services.firebase_service import get_connection, list_client_docs, now_iso, save_client_emails, save_connection
from services.gmail_service import GMAIL_READONLY_SCOPES, extract_plain_text


def get_auth_url(user_id: str) -> str:
    return build_google_auth_url(user_id, "gmail", GMAIL_READONLY_SCOPES)


def handle_callback(code: str, state: str, user_id: str = "") -> dict[str, Any]:
    connected_user_id, payload = exchange_google_callback("gmail", code, state, GMAIL_READONLY_SCOPES)
    credentials = Credentials.from_authorized_user_info(json.loads(str(payload["token_json"])), GMAIL_READONLY_SCOPES)
    extra = dict(payload.get("extra") or {})
    try:
        service = build("gmail", "v1", credentials=credentials)
        profile = service.users().getProfile(userId="me").execute()
        extra["google_email"] = profile.get("emailAddress")
    except Exception:
        pass
    save_connection(connected_user_id, "gmail", {**payload, "extra": extra})
    return {"user_id": connected_user_id, "extra": extra}


def _gmail_service(user_id: str) -> Any:
    get_valid_token_sync(user_id, "gmail")
    connection = get_connection(user_id, "gmail")
    if not connection or not connection.get("token_json"):
        raise RuntimeError("Gmail is not connected.")
    credentials = Credentials.from_authorized_user_info(json.loads(str(connection["token_json"])), GMAIL_READONLY_SCOPES)
    return build("gmail", "v1", credentials=credentials)


def _header(headers: list[dict[str, str]], name: str) -> str:
    for header in headers:
        if header.get("name", "").lower() == name.lower():
            return header.get("value", "")
    return ""


def _fetch_for_email(service: Any, client_email: str, max_results: int = 100) -> list[dict[str, Any]]:
    response = service.users().messages().list(userId="me", q=f"from:{client_email} OR to:{client_email}", maxResults=max_results).execute()
    messages = response.get("messages", [])
    emails: list[dict[str, Any]] = []
    for message in messages:
        full = service.users().messages().get(userId="me", id=message["id"], format="full").execute()
        payload = full.get("payload", {})
        headers = payload.get("headers", [])
        emails.append(
            {
                "id": full.get("id", message["id"]),
                "subject": _header(headers, "Subject"),
                "from": _header(headers, "From"),
                "to": _header(headers, "To"),
                "date": _header(headers, "Date"),
                "body_text": extract_plain_text(payload)[:2000],
                "synced_at": now_iso(),
            }
        )
    return emails


def sync(user_id: str) -> dict[str, Any]:
    service = _gmail_service(user_id)
    records = 0
    for client in list_client_docs(user_id):
        if not client.email:
            continue
        emails = _fetch_for_email(service, str(client.email))
        records += save_client_emails(user_id, client.id, emails)
    save_connection(user_id, "gmail", {"status": "connected", "last_synced_at": now_iso()})
    return {"synced": True, "records": records}


def refresh_token_if_expired(user_id: str) -> bool:
    get_valid_token_sync(user_id, "gmail")
    return True
