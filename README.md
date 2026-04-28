# OmarAI — Multi-User Freelancer Workspace

OmarAI is a production-oriented SaaS app for solo freelancers. Users sign in with Google, connect Gmail with read-only OAuth, add clients, sync real communication history, reconstruct context with Gemini, generate daily triage, chat about each client, and generate invoice HTML from missed billings.

## To run backend
cd omarai-backend
pip install -r requirements.txt
uvicorn main:app --reload

## To run frontend
cd omarai-frontend
npm install && npm run dev

## Required local env
Backend env is loaded from `omarai-backend/.env` with `python-dotenv`.

Required:
- `GEMINI_API_KEY`
- `GEMINI_MODEL=gemini-3.1-flash-lite-preview`
- `FIREBASE_PROJECT_ID`
- `GCP_PROJECT_ID`
- `GOOGLE_APPLICATION_CREDENTIALS=../secrets/serviceAccountKey.json`
- `GMAIL_CREDENTIALS_PATH=../secrets/credentials.json`

Frontend:
- `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000`
- `NEXT_PUBLIC_GOOGLE_PICKER_API_KEY`
- `NEXT_PUBLIC_GOOGLE_APP_ID`
- `NEXT_PUBLIC_GOOGLE_CLIENT_ID`

Use the frontend at `http://127.0.0.1:3001` locally so the signed backend session cookie is sent consistently to `127.0.0.1:8000`.

For local OAuth, the Google OAuth client must allow these redirect URIs:
- `http://127.0.0.1:8000/auth/google/callback`
- `http://127.0.0.1:8000/connectors/gmail/callback`
- `http://127.0.0.1:8000/connectors/calendar/callback`
- `http://127.0.0.1:8000/connectors/drive/callback`

The Gmail integration requests read-only scope only: `https://www.googleapis.com/auth/gmail.readonly`.

Optional app connector env:
- `NOTION_CLIENT_ID`, `NOTION_CLIENT_SECRET`, `NOTION_REDIRECT_URI=http://127.0.0.1:8000/connectors/notion/callback`
- `SLACK_CLIENT_ID`, `SLACK_CLIENT_SECRET`, `SLACK_REDIRECT_URI=http://127.0.0.1:8000/connectors/slack/callback`

## Backend API
- `GET /health`
- `GET /auth/me`
- `POST /auth/logout`
- `GET /auth/google/start`
- `POST /gmail/connect`
- `POST /gmail/sync`
- `GET /connectors`
- `GET /connectors/{connector_id}/connect`
- `GET /connectors/{connector_id}/callback`
- `DELETE /connectors/{connector_id}`
- `POST /connectors/{connector_id}/sync`
- `POST /connectors/drive/set-folder`
- `GET /workspaces/current`
- `POST /clients`
- `GET /clients`
- `GET /clients/{client_id}`
- `POST /clients/{client_id}/context`
- `POST /clients/{client_id}/chat`
- `POST /clients/{client_id}/generate-invoice`
- `GET /triage`
- `POST /triage/refresh`
- `POST /demo/seed` optional authenticated fallback only

## Deploy backend to Cloud Run
cd omarai-backend
bash deploy.sh <gcp_project_id>

The deploy script sets non-file environment variables from `.env`.
For production, mount `serviceAccountKey.json` and `credentials.json` securely with Google Secret Manager or Cloud Run secret volumes at:
- `/secrets/serviceAccountKey.json`
- `/secrets/credentials.json`

Also set production `BACKEND_URL`, `FRONTEND_URL`, `SESSION_SECRET`, and `COOKIE_SECURE=true`.

## Deploy frontend to Vercel
cd omarai-frontend
Set `NEXT_PUBLIC_API_URL` in Vercel to the Cloud Run backend URL, then deploy with Vercel.

## Demo fallback
Normal users start with an empty workspace and real onboarding. Demo data is optional only:

cd omarai-backend
python seed_demo.py
