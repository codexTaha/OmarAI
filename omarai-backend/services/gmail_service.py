from __future__ import annotations

import base64
import json
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from services.auth_service import build_auth_url, build_flow, read_oauth_state
from services.firebase_service import get_gmail_token, now_iso, save_gmail_token


GMAIL_READONLY_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def build_gmail_connect_url(user_id: str) -> str:
    return build_auth_url("gmail", GMAIL_READONLY_SCOPES, "/gmail/oauth2callback", user_id=user_id, next_path="/")


def complete_gmail_oauth(authorization_response: str) -> str:
    flow = build_flow(GMAIL_READONLY_SCOPES, "/gmail/oauth2callback")
    flow.fetch_token(authorization_response=authorization_response)
    state = flow.oauth2session.state or parse_qs(urlparse(authorization_response).query).get("state", [""])[0]
    payload = read_oauth_state(state, "gmail")
    user_id = str(payload["user_id"])
    credentials = flow.credentials
    google_email = None
    try:
        service = build("gmail", "v1", credentials=credentials)
        profile = service.users().getProfile(userId="me").execute()
        google_email = profile.get("emailAddress")
    except Exception:
        google_email = None
    save_gmail_token(user_id, credentials.to_json(), google_email=google_email)
    return user_id


def get_gmail_service(user_id: str) -> Any:
    token = get_gmail_token(user_id)
    if not token or not token.get("token_json"):
        raise RuntimeError("Gmail is not connected. Connect Gmail first.")
    creds = Credentials.from_authorized_user_info(json.loads(token["token_json"]), GMAIL_READONLY_SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        save_gmail_token(user_id, creds.to_json(), google_email=token.get("google_email"))
    if not creds.valid:
        raise RuntimeError("Gmail connection expired. Reconnect Gmail.")
    return build("gmail", "v1", credentials=creds)


def decode_message_part(data: str) -> str:
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")


def _strip_html(value: str) -> str:
    without_tags = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", without_tags).strip()


def extract_plain_text(payload: dict[str, Any]) -> str:
    bodies: list[str] = []

    def walk(part: dict[str, Any]) -> None:
        mime_type = part.get("mimeType", "")
        body_data = (part.get("body") or {}).get("data", "")
        if body_data and mime_type == "text/plain":
            bodies.append(decode_message_part(body_data))
        for child in part.get("parts", []) or []:
            walk(child)

    walk(payload)
    if bodies:
        return "\n".join(text.strip() for text in bodies if text.strip())

    html_bodies: list[str] = []

    def walk_html(part: dict[str, Any]) -> None:
        mime_type = part.get("mimeType", "")
        body_data = (part.get("body") or {}).get("data", "")
        if body_data and mime_type == "text/html":
            html_bodies.append(_strip_html(decode_message_part(body_data)))
        for child in part.get("parts", []) or []:
            walk_html(child)

    walk_html(payload)
    return "\n".join(text for text in html_bodies if text)


def _header(headers: list[dict[str, str]], name: str) -> str:
    for header in headers:
        if header.get("name", "").lower() == name.lower():
            return header.get("value", "")
    return ""


def fetch_emails_for_client(user_id: str, client_email: str, max_results: int = 100) -> list[dict[str, Any]]:
    service = get_gmail_service(user_id)
    query = f"from:{client_email} OR to:{client_email}"
    response = service.users().messages().list(userId="me", q=query, maxResults=max_results).execute()
    messages = response.get("messages", [])
    emails: list[dict[str, Any]] = []

    for message in messages:
        full = service.users().messages().get(userId="me", id=message["id"], format="full").execute()
        payload = full.get("payload", {})
        headers = payload.get("headers", [])
        body_text = extract_plain_text(payload)[:2000]
        emails.append(
            {
                "id": full.get("id", message["id"]),
                "subject": _header(headers, "Subject"),
                "from": _header(headers, "From"),
                "to": _header(headers, "To"),
                "date": _header(headers, "Date"),
                "body_text": body_text,
                "synced_at": now_iso(),
            }
        )

    return emails


def send_email(to: str, subject: str, body: str) -> bool:
    raise RuntimeError("Email sending is disabled. OmarAI connects to Gmail with read-only access only.")
