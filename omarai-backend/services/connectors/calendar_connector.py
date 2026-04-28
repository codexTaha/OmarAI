from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from services.connectors.base import build_google_auth_url, exchange_google_callback, get_valid_token_sync
from services.firebase_service import get_connection, now_iso, save_connection, upsert_connector_record


SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


def get_auth_url(user_id: str) -> str:
    return build_google_auth_url(user_id, "calendar", SCOPES)


def handle_callback(code: str, state: str, user_id: str = "") -> dict[str, Any]:
    connected_user_id, payload = exchange_google_callback("calendar", code, state, SCOPES)
    return {"user_id": connected_user_id, "extra": payload.get("extra") or {}}


def _service(user_id: str) -> Any:
    get_valid_token_sync(user_id, "calendar")
    connection = get_connection(user_id, "calendar")
    if not connection or not connection.get("token_json"):
        raise RuntimeError("Google Calendar is not connected.")
    credentials = Credentials.from_authorized_user_info(json.loads(str(connection["token_json"])), SCOPES)
    return build("calendar", "v3", credentials=credentials)


def sync(user_id: str) -> dict[str, Any]:
    service = _service(user_id)
    now = datetime.now(UTC)
    response = (
        service.events()
        .list(
            calendarId="primary",
            timeMin=now.isoformat(),
            timeMax=(now + timedelta(days=30)).isoformat(),
            singleEvents=True,
            orderBy="startTime",
            maxResults=250,
        )
        .execute()
    )
    records = 0
    for event in response.get("items", []):
        record_id = event.get("id")
        if not record_id:
            continue
        attendees = [attendee.get("email", "") for attendee in event.get("attendees", [])]
        upsert_connector_record(
            user_id,
            "calendar",
            str(record_id),
            {
                "type": "calendar_event",
                "title": event.get("summary", "Untitled event"),
                "description": event.get("description", ""),
                "start": event.get("start", {}),
                "end": event.get("end", {}),
                "attendees": attendees,
                "html_link": event.get("htmlLink"),
            },
        )
        records += 1
    save_connection(user_id, "calendar", {"status": "connected", "last_synced_at": now_iso()})
    return {"synced": True, "records": records}


def refresh_token_if_expired(user_id: str) -> bool:
    get_valid_token_sync(user_id, "calendar")
    return True
