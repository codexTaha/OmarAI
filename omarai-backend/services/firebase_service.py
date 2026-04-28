from __future__ import annotations

import os
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import firebase_admin
from dotenv import load_dotenv
from firebase_admin import credentials, firestore

from models.schemas import ClientCreate, ClientResponse, UserResponse, WorkspaceResponse


ROOT_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT_DIR / ".env"
REQUIRED_ENV_VARS = (
    "GEMINI_API_KEY",
    "FIREBASE_PROJECT_ID",
    "GCP_PROJECT_ID",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "GMAIL_CREDENTIALS_PATH",
)

_db: firestore.Client | None = None


def _resolve_backend_path(value: str) -> str:
    path = Path(value).expanduser()
    if path.is_absolute():
        return str(path)
    return str((ROOT_DIR / path).resolve())


def load_environment() -> None:
    load_dotenv(ENV_PATH)
    missing = [name for name in REQUIRED_ENV_VARS if not os.getenv(name)]
    if missing:
        joined = ", ".join(missing)
        raise RuntimeError(f"Missing required environment variables: {joined}")
    os.environ.setdefault("GEMINI_MODEL", "gemini-3.1-flash-lite-preview")


def initialize_firebase() -> firestore.Client:
    global _db
    if _db is not None:
        return _db

    load_environment()
    credentials_path = _resolve_backend_path(os.environ["GOOGLE_APPLICATION_CREDENTIALS"])
    project_id = os.environ["FIREBASE_PROJECT_ID"]

    if not firebase_admin._apps:
        cred = credentials.Certificate(credentials_path)
        firebase_admin.initialize_app(cred, {"projectId": project_id})

    _db = firestore.client()
    return _db


def get_db() -> firestore.Client:
    return initialize_firebase()


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


def user_ref(user_id: str) -> Any:
    return get_db().collection("users").document(user_id)


def clients_ref(user_id: str) -> Any:
    return user_ref(user_id).collection("clients")


def connections_ref(user_id: str) -> Any:
    return user_ref(user_id).collection("connections")


def oauth_states_ref(user_id: str) -> Any:
    return user_ref(user_id).collection("oauth_states")


def ensure_user(user: dict[str, Any]) -> UserResponse:
    db_user = user_ref(user["id"])
    existing = db_user.get()
    created_at = now_iso()
    payload = {
        "id": user["id"],
        "email": user["email"],
        "name": user.get("name"),
        "picture": user.get("picture"),
        "workspace_id": user["id"],
        "updated_at": created_at,
    }
    if not existing.exists:
        payload["created_at"] = created_at
    db_user.set(payload, merge=True)
    return get_user(user["id"])  # type: ignore[return-value]


def get_user(user_id: str) -> UserResponse | None:
    doc = user_ref(user_id).get()
    if not doc.exists:
        return None
    data = doc.to_dict() or {}
    return UserResponse(
        id=data.get("id", user_id),
        email=data.get("email", ""),
        name=data.get("name"),
        picture=data.get("picture"),
        workspace_id=data.get("workspace_id", user_id),
        gmail_connected=has_gmail_tokens(user_id),
    )


def get_workspace(user_id: str) -> WorkspaceResponse:
    user = get_user(user_id)
    if user is None:
        raise RuntimeError("Authenticated user does not exist.")
    clients = list_client_docs(user_id)
    return WorkspaceResponse(
        id=user.workspace_id,
        owner_email=user.email,
        gmail_status="connected" if has_connection(user_id, "gmail") else "not_connected",
        client_count=len(clients),
    )


def save_gmail_token(user_id: str, token_json: str, google_email: str | None = None) -> None:
    user_ref(user_id).collection("integrations").document("gmail").set(
        {
            "token_json": token_json,
            "google_email": google_email,
            "status": "connected",
            "updated_at": now_iso(),
        },
        merge=True,
    )
    data = {
        "token_json": token_json,
        "connector_id": "gmail",
        "status": "connected",
        "scope": "https://www.googleapis.com/auth/gmail.readonly",
        "connected_at": now_iso(),
        "updated_at": now_iso(),
        "extra": {"google_email": google_email} if google_email else {},
    }
    try:
        import json

        parsed = json.loads(token_json)
        data["access_token"] = parsed.get("token")
        data["refresh_token"] = parsed.get("refresh_token")
        data["token_expiry"] = parsed.get("expiry")
    except Exception:
        pass
    save_connection(user_id, "gmail", data)


def get_gmail_token(user_id: str) -> dict[str, Any] | None:
    migrate_legacy_gmail_connection(user_id)
    connection = get_connection(user_id, "gmail")
    if connection and connection.get("token_json"):
        return connection
    doc = user_ref(user_id).collection("integrations").document("gmail").get()
    if not doc.exists:
        return None
    return doc.to_dict() or {}


