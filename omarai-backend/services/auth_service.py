from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

from fastapi import HTTPException, Request, Response
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from google_auth_oauthlib.flow import Flow

from models.schemas import UserResponse
from services.firebase_service import ROOT_DIR, ensure_user, get_user, load_environment


SESSION_COOKIE = "omarai_session"
SESSION_TTL_SECONDS = 60 * 60 * 24 * 14
AUTH_SCOPES = ["openid", "https://www.googleapis.com/auth/userinfo.email", "https://www.googleapis.com/auth/userinfo.profile"]


def _resolve_backend_path(value: str) -> str:
    path = Path(value).expanduser()
    if path.is_absolute():
        return str(path)
    return str((ROOT_DIR / path).resolve())


def frontend_url() -> str:
    return os.getenv("FRONTEND_URL", "http://127.0.0.1:3001")


def backend_url() -> str:
    return os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")


def google_redirect_uri() -> str:
    return os.getenv("GOOGLE_REDIRECT_URI", f"{backend_url()}/auth/google/callback").rstrip("/")


def legacy_gmail_redirect_uri() -> str:
    return os.getenv("LEGACY_GMAIL_REDIRECT_URI", f"{backend_url()}/gmail/oauth2callback").rstrip("/")


def connector_redirect_uri(connector_id: str) -> str:
    env_name = f"{connector_id.upper()}_REDIRECT_URI"
    return os.getenv(env_name, f"{backend_url()}/connectors/{connector_id}/callback").rstrip("/")


def oauth_redirect_uris() -> dict[str, str]:
    return {
        "GOOGLE_REDIRECT_URI": google_redirect_uri(),
        "LEGACY_GMAIL_REDIRECT_URI": legacy_gmail_redirect_uri(),
        "GMAIL_REDIRECT_URI": connector_redirect_uri("gmail"),
        "CALENDAR_REDIRECT_URI": connector_redirect_uri("calendar"),
        "DRIVE_REDIRECT_URI": connector_redirect_uri("drive"),
    }


def allow_local_http_oauth() -> None:
    parsed = urlparse(backend_url())
    if parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1"}:
        os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")


def session_secret() -> bytes:
    load_environment()
    value = os.getenv("SESSION_SECRET") or os.getenv("GEMINI_API_KEY")
    if not value:
        raise RuntimeError("SESSION_SECRET or GEMINI_API_KEY is required for signed sessions.")
    return value.encode("utf-8")


def _b64encode(payload: bytes) -> str:
    return base64.urlsafe_b64encode(payload).decode("utf-8").rstrip("=")


def _b64decode(payload: str) -> bytes:
    return base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))


def sign_payload(payload: dict[str, Any]) -> str:
    body = _b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(session_secret(), body.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{body}.{signature}"


def verify_signed_payload(token: str) -> dict[str, Any]:
    try:
        body, signature = token.split(".", 1)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid session") from exc
    expected = hmac.new(session_secret(), body.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=401, detail="Invalid session")
    payload = json.loads(_b64decode(body))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=401, detail="Session expired")
    return payload


def user_id_from_email(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()


def set_session_cookie(response: Response, user: UserResponse) -> None:
    token = sign_payload({"sub": user.id, "email": str(user.email), "exp": int(time.time()) + SESSION_TTL_SECONDS})
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")


def current_user_from_request(request: Request) -> UserResponse:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = verify_signed_payload(token)
    user = get_user(str(payload["sub"]))
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def oauth_client_config() -> dict[str, Any]:
    load_environment()
    path = _resolve_backend_path(os.environ["GMAIL_CREDENTIALS_PATH"])
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    config = data.get("web") or data.get("installed")
    if not config:
        raise RuntimeError("Google OAuth credentials must contain a web or installed client.")
    return config


def google_client_id() -> str:
    return str(oauth_client_config()["client_id"])


def create_oauth_state(kind: str, user_id: str | None = None, next_path: str = "/") -> str:
    return sign_payload(
        {
            "kind": kind,
            "user_id": user_id,
            "next": next_path,
            "exp": int(time.time()) + 600,
        }
    )


def read_oauth_state(state: str, expected_kind: str) -> dict[str, Any]:
    payload = verify_signed_payload(state)
    if payload.get("kind") != expected_kind:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")
    return payload


def build_flow(scopes: list[str], redirect_path: str) -> Flow:
    load_environment()
    allow_local_http_oauth()
    credentials_path = _resolve_backend_path(os.environ["GMAIL_CREDENTIALS_PATH"])
    flow = Flow.from_client_secrets_file(credentials_path, scopes=scopes)
    if redirect_path == "/auth/google/callback":
        flow.redirect_uri = google_redirect_uri()
    elif redirect_path == "/gmail/oauth2callback":
        flow.redirect_uri = legacy_gmail_redirect_uri()
    elif redirect_path.startswith("/connectors/"):
        connector_id = redirect_path.split("/", 3)[2]
        flow.redirect_uri = connector_redirect_uri(connector_id)
    else:
        flow.redirect_uri = f"{backend_url()}{redirect_path}".rstrip("/")
    return flow


def build_auth_url(kind: str, scopes: list[str], redirect_path: str, user_id: str | None = None, next_path: str = "/") -> str:
    flow = build_flow(scopes, redirect_path)
    state = create_oauth_state(kind, user_id=user_id, next_path=next_path)
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=state,
    )
    return auth_url


def oauth_error_redirect(message: str) -> str:
    return f"{frontend_url()}/login?error={quote(message)}"


def exchange_google_login(authorization_response: str) -> tuple[UserResponse, str]:
    flow = build_flow(AUTH_SCOPES, "/auth/google/callback")
    flow.fetch_token(authorization_response=authorization_response)
    credentials = flow.credentials
    info = id_token.verify_oauth2_token(credentials.id_token, GoogleRequest(), google_client_id())
    email = str(info["email"]).lower()
    user = ensure_user(
        {
            "id": user_id_from_email(email),
            "email": email,
            "name": info.get("name"),
            "picture": info.get("picture"),
        }
    )
    state = flow.oauth2session.state or parse_qs(urlparse(authorization_response).query).get("state", [""])[0]
    next_path = "/"
    if state:
        try:
            next_path = str(read_oauth_state(state, "login").get("next") or "/")
        except Exception:
            next_path = "/"
    return user, next_path
