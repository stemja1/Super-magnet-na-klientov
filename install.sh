#!/usr/bin/env bash
# =============================================================================
# install.sh — jednoklikový inštalátor (Linux / macOS / WSL).
# Inštaluje backend (venv), frontend (npm), pripraví .env a spustí backend.
# Sťahovanie LLM modelov je voliteľné (interaktívne).
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

echo "==> Super magnet na klientov — inštalácia"

# ---- Backend ---------------------------------------------------------------
echo "==> Backend: venv + závislosti"
cd "$ROOT/backend"
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt -q
deactivate

# ---- Frontend --------------------------------------------------------------
echo "==> Frontend: npm install"
cd "$ROOT/frontend"
if command -v npm >/dev/null 2>&1; then
  npm ci -q
else
  echo "UPOZORNENIE: npm nie je dostupné — frontend nebol nainštalovaný." >&2
fi

if [[ ! -f "$ROOT/backend/.env" ]]; then
  cp "$ROOT/infrastructure/dev.env.example" "$ROOT/backend/.env"
fi
# ---- Voliteľné stiahnutie modelu ------------------------------------------
read -r -p "Stiahnuť testovací model Qwen3 0.6B (639 MB) a CPU runtime? (y/N): " DL || DL=n
if [[ $DL == [yY] ]]; then
  "$ROOT/backend/.venv/bin/python" -m pip install --only-binary=:all: --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu llama-cpp-python==0.3.38 &&
    "$ROOT/backend/.venv/bin/python" "$ROOT/models/download_test_model.py" || \
    echo "Sťahovanie zlyhalo — model môžeš pridať neskôr (models/README.md)."
fi

# ---- Spustenie -------------------------------------------------------------
read -r -p "Spustiť backend teraz? (y/N): " RUN || RUN=n
if [[ $RUN == [yY] ]]; then
  cd "$ROOT/backend"
  source .venv/bin/activate
  uvicorn app.main:app --host 127.0.0.1 --port 8000
fi

echo "==> Inštalácia dokončená. Frontend: cd frontend && npm run dev"