def has_gmail_tokens(user_id: str) -> bool:
    return has_connection(user_id, "gmail")


def get_connection(user_id: str, connector_id: str) -> dict[str, Any] | None:
    doc = connections_ref(user_id).document(connector_id).get()
    if not doc.exists:
        return None
    data = doc.to_dict() or {}
    data.setdefault("connector_id", connector_id)
    return data


def has_connection(user_id: str, connector_id: str) -> bool:
    connection = get_connection(user_id, connector_id)
    return bool(connection and connection.get("status") == "connected")


def list_connections(user_id: str) -> dict[str, dict[str, Any]]:
    migrate_legacy_gmail_connection(user_id)
    return {doc.id: (doc.to_dict() or {}) for doc in connections_ref(user_id).stream()}


def save_connection(user_id: str, connector_id: str, data: dict[str, Any]) -> dict[str, Any]:
    existing = get_connection(user_id, connector_id) or {}
    payload = {
        **data,
        "connector_id": connector_id,
        "status": data.get("status", existing.get("status", "connected")),
        "connected_at": data.get("connected_at") or existing.get("connected_at") or now_iso(),
        "updated_at": now_iso(),
    }
    connections_ref(user_id).document(connector_id).set(payload, merge=True)
    return get_connection(user_id, connector_id) or payload


def update_connection_status(user_id: str, connector_id: str, status: str, error: str | None = None) -> None:
    payload: dict[str, Any] = {"status": status, "updated_at": now_iso()}
    if error:
        payload["error"] = error
    elif status != "error":
        payload["error"] = None
    connections_ref(user_id).document(connector_id).set(payload, merge=True)


def delete_connection(user_id: str, connector_id: str) -> None:
    connection_doc = connections_ref(user_id).document(connector_id)
    for record in connection_doc.collection("records").stream():
        record.reference.delete()
    connection_doc.delete()


def create_oauth_state_doc(user_id: str, connector_id: str, redirect_path: str = "/settings/connections") -> str:
    state = f"{user_id}:{secrets.token_urlsafe(32)}"
    oauth_states_ref(user_id).document(state).set(
        {
            "state": state,
            "connector_id": connector_id,
            "redirect_path": redirect_path,
            "created_at": now_iso(),
            "expires_at": (datetime.now(UTC) + timedelta(minutes=10)).isoformat(),
        }
    )
    return state


def user_id_from_oauth_state(state: str) -> str:
    if ":" not in state:
        raise RuntimeError("Invalid OAuth state.")
    return state.split(":", 1)[0]


def consume_oauth_state(user_id: str, state: str, connector_id: str) -> dict[str, Any]:
    doc_ref = oauth_states_ref(user_id).document(state)
    doc = doc_ref.get()
    if not doc.exists:
        raise RuntimeError("Invalid OAuth state.")
    data = doc.to_dict() or {}
    doc_ref.delete()
    if data.get("connector_id") != connector_id:
        raise RuntimeError("OAuth state does not match connector.")
    expires_at = data.get("expires_at")
    if expires_at and datetime.fromisoformat(expires_at) < datetime.now(UTC):
        raise RuntimeError("OAuth state expired.")
    return data


def upsert_connector_record(user_id: str, connector_id: str, record_id: str, data: dict[str, Any]) -> None:
    payload = {
        **data,
        "id": record_id,
        "connector_id": connector_id,
        "updated_at": now_iso(),
    }
    connections_ref(user_id).document(connector_id).collection("records").document(record_id).set(payload, merge=True)


def list_connector_records(user_id: str, connector_id: str) -> list[dict[str, Any]]:
    docs = connections_ref(user_id).document(connector_id).collection("records").stream()
    return [doc.to_dict() or {} for doc in docs]


def update_connection_extra(user_id: str, connector_id: str, extra: dict[str, Any]) -> dict[str, Any]:
    connection = get_connection(user_id, connector_id) or {}
    merged = {**(connection.get("extra") or {}), **extra}
    connections_ref(user_id).document(connector_id).set({"extra": merged, "updated_at": now_iso()}, merge=True)
    return get_connection(user_id, connector_id) or {}


def migrate_legacy_gmail_connection(user_id: str) -> None:
    existing = connections_ref(user_id).document("gmail").get()
    if existing.exists:
        return
    legacy = user_ref(user_id).collection("integrations").document("gmail").get()
    if not legacy.exists:
        return
    data = legacy.to_dict() or {}
    token_json = data.get("token_json")
    if not token_json:
        return
    payload: dict[str, Any] = {
        "token_json": token_json,
        "connector_id": "gmail",
        "status": data.get("status", "connected"),
        "scope": "https://www.googleapis.com/auth/gmail.readonly",
        "connected_at": data.get("updated_at") or now_iso(),
        "updated_at": now_iso(),
        "extra": {"google_email": data.get("google_email")} if data.get("google_email") else {},
    }
    try:
        import json

        parsed = json.loads(token_json)
        payload["access_token"] = parsed.get("token")
        payload["refresh_token"] = parsed.get("refresh_token")
        payload["token_expiry"] = parsed.get("expiry")
    except Exception:
        pass
    connections_ref(user_id).document("gmail").set(payload, merge=True)


