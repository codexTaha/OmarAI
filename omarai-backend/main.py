from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from models.schemas import HealthResponse
from routers import auth, clients, connectors, demo, gmail, ingest, triage, workspaces
from services.auth_service import oauth_redirect_uris
from services.firebase_service import initialize_firebase, load_environment
from services.gemini_service import get_gemini_client, get_model_name


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    load_environment()
    for name, uri in oauth_redirect_uris().items():
        print(f"{name}={uri}")
    initialize_firebase()
    get_gemini_client()
    yield


async def health() -> HealthResponse:
    return HealthResponse(status="ok", model=get_model_name())


def create_app() -> FastAPI:
    app = FastAPI(title="OmarAI API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://localhost:3001",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:3001",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_api_route("/health", health, methods=["GET"], response_model=HealthResponse)
    app.include_router(auth.router)
    app.include_router(clients.router)
    app.include_router(connectors.router)
    app.include_router(demo.router)
    app.include_router(gmail.router)
    app.include_router(ingest.router)
    app.include_router(triage.router)
    app.include_router(workspaces.router)
    return app


app = create_app()
