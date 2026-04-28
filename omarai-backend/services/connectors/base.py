from __future__ import annotations

import base64
import json
import os
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.credentials import Credentials

from services.auth_service import build_flow, connector_redirect_uri
from services.firebase_service import (
    consume_oauth_state,
    create_oauth_state_doc,
    get_connection,
    now_iso,
    save_connection,
    update_connection_status,
)


def redirect_uri(connector_id: str) -> str:
    return connector_redirect_uri(connector_id)


def build_google_auth_url(user_id: str, connector_id: str, scopes: list[str]) -> str:
    state = create_oauth_state_doc(user_id, connector_id)
    flow = build_flow(scopes, f"/connectors/{connector_id}/callback")
    flow.redirect_uri = redirect_uri(connector_id)
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=state,
    )
    return auth_url


def exchange_google_callback(connector_id: str, code: str, state: str, scopes: list[str]) -> tuple[str, dict[str, Any]]:
    user_id = state.split(":", 1)[0]
    consume_oauth_state(user_id, state, connector_id)
    flow = build_flow(scopes, f"/connectors/{connector_id}/callback")
    flow.redirect_uri = redirect_uri(connector_id)
    flow.fetch_token(code=code)
    credentials = flow.credentials
    token_data = json.loads(credentials.to_json())
    payload = {
        "access_token": token_data.get("token"),
        "refresh_token": token_data.get("refresh_token"),
        "token_expiry": token_data.get("expiry"),
        "token_json": credentials.to_json(),
        "scope": " ".join(scopes),
        "status": "connected",
        "connected_at": now_iso(),
        "extra": {},
    }
    save_connection(user_id, connector_id, payload)
    return user_id, payload


def oauth2_state(user_id: str, connector_id: str) -> str:
    return create_oauth_state_doc(user_id, connector_id)


def validate_oauth2_state(connector_id: str, state: str) -> str:
    user_id = state.split(":", 1)[0]
    consume_oauth_state(user_id, state, connector_id)
    return user_id


def post_form(url: str, data: dict[str, Any], headers: dict[str, str] | None = None) -> dict[str, Any]:
    with httpx.Client(timeout=30) as client:
        response = client.post(url, data=data, headers=headers or {})
        response.raise_for_status()
        return response.json()


def get_json(url: str, token: str, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> dict[str, Any]:
    request_headers = {"Authorization": f"Bearer {token}", **(headers or {})}
    with httpx.Client(timeout=30) as client:
        response = client.get(url, params=params or {}, headers=request_headers)
        response.raise_for_status()
        return response.json()


def post_json(url: str, token: str, payload: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> dict[str, Any]:
    request_headers = {"Authorization": f"Bearer {token}", **(headers or {})}
    with httpx.Client(timeout=30) as client:
        response = client.post(url, json=payload or {}, headers=request_headers)
        response.raise_for_status()
        return response.json()


def basic_auth_header(client_id: str, client_secret: str) -> str:
    encoded = base64.b64encode(f"{client_id}:{client_secret}".encode("utf-8")).decode("utf-8")
    return f"Basic {encoded}"


def is_expired(expiry: str | None) -> bool:
    if not expiry:
        return False
    try:
        return datetime.fromisoformat(expiry.replace("Z", "+00:00")) <= datetime.now(UTC) + timedelta(minutes=2)
    except ValueError:
        return False


async def get_valid_token(user_id: str, connector_id: str) -> str:
    return get_valid_token_sync(user_id, connector_id)


def get_valid_token_sync(user_id: str, connector_id: str) -> str:
    connection = get_connection(user_id, connector_id)
    if not connection:
        raise RuntimeError(f"{connector_id} is not connected.")
    token = connection.get("access_token")
    if token and not is_expired(connection.get("token_expiry")):
        return str(token)
    refresh = connection.get("refresh_token")
    token_json = connection.get("token_json")
    if token_json and refresh:
        scopes = str(connection.get("scope") or "").split()
        credentials = Credentials.from_authorized_user_info(json.loads(token_json), scopes)
        credentials.refresh(GoogleRequest())
        token_data = json.loads(credentials.to_json())
        save_connection(
            user_id,
            connector_id,
            {
                "access_token": token_data.get("token"),
                "refresh_token": token_data.get("refresh_token") or refresh,
                "token_expiry": token_data.get("expiry"),
                "token_json": credentials.to_json(),
                "scope": connection.get("scope", ""),
                "status": "connected",
                "extra": connection.get("extra") or {},
            },
        )
        return str(token_data.get("token"))
    if token:
        return str(token)
    update_connection_status(user_id, connector_id, "error", "Missing access token.")
    raise RuntimeError(f"{connector_id} token is missing.")


def query_string(params: dict[str, Any]) -> str:
    return urlencode({key: value for key, value in params.items() if value is not None})
