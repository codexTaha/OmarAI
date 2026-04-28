#!/usr/bin/env bash
set -euo pipefail

main() {
  if [ "$#" -ne 1 ]; then
    echo "Usage: bash deploy.sh <gcp_project_id>" >&2
    return 1
  fi

  local project_id="$1"
  local service_name="omarai-backend"
  local region="${REGION:-us-central1}"

  if [ ! -f ".env" ]; then
    echo ".env not found. Run this script from omarai-backend/." >&2
    return 1
  fi

  set -a
  # shellcheck disable=SC1091
  source .env
  set +a

  if [ -z "${GEMINI_API_KEY:-}" ]; then
    echo "GEMINI_API_KEY is missing from .env" >&2
    return 1
  fi
  local gemini_model="${GEMINI_MODEL:-gemini-3.1-flash-lite-preview}"

  gcloud config set project "${project_id}"
  gcloud builds submit --tag "gcr.io/${project_id}/${service_name}"
  gcloud run deploy "${service_name}" \
    --image "gcr.io/${project_id}/${service_name}" \
    --platform managed \
    --region "${region}" \
    --allow-unauthenticated \
    --set-env-vars "GEMINI_API_KEY=${GEMINI_API_KEY},GEMINI_MODEL=${gemini_model},FIREBASE_PROJECT_ID=${FIREBASE_PROJECT_ID:-${project_id}},GCP_PROJECT_ID=${GCP_PROJECT_ID:-${project_id}},GOOGLE_APPLICATION_CREDENTIALS=/secrets/serviceAccountKey.json,GMAIL_CREDENTIALS_PATH=/secrets/credentials.json"

  gcloud run services describe "${service_name}" \
    --region "${region}" \
    --format "value(status.url)"
}

main "$@"
