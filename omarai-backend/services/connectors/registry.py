from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ConnectorDefinition:
    id: str
    name: str
    icon: str
    description: str
    auth_type: str
    scopes: list[str]
    service_module: str
    required_env: list[str]
    setup_message: str


CONNECTORS: dict[str, ConnectorDefinition] = {
    "gmail": ConnectorDefinition(
        id="gmail",
        name="Gmail",
        icon="✉️",
        description="Reads client email history from Gmail.",
        auth_type="google_oauth",
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
        service_module="services.connectors.gmail_connector",
        required_env=[],
        setup_message="Google OAuth credentials are missing.",
    ),
    "notion": ConnectorDefinition(
        id="notion",
        name="Notion",
        icon="📝",
        description="Reads shared pages, databases, scope notes, and delivery docs.",
        auth_type="oauth2",
        scopes=["read_content", "read_user_without_email"],
        service_module="services.connectors.notion_connector",
        required_env=["NOTION_CLIENT_ID", "NOTION_CLIENT_SECRET"],
        setup_message="Add NOTION_CLIENT_ID and NOTION_CLIENT_SECRET to enable Notion.",
    ),
    "slack": ConnectorDefinition(
        id="slack",
        name="Slack",
        icon="💬",
        description="Reads recent messages from connected public Slack channels.",
        auth_type="oauth2",
        scopes=["channels:history", "channels:read", "users:read"],
        service_module="services.connectors.slack_connector",
        required_env=["SLACK_CLIENT_ID", "SLACK_CLIENT_SECRET"],
        setup_message="Add SLACK_CLIENT_ID and SLACK_CLIENT_SECRET to enable Slack.",
    ),
    "calendar": ConnectorDefinition(
        id="calendar",
        name="Google Calendar",
        icon="📅",
        description="Reads upcoming meetings and deadlines for the next 30 days.",
        auth_type="google_oauth",
        scopes=["https://www.googleapis.com/auth/calendar.readonly"],
        service_module="services.connectors.calendar_connector",
        required_env=[],
        setup_message="Google OAuth credentials are missing.",
    ),
    "drive": ConnectorDefinition(
        id="drive",
        name="Google Drive",
        icon="📁",
        description="Reads file names and modified dates from one selected Drive folder.",
        auth_type="google_oauth",
        scopes=["https://www.googleapis.com/auth/drive.file"],
        service_module="services.connectors.drive_connector",
        required_env=[],
        setup_message="Google OAuth credentials are missing.",
    ),
}


def get_connector(connector_id: str) -> ConnectorDefinition | None:
    return CONNECTORS.get(connector_id)


def connector_available(connector: ConnectorDefinition) -> bool:
    return all(os.getenv(name) for name in connector.required_env)