def _client_from_doc(doc: Any) -> ClientResponse:
    data = doc.to_dict() or {}
    return ClientResponse(
        id=data.get("id", doc.id),
        name=data.get("name", ""),
        email=data.get("email") or None,
        whatsapp_number=data.get("whatsapp_number"),
        source=data.get("source", "manual"),
        slack_id=data.get("slack_id"),
        notion_page_id=data.get("notion_page_id"),
        context_summary=data.get("context_summary"),
        sync_status=data.get("sync_status", "not_synced"),
        last_synced_at=data.get("last_synced_at"),
        email_count=int(data.get("email_count") or 0),
        created_at=data.get("created_at", ""),
    )


def create_client_doc(user_id: str, client: ClientCreate) -> ClientResponse:
    client_id = str(uuid.uuid4())
    created_at = now_iso()
    payload = {
        "id": client_id,
        "owner_id": user_id,
        "workspace_id": user_id,
        "name": client.name.strip(),
        "email": str(client.email) if client.email else None,
        "whatsapp_number": client.whatsapp_number.strip() if client.whatsapp_number else None,
        "source": client.source or "manual",
        "slack_id": client.slack_id,
        "notion_page_id": client.notion_page_id,
        "context_summary": None,
        "sync_status": "not_synced",
        "last_synced_at": None,
        "email_count": 0,
        "created_at": created_at,
    }
    clients_ref(user_id).document(client_id).set(payload)
    return ClientResponse(**payload)


def upsert_client_doc(
    user_id: str,
    client_id: str,
    name: str,
    email: str,
    context_summary: str | None = None,
) -> ClientResponse:
    created_at = now_iso()
    payload = {
        "id": client_id,
        "owner_id": user_id,
        "workspace_id": user_id,
        "name": name,
        "email": email,
        "context_summary": context_summary,
        "sync_status": "synced",
        "last_synced_at": created_at,
        "created_at": created_at,
    }
    clients_ref(user_id).document(client_id).set(payload, merge=True)
    return _client_from_doc(clients_ref(user_id).document(client_id).get())


def list_client_docs(user_id: str) -> list[ClientResponse]:
    docs = clients_ref(user_id).order_by("created_at").stream()
    return [_client_from_doc(doc) for doc in docs]


def list_clients_with_context(user_id: str) -> list[ClientResponse]:
    return [client for client in list_client_docs(user_id) if client.context_summary]


def list_client_ids(user_id: str) -> list[str]:
    return [client.id for client in list_client_docs(user_id)]


def get_client_doc(user_id: str, client_id: str) -> ClientResponse | None:
    doc = clients_ref(user_id).document(client_id).get()
    if not doc.exists:
        return None
    return _client_from_doc(doc)


def update_client_sync_status(user_id: str, client_id: str, status: str, error: str | None = None) -> None:
    payload: dict[str, Any] = {"sync_status": status, "updated_at": now_iso()}
    if error:
        payload["sync_error"] = error
    clients_ref(user_id).document(client_id).set(payload, merge=True)


def save_client_emails(user_id: str, client_id: str, emails: list[dict[str, Any]]) -> int:
    batch = get_db().batch()
    collection = clients_ref(user_id).document(client_id).collection("emails")
    for email in emails:
        email_id = email.get("id") or str(uuid.uuid4())
        batch.set(collection.document(str(email_id)), email, merge=True)
    if emails:
        batch.commit()
    existing = list_client_emails(user_id, client_id)
    clients_ref(user_id).document(client_id).set(
        {
            "sync_status": "synced",
            "last_synced_at": now_iso(),
            "email_count": len(existing),
            "updated_at": now_iso(),
        },
        merge=True,
    )
    return len(emails)


def list_client_emails(user_id: str, client_id: str) -> list[dict[str, Any]]:
    docs = clients_ref(user_id).document(client_id).collection("emails").order_by("date").stream()
    return [doc.to_dict() or {} for doc in docs]


def update_client_context(user_id: str, client_id: str, summary: str) -> None:
    clients_ref(user_id).document(client_id).update({"context_summary": summary, "updated_at": now_iso()})


def replace_demo_emails(user_id: str, client_id: str, emails: list[dict[str, Any]]) -> int:
    collection = clients_ref(user_id).document(client_id).collection("emails")
    for doc in collection.stream():
        doc.reference.delete()
    return save_client_emails(user_id, client_id, emails)
