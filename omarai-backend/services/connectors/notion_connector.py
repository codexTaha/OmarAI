from __future__ import annotations

import os
from typing import Any

from services.connectors.base import basic_auth_header, get_json, oauth2_state, post_form, post_json, query_string, redirect_uri
from services.firebase_service import now_iso, save_connection, upsert_connector_record


AUTH_URL = "https://api.notion.com/v1/oauth/authorize"
TOKEN_URL = "https://api.notion.com/v1/oauth/token"
API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"


def get_auth_url(user_id: str) -> str:
    state = oauth2_state(user_id, "notion")
    params = {
        "client_id": os.environ["NOTION_CLIENT_ID"],
        "response_type": "code",
        "owner": "user",
        "redirect_uri": os.getenv("NOTION_REDIRECT_URI", redirect_uri("notion")),
        "state": state,
    }
    return f"{AUTH_URL}?{query_string(params)}"


def handle_callback(code: str, state: str, user_id: str = "") -> dict[str, Any]:
    from services.connectors.base import validate_oauth2_state

    connected_user_id = validate_oauth2_state("notion", state)
    token = post_form(
        TOKEN_URL,
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": os.getenv("NOTION_REDIRECT_URI", redirect_uri("notion")),
        },
        headers={
            "Authorization": basic_auth_header(os.environ["NOTION_CLIENT_ID"], os.environ["NOTION_CLIENT_SECRET"]),
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    extra = {
        "workspace_id": token.get("workspace_id"),
        "workspace_name": token.get("workspace_name"),
        "workspace_icon": token.get("workspace_icon"),
        "bot_id": token.get("bot_id"),
    }
    save_connection(
        connected_user_id,
        "notion",
        {
            "access_token": token.get("access_token"),
            "refresh_token": token.get("refresh_token"),
            "scope": "read_content read_user_without_email",
            "status": "connected",
            "connected_at": now_iso(),
            "extra": extra,
        },
    )
    return {"user_id": connected_user_id, "extra": extra}


def sync(user_id: str) -> dict[str, Any]:
    from services.connectors.base import get_valid_token_sync

    token = get_valid_token_sync(user_id, "notion")
    headers = {"Notion-Version": NOTION_VERSION}
    response = post_json(f"{API_BASE}/search", token, {"page_size": 100}, headers=headers)
    records = 0
    for item in response.get("results", []):
        record_id = item.get("id")
        if not record_id:
            continue
        title = _title_from_result(item)
        upsert_connector_record(
            user_id,
            "notion",
            str(record_id),
            {
                "type": item.get("object", "notion_object"),
                "title": title,
                "url": item.get("url", ""),
                "last_edited_time": item.get("last_edited_time", ""),
                "created_time": item.get("created_time", ""),
                "raw": item,
            },
        )
        records += 1
    save_connection(user_id, "notion", {"status": "connected", "last_synced_at": now_iso()})
    return {"synced": True, "records": records}


def _title_from_result(item: dict[str, Any]) -> str:
    properties = item.get("properties") or {}
    for value in properties.values():
        title_parts = value.get("title") if isinstance(value, dict) else None
        if title_parts:
            return "".join(part.get("plain_text", "") for part in title_parts).strip() or "Untitled"
    return item.get("title", [{}])[0].get("plain_text", "Untitled") if isinstance(item.get("title"), list) else "Untitled"


def refresh_token_if_expired(user_id: str) -> bool:
    return True
