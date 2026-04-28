from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool

from models.schemas import GmailIngestRequest, GmailIngestResponse, GmailSyncRequest, SendEmailRequest, SendEmailResponse, UserResponse
from routers.clients import require_user
from services.firebase_service import get_client_doc, save_client_emails, update_client_sync_status
from services.gmail_service import fetch_emails_for_client, send_email


router = APIRouter(tags=["gmail"])


async def _sync_client(user: UserResponse, client_id: str, max_results: int = 100) -> GmailIngestResponse:
    client = await run_in_threadpool(get_client_doc, user.id, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    if not client.email:
        raise HTTPException(status_code=400, detail="This client does not have an email address to sync from Gmail.")
    await run_in_threadpool(update_client_sync_status, user.id, client_id, "syncing", None)
    try:
        emails = await run_in_threadpool(fetch_emails_for_client, user.id, str(client.email), max_results)
        count = await run_in_threadpool(save_client_emails, user.id, client_id, emails)
    except Exception as exc:
        await run_in_threadpool(update_client_sync_status, user.id, client_id, "error", str(exc))
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return GmailIngestResponse(ingested=count, client_id=client_id)


@router.post("/gmail/sync", response_model=GmailIngestResponse)
async def sync_gmail(payload: GmailSyncRequest, user: UserResponse = Depends(require_user)) -> GmailIngestResponse:
    return await _sync_client(user, payload.client_id, payload.max_results)


@router.post("/ingest/gmail", response_model=GmailIngestResponse)
async def ingest_gmail(payload: GmailIngestRequest, user: UserResponse = Depends(require_user)) -> GmailIngestResponse:
    return await _sync_client(user, payload.client_id)


@router.post("/send-email", response_model=SendEmailResponse)
async def send_email_endpoint(payload: SendEmailRequest, user: UserResponse = Depends(require_user)) -> SendEmailResponse:
    try:
        sent = await run_in_threadpool(send_email, str(payload.to), payload.subject, payload.body)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return SendEmailResponse(sent=sent)
