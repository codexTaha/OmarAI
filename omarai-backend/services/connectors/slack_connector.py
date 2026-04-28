from __future__ import annotations

import os
from typing import Any

from services.connectors.base import get_json, oauth2_state, post_form, query_string, redirect_uri, validate_oauth2_state
from services.firebase_service import now_iso, save_connection, upsert_connector_record


AUTH_URL = "https://slack.com/oauth/v2/authorize"
TOKEN_URL = "https://slack.com/api/oauth.v2.access"
API_BASE = "https://slack.com/api"
SCOPES = ["channels:history", "channels:read", "users:read"]


def get_auth_url(user_id: str) -> str:
    state = oauth2_state(user_id, "slack")
    params = {
        "client_id": os.environ["SLACK_CLIENT_ID"],
        "scope": ",".join(SCOPES),
        "redirect_uri": os.getenv("SLACK_REDIRECT_URI", redirect_uri("slack")),
        "state": state,
    }
    return f"{AUTH_URL}?{query_string(params)}"


def handle_callback(code: str, state: str, user_id: str = "") -> dict[str, Any]:
    connected_user_id = validate_oauth2_state("slack", state)
    token = post_form(
        TOKEN_URL,
        {
            "client_id": os.environ["SLACK_CLIENT_ID"],
            "client_secret": os.environ["SLACK_CLIENT_SECRET"],
            "code": code,
            "redirect_uri": os.getenv("SLACK_REDIRECT_URI", redirect_uri("slack")),
        },
    )
    if not token.get("ok", False):
        raise RuntimeError(str(token.get("error", "Slack OAuth failed.")))
    extra = {
        "team_id": (token.get("team") or {}).get("id"),
        "team_name": (token.get("team") or {}).get("name"),
        "bot_user_id": token.get("bot_user_id"),
    }
    save_connection(
        connected_user_id,
        "slack",
        {
            "access_token": token.get("access_token"),
            "scope": token.get("scope", ",".join(SCOPES)),
            "status": "connected",
            "connected_at": now_iso(),
            "extra": extra,
        },
    )
    return {"user_id": connected_user_id, "extra": extra}


def sync(user_id: str) -> dict[str, Any]:
    from services.connectors.base import get_valid_token_sync

    token = get_valid_token_sync(user_id, "slack")
    records = 0

    members = get_json(f"{API_BASE}/users.list", token, params={"limit": 200})
    if members.get("ok", False):
        for member in members.get("members", []):
            slack_id = member.get("id")
            if not slack_id or member.get("deleted") or member.get("is_bot"):
                continue
            profile = member.get("profile") or {}
            name = profile.get("real_name") or profile.get("display_name") or member.get("real_name") or member.get("name") or slack_id
            upsert_connector_record(
                user_id,
                "slack",
                f"member-{slack_id}",
                {
                    "type": "slack_member",
                    "slack_id": slack_id,
                    "name": name,
                    "real_name": profile.get("real_name") or member.get("real_name") or "",
                    "display_name": profile.get("display_name") or "",
                    "email": profile.get("email"),
                    "team_id": member.get("team_id"),
                },
            )
            records += 1

    channels = get_json(f"{API_BASE}/conversations.list", token, params={"types": "public_channel", "limit": 50})
    if not channels.get("ok", False):
        raise RuntimeError(str(channels.get("error", "Slack channel sync failed.")))
    for channel in channels.get("channels", []):
        channel_id = channel.get("id")
        if not channel_id:
            continue
        history = get_json(f"{API_BASE}/conversations.history", token, params={"channel": channel_id, "limit": 50})
        if not history.get("ok", False):
            continue
        for message in history.get("messages", []):
            ts = message.get("ts")
            if not ts:
                continue
            upsert_connector_record(
                user_id,
                "slack",
                f"{channel_id}-{ts}",
                {
                    "type": "slack_message",
                    "channel_id": channel_id,
                    "channel_name": channel.get("name", ""),
                    "user": message.get("user", ""),
                    "text": message.get("text", ""),
                    "ts": ts,
                },
            )
            records += 1
    save_connection(user_id, "slack", {"status": "connected", "last_synced_at": now_iso()})
    return {"synced": True, "records": records}


def refresh_token_if_expired(user_id: str) -> bool:
    return True
