#!/usr/bin/env bash
# Zonda — deploy script (run from your local machine / CI).
#
# Builds the frontend locally, rsyncs frontend + backend to the VPS,
# installs/refreshes the systemd unit and nginx config, then restarts
# services. Safe to re-run (idempotent).
#
# Usage:
#   VPS_HOST=203.0.113.10 VPS_USER=deploy ./deploy/deploy.sh
#
# Config (env vars, all overridable):
#   VPS_HOST   - required. IP or hostname of the VPS.
#   VPS_USER   - SSH user with sudo rights on the VPS (default: deploy).
#   APP_DIR    - remote app directory (default: /opt/zonda).
#   SSH_PORT   - SSH port (default: 22).

set -euo pipefail

VPS_HOST="${VPS_HOST:?Set VPS_HOST, e.g. VPS_HOST=203.0.113.10 ./deploy/deploy.sh}"
VPS_USER="${VPS_USER:-deploy}"
APP_DIR="${APP_DIR:-/opt/zonda}"
SSH_PORT="${SSH_PORT:-22}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SSH="ssh -p $SSH_PORT $VPS_USER@$VPS_HOST"
RSYNC="rsync -az --port=$SSH_PORT -e \"ssh -p $SSH_PORT\""

echo "==> [1/6] Building frontend locally"
(
  cd "$REPO_ROOT/frontend"
  npm ci
  npm run build
)

echo "==> [2/6] Ensuring remote directories exist"
$SSH "mkdir -p $APP_DIR/frontend $APP_DIR/backend $APP_DIR/backups"

echo "==> [3/6] Syncing frontend build (dist/)"
eval "$RSYNC --delete \"$REPO_ROOT/frontend/dist/\" \"$VPS_USER@$VPS_HOST:$APP_DIR/frontend/dist/\""

echo "==> [4/6] Syncing backend source (excluding venv/data/caches)"
eval "$RSYNC --delete \
  --exclude='.venv' \
  --exclude='data' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='.pytest_cache' \
  \"$REPO_ROOT/backend/\" \"$VPS_USER@$VPS_HOST:$APP_DIR/backend/\""

echo "==> [5/6] Syncing deploy configs (nginx + systemd unit)"
eval "$RSYNC \"$REPO_ROOT/deploy/nginx-zonda.conf\" \"$VPS_USER@$VPS_HOST:$APP_DIR/deploy-nginx-zonda.conf\""
eval "$RSYNC \"$REPO_ROOT/deploy/zonda.service\" \"$VPS_USER@$VPS_HOST:$APP_DIR/deploy-zonda.service\""

echo "==> [6/6] Remote install/refresh: venv, deps, systemd, nginx"
$SSH bash -s <<REMOTE_SCRIPT
set -euo pipefail

echo "  -> Ensuring Python venv exists"
if [ ! -d "$APP_DIR/backend/.venv" ]; then
  python3 -m venv "$APP_DIR/backend/.venv"
fi

echo "  -> Installing/upgrading backend dependencies"
"$APP_DIR/backend/.venv/bin/pip" install --upgrade pip
"$APP_DIR/backend/.venv/bin/pip" install -r "$APP_DIR/backend/requirements.txt"

if [ ! -f "$APP_DIR/backend/.env" ]; then
  echo "  !! WARNING: $APP_DIR/backend/.env does not exist yet."
  echo "     Create it with the required ZONDA_* variables before starting the service."
fi

echo "  -> Installing systemd unit"
sudo cp "$APP_DIR/deploy-zonda.service" /etc/systemd/system/zonda.service
sudo systemctl daemon-reload
sudo systemctl enable zonda
sudo systemctl restart zonda

echo "  -> Installing nginx site config"
sudo cp "$APP_DIR/deploy-nginx-zonda.conf" /etc/nginx/sites-available/zonda
sudo ln -sf /etc/nginx/sites-available/zonda /etc/nginx/sites-enabled/zonda
sudo nginx -t
sudo systemctl reload nginx

echo "  -> Done. Service status:"
sudo systemctl --no-pager status zonda | head -n 5
REMOTE_SCRIPT

echo "==> Deploy finished successfully."
