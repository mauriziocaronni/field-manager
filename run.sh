#!/usr/bin/env bash
set -euo pipefail

echo "============================================================"
echo "  Field Manager -- Development Server"
echo "============================================================"
echo

# ── Check virtual environment ────────────────────────────────
if [ ! -f ".venv/bin/activate" ]; then
    echo "[ERROR] Virtual environment not found. Run ./install.sh first."
    exit 1
fi

source .venv/bin/activate
echo "[OK] Virtual environment activated."

# ── Check .env ───────────────────────────────────────────────
if [ ! -f ".env" ]; then
    echo "[WARNING] .env file not found. Database connections may fail."
fi

# ── WXO demo mode (unsecure embedded chat) ───────────────────
echo "[STEP] Enforcing WXO embedded chat unsecure mode for demo..."
if [ -x "scripts/wxo_demo_unsecure.sh" ]; then
    scripts/wxo_demo_unsecure.sh || true
else
    echo "[WXO] scripts/wxo_demo_unsecure.sh not found; skipping."
fi
echo

# ── Celery worker ────────────────────────────────────────────
echo "[STEP] Starting Celery worker in background..."
celery -A field_manager worker --loglevel=info &
CELERY_PID=$!
echo "[OK] Celery worker started (PID $CELERY_PID)."
echo "[NOTE] Redis must be running on localhost:6379."
echo "       Install via: brew install redis && brew services start redis"
echo
echo "[NOTE] Lima (WXO Developer Edition) occupa porte come 8001 e 8080 su IPv6."
echo "       Usa sempre http://127.0.0.1:8002 — non localhost — per evitare conflitti."
echo

# ── Start Django server ──────────────────────────────────────
echo
echo "[STEP] Starting Django development server on http://127.0.0.1:8002"
echo "       Press Ctrl+C to stop."
echo
echo "  Login:       http://127.0.0.1:8002/auth/login/"
echo "  Admin:       http://127.0.0.1:8002/admin/"
echo "  Credentials: admin@fieldmanager.io / admin123"
echo
echo "============================================================"
echo

python manage.py runserver 127.0.0.1:8002
