from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field


class HealthResponse(BaseModel):
    status: str
    model: str


class ErrorResponse(BaseModel):
    detail: str


class ClientCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr | None = None
    whatsapp_number: str | None = None
    source: str | None = "manual"
    slack_id: str | None = None
    notion_page_id: str | None = None


class ClientResponse(BaseModel):
    id: str
    name: str
    email: EmailStr | None = None
    whatsapp_number: str | None = None
    source: str | None = "manual"
    slack_id: str | None = None
    notion_page_id: str | None = None
    context_summary: str | None = None
    sync_status: str = "not_synced"
    last_synced_at: str | None = None
    email_count: int = 0
    created_at: str


class UserResponse(BaseModel):
    id: str
    email: EmailStr
    name: str | None = None
    picture: str | None = None
    workspace_id: str
    gmail_connected: bool = False


class WorkspaceResponse(BaseModel):
    id: str
    owner_email: EmailStr
    gmail_status: str
    client_count: int


class AuthUrlResponse(BaseModel):
    auth_url: str


class ConnectorStatus(BaseModel):
    id: str
    name: str
    icon: str
    description: str
    auth_type: Literal["google_oauth", "oauth2"]
    scopes: list[str]
    status: Literal["not_connected", "connected", "syncing", "error"]
    connected_at: str | None = None
    available: bool = True
    setup_message: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class ConnectorConnectResponse(BaseModel):
    auth_url: str


class ConnectorSyncResponse(BaseModel):
    synced: bool
    records: int


class DriveFolderRequest(BaseModel):
    folder_id: str = Field(min_length=1)


class DriveFolderResponse(BaseModel):
    ok: bool


class ContactSuggestion(BaseModel):
    source: Literal["gmail", "slack", "notion"]
    name: str | None = None
    email: EmailStr | None = None
    slack_id: str | None = None
    notion_page_id: str | None = None


class ContactsResponse(BaseModel):
    contacts: list[ContactSuggestion]
    sources_used: list[str]


class GmailSyncRequest(BaseModel):
    client_id: str = Field(min_length=1)
    max_results: int = Field(default=100, ge=1, le=500)


class GmailIngestRequest(BaseModel):
    client_id: str = Field(min_length=1)
    client_email: EmailStr


class GmailIngestResponse(BaseModel):
    ingested: int
    client_id: str


class SendEmailRequest(BaseModel):
    to: EmailStr
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1)


class SendEmailResponse(BaseModel):
    sent: bool


class ClientContextResponse(BaseModel):
    client_id: str
    summary: str


class ChatMessage(BaseModel):
    question: str = Field(min_length=1)
    chat_history: list[dict[str, Any]] = Field(default_factory=list)


class ChatResponse(BaseModel):
    answer: str


class InvoiceRequest(BaseModel):
    milestone: str = Field(min_length=1)
    amount: str = Field(min_length=1)
    client_name: str = Field(min_length=1)
    client_email: EmailStr


class InvoiceResponse(BaseModel):
    invoice_html: str


class PriorityAction(BaseModel):
    client: str
    action: str
    reason: str
    urgency: Literal["HIGH", "MEDIUM", "LOW"]
    follow_up_date: str
    draft_message: str


class OverdueInvoice(BaseModel):
    client: str
    amount: str
    days_overdue: int
    follow_up_date: str
    chase_draft: str


class MissedBilling(BaseModel):
    client_id: str
    client: str
    milestone: str
    suggested_amount: str


class TriageResponse(BaseModel):
    priority_actions: list[PriorityAction]
    overdue_invoices: list[OverdueInvoice]
    missed_billings: list[MissedBilling]
    today_summary: str


JsonDict = dict[str, Any]
