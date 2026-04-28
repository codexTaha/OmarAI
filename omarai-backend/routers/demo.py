from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool

from models.schemas import UserResponse
from routers.clients import require_user
from seed_demo import seed_demo_clients


router = APIRouter(prefix="/demo", tags=["demo"])


@router.post("/seed")
async def seed_demo(user: UserResponse = Depends(require_user)) -> dict[str, bool]:
    await run_in_threadpool(seed_demo_clients, user.id)
    return {"seeded": True}
