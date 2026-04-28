from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool

from models.schemas import UserResponse, WorkspaceResponse
from routers.clients import require_user
from services.firebase_service import get_workspace


router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("/current", response_model=WorkspaceResponse)
async def current_workspace(user: UserResponse = Depends(require_user)) -> WorkspaceResponse:
    return await run_in_threadpool(get_workspace, user.id)
