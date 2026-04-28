from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool

from models.schemas import UserResponse
from routers.clients import require_user
from services.context_engine import reconstruct_client_context
from services.firebase_service import list_client_docs, list_client_ids
from services.triage_engine import generate_daily_triage


router = APIRouter(prefix="/triage", tags=["triage"])


@router.get("")
async def get_triage(user: UserResponse = Depends(require_user)) -> dict[str, Any]:
    client_ids = await run_in_threadpool(list_client_ids, user.id)
    return await run_in_threadpool(generate_daily_triage, user.id, client_ids)


@router.post("/refresh")
async def refresh_triage(user: UserResponse = Depends(require_user)) -> dict[str, Any]:
    clients = await run_in_threadpool(list_client_docs, user.id)
    for client in clients:
        await run_in_threadpool(reconstruct_client_context, user.id, client.id, client.name)
    client_ids = [client.id for client in clients]
    return await run_in_threadpool(generate_daily_triage, user.id, client_ids)
