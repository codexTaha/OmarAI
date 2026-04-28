from __future__ import annotations

import json
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from services.connectors.base import build_google_auth_url, exchange_google_callback, get_valid_token_sync
from services.firebase_service import get_connection, now_iso, save_connection, update_connection_extra, upsert_connector_record


SCOPES = ["https://www.googleapis.com/auth/drive.file"]


def get_auth_url(user_id: str) -> str:
    return build_google_auth_url(user_id, "drive", SCOPES)


def handle_callback(code: str, state: str, user_id: str = "") -> dict[str, Any]:
    connected_user_id, payload = exchange_google_callback("drive", code, state, SCOPES)
    return {"user_id": connected_user_id, "extra": payload.get("extra") or {}}


def set_folder(user_id: str, folder_id: str) -> dict[str, Any]:
    return update_connection_extra(user_id, "drive", {"folder_id": folder_id})


def _service(user_id: str) -> Any:
    get_valid_token_sync(user_id, "drive")
    connection = get_connection(user_id, "drive")
    if not connection or not connection.get("token_json"):
        raise RuntimeError("Google Drive is not connected.")
    credentials = Credentials.from_authorized_user_info(json.loads(str(connection["token_json"])), SCOPES)
    return build("drive", "v3", credentials=credentials)


def sync(user_id: str) -> dict[str, Any]:
    connection = get_connection(user_id, "drive") or {}
    folder_id = (connection.get("extra") or {}).get("folder_id")
    if not folder_id:
        raise RuntimeError("Choose a Drive folder before syncing.")
    service = _service(user_id)
    response = (
        service.files()
        .list(
            q=f"'{folder_id}' in parents and trashed=false",
            fields="files(id,name,mimeType,modifiedTime,webViewLink)",
            pageSize=200,
        )
        .execute()
    )
    records = 0
    for file in response.get("files", []):
        record_id = file.get("id")
        if not record_id:
            continue
        upsert_connector_record(
            user_id,
            "drive",
            str(record_id),
            {
                "type": "drive_file",
                "name": file.get("name", ""),
                "mime_type": file.get("mimeType", ""),
                "modified_time": file.get("modifiedTime", ""),
                "web_link": file.get("webViewLink", ""),
                "folder_id": folder_id,
            },
        )
        records += 1
    save_connection(user_id, "drive", {"status": "connected", "last_synced_at": now_iso(), "extra": connection.get("extra") or {}})
    return {"synced": True, "records": records}


def refresh_token_if_expired(user_id: str) -> bool:
    get_valid_token_sync(user_id, "drive")
    return True
