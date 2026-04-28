from __future__ import annotations

import importlib
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse

from models.schemas import (
    ConnectorConnectResponse,
    ConnectorStatus,
    ConnectorSyncResponse,
    ContactsResponse,
    DriveFolderRequest,
    DriveFolderResponse,
    UserResponse,
)
from routers.clients import require_user
from services.auth_service import frontend_url, oauth_error_redirect
from services.connectors import CONNECTORS, ConnectorDefinition, connector_available, get_connector
from services.contact_discovery import discover_contacts
from services.firebase_service import delete_connection, get_connection, list_connections, update_connection_status, user_id_from_oauth_state


router = APIRouter(prefix="/connectors", tags=["connectors"])


def _service(connector: ConnectorDefinition) -> Any:
    return importlib.import_module(connector.service_module)


def _status_for(connector: ConnectorDefinition, connection: dict[str, Any] | None) -> ConnectorStatus:
    available = connector_available(connector)
    status = "not_connected"
    connected_at = None
    extra: dict[str, Any] = {}
    if connection:
        status = connection.get("status", "connected")
        connected_at = connection.get("connected_at")
        extra = connection.get("extra") or {}
    return ConnectorStatus(
        id=connector.id,
        name=connector.name,
        icon=connector.icon,
        description=connector.description,
        auth_type=connector.auth_type,  # type: ignore[arg-type]
        scopes=connector.scopes,
        status=status,
        connected_at=connected_at,
        available=available,
        setup_message=None if available else connector.setup_message,
        extra=extra,
    )


@router.get("", response_model=list[ConnectorStatus])
async def list_connector_statuses(user: UserResponse = Depends(require_user)) -> list[ConnectorStatus]:
    connections = await run_in_threadpool(list_connections, user.id)
    return [_status_for(connector, connections.get(connector.id)) for connector in CONNECTORS.values()]


@router.get("/contacts", response_model=ContactsResponse)
async def list_connector_contacts(user: UserResponse = Depends(require_user)) -> ContactsResponse:
    return ContactsResponse(**await run_in_threadpool(discover_contacts, user.id))


@router.get("/{connector_id}/connect", response_model=ConnectorConnectResponse)
async def connect_connector(connector_id: str, user: UserResponse = Depends(require_user)) -> ConnectorConnectResponse:
    connector = get_connector(connector_id)
    if connector is None:
        raise HTTPException(status_code=404, detail="Connector not found")
    if not connector_available(connector):
        raise HTTPException(status_code=400, detail=connector.setup_message)
    auth_url = await run_in_threadpool(_service(connector).get_auth_url, user.id)
    return ConnectorConnectResponse(auth_url=auth_url)


@router.get("/{connector_id}/callback")
async def connector_callback(connector_id: str, code: str | None = None, state: str | None = None, error: str | None = None) -> RedirectResponse:
    connector = get_connector(connector_id)
    if connector is None:
        return RedirectResponse(oauth_error_redirect("Unknown connector."))
    if error:
        return RedirectResponse(f"{frontend_url()}/settings/connections?error={connector_id}")
    if not code or not state:
        return RedirectResponse(oauth_error_redirect("Connector authorization failed."))
    try:
        user_id = user_id_from_oauth_state(state)
        await run_in_threadpool(_service(connector).handle_callback, code, state, user_id)
    except Exception:
        return RedirectResponse(oauth_error_redirect(f"{connector.name} connection failed. Please try again."))
    return RedirectResponse(f"{frontend_url()}/settings/connections?connected={connector_id}")


@router.post("/drive/set-folder", response_model=DriveFolderResponse)
async def set_drive_folder(payload: DriveFolderRequest, user: UserResponse = Depends(require_user)) -> DriveFolderResponse:
    connector = get_connector("drive")
    if connector is None:
        raise HTTPException(status_code=404, detail="Connector not found")
    await run_in_threadpool(_service(connector).set_folder, user.id, payload.folder_id)
    return DriveFolderResponse(ok=True)


@router.delete("/{connector_id}")
async def disconnect_connector(connector_id: str, user: UserResponse = Depends(require_user)) -> dict[str, bool]:
    if get_connector(connector_id) is None:
        raise HTTPException(status_code=404, detail="Connector not found")
    await run_in_threadpool(delete_connection, user.id, connector_id)
    return {"disconnected": True}


@router.post("/{connector_id}/sync", response_model=ConnectorSyncResponse)
async def sync_connector(connector_id: str, user: UserResponse = Depends(require_user)) -> ConnectorSyncResponse:
    connector = get_connector(connector_id)
    if connector is None:
        raise HTTPException(status_code=404, detail="Connector not found")
    if not connector_available(connector):
        raise HTTPException(status_code=400, detail=connector.setup_message)
    if await run_in_threadpool(get_connection, user.id, connector_id) is None:
        raise HTTPException(status_code=400, detail=f"{connector.name} is not connected.")
    await run_in_threadpool(update_connection_status, user.id, connector_id, "syncing", None)
    try:
        result = await run_in_threadpool(_service(connector).sync, user.id)
    except Exception as exc:
        await run_in_threadpool(update_connection_status, user.id, connector_id, "error", str(exc))
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ConnectorSyncResponse(synced=bool(result.get("synced", True)), records=int(result.get("records") or 0))
