from __future__ import annotations

import random
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from models.schemas import (
    ChatMessage,
    ChatResponse,
    ClientContextResponse,
    ClientCreate,
    ClientResponse,
    InvoiceRequest,
    InvoiceResponse,
    UserResponse,
)
from services.auth_service import current_user_from_request
from services.context_engine import reconstruct_client_context
from services.firebase_service import create_client_doc, get_client_doc, list_client_docs, list_client_emails
from services.gemini_service import ask_gemini


router = APIRouter(prefix="/clients", tags=["clients"])

CHAT_SYSTEM_PROMPT = """You are Omar's personal client relationship assistant.
Omar is a solo freelancer. You have deep context about this specific client.
Be direct, specific, and practical. Use real names, dates, and amounts from the data.
Never guess or make up facts. If something is not in the data, say so clearly.
Keep answers under 4 sentences unless a list is genuinely more helpful."""

INVOICE_SYSTEM_PROMPT = """You are a professional invoice generator.
Output ONLY valid raw HTML starting with <!DOCTYPE html>.
No markdown. No code fences. No explanation. Pure HTML only."""


def require_user(request: Request) -> UserResponse:
    return current_user_from_request(request)


def _format_chat_email(email: dict[str, Any]) -> str:
    body = str(email.get("body_text") or "")[:500]
    return "\n".join(
        [
            f"[{email.get('date', '')}] {email.get('from', '')} → {email.get('to', '')}",
            f"Subject: {email.get('subject', '')}",
            body,
            "---",
        ]
    )


def _format_recent_emails(emails: list[dict[str, Any]]) -> str:
    recent_emails = emails[-15:]
    if not recent_emails:
        return "No recent emails found."
    return "\n".join(_format_chat_email(email) for email in recent_emails)


def _format_chat_history(chat_history: list[dict[str, Any]]) -> str:
    formatted: list[str] = []
    for item in chat_history[-5:]:
        role = str(item.get("role") or item.get("sender") or "").lower()
        speaker = "AI" if role in {"ai", "assistant"} else "Omar"
        content = str(item.get("content") or item.get("message") or item.get("text") or "")
        if content:
            formatted.append(f"{speaker}: {content}")
    return "\n".join(formatted) if formatted else "No previous conversation."


def _build_chat_prompt(
    client_name: str,
    context_summary: str,
    formatted_emails: str,
    formatted_chat_history: str,
    question: str,
) -> str:
    return f"""Client: {client_name}

--- CONTEXT SUMMARY ---
{context_summary}

--- RECENT EMAILS (last 15) ---
{formatted_emails}

--- PREVIOUS CONVERSATION ---
{formatted_chat_history}

Omar asks: {question}"""


def _strip_markdown_fences(value: str) -> str:
    clean = value.strip()
    if clean.startswith("```"):
        clean = re.sub(r"^```(?:html)?", "", clean, flags=re.IGNORECASE).strip()
        clean = re.sub(r"```$", "", clean).strip()
    return clean


def _build_invoice_prompt(payload: InvoiceRequest, invoice_number: int, today: str, due_date: str) -> str:
    return f"""Generate a clean, world-class professional invoice with this data:
Invoice Number: INV-{invoice_number}
Date Issued: {today}
Date Due: {due_date}
From: Omar — Independent Freelancer | omar@omarai.com
To: {payload.client_name} | {payload.client_email}
Service Rendered: {payload.milestone}
Amount: PKR {payload.amount}
Payment Terms: Net 30 days

Design requirements — make it look like it came from a top-tier agency:
- Use Google Font 'Inter' loaded via CDN
- White background (#ffffff), primary accent color #6366f1 (indigo)
- Large 'INVOICE' header top left, invoice number top right
- Clean horizontal rules separating sections
- Sender and client info in a clean two-column row
- Itemized table: Description | Qty | Rate | Total
  (Qty: 1, Rate = Total = PKR {payload.amount})
- Subtotal row, Tax row (0% — PKR 0), bold Total row
- 'Payment Details' section with placeholder bank info:
  Bank: HBL | Account Title: Omar Freelancer | IBAN: PK00HABB0000000000000000
- Footer: 'Thank you for your business. Payment due by {due_date}.'
- A prominent 'Print / Save as PDF' button — indigo background, white text
- @media print CSS: hide the print button, reset margins to 0
- The page must be self-contained — no external JS needed"""


@router.post("", response_model=ClientResponse)
async def create_client(payload: ClientCreate, user: UserResponse = Depends(require_user)) -> ClientResponse:
    return await run_in_threadpool(create_client_doc, user.id, payload)


@router.get("", response_model=list[ClientResponse])
async def list_clients(user: UserResponse = Depends(require_user)) -> list[ClientResponse]:
    return await run_in_threadpool(list_client_docs, user.id)


@router.get("/{client_id}", response_model=ClientResponse)
async def get_client(client_id: str, user: UserResponse = Depends(require_user)) -> ClientResponse:
    client = await run_in_threadpool(get_client_doc, user.id, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    return client


@router.post("/{client_id}/context", response_model=ClientContextResponse)
async def reconstruct_context(client_id: str, user: UserResponse = Depends(require_user)) -> ClientContextResponse:
    client = await run_in_threadpool(get_client_doc, user.id, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    summary = await run_in_threadpool(reconstruct_client_context, user.id, client_id, client.name)
    return ClientContextResponse(client_id=client_id, summary=summary)


@router.post("/{client_id}/chat", response_model=ChatResponse)
async def chat_with_client_context(
    client_id: str,
    payload: ChatMessage,
    user: UserResponse = Depends(require_user),
) -> ChatResponse:
    client = await run_in_threadpool(get_client_doc, user.id, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    if not client.context_summary:
        return ChatResponse(answer="No context yet. Click 'Reconstruct Context' first.")

    emails = await run_in_threadpool(list_client_emails, user.id, client_id)
    formatted_emails = _format_recent_emails(emails)
    formatted_chat_history = _format_chat_history(payload.chat_history)
    user_prompt = _build_chat_prompt(
        client.name,
        client.context_summary,
        formatted_emails,
        formatted_chat_history,
        payload.question,
    )
    answer = await run_in_threadpool(ask_gemini, user_prompt, CHAT_SYSTEM_PROMPT)
    return ChatResponse(answer=answer)


@router.post("/{client_id}/generate-invoice", response_model=InvoiceResponse)
async def generate_invoice(
    client_id: str,
    payload: InvoiceRequest,
    user: UserResponse = Depends(require_user),
) -> InvoiceResponse:
    client = await run_in_threadpool(get_client_doc, user.id, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")

    invoice_number = random.randint(1000, 9999)
    issued_at = datetime.now(UTC)
    due_at = issued_at + timedelta(days=30)
    today = issued_at.strftime("%d %B %Y")
    due_date = due_at.strftime("%d %B %Y")
    user_prompt = _build_invoice_prompt(payload, invoice_number, today, due_date)
    response_text = await run_in_threadpool(ask_gemini, user_prompt, INVOICE_SYSTEM_PROMPT)
    return InvoiceResponse(invoice_html=_strip_markdown_fences(response_text))


@router.get("/{client_id}/emails/count")
async def count_client_emails(client_id: str, user: UserResponse = Depends(require_user)) -> dict[str, int]:
    emails = await run_in_threadpool(list_client_emails, user.id, client_id)
    return {"count": len(emails)}
