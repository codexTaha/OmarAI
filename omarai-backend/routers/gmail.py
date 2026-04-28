from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse

from models.schemas import AuthUrlResponse, UserResponse
from routers.clients import require_user
from services.auth_service import frontend_url, oauth_error_redirect
from services.connectors.gmail_connector import get_auth_url, handle_callback


router = APIRouter(prefix="/gmail", tags=["gmail"])


@router.post("/connect", response_model=AuthUrlResponse)
async def connect_gmail(user: UserResponse = Depends(require_user)) -> AuthUrlResponse:
    return AuthUrlResponse(auth_url=get_auth_url(user.id))


@router.get("/oauth2callback")
async def gmail_oauth_callback(request: Request) -> RedirectResponse:
    try:
        code = request.query_params.get("code")
        state = request.query_params.get("state")
        if not code or not state:
            raise RuntimeError("Missing OAuth callback parameters.")
        handle_callback(code, state)
    except Exception:
        return RedirectResponse(oauth_error_redirect("Gmail connection failed. Please try again."))
    return RedirectResponse(f"{frontend_url()}/settings/connections?connected=gmail")
