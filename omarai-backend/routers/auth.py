from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse

from models.schemas import UserResponse
from routers.clients import require_user
from services.auth_service import (
    AUTH_SCOPES,
    build_auth_url,
    clear_session_cookie,
    exchange_google_login,
    frontend_url,
    oauth_error_redirect,
    set_session_cookie,
)


router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/google/start")
async def google_start(next: str = "/") -> RedirectResponse:
    auth_url = build_auth_url("login", AUTH_SCOPES, "/auth/google/callback", next_path=next)
    return RedirectResponse(auth_url)


@router.get("/google/callback")
async def google_callback(request: Request) -> RedirectResponse:
    try:
        user, next_path = exchange_google_login(str(request.url))
    except Exception:
        return RedirectResponse(oauth_error_redirect("Google sign-in failed. Please try again."))
    response = RedirectResponse(f"{frontend_url()}{next_path}")
    set_session_cookie(response, user)
    return response


@router.get("/me", response_model=UserResponse)
async def me(user: UserResponse = Depends(require_user)) -> UserResponse:
    return user


@router.post("/logout")
async def logout(response: Response) -> dict[str, bool]:
    clear_session_cookie(response)
    return {"ok": True}
