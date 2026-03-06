#!/usr/bin/env bash
set -euo pipefail

echo "============================================================"
echo "  Field Manager -- Installation"
echo "============================================================"
echo

# ── Check Python ─────────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
    echo "[ERROR] python3 not found. Install Python 3.10+ first."
    exit 1
fi
PYVER=$(python3 --version 2>&1)
echo "[OK] $PYVER found."

# ── Virtual environment ──────────────────────────────────────
if [ ! -d ".venv" ]; then
    echo
    echo "[STEP] Creating virtual environment..."
    python3 -m venv .venv
    echo "[OK] Virtual environment created in .venv/"
else
    echo "[OK] Virtual environment already exists."
fi

# ── Activate venv ────────────────────────────────────────────
source .venv/bin/activate
echo "[OK] Virtual environment activated."

# ── Upgrade pip ──────────────────────────────────────────────
echo
echo "[STEP] Upgrading pip..."
pip install --upgrade pip --quiet

# ── Install dependencies ─────────────────────────────────────
echo
echo "[STEP] Installing dependencies from requirements.txt..."
pip install -r requirements.txt
echo "[OK] Dependencies installed."

# ── Check .env ───────────────────────────────────────────────
echo
if [ ! -f ".env" ]; then
    echo "[WARNING] .env file not found. Make sure DB_URL and DB_URL_DJANGO are set."
else
    echo "[OK] .env file found."
fi

# ── PostgreSQL schemas ────────────────────────────────────────
# Schemas "django" and "public" must already exist before running migrations.
# If you need to create them, run once as superuser:
#   psql -U postgres -d field_manager \
#     -c 'CREATE SCHEMA IF NOT EXISTS "django"; GRANT ALL ON SCHEMA "django" TO <your_user>;'
echo
echo "[INFO] Skipping schema creation — schemas must already exist in PostgreSQL."

# ── Migrations ───────────────────────────────────────────────
# Migration files are shipped with the code (see cases/migrations/ and
# authentication/migrations/). The two databases must be migrated separately:
#   default → schema "django"  → Django system tables (admin, auth, sessions…)
#   app     → schema "public"  → application tables (users, cases, …)
echo
echo "[STEP] Running migrations on 'default' database (Django system tables)..."
python manage.py migrate --database=default

echo
echo "[STEP] Running migrations on 'app' database (application tables)..."
python manage.py migrate --database=app

# ── Collect static files ─────────────────────────────────────
echo
echo "[STEP] Collecting static files..."
python manage.py collectstatic --noinput --quiet
echo "[OK] Static files collected."

# ── Create admin user ────────────────────────────────────────
echo
echo "[STEP] Creating default admin user..."
python manage.py create_admin_user \
    --email admin@fieldmanager.io \
    --password admin123 \
    --first-name Admin \
    --last-name User
echo "[OK] Admin user ready: admin@fieldmanager.io / admin123"

echo
echo "============================================================"
echo "  Installation complete!"
echo "  Run './run.sh' to start the development server."
echo "============================================================"
echo
