#!/usr/bin/env bash
# DEUS speaks with Google Cloud Text-to-Speech; recognition stays local (Vosk).
# Keeps the configured LLM providers. On Google Cloud the VM's service account needs the
# cloud-platform scope and the Text-to-Speech API enabled in its project.
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then exec sudo -E bash "$0" "$@"; fi
REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_DIR"
source "$REPO_DIR/deploy/oracle/env-file.sh"
[ -f .env ] || { echo "Run install.sh first." >&2; exit 1; }
COMPOSE=(docker compose -f docker-compose.yml -f docker-compose.cloud.yml)
VOICE="${DEUS_GOOGLE_TTS_VOICE:-pt-BR-Chirp3-HD-Charon}"
ENV=(-e DEUS_LOCAL_VOICE_MODELS_DIR=/var/lib/creation/voice -e DEUS_VOICE_TTS_PROVIDER=google -e DEUS_GOOGLE_TTS_VOICE="$VOICE")
"${COMPOSE[@]}" build api
"${COMPOSE[@]}" run --rm --no-deps "${ENV[@]}" api python -m app.voice_session.prepare
"${COMPOSE[@]}" run --rm --no-deps "${ENV[@]}" api python -m app.voice_session.verify_local
cp .env .env.before-google-voice
chmod 600 .env.before-google-voice
env_set DEUS_VOICE_SESSION_ENABLED true
env_set DEUS_VOICE_TTS_PROVIDER google
env_set DEUS_GOOGLE_TTS_VOICE "$VOICE"
env_set DEUS_LOCAL_VOICE_MODELS_DIR /var/lib/creation/voice
[ -n "$(env_get DEUS_VOICE_PRIMARY_PROVIDER)" ] || env_set DEUS_VOICE_PRIMARY_PROVIDER "$(env_get LLM_PROVIDER)"
chmod 600 .env
"${COMPOSE[@]}" up -d --no-deps --force-recreate api
for attempt in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:8000/api/v1/health/ready >/dev/null; then
    echo "DEUS voice is ready: Google $VOICE, Vosk Portuguese, inference: $(env_get DEUS_VOICE_PRIMARY_PROVIDER)."
    exit 0
  fi
  sleep 2
done
echo "API did not become ready; restoring the previous environment." >&2
cp .env.before-google-voice .env
"${COMPOSE[@]}" up -d --no-deps --force-recreate api
exit 1
